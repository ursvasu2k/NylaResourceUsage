"""Tenant-friendly presentation and calculations, independent of Kivy."""
from datetime import date, datetime, timedelta
from hashlib import sha256

from elnet import _get, _num, rate_line

UNKNOWN = 'Not shared by the server'


def money(n):
    return UNKNOWN if n is None else f'Rs {n:,.2f}'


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
    delta = round(round(charged, 2)-round(expected, 2), 2)
    if delta == 0:
        return 'Matches the estimate'
    direction = 'more' if delta > 0 else 'less'
    small = ' (within Rs 1 rounding allowance)' if abs(delta) <= 1 else ''
    return f'{money(abs(delta))} {direction} than estimated{small}'


def power_rows(data, period):
    today = data['today']
    start = today if period == 'day' else today-timedelta(days=today.weekday()) if period == 'week' else today.replace(day=1)
    usage, rates = data['usage'], data['rates']
    rows = []
    for code, label, aliases in [('eb', 'Regular electricity (Grid)', ('grid', 'eb', 'mains')),
                                 ('dg', 'Backup electricity (Generator)', ('dg', 'generator', 'diesel'))]:
        points = data['power_points'].get(code, {})
        units = total(points, start, today)
        prefix = 'day' if period == 'day' else 'month'
        if period != 'week' and units is None:
            units = usage.get(prefix+'_'+code)
        charged = usage.get(prefix+'_'+code+'_charge') if period != 'week' else total(data['power_cost_points'].get(code, {}), start, today)
        price = rate(rates, *aliases)
        expected = units*price if units is not None and price is not None and data.get('flat_rate_confirmed') else None
        rows.append((label, [('Used', UNKNOWN if units is None else f'{units:,.3f} electricity units (kWh)'),
                             ('Price for 1 unit', money(price)), ('Expected cost', money(expected) if expected is not None else 'Not enough information to calculate'),
                             ('Amount charged', money(charged)), ('Difference', comparison(charged, expected))]))
    return rows


def resource_rows(data, period):
    today = data['today']
    start = today if period == 'day' else today-timedelta(days=today.weekday()) if period == 'week' else today.replace(day=1)
    rows = []
    for name in ('gas', 'water'):
        count = total(data['resource_points'].get(name, {}), start, today)
        gap = gap_for(data['water_gaps'], start, today) if name == 'water' else None
        price = rate(data['rates'], name)
        unit = data['rates'].get(name, (None, ''))[1].casefold()
        # The server exposes DI counts, not a verified physical volume.
        expected = count*price if count is not None and price is not None and unit == 'pulse' and gap is None else None
        charged = total(data['resource_cost_points'].get(name, {}), start, today)
        used = UNKNOWN if count is None else f'{count:,.0f} meter counts'
        if gap:
            used = 'Unknown — water readings may be missing' if not count else f'{count:,.0f} counts recorded; full use is unknown'
        values = [('Used', used), ('Listed price', rate_line(data['rates'], (name,))),
                  ('Expected cost', 'Not calculated — readings may be missing' if gap else money(expected) if expected is not None else 'Not enough information to calculate'),
                  ('Amount charged', money(charged)), ('Difference', 'Cannot check — readings may be missing' if gap else comparison(charged, expected))]
        rows.append((name.title(), values))
    return rows


def water_history(data):
    today, points, gaps = data['today'], data['resource_points'].get('water', {}), data['water_gaps']
    first = today.replace(day=1)
    last_before = {max((d for d, n in points.items() if d < start and n is not None and n > 0), default=None) for start, _ in gaps}
    rows = []
    for i in range((today-first).days+1):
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
