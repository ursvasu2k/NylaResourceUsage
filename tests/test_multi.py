from nyla_audit import multi


def test_tolerant_lookup_handles_gson_renames():
    # CurrentDay_EB (wire) and currentDayEB (java) and mEB (bill) all resolve.
    assert multi.gnum({"CurrentDay_EB": "5.5"}, "currentDayEB") == 5.5
    assert multi.gnum({"mEB": 3}, "EB") == 3.0
    assert multi.g({"Status": "Success"}, "status") == "Success"


HOME = {"Status": "Success", "Data": {
    "eBDGStatus": 0, "meterBal": 994.11,
    "kWhRecToday": 1.0, "kWhDelToday": 0.0,
    "kWhRecMonth": 130.75, "kWhDelMonth": 3.09,
    "CurrentDay_EB": 1.0, "CurrentDay_DG": 0.0,
    "CurrentMonth_EB": 130.75, "CurrentMonth_DG": 3.09,
    "FixedChargesToday": 5.0, "FixedChargesMonth": 150.0}}

TARIFF = {"Status": "Success", "Data": [
    {"Type": "EB", "Unit": "kWh", "Cost": 8.24},
    {"Type": "DG", "Unit": "kWh", "Cost": 30.0},
    {"Type": "Water", "Unit": "KL", "Cost": 50.0}]}


def test_parse_home_and_mode():
    h = multi.parse_home(HOME)
    assert h.mode.startswith("AC") and h.balance == 994.11
    assert h.month_eb == 130.75 and h.month_dg == 3.09


def test_parse_tariff_rate_lookup():
    t = multi.parse_tariff(TARIFF)
    assert t.rate("EB") == 8.24 and t.rate("DG") == 30.0
    assert t.rate("grid", "EB") == 8.24  # synonym fallback
    assert t.rate("Nonexistent") is None


def test_bill_others_is_flagged():
    bill = {"Data": {"BillingMonth": "Nov-2026",
                     "Consumption": {"EB": 100, "DG": 2, "Solar": 0},
                     "Cost": {"EB": 824.0, "DG": 60.0, "Solar": 0, "Others": 250.0},
                     "TotalAmount": 1134.0}}
    rep = multi.build({"home": HOME, "tariff": TARIFF, "bill": bill})
    others = [r for r in rep.rows if r.utility == "Other charges"]
    assert others and others[0].charged == 250.0
    assert any("UNEXPLAINED_OTHERS" in f for f in others[0].flags)


def test_bill_charge_mismatch_detected():
    # EB billed at 100 units but cost 1000 while tariff says 8.24 -> mismatch.
    bill = {"Data": {"BillingMonth": "Nov",
                     "Consumption": {"EB": 100, "DG": 0, "Solar": 0},
                     "Cost": {"EB": 1000.0, "DG": 0, "Solar": 0, "Others": 0},
                     "TotalAmount": 1000.0}}
    rep = multi.build({"home": HOME, "tariff": TARIFF, "bill": bill})
    eb_bill = [r for r in rep.rows if r.utility.startswith("Power EB") and r.period.startswith("Bill")][0]
    assert eb_bill.expected == 824.0
    assert any("CHARGE_MISMATCH" in f for f in eb_bill.flags)


def test_bill_matching_tariff_has_no_flag():
    bill = {"Data": {"BillingMonth": "Nov",
                     "Consumption": {"EB": 100, "DG": 2, "Solar": 0},
                     "Cost": {"EB": 824.0, "DG": 60.0, "Solar": 0, "Others": 0},
                     "TotalAmount": 884.0}}
    rep = multi.build({"home": HOME, "tariff": TARIFF, "bill": bill})
    for r in rep.rows:
        if r.period.startswith("Bill"):
            assert not r.flags


def test_parse_resources_names_water_and_gas():
    raw = {"Data": {
        "digitalInputs": [{"name": "Water"}, {"name": "Gas"}],
        "resources": [
            {"axis": "2026-11-28", "value": [{"dI": 0.3}, {"dI": 1.2}]},
            {"axis": "2026-11-29", "value": [{"dI": 0.4}, {"dI": 0.0}]}]}}
    series = {s.name: s for s in multi.parse_resources(raw)}
    assert set(series) == {"Water", "Gas"}
    assert round(series["Water"].total, 2) == 0.7
    assert round(series["Gas"].total, 2) == 1.2


def test_parse_resources_flat_di_dict_form():
    raw = {"Data": {"digitalInputs": [{"name": "Water"}, {"name": "Gas"}],
                    "resources": [{"axis": "d1", "value": {"dI1": 2.0, "dI2": 5.0}}]}}
    series = {s.name: s for s in multi.parse_resources(raw)}
    assert series["Water"].total == 2.0 and series["Gas"].total == 5.0


def test_parse_energy_series():
    raw = {"Data": {"energy": [
        {"axis": "h1", "value": {"eB": 1.0, "dG": 0.0}},
        {"axis": "h2", "value": {"eB": 0.5, "dG": 2.0}}]}}
    s = multi.parse_energy(raw)
    assert s["EB"].total == 1.5 and s["DG"].total == 2.0


def test_report_renders_without_data():
    rep = multi.build({})
    assert "Current mode" in multi.render_text(rep)
    assert "No EB/DG tariff" in " ".join(rep.notes)


REAL_TARIFF = {"Status": "Success", "Data": [
    {"TariffType": "GRID", "TariffUnit": "1 Unit", "TariffCost": 8.5},
    {"TariffType": "DG", "TariffUnit": "1 Unit", "TariffCost": 40.0},
    {"TariffType": "Solar", "TariffUnit": "1 Unit", "TariffCost": 0.0},
    {"TariffType": "Gas", "TariffUnit": "Pulse", "TariffCost": 1.792},
    {"TariffType": "Water", "TariffUnit": "Pulse", "TariffCost": 0.014},
    {"TariffType": "", "TariffUnit": "Pulse", "TariffCost": 0.0}]}


def test_real_tariff_wire_names_and_grid_as_eb():
    t = multi.parse_tariff(REAL_TARIFF)
    assert t.rate("EB", "Grid") == 8.5   # GRID maps to EB via synonym
    assert t.rate("DG") == 40.0
    assert t.rate("Gas") == 1.792 and t.rate("Water") == 0.014
    assert "" not in t.rates  # blank rows skipped


def test_real_resources_empty_values_noted():
    res = {"Status": "Success", "Data": {
        "DigitalInputs": [{"Name": "Gas"}, {"Name": "Water"},
                          {"Name": "Digital Input-3"}, {"Name": "Digital Input-4"}],
        "Resources": [{"Axis": d, "Value": []} for d in
                      ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]]}}
    rep = multi.build({"home": HOME, "tariff": REAL_TARIFF, "resources": res})
    assert any("configured but returned no readings" in n for n in rep.notes)
    # Unused "Digital Input-3/4" are not shown as utility rows.
    assert not any(r.utility.startswith("Digital Input") for r in rep.rows)


def test_real_home_month_recompute_against_real_rates():
    rep = multi.build({"home": HOME, "tariff": REAL_TARIFF})
    eb_month = [r for r in rep.rows if r.utility.startswith("Power EB") and r.period == "This month"][0]
    assert eb_month.units == 130.75 and eb_month.expected == round(130.75 * 8.5, 2) or \
           abs(eb_month.expected - 130.75 * 8.5) < 0.01


def test_water_charge_recompute_from_tariff():
    res = {"Data": {"digitalInputs": [{"name": "Water"}],
                    "resources": [{"axis": "m", "value": [{"dI": 10.0}]}]}}
    cost = {"Data": {"digitalInputs": [{"name": "Water"}],
                     "resources": [{"axis": "m", "value": [{"dI": 700.0}]}]}}  # overcharged
    rep = multi.build({"home": HOME, "tariff": TARIFF, "resources": res, "resources_cost": cost})
    water = [r for r in rep.rows if r.utility == "Water"][0]
    assert water.units == 10.0 and water.charged == 700.0
    assert water.expected == 500.0  # 10 * 50
    assert any("CHARGE_MISMATCH" in f for f in water.flags)


def test_monthly_rows_from_bills():
    bills = {
        "2026-09": {"Data": {"BillingMonth": "Sep-26",
                             "Consumption": {"EB": 209.24, "DG": 0.44},
                             "Cost": {"EB": 1778.51, "DG": 17.57, "Others": 678.82},
                             "TotalAmount": 2474.90}},
        "2026-10": {"Data": {"BillingMonth": "Oct-26",
                             "Consumption": {"EB": 208.59, "DG": 0.36},
                             "Cost": {"EB": 1773.03, "DG": 14.38, "Others": 1373.80},
                             "TotalAmount": 3161.21}},
    }
    rows = multi.monthly_rows(bills)
    assert [r["month"] for r in rows] == ["Sep-26", "Oct-26"]
    oct = rows[1]
    assert round(oct["eb_rate"], 2) == 8.50   # implied grid rate
    assert round(oct["others_pct"]) == 43
    assert round(oct["dg_rate"]) == 40


def test_gui_fetch_uses_client(monkeypatch):
    # fetch() should log in, read home + bills, and return parsed rows.
    from nyla_audit import gui

    class FakeClient:
        def __init__(self, *a, **k): self.meter_id = 1
        def login(self): pass
        def home(self): return {"Data": {"eBDGStatus": 0, "meterBal": 994.11}}
        def bill(self, y, m):
            if (y, m) == (2026, 10):
                return {"Data": {"BillingMonth": "Oct-26", "Consumption": {"EB": 208.59, "DG": 0.36},
                                 "Cost": {"EB": 1773.03, "DG": 14.38, "Others": 1373.80},
                                 "TotalAmount": 3161.21}}
            raise gui.ELNetError("no bill")

    monkeypatch.setattr(gui, "ReadOnlyELNet", FakeClient)
    balance, mode, rows = gui.fetch("http://x", "C1", "pw", months=3)
    assert balance == 994.11 and mode.startswith("AC")
    assert len(rows) == 1 and rows[0]["others"] == 1373.80
