"""CSV and static HTML output for reconciled intervals."""
from __future__ import annotations

import csv
import html
from typing import IO

from .audit import Interval, RateFit

COLUMNS = ["from", "to", "days", "eb_kwh", "dg_kwh", "recharged", "actual_deduction",
           "expected_energy", "expected_fixed", "expected_total", "gap", "flags"]


def _fmt(x: float | None, nd: int = 2) -> str:
    return "" if x is None else f"{x:.{nd}f}"


def _row(iv: Interval) -> list[str]:
    return [iv.start_day.isoformat(), iv.end_day.isoformat(), str(iv.days), _fmt(iv.eb_kwh, 3),
            _fmt(iv.dg_kwh, 3), _fmt(iv.recharged), _fmt(iv.actual), _fmt(iv.expected_energy),
            _fmt(iv.expected_fixed), _fmt(iv.expected), _fmt(iv.gap), "; ".join(iv.flags)]


def write_csv(intervals: list[Interval], out: IO[str]) -> None:
    w = csv.writer(out)
    w.writerow(COLUMNS)
    for iv in intervals:
        w.writerow(_row(iv))


def summary(intervals: list[Interval]) -> dict[str, float]:
    priced = [iv for iv in intervals if iv.expected is not None]
    return {
        "intervals": len(intervals),
        "eb_kwh": sum(iv.eb_kwh for iv in intervals),
        "dg_kwh": sum(iv.dg_kwh for iv in intervals),
        "recharged": sum(iv.recharged for iv in intervals),
        "actual": sum(iv.actual for iv in priced),
        "expected": sum(iv.expected for iv in priced),
        "gap": sum(iv.gap for iv in priced),
        "flagged": sum(1 for iv in intervals if iv.flags),
    }


def write_html(intervals: list[Interval], fit: RateFit | None, out: IO[str]) -> None:
    s = summary(intervals)
    e = html.escape
    rows = []
    for iv in intervals:
        cls = ' class="flag"' if any(not f.startswith("GAP") for f in iv.flags) else ""
        rows.append(f"<tr{cls}>" + "".join(f"<td>{e(c)}</td>" for c in _row(iv)) + "</tr>")
    fit_html = "<p>Not enough clean data yet to infer the rates being applied.</p>"
    if fit:
        dg = "n/a (no DG usage in data)" if fit.dg_rate is None else f"Rs {fit.dg_rate:.2f}/kWh"
        fit_html = (
            f"<p>From {fit.n} days of actual deductions, the server behaves as if it charges "
            f"<b>EB Rs {fit.eb_rate:.2f}/kWh</b>, <b>DG {dg}</b>, and "
            f"<b>Rs {fit.fixed_per_day:.2f}/day fixed</b> "
            f"(R&sup2; {fit.r_squared:.3f}, worst day off by Rs {fit.max_abs_residual:.2f}). "
            "Compare these with the published tariff.</p>"
        )
    out.write(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prepaid meter audit</title>
<style>
body{{font:14px/1.4 system-ui,sans-serif;margin:1.5rem;color:#1a1a1a}}
table{{border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{border:1px solid #ccc;padding:.3rem .5rem;text-align:right}}
td:last-child,th:last-child{{text-align:left;max-width:32rem}}
tr.flag{{background:#fff3cd}}
dl{{display:grid;grid-template-columns:max-content max-content;gap:.2rem 1rem}}
dd{{margin:0;text-align:right;font-variant-numeric:tabular-nums}}
</style></head><body>
<h1>Prepaid meter audit</h1>
<dl>
<dt>Daily intervals</dt><dd>{s['intervals']}</dd>
<dt>Grid (EB) units</dt><dd>{s['eb_kwh']:.2f} kWh</dd>
<dt>DG units</dt><dd>{s['dg_kwh']:.2f} kWh</dd>
<dt>Recharged</dt><dd>Rs {s['recharged']:.2f}</dd>
<dt>Actually deducted</dt><dd>Rs {s['actual']:.2f}</dd>
<dt>Tariff explains</dt><dd>Rs {s['expected']:.2f}</dd>
<dt>Unexplained</dt><dd>Rs {s['gap']:+.2f}</dd>
<dt>Flagged intervals</dt><dd>{s['flagged']}</dd>
</dl>
<h2>Rates implied by the deductions</h2>
{fit_html}
<h2>Daily ledger</h2>
<table><thead><tr>{''.join(f'<th>{e(c)}</th>' for c in COLUMNS)}</tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</body></html>
""")
