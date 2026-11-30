from datetime import date

import pytest

from nyla_audit import multi, transparency as t
from nyla_audit.client import ELNetError
from nyla_audit.elnet_api import ReadOnlyELNet


TODAY = date(2026, 11, 29)
TARIFF = {"Data": [
    {"TariffType": "GRID", "TariffUnit": "1 Unit", "TariffCost": 8.5},
    {"TariffType": "DG", "TariffUnit": "1 Unit", "TariffCost": 40},
    {"TariffType": "Gas", "TariffUnit": "Pulse", "TariffCost": 1.792},
    {"TariffType": "Water", "TariffUnit": "KL", "TariffCost": 50},
]}
BASE = {"tariff": TARIFF, "slabs": {"Data": {"IsSlabAvailable": False}},
        "home": {"Data": {"EBDGStatus": 1, "MeterBal": 400, "kWhRecToday": 2,
                           "kWhDelToday": 0, "kWhRecMonth": 100, "CurrentDay_EB": 17,
                           "CurrentDay_DG": 0, "CurrentMonth_EB": 850}}}


def item(report, period, name):
    return next(i for p in report.periods if p.key == period for i in p.items if i.name == name)


def resources(values, unit=None):
    definition = {"Name": "Water"}
    if unit:
        definition["Unit"] = unit
    return {"Data": {"DigitalInputs": [definition], "Resources": [
        {"Axis": day, "Value": [{"DI": n}]} for day, n in values]}}


def test_missing_information_is_not_zero_in_any_period():
    report = t.build({}, TODAY)
    assert {p.key for p in report.periods} == {"current", "day", "week", "month"}
    for p in report.periods:
        assert [i.name for i in p.items] == list(t.UTILITIES)
        assert all(i.used is None and i.charged is None and i.estimate is None for i in p.items)
    assert "Not available" in t.render_text(report)
    assert report.balance is None


def test_home_units_and_charge_are_separate_fields():
    report = t.build(BASE, TODAY, TODAY)
    grid = item(report, "day", t.UTILITIES[2])
    assert grid.used == 2 and grid.estimate == 17 and grid.charged == 17
    assert grid.check == "Matches within Rs 1"
    assert report.mode == "Generator power (DG)"
    assert item(report, "day", t.UTILITIES[3]).used == 0
    assert item(report, "current", "Others").charged is None


def test_saved_readings_need_capture_date_before_using_home_totals():
    for observed in (None, date(2026, 11, 28)):
        report = t.build(BASE, TODAY, observed)
        assert item(report, "day", t.UTILITIES[2]).used is None


def test_unknown_weekday_labels_do_not_become_this_weeks_usage():
    data = {**BASE, "energy": {"Data": {"Energy": [
        {"Axis": "Mon", "Value": {"EB": 12, "DG": 0}}]}}}
    report = t.build(data, TODAY, TODAY)
    assert item(report, "week", t.UTILITIES[2]).used is None
    assert any("weekday names" in n for n in report.notes)


def test_week_requires_all_days_and_keeps_cost_only_utilities_visible():
    days = [(f"2026-11-{d}", 2) for d in range(23, 30)]
    data = {**BASE, "resources": resources(days, "KL"),
            "resources_cost": resources([(day, 100) for day, _ in days])}
    report = t.build(data, TODAY, TODAY)
    water = item(report, "week", "Water")
    assert water.used == 14 and water.charged == 700 and water.estimate == 700
    assert water.check == "Matches within Rs 1"
    assert item(report, "month", "Water").used is None
    data.pop("resources")
    water = item(t.build(data, TODAY, TODAY), "week", "Water")
    assert water.used is None and water.charged == 700


def test_missing_resource_units_prevent_pulse_or_volume_estimates():
    data = {**BASE, "resources": resources([("2026-11-29", 10)])}
    water = item(t.build(data, TODAY, TODAY), "day", "Water")
    assert water.used == 10 and water.estimate is None
    assert "unit" in water.detail


def test_duplicate_or_invalid_days_never_make_complete_totals():
    for readings in ([('2026-11-29', 1), ('2026-11-29', 2)], [('2026-11-29', None)], [('2026-11-29', 'NaN')]):
        data = {"resources": resources(readings, "KL")}
        assert item(t.build(data, TODAY), "day", "Water").used is None


def test_slab_rates_are_not_treated_as_flat_rates():
    data = {**BASE, "slabs": {"Data": {"IsSlabAvailable": True}}}
    grid = item(t.build(data, TODAY, TODAY), "day", t.UTILITIES[2])
    assert grid.estimate is None and "slab" in grid.detail


def test_errors_are_not_parsed_as_zero_bills():
    error = {"Status": "Failure", "Message": "expired", "Data": None}
    assert multi.parse_bill(error) is None
    assert multi.monthly_rows({"2026-10": error}) == []
    report = t.build({"home": error, "bill_2026-10": error}, TODAY, TODAY)
    assert report.balance is None
    assert all(i.charged is None for p in report.periods for i in p.items)


def test_historical_bill_preserves_others_without_fabricating_gas_split():
    bill = {"Data": {"BillingMonth": "Oct-26", "Consumption": {"EB": 10, "DG": 1},
                     "Cost": {"EB": 90, "DG": 40, "Others": 100}, "TotalAmount": 230}}
    report = t.build({**BASE, "bill": bill}, TODAY, TODAY)
    assert item(report, "bill_2026-10", "Others").charged == 100
    assert item(report, "bill_2026-10", "Gas").charged is None
    assert "Confirm the rate" in item(report, "bill_2026-10", t.UTILITIES[2]).check


def test_html_escapes_data_and_does_not_include_login_details():
    report = t.build({}, TODAY, source="<script>alert(1)</script>")
    output = t.render_html(report)
    assert "<script>" not in output and "&lt;script&gt;" in output
    assert "Actual charged" in output and "Estimated cost" in output


def test_collect_continues_after_one_endpoint_fails():
    class Fake:
        def login(self): pass
        def home(self): return BASE['home']
        def tariff(self): return TARIFF
        def slabs(self): return BASE['slabs']
        def energy(self, **kwargs): raise ELNetError('unavailable')
        def resources(self, **kwargs): return resources([])
        def bill(self, *args): raise ELNetError('unavailable')
    data, errors = t.collect(Fake(), TODAY)
    assert data['home'] == BASE['home'] and 'resources' in data
    assert len(errors) == 3


def test_read_only_guard_and_application_error_validation(monkeypatch):
    client = ReadOnlyELNet('https://example.invalid', 'user', 'password', b'0'*32, b'1'*16)
    client.token = 'test'
    with pytest.raises(ELNetError):
        client.call('UnknownEndpoint', {})
    monkeypatch.setattr(client, '_post', lambda *a, **kw: {'Status': 'Failure', 'Data': None})
    with pytest.raises(ELNetError):
        client.home()


def test_first_home_call_uses_meter_id_after_login(monkeypatch):
    client = ReadOnlyELNet('https://example.invalid', 'u', 'p', b'0'*32, b'1'*16)
    def login():
        client.token, client.meter_id = 'token', 7
    seen = []
    monkeypatch.setattr(client, 'login', login)
    monkeypatch.setattr(client, '_post', lambda path, payload, **kw: seen.append(payload) or {'Status': 'Success'})
    client.home()
    assert seen == [{'MeterID': 7}]


def test_cli_saved_report_has_separate_utility_views(tmp_path, capsys):
    import json
    from nyla_audit.cli import main
    folder = tmp_path / 'probe'
    folder.mkdir()
    for name, raw in BASE.items():
        (folder / (name + '.json')).write_text(json.dumps(raw))
    config = tmp_path / 'config.toml'
    config.write_text('[[tariff]]\neffective_from = 2026-01-01\neb_rate = 8.5\ndg_rate = 40\n')
    target = tmp_path / 'report.html'
    assert main(['-c', str(config), 'report', '--probe-dir', str(folder),
                 '--date', '2026-11-29', '--as-of', '2026-11-29', '--html', str(target)]) == 0
    output = target.read_text(encoding='utf-8')
    assert all(label in output for label in ('Gas', 'Water', 'Current bill so far', 'Week', 'Month', 'Gas &amp; Water / other charges'))
    assert 'Rs 17.00' in output and 'Matches within Rs 1' in output
    assert 'Not available' in capsys.readouterr().out


def test_desktop_reports_missing_tcl_runtime(monkeypatch, capsys):
    import pytest
    tk = pytest.importorskip("tkinter")  # skip where Tkinter isn't installed (headless CI)
    from nyla_audit import gui
    def unavailable():
        raise tk.TclError('missing runtime')
    monkeypatch.setattr(tk, 'Tk', unavailable)
    assert gui.main() == 1
    assert 'Tcl/Tk' in capsys.readouterr().out


def test_v3_resource_divalue_supplies_real_day_week_month_amounts():
    # Synthetic values in the wire format verified in the supplied v3 APK.
    def raw(cost=False):
        return {'Data': {'DigitalInputs': [{'Name': 'Gas'}, {'Name': 'Water'}], 'Resources': [
            {'Axis': f'2026-11-{d}', 'Value': [{'DIValue': 4 if cost else 2}, {'DIValue': 9 if cost else 3}]}
            for d in range(1, 30)]}}
    report = t.build({'resources': raw(), 'resources_cost': raw(True)}, TODAY)
    for period, days in [('day', 1), ('week', 7), ('month', 29), ('current', 29)]:
        assert item(report, period, 'Gas').used == 2 * days
        assert item(report, period, 'Gas').charged == 4 * days
        assert item(report, period, 'Water').used == 3 * days
        assert item(report, period, 'Water').charged == 9 * days
    # Consumption counts do not establish litres/cubic metres or per-pulse estimates.
    assert item(report, 'month', 'Water').estimate is None


def test_v3_trending_request_matches_apk_and_uses_custom_dates(monkeypatch):
    client = ReadOnlyELNet('https://example.invalid', 'u', 'p', b'0'*32, b'1'*16)
    client.token, client.meter_id, client.user_id = 'token', 7, 99
    seen = []
    monkeypatch.setattr(client, '_post', lambda path, payload, **kw: seen.append((path, payload)) or {'Status': 'Success'})
    client.resources(period_code=1, start='2026-11-01', end='2026-11-29')
    client.resources(period_code=1, in_cost=True, start='2026-11-01', end='2026-11-29')
    client.energy(period_code=1, in_cost=True, start='2026-11-01', end='2026-11-29')
    assert [path for path, _ in seen] == ['GetResourcesDetails', 'GetResourcesDetailsInCost', 'GetResourcesDetailsInCost']
    assert seen[0][1] == {'UserId': 99, 'MeterID': 7, 'Input': 1, 'Type': 2, 'StartDate': '2026-11-01', 'EndDate': '2026-11-29'}
    assert seen[2][1]['Type'] == 1


def test_v3_power_uses_resources_envelope():
    raw = {'Data': {'DigitalInputs': [{'Name': 'GRID'}, {'Name': 'DG'}], 'Resources': [
        {'Axis': '2026-11-29', 'Value': [{'DIValue': 2}, {'DIValue': 1}]}]}}
    report = t.build({'energy': raw, 'energy_cost': raw}, TODAY)
    assert item(report, 'day', t.UTILITIES[2]).used == 2
    assert item(report, 'day', t.UTILITIES[3]).charged == 1


def test_diagnostics_excludes_login_secrets(tmp_path):
    import json
    path = tmp_path / 'diagnostics.json'
    report = t.build({'resources': {'Data': {'Resources': [], 'AuthToken': 'secret',
                                           'Password': 'pw', 'DeviceId': 'private'}},
                      '_requests': {'resources_cost': {'ok': False, 'error': 'HTTP 405'}}}, TODAY)
    t.save_diagnostics(report, path)
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert saved['resources']['Data'] == {'Resources': []}
    assert saved['_requests']['resources_cost']['error'] == 'HTTP 405'


def test_live_v3_day_labels_require_a_unique_captured_date_range():
    raw = {'Data': {'DigitalInputs': [{'Name': 'Gas'}], 'Resources': [
        {'Axis': '29', 'Value': [{'DIName': 'DI1', 'DIValue': 8}]}]}}
    assert item(t.build({'resources': raw}, TODAY), 'day', 'Gas').used is None
    raw['_nyla_query'] = {'Input': 1, 'StartDate': '2026-11-01', 'EndDate': '2026-11-29'}
    gas = item(t.build({'resources': raw, 'tariff': TARIFF}, TODAY), 'day', 'Gas')
    assert gas.used == 8 and gas.unit == 'meter counts'
    assert gas.estimate == pytest.approx(8 * 1.792) and gas.charged is None
    assert 'assumes' in gas.detail
    raw['_nyla_query']['EndDate'] = '2026-12-29'
    assert item(t.build({'resources': raw}, TODAY), 'day', 'Gas').used is None


def test_dated_power_total_is_not_overwritten_by_conflicting_home_total():
    data = {**BASE, 'energy': {'Data': {'Energy': [
        {'Axis': '2026-11-29', 'Value': {'EB': 3, 'DG': 0}}]}}}
    grid = item(t.build(data, TODAY, TODAY), 'day', t.UTILITIES[2])
    assert grid.used == 3
    assert 'differs' in grid.detail


def test_water_gap_does_not_present_zero_as_consumption_or_free_usage():
    from nyla_audit.config import ReportingIssue
    data = {**BASE, 'resources': resources([(f'2026-11-{d}', 0) for d in range(23, 30)], 'KL')}
    report = t.build(data, TODAY, issues=[ReportingIssue('Water', date(2026, 11, 8))])
    for period in ('day', 'week'):
        water = item(report, period, 'Water')
        assert water.used == 0  # Keep the source reading for evidence.
        assert water.usage == 'Unreliable — server reports zero'
        assert water.estimate is None and water.estimated_cost == 'Withheld — reporting issue'
        assert 'Possible water meter reporting issue since 8 November 2026' == water.check
        assert water.difference is None
    assert 'role="alert"' in t.render_html(report)
    assert 'Withheld — reporting issue' in t.render_text(report)
    assert data['resources']['Data']['Resources'][0]['Value'][0]['DI'] == 0


def test_month_containing_water_gap_is_incomplete_even_with_positive_counts():
    from nyla_audit.config import ReportingIssue
    days = [(f'2026-11-{d}', 10 if d < 8 else 0) for d in range(1, 30)]
    report = t.build({**BASE, 'resources': resources(days, 'KL')}, TODAY,
                     issues=[ReportingIssue('Water', date(2026, 11, 8))])
    for period in ('current', 'month'):
        water = item(report, period, 'Water')
        assert water.used == 70 and water.usage.startswith('Incomplete:')
        assert water.estimate is None and water.reporting_issue_since == date(2026, 11, 8)


def test_water_gap_does_not_affect_earlier_days_or_other_utilities():
    from nyla_audit.config import ReportingIssue
    issues = [ReportingIssue('Water', date(2026, 11, 8))]
    earlier = t.build({'resources': resources([('2026-11-07', 0)], 'KL')}, date(2026, 11, 7), issues=issues)
    assert item(earlier, 'day', 'Water').reporting_issue_since is None
    report = t.build(BASE, TODAY, TODAY, issues=issues)
    assert item(report, 'day', t.UTILITIES[3]).used == 0
    assert item(report, 'day', t.UTILITIES[3]).reporting_issue_since is None
    assert item(report, 'day', t.UTILITIES[3]).estimated_cost == 'Rs 0.00'


def test_water_resumption_clears_later_days_but_not_month_containing_gap():
    from nyla_audit.config import ReportingIssue
    data = {'resources': resources([(f'2026-11-{d}', 2 if d == 30 else 0) for d in range(1, 31)], 'KL')}
    report = t.build(data, date(2026, 11, 30), issues=[ReportingIssue('Water', date(2026, 11, 8))])
    assert item(report, 'day', 'Water').reporting_issue_since is None
    assert item(report, 'day', 'Water').used == 2
    assert item(report, 'month', 'Water').reporting_issue_since is not None


def test_known_reporting_gap_preserves_actual_server_charge():
    from nyla_audit.config import ReportingIssue
    data = {'resources': resources([('2026-11-29', 0)], 'KL'),
            'resources_cost': resources([('2026-11-29', 25)])}
    water = item(t.build(data, TODAY, issues=[ReportingIssue('Water', date(2026, 11, 8))]), 'day', 'Water')
    assert water.charged == 25 and water.estimate is None
    assert water.check.startswith('Possible water')


def test_reporting_issues_are_scoped_to_configured_account(tmp_path, monkeypatch):
    from nyla_audit.config import reporting_issues_for
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[server]\nbase_url = "https://example.invalid"\nusername = "flat1"\n'
        '[[tariff]]\neffective_from = 2026-01-01\neb_rate = 8.5\ndg_rate = 40\n'
        '[[reporting_issue]]\nutility = "Water"\nsince = 2026-11-08\n')
    assert reporting_issues_for('https://example.invalid/', 'flat1')[0].since == date(2026, 11, 8)
    assert reporting_issues_for('https://example.invalid', 'flat2') == []
    assert reporting_issues_for('https://other.invalid', 'flat1') == []


def test_water_history_marks_last_nonzero_and_gap_without_inventing_usage():
    from nyla_audit.config import ReportingIssue
    days = [(f'2026-11-{d}', 313 if d == 7 else 0) for d in range(1, 30)]
    report = t.build({'resources': resources(days, 'meter counts')}, TODAY,
                     issues=[ReportingIssue('Water', date(2026, 11, 8))])
    history = {row.day.day: row for row in report.water_history}
    assert len(history) == 29
    assert history[7].reported == 313 and history[7].status == 'Last nonzero reading before the reporting gap'
    assert not history[7].gap
    assert all(history[d].gap and history[d].reported == 0 and 'unknown' in history[d].status for d in range(8, 30))
    assert 'Day-wise water history' in t.render_html(report)
    assert '2026-11-07' in t.render_text(report)


def test_water_history_missing_day_remains_missing_and_does_not_become_zero():
    report = t.build({'resources': resources([('2026-11-07', 313)], 'meter counts')}, TODAY)
    row = next(row for row in report.water_history if row.day.day == 8)
    assert row.reported is None and row.reading == 'Missing' and row.status == 'No reading returned'


def test_extra_difference_and_others_are_distinct_and_unknown_is_not_zero():
    grid = t.Item('Grid power (AC / EB)', used=10, rate=8.5, estimate=85, charged=100)
    assert grid.difference == 15 and grid.extra_text == 'Rs 15.00 above estimate'
    grid.charged = 75
    assert grid.extra_text == 'Rs 10.00 below estimate'
    grid.charged = None
    assert grid.extra_text.startswith('Cannot check')
    others = t.Item('Others', charged=250)
    assert '250.00' in others.extra_text and 'no breakdown given' in others.extra_text
    assert others.difference is None
    grid.charged, grid.estimate = 100, 85
    grid.comparison = False
    assert 'confirm that month’s price / meter-count conversion' in grid.extra_text


def test_differences_match_displayed_paise_and_do_not_label_rounding_as_hidden():
    row = t.Item('Grid power (AC / EB)', estimate=1773.015, charged=1773.03)
    assert row.difference == 0.01
    assert 'within Rs 1 rounding allowance' in row.extra_text


def test_unit_rates_are_always_visible_and_power_units_are_clear():
    report = t.build(BASE, TODAY, TODAY)
    rates = dict(report.rates)
    assert rates['Grid power (AC / EB)'] == 'Rs 8.5 / kWh'
    assert rates['Generator power (DG)'] == 'Rs 40 / kWh'
    assert rates['Gas'] == 'Rs 1.792 / Pulse'
    assert rates['Water'] == 'Rs 50 / KL'
    assert 'Listed prices' in t.render_text(report)
    assert 'Difference / breakdown' in t.render_html(report)


def test_gas_water_label_preserves_combined_server_amount_and_estimate_caveat():
    bill = {'Data': {'Consumption': {'EB': 10, 'DG': 0},
                     'Cost': {'EB': 85, 'DG': 0, 'Others': 1373.80}, 'TotalAmount': 1458.80}}
    report = t.build({**BASE, 'bill_2026-10': bill}, TODAY, TODAY)
    combined = item(report, 'bill_2026-10', 'Others')
    assert combined.display_name == 'Gas & Water / other charges'
    assert combined.charged == 1373.80 and combined.estimate is None
    for output in (t.render_text(report), t.render_html(report)):
        assert 'Others' not in output and '1,373.80' in output
        assert 'not confirmed deductions' in output and 'may include other fees' in output


def test_bill_total_difference_is_exposed_without_folding_it_into_others():
    bill = {'Data': {'Consumption': {'EB': 10, 'DG': 0},
                     'Cost': {'EB': 85, 'DG': 0, 'Solar': 0, 'Others': 100}, 'TotalAmount': 200}}
    report = t.build({'bill_2026-10': bill}, TODAY)
    period = next(p for p in report.periods if p.key == 'bill_2026-10')
    assert period.bill_residual == 15
    assert next(i for i in period.items if i.name == 'Others').charged == 100
    assert 'Bill total minus the listed charges' in t.render_html(report)
