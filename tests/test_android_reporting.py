"""Android regressions use synthetic data in the verified ELNetPPS wire format."""
import ast
from datetime import date, timedelta
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'androidapp'))
import elnet
import reporting as r

TODAY = date(2026, 11, 29)
HOME = {'MeterBal': 100, 'kWhRecToday': 2, 'kWhDelToday': 0, 'kWhRecMonth': 100, 'kWhDelMonth': 1,
        'CurrentDay_EB': 17, 'CurrentDay_DG': 0, 'CurrentMonth_EB': 850, 'CurrentMonth_DG': 40,
        'CurrentDay_Solar': 0, 'CurrentMonth_Solar': 0, 'FixedChargesToday': 0, 'FixedChargesMonth': 0}
RATES = {'grid': (8.5, '1 Unit'), 'dg': (40, '1 Unit'), 'gas': (1.792, 'Pulse'), 'water': (0.014, 'Pulse')}


def sample(kind=2):
    names = ['Gas', 'Water'] if kind == 2 else ['EB', 'DG']
    return {'Data': {'DigitalInputs': [{'Name': n} for n in names], 'Resources': [
        {'Axis': f'{i:02}', 'Value': [{'DIName': 'DI1', 'DIValue': 2},
                                    {'DIName': 'DI2', 'DIValue': (100 if i < 8 else 0) if kind == 2 else 0}]}
        for i in range(1, 30)]},
        '_nyla_query': {'Input': 1, 'StartDate': '2026-11-01', 'EndDate': '2026-11-29'}}


def data():
    resources = r.dated_resources(sample())
    return {'today': TODAY, 'usage': elnet.home_usage(HOME), 'rates': RATES,
            'power_points': {}, 'power_cost_points': {}, 'resource_points': resources,
            'resource_cost_points': {}, 'water_gaps': r.water_gaps(resources['water']),
            'flat_rate_confirmed': True}


def load_main_function(name, namespace):
    tree = ast.parse((Path(__file__).resolve().parents[1] / 'androidapp/main.py').read_text(encoding='utf-8'))
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
    assert len(functions) == 1
    exec(compile(ast.Module(body=functions, type_ignores=[]), 'androidapp/main.py', 'exec'), namespace)
    return namespace[name]


def test_power_units_are_not_rupees_on_both_clients():
    from nyla_audit import transparency as desktop
    usage = elnet.home_usage(HOME)
    assert usage['day_eb'] == 2 and usage['day_eb_charge'] == 17
    assert usage['month_eb'] == 100 and usage['month_eb_charge'] == 850
    assert usage['month_dg'] == 1 and usage['month_dg_charge'] == 40
    statement = desktop.build({'home': {'Data': HOME}}, TODAY, TODAY)
    row = next(i for p in statement.periods if p.key == 'month' for i in p.items if i.name.startswith('Grid'))
    assert row.used == usage['month_eb'] and row.charged == usage['month_eb_charge']


def test_daily_and_monthly_electricity_costs_use_the_right_fields():
    rows = r.power_rows(data(), 'day')
    values = dict(rows[0][1])
    assert values['Used'].startswith('2.000')
    assert values['Amount charged'] == 'Rs 17.00' and values['Expected cost'] == 'Rs 17.00'
    assert values['Difference'] == 'Matches the estimate'


def test_week_does_not_reuse_month_or_day_charge():
    values = dict(r.power_rows(data(), 'week')[0][1])
    assert values['Amount charged'] == r.UNKNOWN


def test_tenant_breakdown_separates_actual_cost_from_estimate_and_missing_water():
    rows = {row['name']: row for row in r.utility_breakdown(data(), 'day')}
    assert set(rows) == {'Grid power', 'DG power', 'Gas', 'Water'}
    assert rows['Grid power']['actual'] == rows['Grid power']['estimate'] == 'Rs 17.00'
    assert rows['DG power']['actual'] == 'Rs 0.00'
    assert rows['Gas']['actual'] == r.UNKNOWN and rows['Gas']['estimate'] == 'Rs 3.58'
    assert '1.792' in rows['Gas']['price'] and 'pulse' in rows['Gas']['price']
    water = rows['Water']
    assert water['warning'] and 'Unknown' in water['used']
    assert water['estimate'] == 'Cannot calculate reliably'
    assert '08 Nov 2026' in water['reading'] and '07 Nov' in water['reading']
    assert water['actual'] == r.UNKNOWN


def test_partial_resource_history_shows_recorded_count_without_full_period_cost():
    d = data()
    d['resource_points']['gas'].pop(date(2026, 11, 1))
    gas = next(row for row in r.utility_breakdown(d, 'month') if row['name'] == 'Gas')
    assert '56 counts recorded; full use unknown' == gas['used']
    assert '1 of 29' in gas['reading']
    assert gas['estimate'] == 'Cannot calculate reliably' and gas['warning']
    grid = r.utility_breakdown(d, 'week')[0]
    assert 'without a reading' in grid['reading'] and grid['actual'] == r.UNKNOWN


def test_daily_history_can_show_previous_month_and_keeps_unit_price_in_each_cell():
    d = data()
    d['today'] = date(2026, 12, 1)
    rows = r.gas_water_history(d, date(2026, 11, 1), date(2026, 11, 30))
    assert len(rows) == 30 and rows[6][0] == date(2026, 11, 7)
    assert '1.792' in rows[6][1] and '0.014' in rows[6][2]
    assert rows[6][4] and rows[7][3]
    assert 'Cannot calculate' in rows[7][2]


def test_fresh_december_load_detects_november_gap_even_when_bill_is_unavailable():
    from types import SimpleNamespace
    calls = []
    class FakeClient:
        def __init__(self, *args): pass
        def login(self): pass
        def home(self): return {'Data': HOME}
        def tariff(self): return {'Data': []}
        def slabs(self): return {'Data': {'IsSlabAvailable': False}}
        def bill(self, *args): raise elnet.ELNetError('HTTP 400')
        def resources(self, **kwargs):
            calls.append(kwargs)
            if kwargs.get('in_cost'): raise elnet.ELNetError('HTTP 405')
            first, last = date.fromisoformat(kwargs['start']), date.fromisoformat(kwargs['end'])
            days = [first+timedelta(days=i) for i in range((last-first).days+1)]
            return {'Data': {'DigitalInputs': [{'Name': 'Gas'}, {'Name': 'Water'}],
                'Resources': [{'Axis': day.isoformat(), 'Value': [
                    {'DIName': 'DI1', 'DIValue': 3},
                    {'DIName': 'DI2', 'DIValue': 313 if day == date(2026, 11, 7) else 0}]} for day in days]},
                '_nyla_query': {'Input': 1, 'StartDate': kwargs['start'], 'EndDate': kwargs['end']}}
    module = SimpleNamespace(Client=FakeClient, **{n: getattr(elnet, n) for n in
        ('ELNetError', '_get', '_num', 'home_usage', 'tariff_rates', 'prev_month', 'parse_bill')})
    fetch = load_main_function('fetch', {'MONTHS': 12, 'date': date, 'timedelta': timedelta, 'elnet': module, 'report': r})
    d = fetch('http://example.test', 'dummy', 'dummy', months=1, today=date(2026, 12, 1))
    assert d['rows'] == []
    assert d['water_gaps'] == [(date(2026, 11, 8), None)]
    assert d['resource_points']['water'][date(2026, 11, 7)] == 313
    assert d['resource_points']['gas'][date(2026, 12, 1)] == 3
    assert any(c['start'] == '2026-11-01' and c['end'] == '2026-11-30' for c in calls)


def test_electricity_units_and_charges_come_from_the_same_home_response():
    d = data()
    d['power_points'] = {'eb': {TODAY: 99}}
    values = dict(r.power_rows(d, 'day')[0][1])
    assert values['Used'].startswith('2.000')
    assert values['Expected cost'] == values['Amount charged'] == 'Rs 17.00'


def test_remainder_is_not_automatically_a_gas_water_charge():
    assert r.remaining_deduction(120, 30, 80, 0, 0) == 10
    assert r.remaining_deduction(120, 30, 80, 0, 5) == 5
    assert r.remaining_deduction(100, 30, 80, 0, 0) == -10
    assert r.remaining_deduction(None, 30, 80, 0, 0) is None
    assert r.remaining_deduction(120, 30, None, 0, 0) is None
    assert r.remaining_deduction(120, 30, 80, None, 0) is None


def test_balance_and_estimates_are_not_a_total_daily_deduction():
    d = data()
    d['balance'] = 120
    rows, remaining = r.deduction_check(d, 'day')
    assert remaining is None
    assert dict(rows)['Total deducted for this period'] == r.UNKNOWN
    assert dict(rows)['Grid + generator charged'] == 'Rs 17.00'
    d['deduction_totals'] = {'day': 120}
    assert r.deduction_check(d, 'day')[1] == 103
    assert r.deduction_check(d, 'month')[1] is None


def test_others_breakdown_uses_the_entire_bill_month_and_keeps_paise():
    first, last = r.month_bounds(2026, 10)
    points = {'gas': {first+timedelta(days=i): (665 if i == 0 else 0) for i in range(31)},
              'water': {first+timedelta(days=i): (13009 if i == 0 else 0) for i in range(31)}}
    rows = dict(r.others_rows(points, RATES, first, last, [], 1373.80))
    assert 'Rs 1,191.68' in rows['Gas — estimated cost']
    assert 'Rs 182.13' in rows['Water — estimated cost']
    assert rows['Gas + water — estimated total'] == 'Rs 1,373.81'
    assert rows['Combined amount on bill'] == 'Rs 1,373.80'
    assert 'Rs 0.01 less' in rows['Difference from that estimate']
    points['water'].pop(last)
    rows = dict(r.others_rows(points, RATES, first, last, [], 1373.80))
    assert 'Cannot calculate' in rows['Gas + water — estimated total']
    assert rows['Difference from that estimate'] == 'Cannot check yet'


def test_others_cannot_assign_the_remainder_to_missing_water():
    d = data()
    first = r.period_start(TODAY, 'week')
    rows = dict(r.others_rows(d['resource_points'], RATES, first, TODAY, d['water_gaps'], 10))
    assert 'Rs 10.00' == rows['Combined amount on bill']
    assert 'readings may be missing' in rows['Water — estimated cost']
    assert rows['Difference from that estimate'] == 'Cannot check yet'
    assert 'Rs 0.00' not in rows['Water — estimated cost']


def test_count_estimate_requires_a_pulse_rate_and_month_bounds_handle_leap_year():
    first, last = r.month_bounds(2024, 2)
    assert last == date(2024, 2, 29)
    points = {'gas': {first: 10}, 'water': {first: 10}}
    estimates = r.resource_estimates(points, {'gas': (1, 'm3'), 'water': (.014, 'Pulse')}, first, first, [])
    assert estimates['gas'][0] is None
    assert estimates['water'][0] == .14
    assert r.bill_month_matches('Oct-26', 2026, 10)
    assert not r.bill_month_matches('Sep-26', 2026, 10)
    assert not r.bill_month_matches('Unclear date', 2026, 10)


def test_historical_breakdown_requests_the_bill_month_not_the_current_month():
    from types import SimpleNamespace
    calls = []
    class FakeClient:
        def __init__(self, *args): pass
        def login(self): pass
        def home(self): return {'Data': HOME}
        def tariff(self): return {'Data': []}
        def slabs(self): return {'Data': {'IsSlabAvailable': False}}
        def bill(self, year, month):
            return {'Data': {'BillingMonth': 'Oct-26', 'TotalAmount': 500,
                             'Cost': {'EB': 300, 'DG': 100, 'Others': 100}}}
        def resources(self, **kwargs):
            calls.append(kwargs)
            if kwargs.get('in_cost'): raise elnet.ELNetError('HTTP 405')
            first, last = date.fromisoformat(kwargs['start']), date.fromisoformat(kwargs['end'])
            raw = sample()
            raw['Data']['Resources'] = [{'Axis': f'{(first+timedelta(days=i)).day:02}',
                 'Value': [{'DIName': 'DI1', 'DIValue': 2}, {'DIName': 'DI2', 'DIValue': 10}]}
                 for i in range((last-first).days+1)]
            raw['_nyla_query'].update(StartDate=kwargs['start'], EndDate=kwargs['end'])
            return raw
    module = SimpleNamespace(Client=FakeClient, **{n: getattr(elnet, n) for n in
                             ('ELNetError', '_get', '_num', 'home_usage', 'tariff_rates', 'prev_month', 'parse_bill')})
    fetch = load_main_function('fetch', {'MONTHS': 12, 'date': date, 'timedelta': timedelta, 'elnet': module, 'report': r})
    d = fetch('http://example.test', 'dummy', 'dummy', months=1, today=TODAY)
    bill = d['rows'][0]
    assert bill['start'] == date(2026, 10, 1) and bill['end'] == date(2026, 10, 31)
    assert len(bill['resource_points']['water']) == 31
    assert any(c['start'] == '2026-10-01' and c['end'] == '2026-10-31' for c in calls)
    assert d['deduction_totals'] == {}


def test_water_gap_starts_after_last_positive_and_suppresses_zero_estimate():
    d = data()
    assert d['water_gaps'] == [(date(2026, 11, 8), None)]
    values = dict(r.resource_rows(d, 'week')[1][1])
    assert 'Unknown' in values['Used']
    assert 'Not calculated' in values['Expected cost']
    assert values['Amount charged'] == r.UNKNOWN
    assert values['Expected cost'] != 'Rs 0.00'
    assert 'full use is unknown' in dict(r.resource_rows(d, 'month')[1][1])['Used']


def test_history_preserves_last_reading_and_raw_zeros_as_evidence():
    rows = r.water_history(data())
    assert rows[6][0] == date(2026, 11, 7) and rows[6][1] == 100 and rows[6][4]
    assert rows[7][1] == 0 and rows[7][3] and 'unknown' in rows[7][2]


def test_combined_daily_history_keeps_gas_estimate_during_water_gap():
    rows = r.gas_water_history(data())
    assert len(rows) == 29
    day, gas, water, gap, last = rows[6]
    assert day == date(2026, 11, 7) and last and not gap
    assert 'Used: 2 counts' in gas and 'Estimated cost: Rs 3.58' in gas
    assert 'Used: 100 counts' in water and 'Estimated cost: Rs 1.40' in water
    assert 'Last nonzero reading' in water
    day, gas, water, gap, last = rows[7]
    assert day == date(2026, 11, 8) and gap and not last
    assert 'Estimated cost: Rs 3.58' in gas and 'Charged: Not shared' in gas
    assert 'Used: Unknown' in water and 'Server count: 0' in water
    assert 'Estimated cost: Cannot calculate' in water and 'Rs 0.00' not in water


def test_combined_daily_history_keeps_missing_readings_prices_and_charges_distinct():
    d = data()
    first = date(2026, 11, 1)
    d['resource_points']['gas'].pop(first)
    d['resource_cost_points'] = {'gas': {first: 5}, 'water': {first: 0}}
    gas, water = r.gas_water_history(d)[0][1:3]
    assert 'Used: Unknown' in gas and 'No reading received' in gas
    assert 'Estimated cost: Cannot calculate' in gas and 'Charged: Rs 5.00' in gas
    assert 'Estimated cost: Rs 1.40' in water and 'Charged: Rs 0.00' in water
    d['rates']['gas'] = (1.792, 'm3')
    assert 'Estimated cost: Cannot calculate' in r.gas_water_history(d)[1][1]


def test_known_issue_persists_into_next_month_but_not_other_account():
    points = {date(2026, 12, 1): 0, date(2026, 12, 2): 0}
    assert r.water_gaps(points, date(2026, 11, 8)) == [(date(2026, 11, 8), None)]
    assert r.water_gaps(points) == []
    assert r.account_key('http://example.test/', 'flat1') == r.account_key('http://example.test', 'flat1')
    assert r.account_key('http://example.test', 'flat1') != r.account_key('http://example.test', 'flat2')


def test_recovered_water_does_not_make_the_earlier_gap_disappear():
    points = data()['resource_points']['water']
    points[date(2026, 11, 30)] = 50
    gaps = r.water_gaps(points)
    assert r.gap_for(gaps, date(2026, 11, 29), date(2026, 11, 29))
    assert r.gap_for(gaps, date(2026, 11, 30), date(2026, 11, 30)) is None


def test_missing_and_duplicate_values_do_not_become_zero():
    raw = sample()
    raw['Data']['Resources'][3]['Value'] = []
    raw['Data']['Resources'].append(raw['Data']['Resources'][4])
    points = r.dated_resources(raw)['water']
    assert points[date(2026, 11, 4)] is None
    assert points[date(2026, 11, 5)] is None
    assert r.total(points, date(2026, 11, 1), TODAY) is None


def test_reordered_di_values_do_not_swap_gas_and_water():
    raw = sample()
    raw['Data']['Resources'][0]['Value'].reverse()
    points = r.dated_resources(raw)
    assert points['gas'][date(2026, 11, 1)] == 2
    assert points['water'][date(2026, 11, 1)] == 100


def test_monthly_bill_missing_cost_stays_unknown():
    bill = elnet.parse_bill({'Data': {'Cost': {'Others': 100}, 'TotalAmount': 100}})
    assert bill['eb'] is None and bill['others'] == 100
    assert elnet.parse_bill({'Status': 'Failure', 'Data': None}) is None


@pytest.mark.parametrize('error,rejected', [(elnet.AuthenticationError('rejected'), True),
                                          (elnet.ELNetError('login: connection timed out'), False)])
def test_deferred_login_failure_recovers_after_exception_scope_has_ended(error, rejected):
    import signin
    import threading
    callbacks, results = [], []
    class Clock:
        @staticmethod
        def schedule_once(fn): callbacks.append(fn)
    def failing_fetch(*args, **kwargs): raise error
    method = load_main_function('_work', {'fetch': failing_fetch, 'report': r, 'Clock': Clock, 'elnet': elnet})
    class UI:
        _request_slots = threading.BoundedSemaphore(2)
        def _known_since(self, *args): return None
        def _load_failed(self, *args, **kwargs): results.append((args, kwargs))
    credentials = signin.Credentials('http://example.test', 'dummy', 'dummy-password')
    method(UI(), credentials, 7, True)
    callbacks[0](0)
    assert results == [((7, credentials, rejected, True), {'retryable': True})]


def test_fetch_requests_dated_history_and_handles_unavailable_costs():
    calls = []
    class FakeClient:
        def __init__(self, *args): pass
        def login(self): pass
        def home(self): return {'Data': HOME}
        def tariff(self): return {'Data': [{'TariffType': 'GRID', 'TariffCost': 8.5, 'TariffUnit': '1 Unit'}]}
        def slabs(self): return {'Data': {'IsSlabAvailable': False}}
        def resources(self, **kwargs):
            calls.append(kwargs)
            if kwargs['in_cost']: raise elnet.ELNetError('HTTP 405')
            return sample(kwargs['resource_type'])
    class Module:
        Client = FakeClient
        ELNetError = elnet.ELNetError
        _get = staticmethod(elnet._get)
        _num = staticmethod(elnet._num)
        home_usage = staticmethod(elnet.home_usage)
        tariff_rates = staticmethod(elnet.tariff_rates)
        prev_month = staticmethod(elnet.prev_month)
    fetch = load_main_function('fetch', {'MONTHS': 12, 'date': date, 'timedelta': timedelta, 'elnet': Module, 'report': r})
    d = fetch('http://example.test', 'dummy', 'dummy', months=0, today=TODAY)
    assert all(c['period_code'] == 1 for c in calls)
    assert any(c['start'] == '2026-10-01' and c['end'] == '2026-10-31' and c['resource_type'] == 2 for c in calls)
    assert all((c['start'], c['end']) in [('2026-11-01', '2026-11-29'), ('2026-10-01', '2026-10-31')] for c in calls)
    assert d['water_gaps'][0][0] == date(2026, 11, 8)
    assert d['resource_cost_points'] == {}
    assert any('not actual deductions' in msg for msg in d['messages'])
