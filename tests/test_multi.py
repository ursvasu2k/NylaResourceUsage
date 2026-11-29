from nyla_audit import multi


def test_tolerant_lookup_handles_gson_renames():
    # CurrentDay_EB (wire) and currentDayEB (java) and mEB (bill) all resolve.
    assert multi.gnum({"CurrentDay_EB": "5.5"}, "currentDayEB") == 5.5
    assert multi.gnum({"mEB": 3}, "EB") == 3.0
    assert multi.g({"Status": "Success"}, "status") == "Success"


HOME = {"Status": "Success", "Data": {
    "eBDGStatus": 0, "meterBal": 994.11,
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
