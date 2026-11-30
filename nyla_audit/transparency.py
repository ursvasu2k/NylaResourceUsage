"""Resident-facing utility statements. Unknown readings are never zero-filled.

Only explicitly dated, complete daily series are assigned to a period. Weekday
names and undocumented API period codes are deliberately not interpreted.
"""
from __future__ import annotations

import calendar
import html
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import multi
from .client import ELNetError
from .config import ReportingIssue

UTILITIES = ("Gas", "Water", "Grid power (AC / EB)", "Generator power (DG)", "Others")
POWER = {"EB": UTILITIES[2], "DG": UTILITIES[3], "Solar": "Solar power"}
GAS_WATER_LABEL = "Gas & Water / other charges"
GAS_WATER_NOTE = (
    "The server has not shared a clear separate bill for gas and water like it does for power. "
    "Gas & Water costs marked estimated are calculated from available meter counts and current listed prices. "
    "They are not confirmed deductions. The combined bill amount may include other fees. "
    "Missing readings mean we cannot estimate the full cost. "
    "Ask the community manager for separate gas and water readings, rates and charges."
)


def number(value):
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def value(raw, *names):
    return number(multi.g(raw, *names))


def money(amount):
    return "Not available" if amount is None else f"Rs {amount:,.2f}"


@dataclass
class Item:
    name: str
    used: float | None = None
    unit: str = ""
    rate: float | None = None
    rate_unit: str = ""
    charged: float | None = None
    estimate: float | None = None
    detail: str = "The server has not supplied this information."
    comparison: bool = True
    reporting_issue_since: date | None = None

    @property
    def display_name(self):
        return GAS_WATER_LABEL if self.name == "Others" else self.name

    @property
    def usage(self):
        if self.reporting_issue_since:
            if self.used is None:
                return "Unreliable — reporting gap"
            if self.used == 0:
                return "Unreliable — server reports zero"
            return f"Incomplete: {self.used:,.3f} reported {self.unit}"
        if self.used is None:
            return "Not available" if self.name not in ("Others", "Fixed charges") else "—"
        return f"{self.used:,.3f} {self.unit}"

    @property
    def rate_text(self):
        unit = "kWh" if self.name in POWER.values() and multi._norm(self.rate_unit) in {"1unit", "unit", "kwh"} else self.rate_unit
        return "Not available" if self.rate is None else f"Rs {self.rate:g} / {unit}"

    @property
    def difference(self):
        if self.charged is None or self.estimate is None:
            return None
        return round(round(self.charged, 2) - round(self.estimate, 2), 2)

    @property
    def check(self):
        if self.reporting_issue_since:
            since = self.reporting_issue_since.strftime("%d %B %Y").lstrip("0")
            return f"Possible {self.name.lower()} meter reporting issue since {since}"
        if self.name == "Others" and self.charged is not None:
            return "Ask for a breakdown" if self.charged else "No other charge reported"
        if self.difference is not None:
            if not self.comparison:
                return "Confirm the rate for this billing period"
            if abs(self.difference) <= 1.0:
                return "Matches within Rs 1"
            return "Difference to check"
        if self.charged is None and self.estimate is not None:
            return "Estimate only — actual charge unavailable"
        return "Cannot check yet"

    @property
    def estimated_cost(self):
        return "Withheld — reporting issue" if self.reporting_issue_since else money(self.estimate)

    @property
    def extra_text(self):
        if self.name == "Others":
            return "Not supplied" if self.charged is None else f"{money(self.charged)} — no breakdown given; ask the facilities team"
        if self.reporting_issue_since:
            return "Cannot check — water readings may be missing"
        if self.difference is None:
            return "Cannot check — charge or estimate missing"
        delta = self.difference
        if abs(delta) < 0.005:
            return "Rs 0.00 — matches estimate" if self.comparison else "Rs 0.00 vs current-rate estimate; verify period rate"
        suffix = "above" if delta > 0 else "below"
        caveat = "; within Rs 1 rounding allowance" if abs(delta) <= 1 else ""
        if not self.comparison:
            caveat += "; confirm that month’s price / meter-count conversion"
        return f"{money(abs(delta))} {suffix} estimate{caveat}"


@dataclass
class WaterDay:
    day: date
    reported: float | None
    unit: str
    status: str
    gap: bool = False

    @property
    def reading(self):
        return "Missing" if self.reported is None else f"{self.reported:,.3f} {self.unit} (server)"


@dataclass
class Period:
    key: str
    title: str
    start: date
    end: date
    items: list[Item] = field(default_factory=list)
    bill_total: float | None = None
    bill_residual: float | None = None


@dataclass
class Statement:
    as_of: date
    mode: str
    balance: float | None
    source: str
    periods: list[Period]
    notes: list[str]
    diagnostics: dict = field(default_factory=dict, repr=False)
    water_history: list[WaterDay] = field(default_factory=list)

    @property
    def rates(self):
        return [(i.name, i.rate_text) for i in self.periods[0].items if i.name in UTILITIES[:4]] if self.periods else []


def save_diagnostics(statement, path):
    """Save dashboard evidence and request outcomes, excluding login secrets."""
    import json
    from pathlib import Path
    def clean(obj):
        if isinstance(obj, dict):
            return {k: clean(v) for k, v in obj.items() if not any(
                word in multi._norm(str(k)) for word in
                ("password", "token", "authorization", "username", "flatid", "deviceid", "metersn", "phone", "email", "address"))}
        if isinstance(obj, list):
            return [clean(x) for x in obj]
        return obj
    Path(path).write_text(json.dumps(clean(statement.diagnostics), indent=2, ensure_ascii=False), encoding="utf-8")


def _date(label):
    text = str(label)
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _series(raw, resources=False):
    """Return per-utility date/value maps and explicit resource unit labels.

    A duplicate day is ambiguous (hourly, cumulative or duplicate response),
    so it is excluded rather than silently summed.
    """
    d = multi.data_of(raw)
    if not resources and isinstance(multi.g(d, "Resources"), list):
        # v3 power trends share the digital-resource response envelope.
        series, units = _series(raw, True)
        aliases = {"grid": "EB", "eb": "EB", "dg": "DG", "solar": "Solar"}
        return {aliases.get(n.strip().lower(), n): points for n, points in series.items()}, units
    definitions = multi.g(d, "DigitalInputs", default=[]) or []
    names = [str(multi.g(x, "Name", default="")) for x in definitions]
    names = [{"gas": "Gas", "water": "Water"}.get(n.strip().lower(), n) for n in names]
    units = {name: str(multi.g(x, "Unit", default="")) for name, x in zip(names, definitions)}
    out, seen = {}, set()
    rows = multi.g(d, "Resources" if resources else "Energy", default=[]) or []
    query = (raw or {}).get("_nyla_query", {})
    first, last = _date(query.get("StartDate")), _date(query.get("EndDate"))
    dates = []
    if query.get("Input") == 1 and first and last and 0 <= (last-first).days <= 62:
        dates = [first + timedelta(days=i) for i in range((last-first).days + 1)]
    for row in rows if isinstance(rows, list) else []:
        axis = multi.g(row, "Axis")
        day = _date(axis)
        if day is None and re.fullmatch(r"\d{1,2}", str(axis)):
            # Live v3 custom ranges return day-of-month labels (01, 02, ...).
            # Resolve only against the captured request and only when unique.
            matches = [d for d in dates if d.day == int(axis)]
            day = matches[0] if len(matches) == 1 else None
        if day is None:
            continue
        readings = multi.g(row, "Value")
        if resources:
            pairs = []
            for i, name in enumerate(names):
                v = (readings[i] if i < len(readings) else None) if isinstance(readings, list) else multi.g(readings, f"DI{i+1}")
                if isinstance(v, dict) and re.fullmatch(r"DI\d+", str(multi.g(v, "DIName", default="")), re.I) and not units.get(name):
                    units[name] = "meter counts"
                pairs.append((name, number(multi.g(v, "DIValue", "DI")) if isinstance(v, dict) else number(v)))
        else:
            pairs = [(name, value(readings, name)) for name in POWER]
        for name, reading in pairs:
            points = out.setdefault(name, {})
            key = (name, day)
            if key in seen:
                points[day] = None
            else:
                points[day] = reading
            seen.add(key)
    return out, units


def _total(points, start, end):
    days = (end - start).days + 1
    readings = [points.get(start + timedelta(days=i)) for i in range(days)]
    valid = [x for x in readings if x is not None]
    return (sum(valid) if len(valid) == days else None), len(valid), days


def _active_issue(name, start, end, points, issues):
    for issue in issues:
        if name != issue.utility:
            continue
        resumed = min((d for d, n in points.items() if d >= issue.since and n is not None and n > 0), default=None)
        through = issue.through
        if resumed:
            through = min(through, resumed - timedelta(days=1)) if through else resumed - timedelta(days=1)
        if end >= issue.since and (through is None or (start <= through and through >= issue.since)):
            return issue
    return None


def _water_history(points, unit, as_of, issues):
    first = as_of.replace(day=1)
    days = [first + timedelta(days=i) for i in range((as_of-first).days + 1)]
    last_nonzero = max((d for d, n in points.items() if first <= d <= as_of and n is not None and n > 0), default=None)
    before_gaps = {max((d for d, n in points.items() if first <= d < i.since and n is not None and n > 0), default=None)
                   for i in issues if i.utility == "Water"}
    history = []
    for day in days:
        reading = points.get(day)
        issue = _active_issue("Water", day, day, points, issues)
        status = "No reading returned" if reading is None else "Server reports zero" if reading == 0 else "Reading received"
        if issue:
            status = "Possible reporting gap — actual usage unknown"
        elif day in before_gaps:
            status = "Last nonzero reading before the reporting gap"
        elif day == last_nonzero:
            status = "Last nonzero reading in this history"
        history.append(WaterDay(day, reading, unit, status, bool(issue)))
    return history


def collect(client, as_of: date):
    """Fetch each read operation independently; keep partial results usable."""
    client.login()
    data, errors = {}, []
    requests = {}
    start = min(as_of.replace(day=1), as_of - timedelta(days=as_of.weekday()))
    query = {"period_code": 1, "start": start.isoformat(), "end": as_of.isoformat()}
    calls = {
        "home": client.home, "tariff": client.tariff, "slabs": client.slabs,
        "energy": lambda: client.energy(**query), "energy_cost": lambda: client.energy(in_cost=True, **query),
        "resources": lambda: client.resources(**query), "resources_cost": lambda: client.resources(in_cost=True, **query),
    }
    for name, call in calls.items():
        try:
            data[name] = call()
            requests[name] = {"ok": True}
        except ELNetError as err:
            requests[name] = {"ok": False, "error": str(err)}
            label = {"home": "Latest meter reading", "tariff": "Price list", "slabs": "Pricing rules",
                     "energy": "Power usage history", "energy_cost": "Power charge history",
                     "resources": "Gas and water usage", "resources_cost": "Gas and water charges"}[name]
            errors.append(f"{label} could not be read from the server.")
    # Fetch last closed month as useful fallback, not an unfinished monthly bill.
    previous = as_of if as_of < date.today().replace(day=1) else as_of.replace(day=1) - timedelta(days=1)
    try:
        data["bill_" + previous.strftime("%Y-%m")] = client.bill(previous.year, previous.month)
    except ELNetError:
        errors.append("The requested completed month's bill could not be read.")
    data["_requests"] = requests
    data["_capture"] = {"retrieved_at": datetime.now().astimezone().isoformat(),
                        "selected_date": as_of.isoformat(),
                        "series_request": {"Input": 1, "StartDate": start.isoformat(), "EndDate": as_of.isoformat()},
                        "period_codes_confirmed": True,
                        "protocol_source": "ELNetPPS v3.0 APK: TrendingUserFragment / TrendUserInput"}
    return data, errors


def build(data, as_of=None, observation_date=None, source="Saved readings", errors=(), issues: tuple[ReportingIssue, ...] | list[ReportingIssue] = ()):
    as_of = as_of or date.today()
    home = multi.data_of(data.get("home"))
    tariff = multi.parse_tariff(data.get("tariff"))
    energy, _ = _series(data.get("energy"))
    energy_cost, _ = _series(data.get("energy_cost"))
    resources, units = _series(data.get("resources"), True)
    costs, _ = _series(data.get("resources_cost"), True)
    mode_value = value(home, "EBDGStatus")
    mode = {0: "Grid power (AC / EB)", 1: "Generator power (DG)"}.get(mode_value, "Not available")
    notes = [
        "Current means this calendar month up to the latest available reading. Confirm your community's billing-cycle start date.",
        "This week runs Monday to the selected date. Other dates can be selected to view past days, weeks and months.",
        "Actual charged is reported by the server. Estimated cost is usage × the server's current rate; it is not proof of a deduction or an approved rate.",
        "A difference needs an explanation; it does not by itself prove overcharging. Rate changes, taxes and timing may affect it.",
        "The combined Gas & Water / other charges amount may include gas, water or fixed charges. Do not add these figures together without an itemised bill.",
        "kWh means one unit of electricity. A pulse is a meter count; a confirmed conversion is needed to express gas or water in litres or cubic metres.",
    ] + list(errors)
    if observation_date is None:
        notes.append("The capture date of the saved home reading is unknown. Its daily and monthly figures cannot be assigned to dates.")
    elif observation_date != as_of:
        notes.append(f"Home reading is from {observation_date}; it is not used for the selected date's totals.")
    if any(str(multi.g(row, "Axis")) in {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
           for row in multi.g(multi.data_of(data.get("energy")), "Energy", default=[]) or []):
        notes.append("Power history contains weekday names without dates. Daily and weekly totals need dated readings; these labels are not assigned to dates.")
    specs = [("current", "Current bill so far", as_of.replace(day=1), as_of),
             ("day", "Day", as_of, as_of),
             ("week", "Week", as_of - timedelta(days=as_of.weekday()), as_of),
             ("month", "Month", as_of.replace(day=1), as_of)]
    bills = {}
    for key, raw in data.items():
        if not multi.parse_bill(raw):
            continue
        if key.startswith("bill_") and re.fullmatch(r"bill_\d{4}-\d{2}", key):
            bills[key[5:]] = raw
        elif key == "bill":
            label = str(multi.g(multi.data_of(raw), "BillingMonth", default=""))
            for fmt in ("%b-%y", "%b-%Y", "%Y-%m", "%B %Y"):
                try:
                    bills[datetime.strptime(label, fmt).strftime("%Y-%m")] = raw
                    break
                except ValueError:
                    continue
    for label in sorted(bills, reverse=True):
        first = _date(label + "-01")
        if first:
            last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
            if last <= as_of:
                specs.append(("bill_" + label, "Monthly bill " + first.strftime("%B %Y"), first, last))

    periods = []
    slab = multi.g(multi.data_of(data.get("slabs")), "IsSlabAvailable")
    slab_unknown = slab not in (False, 0, "false", "False")
    for key, title, start, end in specs:
        period = Period(key, title, start, end)
        bill = multi.data_of(bills.get(start.strftime("%Y-%m"))) if key.startswith("bill_") else {}
        period.bill_total = value(bill, "TotalAmount")
        cost = multi.g(bill, "Cost", default={})
        parts = [value(cost, name) for name in ("EB", "DG", "Solar", "Others")]
        if period.bill_total is not None and all(n is not None for n in parts):
            period.bill_residual = period.bill_total - sum(parts) - sum(value(cost, n) or 0 for n in ("Gas", "Water"))
        for name in UTILITIES:
            item = Item(name)
            is_power = name in POWER.values()
            typ = next((k for k, v in POWER.items() if v == name), name)
            series = energy if is_power else resources
            cost_series = energy_cost if is_power else costs
            item.used, have, need = _total(series.get(typ, {}), start, end)
            item.charged, _, _ = _total(cost_series.get(typ, {}), start, end)
            item.unit = "kWh" if is_power else units.get(name, "") or "meter units (unit not supplied)"
            item.detail = "Dated server readings." if item.used is not None else f"Dated usage available for {have} of {need} days."
            if name in ("Gas", "Water") and item.used is None and have == 0:
                raw_resources = multi.data_of(data.get("resources"))
                resource_rows = multi.g(raw_resources, "Resources", default=[]) or []
                if not raw_resources:
                    item.detail = "Gas/water usage could not be read. Refresh with your current login and save diagnostic data."
                elif resource_rows and all(not multi.g(r, "Value") for r in resource_rows):
                    item.detail = f"No {name.lower()} consumption figures returned."
                else:
                    item.detail = "No usable dated readings for this period. Save diagnostic data to check the returned dates and fields."
                if not multi.data_of(data.get("resources_cost")):
                    item.detail += " No separate charges returned."
            if observation_date == as_of and key in ("current", "day", "month") and is_power:
                # HomeUserFragment displays kWhRec/Del as units. Its callback
                # formats CurrentDay/Month amounts with the currency symbol.
                unit_field = ("kWhRec" if typ == "EB" else "kWhDel") + ("Today" if key == "day" else "Month")
                reported = value(home, unit_field)
                charge = value(home, ("CurrentDay_" if key == "day" else "CurrentMonth_") + typ)
                if charge is not None:
                    item.charged = charge
                if reported is not None:
                    if item.used is None:
                        item.used = reported
                        item.detail = "Usage and amount charged are separate readings from the home screen."
                    elif abs(item.used - reported) > 0.01:
                        item.detail += f" Home screen reports {reported:g} kWh, which differs from the dated total; this report uses dated usage. Confirm the difference."
                    elif charge is not None:
                        item.detail += " Amount charged comes from the home screen."
            if bill and is_power:
                item.used = value(multi.g(bill, "Consumption"), typ)
                item.charged = value(multi.g(bill, "Cost"), typ)
                item.detail = "From the monthly bill. Confirm the historical tariff before checking the difference."
                item.comparison = False
            if bill and name in ("Gas", "Water"):
                # Use explicit utility entries only; never split a lumped Others charge.
                bill_units = value(multi.g(bill, "Consumption"), name)
                bill_charge = value(multi.g(bill, "Cost"), name)
                if bill_units is not None or bill_charge is not None:
                    item.used, item.charged = bill_units, bill_charge
                    item.detail = "Separate gas/water entries from the monthly bill; not inferred from the combined charge."
                    item.comparison = False
            rate_names = ("EB", "Grid", "Mains") if typ == "EB" else (typ,)
            item.rate = tariff.rate(*rate_names)
            tariff_row = next((r for r in tariff.rows if multi._norm(r[0]) in {multi._norm(n) for n in rate_names}), None)
            item.rate_unit = tariff_row[1] if tariff_row else "unit"
            compatible = (multi._norm(item.rate_unit) in {"kwh", "unit", "1unit"}) if is_power else (
                bool(units.get(name)) and multi._norm(units[name]) == multi._norm(item.rate_unit))
            pulse_estimate = not is_power and units.get(name) == "meter counts" and multi._norm(item.rate_unit) == "pulse"
            if name in ("Gas", "Water") and item.used == 0 and need >= 7:
                item.detail += " The server reports zero throughout this period; confirm the meter is reporting correctly."
            if pulse_estimate:
                item.comparison = False
                item.detail += " Estimate assumes one meter count per tariff pulse; confirm this conversion."
            if name == "Others":
                item.used = item.rate = None
                item.charged = value(multi.g(bill, "Cost"), "Others")
                item.detail = "The bill's combined amount; separate gas/water charges and any extra fees have not been confirmed." if item.charged is not None else "No separate gas/water or combined bill amount supplied for this period."
            elif item.used is not None and item.rate is not None:
                if is_power and slab_unknown:
                    item.detail += " Estimate unavailable: slab rates (different prices at different usage levels) are enabled or have not been checked."
                elif compatible or pulse_estimate:
                    item.estimate = item.used * item.rate
                else:
                    item.detail += " Cost cannot be estimated until the meter unit and tariff unit are confirmed (for example, pulses versus litres)."
            issue = _active_issue(item.name, start, end, resources.get(item.name, {}), issues)
            if issue:
                item.reporting_issue_since = issue.since
                item.estimate = None
                item.comparison = False
                item.detail = ("The official app and server also reported zeros. Actual consumption is unknown; "
                               f"ask maintenance to check the {item.name.lower()} meter and reporting path. "
                               "Any counts shown cover only the reported portion; the full-period cost estimate is withheld.")
            period.items.append(item)
        if observation_date == as_of and key in ("current", "day", "month"):
            fixed = value(home, "FixedChargesToday" if key == "day" else "FixedChargesMonth")
            if fixed is not None:
                period.items.append(Item("Fixed charges", charged=fixed, detail="Reported separately by the server; may also be included in the combined bill amount."))
        if bill and value(multi.g(bill, "Cost"), "Solar") not in (None, 0):
            period.items.append(Item("Solar power", value(multi.g(bill, "Consumption"), "Solar"), "kWh",
                                     charged=value(multi.g(bill, "Cost"), "Solar"), detail="From the monthly bill."))
        periods.append(period)
    notes.append("Difference / breakdown shows actual minus expected cost, or the bill's combined amount without a breakdown. These are separate checks: do not add them together. Differences are not proof of hidden charges; rates, conversions and taxes may need confirmation.")
    notes.append(GAS_WATER_NOTE)
    history = _water_history(resources.get("Water", {}), units.get("Water") or "meter units (unit not supplied)", as_of, issues)
    return Statement(as_of, mode, value(home, "MeterBal", "Balance"), source, periods, notes, data, history)


def render_text(statement, period="all"):
    lines = ["MY UTILITY USAGE AND CHARGES", f"Selected date: {statement.as_of} | {statement.source}",
             f"Power mode at saved/latest reading: {statement.mode}", f"Prepaid balance: {money(statement.balance)}"]
    lines += ["Listed prices: " + " | ".join(f"{n}: {r}" for n, r in statement.rates)]
    for p in statement.periods:
        if period != "all" and p.key != period:
            continue
        lines.extend(["", f"{p.title.upper()} ({p.start} to {p.end})"])
        for item in p.items:
            lines.append(f"{item.display_name}: {item.usage} | Actual charged: {money(item.charged)} | Estimated cost: {item.estimated_cost}")
            lines.append(f"  Rate: {item.rate_text}. {item.check}. {item.detail}")
            lines.append(f"  Difference / breakdown: {item.extra_text}")
            if item.difference is not None:
                lines.append(f"  Actual minus estimate: {money(item.difference)}")
        if p.bill_total is not None:
            lines.append(f"Server bill total: {money(p.bill_total)}")
        if p.bill_residual is not None and abs(p.bill_residual) > 1:
            lines.append(f"Bill total minus the listed charges: {money(p.bill_residual)}. Ask for an explanation.")
    lines += ["", "DAY-WISE WATER HISTORY — raw server counts, not confirmed consumption during a reporting gap"]
    lines += [f"{d.day}: {d.reading} | {d.status}" for d in statement.water_history]
    lines += ["", *statement.notes]
    return "\n".join(lines)


def render_html(statement, period="all"):
    e = html.escape
    sections, navigation = [], []
    for p in statement.periods:
        if period != "all" and p.key != period:
            continue
        navigation.append(f'<a href="#{e(p.key)}">{e(p.title)}</a>')
        rows = []
        for item in p.items:
            difference = "" if item.difference is None else f"<br>Actual minus estimate: {e(money(item.difference))}"
            cls = ' class="reporting-issue"' if item.reporting_issue_since else ''
            rows.append(f"<tr{cls}><th scope='row'>{e(item.display_name)}</th><td>{e(item.usage)}</td>"
                        f"<td>{e(item.rate_text)}</td><td>{e(money(item.charged))}</td><td>{e(item.estimated_cost)}</td>"
                        f"<td>{e(item.extra_text)}</td><td><strong>{e(item.check)}</strong>{difference}<br><small>{e(item.detail)}</small></td></tr>")
        total = f"<p>Server bill total: <strong>{e(money(p.bill_total))}</strong></p>" if p.bill_total is not None else "<p>A complete actual total is unavailable. Missing amounts are not counted as zero.</p>"
        if p.bill_residual is not None and abs(p.bill_residual) > 1:
            total += f'<p class="issue-banner">Bill total minus the listed charges: {e(money(p.bill_residual))}. Ask for an explanation.</p>'
        warnings = ''.join(f'<p class="issue-banner" role="alert">{e(i.check)}. Zero reported does not mean no water was used.</p>' for i in p.items if i.reporting_issue_since)
        sections.append(f'<section id="{e(p.key)}"><h2>{e(p.title)}</h2><p>{p.start:%d %b %Y} – {p.end:%d %b %Y}</p>{warnings}'
                        f'<div class="scroll"><table><thead><tr><th>Utility</th><th>Used</th><th>Listed price</th><th>Amount charged</th><th>Expected cost (estimate)</th><th>Difference / breakdown</th><th>What this means</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>{total}</section>')
    navigation.append('<a href="#water-history">Day-wise water history</a>')
    history_rows = ''.join(f'<tr class="{"reporting-issue" if d.gap else ""}"><td>{d.day:%d %b %Y}</td><td>{e(d.reading)}</td><td>{e(d.status)}</td></tr>' for d in statement.water_history)
    sections.append('<section id="water-history"><h2>Day-wise water history</h2><p>Raw server readings. Zero reported during the flagged gap does not establish zero consumption.</p>'
                    f'<div class="scroll"><table><thead><tr><th>Date</th><th>Server water reading</th><th>Meaning</th></tr></thead><tbody>{history_rows}</tbody></table></div></section>')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>My utility usage and charges</title><style>
body{{margin:0;background:#f4f7fa;color:#172b3a;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1250px;margin:auto;padding:24px}}
header,section,aside{{background:white;border:1px solid #d9e3eb;border-radius:14px;padding:24px;margin:18px 0}}h1{{font-size:30px;margin:0}}h2{{margin:0}}
.eyebrow{{color:#476170;font-size:13px;letter-spacing:2px}}.cards,nav{{display:flex;gap:16px;flex-wrap:wrap}}.cards p{{background:#eef6f5;padding:14px;border-radius:8px;flex:1;min-width:220px}}
nav a{{color:#164c60;padding:8px 14px;background:white;border:1px solid #bdced7;border-radius:24px;text-decoration:none}}.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;min-width:900px}}th,td{{padding:14px 10px;border-bottom:1px solid #d9e3eb;text-align:left;vertical-align:top}}thead{{background:#eef4f8}}small{{color:#476170}}li{{margin-bottom:10px}}
.reporting-issue{{background:#fff4d6}}.issue-banner{{background:#fff0c2;color:#794000;border-left:5px solid #bb7900;padding:14px;font-weight:700}}
@media print{{body{{background:white}}nav{{display:none}}section{{break-inside:avoid}}main{{padding:0}}}}
</style></head><body><main><header><div class="eyebrow">NYLA · RESIDENT UTILITY STATEMENT</div><h1>Where is my money going?</h1>
<p>Gas, water and electricity — usage and charges in one place.</p><p>{e(statement.source)} · Selected date: {statement.as_of}</p>
<div class="cards"><p>Power mode at saved/latest reading<br><strong>{e(statement.mode)}</strong></p><p>Prepaid balance<br><strong>{e(money(statement.balance))}</strong></p></div>
<div class="cards">{"".join(f"<p>{e(n)}<br><strong>{e(r)}</strong></p>" for n, r in statement.rates)}</div>
<p><strong>Actual charged</strong> comes from the server. <strong>Estimated cost</strong> is calculated from usage and the current server rate. “Not available” means the information is missing.</p></header>
<nav aria-label="Report periods">{"".join(navigation)}</nav>{"".join(sections)}
<aside><h2>Before you compare</h2><ul>{"".join(f"<li>{e(n)}</li>" for n in statement.notes)}</ul></aside></main></body></html>'''
