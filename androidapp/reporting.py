"""Tenant-friendly presentation and calculations, independent of Kivy."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from decimal import Decimal, ROUND_HALF_UP

from elnet import _get, _num, rate_line

UNKNOWN = 'Not shared by the server'
GAS_WATER_NOTE = (
    'The server has not shared a clear separate bill for gas and water like it does for power. '
    'Gas & Water costs marked estimated are our calculation: available meter counts × current listed prices. '
    'They are not confirmed deductions. The combined bill amount may include other fees. '
    'Missing readings mean we cannot estimate the full cost. '
    'Ask the community manager for separate gas and water readings, rates and charges.'
)


def community_now():
    return datetime.now(timezone(timedelta(hours=5, minutes=30)))


def money(n):
    return UNKNOWN if n is None else f'Rs {Decimal(str(n)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP):,.2f}'


def cost(units, price):
    return None if units is None or price is None else float(Decimal(str(units))*Decimal(str(price)))


def period_start(today, period):
    return today if period == 'day' else today-timedelta(days=today.weekday()) if period == 'week' else today.replace(day=1)


def month_bounds(year, month):
    first = date(year, month, 1)
    next_month = date(year+1, 1, 1) if month == 12 else date(year, month+1, 1)
    return first, next_month-timedelta(days=1)


def bill_month_matches(label, year, month):
    for fmt in ('%b-%y', '%b-%Y', '%B %Y', '%Y-%m'):
        try:
            parsed = datetime.strptime(label, fmt)
            return (parsed.year, parsed.month) == (year, month)
        except ValueError:
            pass
    return False


def account_key(server, user):
    return sha256((server.rstrip('/').casefold() + '\n' + user.casefold()).encode()).hexdigest()


def parse_date(text):
    for fmt in ('%Y-%m-%d', '%d-%b-%Y', '%Y/%m/%d'):
        try:
            return datetime.strptime(str(text), fmt).date()
        except ValueError:
            pass
    return None


def dated_resources(raw):
    """Keep missing/duplicate values missing and date labels tied to the request."""
    data = _get(raw, 'Data') or {}
    query = (raw or {}).get('_nyla_query', {})
    first, last = parse_date(query.get('StartDate')), parse_date(query.get('EndDate'))
    days = []
    if query.get('Input') == 1 and first and last and 0 <= (last-first).days <= 62:
        days = [first + timedelta(days=i) for i in range((last-first).days+1)]
    definitions = _get(data, 'DigitalInputs') or []
    names = [str(_get(d, 'Name') or f'Input {i+1}').strip() for i, d in enumerate(definitions)]
    points, seen = {name: {} for name in names}, set()
    for row in _get(data, 'Resources') or []:
        axis = str(_get(row, 'Axis'))
        day = parse_date(axis)
        if day is None and axis.isdigit():
            candidates = [d for d in days if d.day == int(axis)]
            day = candidates[0] if len(candidates) == 1 else None
        if day is None:
            continue
        values = _get(row, 'Value')
        if not isinstance(values, list):
            continue
        by_id = {str(_get(v, 'DIName')).upper(): v for v in values if isinstance(v, dict) and _get(v, 'DIName')}
        for i, name in enumerate(names):
            # Water DI2 must not become DI1 if response values are reordered.
            val = by_id.get(f'DI{i+1}') if any(k.startswith('DI') and k[2:].isdigit() for k in by_id) else (values[i] if i < len(values) else None)
            number = _num(_get(val, 'DIValue', 'DI')) if isinstance(val, dict) else _num(val)
            key = name, day
            points[name][day] = None if key in seen else number
            seen.add(key)
    return {name.casefold(): values for name, values in points.items()}


def total(points, start, end):
    values = [points.get(start+timedelta(days=i)) for i in range((end-start).days+1)]
    return sum(values) if all(n is not None for n in values) else None


def water_gaps(points, known_since=None):
    """Flag possible gaps, never assert a hardware fault or replace missing data."""
    gaps = []
    if known_since:
        resumed = min((d for d, n in points.items() if d >= known_since and n is not None and n > 0), default=None)
        gaps.append((known_since, resumed-timedelta(days=1) if resumed else None))
    run, previous = [], None
    for day in sorted(points):
        n = points[day]
        if n == 0 and (not run or day == run[-1]+timedelta(days=1)):
            run.append(day)
        else:
            if len(run) >= 3 and previous is not None and previous == run[0]-timedelta(days=1):
                gaps.append((run[0], run[-1]))
            run = [day] if n == 0 else []
            if n is not None and n > 0:
                previous = day
            elif n is None:
                previous = None
    if len(run) >= 3 and previous is not None and previous == run[0]-timedelta(days=1):
        gaps.append((run[0], None))
    return gaps


def gap_for(gaps, start, end):
    return next((first for first, last in gaps if end >= first and (last is None or start <= last)), None)


def rate(rates, *names):
    return next((rates[n][0] for n in names if n in rates and rates[n][0] is not None), None)


def comparison(charged, expected):
    if charged is None or expected is None:
        return 'Cannot check yet'
    cents = lambda n: Decimal(str(n)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    delta = cents(charged)-cents(expected)
    if delta == 0:
        return 'Matches the estimate'
    direction = 'more' if delta > 0 else 'less'
    small = ' (small difference; check rounding)' if abs(delta) <= 1 else ''
    return f'{money(abs(delta))} {direction} than estimated{small}'


def power_rows(data, period):
    today = data['today']
    start = period_start(today, period)
    usage, rates = data['usage'], data['rates']
    rows = []
    for code, label, aliases in [('eb', 'Regular electricity (Grid)', ('grid', 'eb', 'mains')),
                                 ('dg', 'Backup electricity (Generator)', ('dg', 'generator', 'diesel'))]:
        points = data['power_points'].get(code, {})
        prefix = 'day' if period == 'day' else 'month'
        # Match units and money from the SAME HomeData response. Trend history
        # is a separate request and may have a different update time/precision.
        units = usage.get(prefix+'_'+code) if period != 'week' else total(points, start, today)
        charged = usage.get(prefix+'_'+code+'_charge') if period != 'week' else total(data['power_cost_points'].get(code, {}), start, today)
        price = rate(rates, *aliases)
        expected = cost(units, price) if data.get('flat_rate_confirmed') else None
        rows.append((label, [('Used', UNKNOWN if units is None else f'{units:,.3f} electricity units (kWh)'),
                             ('Price for 1 unit', money(price)), ('Expected cost', money(expected) if expected is not None else 'Not enough information to calculate'),
                             ('Amount charged', money(charged)), ('Difference', comparison(charged, expected))]))
    return rows


def resource_rows(data, period):
    today = data['today']
    start = period_start(today, period)
    rows = []
    for name in ('gas', 'water'):
        count = total(data['resource_points'].get(name, {}), start, today)
        gap = gap_for(data['water_gaps'], start, today) if name == 'water' else None
        price = rate(data['rates'], name)
        unit = data['rates'].get(name, (None, ''))[1].casefold()
        # The server exposes DI counts, not a verified physical volume.
        expected = cost(count, price) if count is not None and count >= 0 and price is not None and price >= 0 and unit == 'pulse' and gap is None else None
        charged = total(data['resource_cost_points'].get(name, {}), start, today)
        used = UNKNOWN if count is None else f'{count:,.0f} meter counts'
        if gap:
            used = 'Unknown — water readings may be missing' if not count else f'{count:,.0f} counts recorded; full use is unknown'
        values = [('Used', used), ('Listed price', rate_line(data['rates'], (name,))),
                  ('Expected cost', 'Not calculated — readings may be missing' if gap else money(expected) if expected is not None else 'Not enough information to calculate'),
                  ('Amount charged', money(charged)), ('Difference', 'Cannot check — readings may be missing' if gap else comparison(charged, expected))]
        rows.append((name.title(), values))
    return rows


def utility_breakdown(data, period):
    """Keep billed money, estimates and the quality of readings separate."""
    today = data['today']
    first = period_start(today, period)
    rows = []
    for index, (name, values) in enumerate(power_rows(data, period)):
        values = dict(values)
        code = ('eb', 'dg')[index]
        units_known = values['Used'] != UNKNOWN
        if period == 'week':
            points = data['power_points'].get(code, {})
            missing = sum(points.get(first+timedelta(days=i)) is None for i in range((today-first).days+1))
            reading = f'{missing} day(s) without a reading' if missing else 'Daily readings received'
        else:
            reading = 'Server usage received' if units_known else 'Usage reading not shared'
        rows.append({'name': ('Grid power', 'DG power')[index], 'used': values['Used'],
                     'price': values['Price for 1 unit']+' / kWh' if values['Price for 1 unit'] != UNKNOWN else UNKNOWN,
                     'actual': values['Amount charged'], 'estimate': values['Expected cost'],
                     'reading': reading, 'difference': values['Difference'], 'warning': not units_known})
    for name in ('gas', 'water'):
        points = data['resource_points'].get(name, {})
        days = [first+timedelta(days=i) for i in range((today-first).days+1)]
        missing = sum(points.get(d) is None for d in days)
        recorded = sum(points[d] for d in days if points.get(d) is not None)
        gap = gap_for(data['water_gaps'], first, today) if name == 'water' else None
        expected = resource_estimates(data['resource_points'], data['rates'], first, today, data['water_gaps'])[name][0]
        charged = total(data['resource_cost_points'].get(name, {}), first, today)
        if gap:
            used = f'{recorded:,.0f} counts recorded; full use unknown' if recorded else 'Unknown; server reports zero or no reading'
            reading = f'Possible reporting gap since {gap:%d %b %Y}'
            last = max((d for d, n in points.items() if d < gap and n is not None and n > 0), default=None)
            if last:
                reading += f'. Last positive: {last:%d %b}, {points[last]:,.0f} counts'
        elif missing:
            used = f'{recorded:,.0f} counts recorded; full use unknown' if missing < len(days) else 'Unknown'
            reading = f'{missing} of {len(days)} day(s) without a reading'
        else:
            used = f'{recorded:,.0f} meter counts'
            reading = 'Daily readings received'
            if any(points[d] == 0 for d in days):
                reading += '; some days report zero (reason unknown)'
        rows.append({'name': name.title(), 'used': used, 'price': rate_line(data['rates'], (name,)),
                     'actual': money(charged), 'estimate': money(expected) if expected is not None else 'Cannot calculate reliably',
                     'reading': reading, 'difference': comparison(charged, expected), 'warning': bool(gap or missing)})
    return rows


def remaining_deduction(total_deducted, grid, generator, solar, fixed):
    """A remainder needs a confirmed SAME-PERIOD total and every known charge.

    A current balance, a balance drop, or estimated gas/water costs are never
    passed off as the total deduction. Negative results remain visible.
    """
    amounts = [total_deducted, grid, generator, solar, fixed]
    if any(_num(n) is None for n in amounts):
        return None
    return float(Decimal(str(total_deducted))-sum((Decimal(str(n)) for n in amounts[1:]), Decimal(0)))


def deduction_check(data, period):
    prefix = 'day' if period == 'day' else 'month'
    usage = data['usage']
    if period == 'week':
        first = period_start(data['today'], period)
        grid, dg = [total(data['power_cost_points'].get(k, {}), first, data['today']) for k in ('eb', 'dg')]
        solar = fixed = None
    else:
        grid, dg, solar = [usage.get(prefix+'_'+k+'_charge') for k in ('eb', 'dg', 'solar')]
        fixed = usage.get('fixed_today' if period == 'day' else 'fixed_month')
    # ELNetPPS v3 HomeData has no confirmed all-utilities daily/monthly total.
    # Only a verified adapter may populate this by period; never use MeterBal.
    deducted = data.get('deduction_totals', {}).get(period)
    remaining = remaining_deduction(deducted, grid, dg, solar, fixed)
    electricity = None if grid is None or dg is None else grid+dg
    known = None if solar is None or fixed is None else solar+fixed
    rows = [('Total deducted for this period', money(deducted)),
            ('Grid electricity charged', money(grid)), ('Generator electricity charged', money(dg)),
            ('Grid + generator charged', money(electricity)), ('Other known charges', money(known)),
            ('Remaining deduction', money(remaining) if remaining is not None else 'Cannot calculate — the total or a charge is missing')]
    return rows, remaining


def resource_estimates(points, rates, first, last, gaps):
    result = {}
    for name in ('gas', 'water'):
        count = total(points.get(name, {}), first, last)
        price, unit = rates.get(name, (None, ''))
        gap = gap_for(gaps, first, last) if name == 'water' else None
        expected = cost(count, price) if count is not None and count >= 0 and price is not None and price >= 0 and unit.casefold() == 'pulse' and not gap else None
        if gap:
            explanation = 'Cannot estimate — water readings may be missing'
        elif expected is None:
            explanation = 'Cannot estimate — readings or a price are missing'
        else:
            explanation = f'{count:,.0f} counts × Rs {price:g} = {money(expected)} (estimate)'
        result[name] = (expected, explanation)
    return result


def others_rows(points, rates, first, last, gaps, charged, amount_label='Combined amount on bill'):
    estimates = resource_estimates(points, rates, first, last, gaps)
    gas, water = [estimates[k][0] for k in ('gas', 'water')]
    expected = None if gas is None or water is None else float(Decimal(str(gas))+Decimal(str(water)))
    rows = [(amount_label, money(charged)),
            ('Gas — estimated cost', estimates['gas'][1]),
            ('Water — estimated cost', estimates['water'][1]),
            ('Gas + water — estimated total', money(expected) if expected is not None else 'Cannot calculate the full estimate'),
            ('Difference from that estimate', comparison(charged, expected))]
    return rows


def water_history(data, first=None, end=None):
    today, points, gaps = data['today'], data['resource_points'].get('water', {}), data['water_gaps']
    first = first or today.replace(day=1)
    end = min(end or today, today)
    last_before = {max((d for d, n in points.items() if d < start and n is not None and n > 0), default=None) for start, _ in gaps}
    rows = []
    for i in range((end-first).days+1):
        day = first+timedelta(days=i)
        n = points.get(day)
        gap = gap_for(gaps, day, day)
        status = 'No reading received' if n is None else 'Zero reported' if n == 0 else 'Reading received'
        if gap:
            status = 'Reading may be missing — actual use unknown'
        elif day in last_before:
            status = 'Last nonzero reading before the gap'
        rows.append((day, n, status, bool(gap), day in last_before))
    return rows


def gas_water_history(data, first=None, end=None):
    """Pair daily readings without treating estimates as confirmed deductions."""
    rows = []
    for day, water, meaning, gap, last in water_history(data, first, end):
        estimates = resource_estimates(data['resource_points'], data['rates'], day, day, data['water_gaps'])
        cells = []
        for name in ('gas', 'water'):
            count = water if name == 'water' else data['resource_points'].get(name, {}).get(day)
            missing_water = name == 'water' and gap
            used = 'Unknown' if count is None or missing_water else f'{count:,.0f} counts'
            expected = estimates[name][0]
            charged = data.get('resource_cost_points', {}).get(name, {}).get(day)
            lines = ['Used: '+used,
                     'Unit price: '+rate_line(data['rates'], (name,)),
                     'Estimated cost: '+('Cannot calculate' if expected is None else money(expected)),
                     'Charged: '+('Not shared' if charged is None else money(charged))]
            if missing_water:
                lines.extend(['Server count: '+('No reading' if count is None else f'{count:,.0f}'), meaning])
            elif name == 'water' and last:
                lines.append(meaning)
            elif count is None:
                lines.append('No reading received')
            cells.append('\n'.join(lines))
        rows.append((day, *cells, gap, last))
    return rows
