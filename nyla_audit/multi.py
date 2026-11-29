"""Consolidated multi-utility report: gas, water, power (EB/DG).

Takes the raw JSON captured from the ELNet server (see elnet_api.probe) and
produces a CURRENT / day / week / month view per utility, with consumption and
charges, plus an independent recompute from the tariff so you can see whether
the charge matches units x rate or whether extra is being taken.

Parsing is deliberately tolerant: the app's Gson layer renames fields
(CurrentDay_EB, mEB, totalEB ...), so keys are matched case-insensitively,
ignoring separators and an optional leading 'm'. Confirm against a real probe.
"""
from __future__ import annotations

import re
import math
from dataclasses import dataclass, field


# ---- tolerant field access --------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _variants(key: str) -> set[str]:
    n = _norm(key)
    out = {n}
    if key[:1].lower() == "m" and len(key) > 1 and key[1:2].isupper():
        out.add(_norm(key[1:]))  # Gson 'm' prefix: mEB -> eb
    return out


def _lookup(d: dict) -> dict[str, object]:
    """Map every normalised variant of each key to its value."""
    table: dict[str, object] = {}
    for k, v in d.items():
        for variant in _variants(str(k)):
            table.setdefault(variant, v)
    return table


def g(d: dict | None, *names, default=None):
    if not isinstance(d, dict):
        return default
    table = _lookup(d)
    for name in names:
        for variant in _variants(name):
            if variant in table:
                return table[variant]
    return default


def gnum(d: dict | None, *names, default=0.0) -> float:
    v = g(d, *names, default=None)
    if v is None or v == "":
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def data_of(raw: dict | None) -> dict:
    """Unwrap the common {Status, Message, Data} envelope."""
    status = g(raw, "Status")
    if status is not None and str(status).lower() != "success":
        return {}
    inner = g(raw, "Data", "data")
    if isinstance(raw, dict) and "data" in _lookup(raw):
        return inner if isinstance(inner, dict) else {}
    return inner if isinstance(inner, dict) else (raw if isinstance(raw, dict) else {})


# ---- parsed views -----------------------------------------------------------
@dataclass
class Tariff:
    rates: dict[str, float] = field(default_factory=dict)  # normalised type -> cost
    rows: list[tuple[str, str, float]] = field(default_factory=list)  # (type, unit, cost)

    def rate(self, *type_names: str) -> float | None:
        for t in type_names:
            if _norm(t) in self.rates:
                return self.rates[_norm(t)]
        return None


def parse_tariff(raw: dict | None) -> Tariff:
    status = g(raw, "Status")
    if status is not None and str(status).lower() != "success":
        return Tariff()
    rows_in = g(raw, "Data", "data") or []
    if isinstance(rows_in, dict):
        rows_in = g(rows_in, "Data", "data", default=[]) or []
    t = Tariff()
    for r in rows_in if isinstance(rows_in, list) else []:
        typ = str(g(r, "TariffType", "Type", "mType", default=""))
        unit = str(g(r, "TariffUnit", "Unit", "mUnit", default=""))
        cost = gnum(r, "TariffCost", "Cost", "mCost", default=None)
        if typ and cost is not None and math.isfinite(cost):
            t.rates[_norm(typ)] = cost
            t.rows.append((typ, unit, cost))
    return t


@dataclass
class Home:
    mode: str = "unknown"           # AC (EB/grid) or DC (DG)
    balance: float = 0.0
    day_eb: float = 0.0
    day_dg: float = 0.0
    month_eb: float = 0.0
    month_dg: float = 0.0
    fixed_today: float = 0.0
    fixed_month: float = 0.0


def parse_home(raw: dict | None) -> Home:
    d = data_of(raw)
    status = g(d, "eBDGStatus", "EBDGStatus", "eBDG_Status", default=None)
    mode = "unknown"
    if status is not None:
        try:
            mode = "AC (EB/grid)" if int(status) == 0 else "DC (DG/generator)"
        except (TypeError, ValueError):
            mode = str(status)
    return Home(
        mode=mode,
        balance=gnum(d, "meterBal", "MeterBal", "Balance"),
        day_eb=gnum(d, "kWhRecToday"),
        day_dg=gnum(d, "kWhDelToday"),
        month_eb=gnum(d, "kWhRecMonth"),
        month_dg=gnum(d, "kWhDelMonth"),
        fixed_today=gnum(d, "fixedChargesToday", "FixedChargesToday"),
        fixed_month=gnum(d, "fixedChargesMonth", "FixedChargesMonth"),
    )


@dataclass
class Bill:
    month: str = ""
    cons_eb: float = 0.0
    cons_dg: float = 0.0
    cons_solar: float = 0.0
    cost_eb: float = 0.0
    cost_dg: float = 0.0
    cost_solar: float = 0.0
    cost_others: float = 0.0
    total: float = 0.0
    pdf_url: str = ""


def parse_bill(raw: dict | None) -> Bill | None:
    d = data_of(raw)
    if not d or not isinstance(g(d, "Consumption"), dict) or not isinstance(g(d, "Cost"), dict):
        return None
    cons = g(d, "Consumption", "mConsumption", default={})
    cost = g(d, "Cost", "mCost", default={})
    return Bill(
        month=str(g(d, "BillingMonth", "mBillingMonth", default="")),
        cons_eb=gnum(cons, "EB"), cons_dg=gnum(cons, "DG"), cons_solar=gnum(cons, "Solar"),
        cost_eb=gnum(cost, "EB"), cost_dg=gnum(cost, "DG"),
        cost_solar=gnum(cost, "Solar"), cost_others=gnum(cost, "Others"),
        total=gnum(d, "TotalAmount", "mTotalAmount"),
        pdf_url=str(g(d, "BillPdfUrl", "mBillPdfUrl", default="")),
    )


@dataclass
class Deduction:
    amount: float
    duration: str
    type: str


def monthly_rows(bills: dict[str, dict]) -> list[dict]:
    """Turn {label: raw bill json} into display rows, sorted by label.

    Each row: month, eb, dg, others, total, others_pct, eb_rate, dg_rate.
    Pure and testable; used by the GUI and any report.
    """
    out = []
    for label in sorted(bills):
        b = parse_bill(bills[label])
        if not b:
            continue
        total = b.total or (b.cost_eb + b.cost_dg + b.cost_solar + b.cost_others)
        out.append({
            "month": b.month or label,
            "eb_units": b.cons_eb, "eb": b.cost_eb,
            "dg_units": b.cons_dg, "dg": b.cost_dg,
            "others": b.cost_others, "total": total,
            "others_pct": (100 * b.cost_others / total) if total else 0.0,
            "eb_rate": (b.cost_eb / b.cons_eb) if b.cons_eb else 0.0,
            "dg_rate": (b.cost_dg / b.cons_dg) if b.cons_dg else 0.0,
        })
    return out


def parse_deductions(raw: dict | None) -> list[Deduction]:
    rows = g(raw, "Data", "data")
    if isinstance(rows, dict):
        rows = g(rows, "Data", "data", default=[])
    out = []
    for r in rows if isinstance(rows, list) else []:
        out.append(Deduction(gnum(r, "Amount", "mAmount"),
                             str(g(r, "Duration", "mDuration", default="")),
                             str(g(r, "Type", "mType", default=""))))
    return out


@dataclass
class UtilitySeries:
    """A named digital input (water/gas) or source (EB/DG) over axis points."""
    name: str
    points: list[tuple[str, float]] = field(default_factory=list)  # (axis label, value)

    @property
    def total(self) -> float:
        return sum(v for _, v in self.points)


def parse_resources(raw: dict | None) -> list[UtilitySeries]:
    """GetResourcesDetails: digitalInputs names + per-axis dI values."""
    d = data_of(raw)
    names_raw = g(d, "digitalInputs", "DigitalInputs", default=[]) or []
    names = [str(g(n, "name", "Name", default=f"input{i+1}")) for i, n in enumerate(names_raw)]
    series = [UtilitySeries(n) for n in names]
    rows = g(d, "resources", "Resources", default=[]) or []
    for r in rows if isinstance(rows, list) else []:
        axis = str(g(r, "axis", "Axis", default=""))
        values = g(r, "value", "Value", default=[]) or []
        if isinstance(values, dict):  # dI1..dI4 form
            values = [g(values, f"dI{i+1}", f"DI{i+1}", default=0.0) for i in range(len(series))]
        for i, val in enumerate(values):
            if i >= len(series):
                series.append(UtilitySeries(f"input{i+1}"))
            v = val if not isinstance(val, dict) else g(val, "DIValue", "dI", "DI", default=0.0)
            series[i].points.append((axis, float(v or 0)))
    return series


def parse_energy(raw: dict | None) -> dict[str, UtilitySeries]:
    """GetEnergyDashboard: per-axis EB/DG (units or cost)."""
    d = data_of(raw)
    eb, dg = UtilitySeries("EB"), UtilitySeries("DG")
    rows = g(d, "energy", "Energy", default=[]) or []
    for r in rows if isinstance(rows, list) else []:
        axis = str(g(r, "axis", "Axis", default=""))
        val = g(r, "value", "Value", default={})
        eb.points.append((axis, gnum(val, "eB", "EB")))
        dg.points.append((axis, gnum(val, "dG", "DG")))
    return {"EB": eb, "DG": dg}


# ---- consolidated report ----------------------------------------------------
@dataclass
class Row:
    utility: str
    period: str
    units: float | None
    unit_label: str
    charged: float | None
    charge_source: str
    expected: float | None
    flags: list[str] = field(default_factory=list)


@dataclass
class Consolidated:
    mode: str
    balance: float
    rows: list[Row] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _check(units, rate, charged, tol=1.0):
    """Expected = units*rate; flag if the actual charge differs materially."""
    if units is None or rate is None:
        return None, []
    expected = units * rate
    flags = []
    if charged is not None and abs(charged - expected) > max(tol, 0.05 * expected):
        flags.append(f"CHARGE_MISMATCH: charged Rs {charged:.2f} vs units x rate Rs {expected:.2f} "
                     f"(diff Rs {charged - expected:+.2f})")
    return expected, flags


def build(data: dict[str, dict]) -> Consolidated:
    """data maps probe names (home, tariff, bill, resources_cost, ...) -> raw JSON."""
    home = parse_home(data.get("home"))
    tariff = parse_tariff(data.get("tariff"))
    bill = parse_bill(data.get("bill"))
    rep = Consolidated(mode=home.mode, balance=home.balance)

    eb_rate = tariff.rate("EB", "Grid", "Mains")
    dg_rate = tariff.rate("DG", "Generator", "Diesel")

    # POWER - today and month from HomeData, recomputed against the tariff.
    for period, eb_u, dg_u in [("Today", home.day_eb, home.day_dg),
                               ("This month", home.month_eb, home.month_dg)]:
        exp_eb, f_eb = _check(eb_u, eb_rate, None)
        rep.rows.append(Row("Power EB (AC/grid)", period, eb_u, "kWh",
                            None, "", exp_eb, f_eb))
        exp_dg, f_dg = _check(dg_u, dg_rate, None)
        rep.rows.append(Row("Power DG (DC/gen)", period, dg_u, "kWh",
                            None, "", exp_dg, f_dg))

    # POWER - monthly bill: server's own cost split, cross-checked to tariff.
    if bill:
        exp_eb, f_eb = _check(bill.cons_eb, eb_rate, bill.cost_eb)
        rep.rows.append(Row("Power EB (AC/grid)", f"Bill {bill.month}".strip(), bill.cons_eb,
                            "kWh", bill.cost_eb, "server bill", exp_eb, f_eb))
        exp_dg, f_dg = _check(bill.cons_dg, dg_rate, bill.cost_dg)
        rep.rows.append(Row("Power DG (DC/gen)", f"Bill {bill.month}".strip(), bill.cons_dg,
                            "kWh", bill.cost_dg, "server bill", exp_dg, f_dg))
        if bill.cost_others > 0:
            rep.rows.append(Row("Other charges", f"Bill {bill.month}".strip(), None, "",
                                bill.cost_others, "server bill 'Others'", None,
                                ["UNEXPLAINED_OTHERS: bill has an 'Others' charge not tied to EB/DG/Solar"]))
        total_parts = bill.cost_eb + bill.cost_dg + bill.cost_solar + bill.cost_others
        if bill.total and abs(bill.total - total_parts) > 1.0:
            rep.notes.append(f"Bill total Rs {bill.total:.2f} != EB+DG+Solar+Others Rs {total_parts:.2f}")

    # WATER / GAS - from resources (units) and resources_cost (rupees), by name.
    units_series = {s.name: s for s in parse_resources(data.get("resources"))}
    cost_series = {s.name: s for s in parse_resources(data.get("resources_cost"))}
    named = [n for n in units_series if not n.lower().startswith("digital input")]
    if named and all(units_series[n].total == 0 for n in named) and not cost_series:
        rep.notes.append("Resources (" + ", ".join(named) + ") are configured but returned no "
                         "readings for this period: confirm gas/water meters are feeding the system.")
    for name in list(units_series) or list(cost_series):
        if name.lower().startswith("digital input"):
            continue  # unnamed/unused inputs
        u = units_series.get(name)
        c = cost_series.get(name)
        util = name if name else "Resource"
        rate = tariff.rate(name)
        units = u.total if u else None
        charged = c.total if c else None
        exp, flags = _check(units, rate, charged)
        rep.rows.append(Row(util, "This period", units, "units", charged,
                            "server" if c else "", exp, flags))

    if eb_rate is None and dg_rate is None:
        rep.notes.append("No EB/DG tariff found: charge recomputation skipped. Check TariffMaster output.")
    if not bill:
        rep.notes.append("No bill parsed: run probe for the target month, or confirm BillingDetails fields.")
    return rep


# ---- rendering --------------------------------------------------------------
def render_text(rep: Consolidated) -> str:
    out = [f"Current mode: {rep.mode}    Balance: Rs {rep.balance:.2f}", ""]
    out.append(f"{'Utility':22} {'Period':14} {'Units':>10} {'Charged':>12} {'Units x rate':>14}  Flags")
    for r in rep.rows:
        units = "" if r.units is None else f"{r.units:.2f} {r.unit_label}"
        charged = "" if r.charged is None else f"Rs {r.charged:.2f}"
        exp = "" if r.expected is None else f"Rs {r.expected:.2f}"
        out.append(f"{r.utility:22} {r.period:14} {units:>10} {charged:>12} {exp:>14}  "
                   + ("; ".join(r.flags)))
    if rep.notes:
        out.append("")
        out += [f"note: {n}" for n in rep.notes]
    return "\n".join(out)


def render_html(rep: Consolidated) -> str:
    import html
    e = html.escape
    rows = []
    for r in rep.rows:
        cls = ' class="flag"' if r.flags else ""
        units = "" if r.units is None else f"{r.units:.2f} {e(r.unit_label)}"
        charged = "" if r.charged is None else f"&#8377; {r.charged:.2f}"
        exp = "" if r.expected is None else f"&#8377; {r.expected:.2f}"
        rows.append(f"<tr{cls}><td>{e(r.utility)}</td><td>{e(r.period)}</td>"
                    f"<td class=n>{units}</td><td class=n>{charged}</td>"
                    f"<td class=n>{exp}</td><td>{e('; '.join(r.flags))}</td></tr>")
    notes = "".join(f"<li>{e(n)}</li>" for n in rep.notes)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Utility usage &amp; charges</title>
<style>
body{{font:14px/1.45 system-ui,sans-serif;margin:1.5rem;color:#161616}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:1rem}}
.card{{border:1px solid #ddd;border-radius:10px;padding:.8rem 1rem;min-width:11rem}}
.card b{{font-size:1.4rem}}
table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ddd;padding:.35rem .6rem;text-align:left}}
td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}
tr.flag{{background:#fff3cd}}
small{{color:#666}}
</style></head><body>
<h1>Utility usage &amp; charges</h1>
<div class="cards">
  <div class="card"><small>Current mode</small><br><b>{e(rep.mode)}</b></div>
  <div class="card"><small>Meter balance</small><br><b>&#8377; {rep.balance:.2f}</b></div>
</div>
<table><thead><tr><th>Utility</th><th>Period</th><th class=n>Units</th>
<th class=n>Charged</th><th class=n>Units &times; rate</th><th>Flags</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p><small>"Units &times; rate" is recomputed independently from the published tariff.
A row is highlighted when the charge does not match, or when the bill carries an
unexplained "Others" amount. Figures depend on the server's own data; confirm the
tariff is the one published to residents.</small></p>
{f'<h2>Notes</h2><ul>{notes}</ul>' if notes else ''}
</body></html>
"""
