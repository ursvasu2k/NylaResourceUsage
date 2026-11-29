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
HOME = {'kWhRecToday': 2, 'kWhDelToday': 0, 'kWhRecMonth': 100, 'kWhDelMonth': 1,
        'CurrentDay_EB': 17, 'CurrentDay_DG': 0, 'CurrentMonth_EB': 850, 'CurrentMonth_DG': 40}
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


def test_deferred_login_failure_recovers_after_exception_scope_has_ended():
    callbacks, messages = [], []
    class Clock:
        @staticmethod
        def schedule_once(fn): callbacks.append(fn)
    def failing_fetch(*args, **kwargs): raise elnet.ELNetError('login: HTTP 401')
    method = load_main_function('_work', {'fetch': failing_fetch, 'report': r, 'Clock': Clock})
    class UI:
        def _known_since(self, *args): return None
        def _fail(self, message): messages.append(message)
    method(UI(), 'http://example.test', 'dummy', 'dummy')
    callbacks[0](0)
    assert len(messages) == 1 and 'Check your flat ID' in messages[0]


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
    assert all(c['period_code'] == 1 and c['start'] == '2026-11-01' and c['end'] == '2026-11-29' for c in calls)
    assert d['water_gaps'][0][0] == date(2026, 11, 8)
    assert d['resource_cost_points'] == {}
    assert any('not actual deductions' in msg for msg in d['messages'])
