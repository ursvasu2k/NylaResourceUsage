"""Reconcile balance movements against metered units and the published tariff.

For each pair of consecutive daily closes (last snapshot of a local day):

    actual   = balance_before + recharges_in_between - balance_after
    expected = dEB * eb_rate + dDG * dg_rate + sum(fixed charges per day)
    gap      = actual - expected     (positive = charged more than the tariff explains)

`infer_rates` goes the other way: it fits actual deductions to units to
estimate what EB rate, DG rate and daily fixed charge the server is really
applying, without trusting any published tariff.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .config import Config
from .store import Recharge, Snapshot


@dataclass
class Interval:
    start: Snapshot
    end: Snapshot
    start_day: date
    end_day: date
    days: int
    eb_kwh: float
    dg_kwh: float
    recharged: float
    actual: float
    expected: float | None
    expected_energy: float | None
    expected_fixed: float | None
    flags: list[str] = field(default_factory=list)

    @property
    def gap(self) -> float | None:
        return None if self.expected is None else self.actual - self.expected


def daily_closes(snapshots: list[Snapshot], cfg: Config) -> list[tuple[date, Snapshot]]:
    """Last snapshot of each local calendar day, in order."""
    closes: dict[date, Snapshot] = {}
    for s in sorted(snapshots, key=lambda s: s.taken_at):
        closes[s.taken_at.astimezone(cfg.timezone).date()] = s
    return sorted(closes.items())


def reconcile(snapshots: list[Snapshot], recharges: list[Recharge], cfg: Config) -> list[Interval]:
    closes = daily_closes(snapshots, cfg)
    ordered = sorted(snapshots, key=lambda s: s.taken_at)
    out: list[Interval] = []

    for (d0, s0), (d1, s1) in zip(closes, closes[1:]):
        days = (d1 - d0).days
        d_eb = s1.eb_kwh - s0.eb_kwh
        d_dg = s1.dg_kwh - s0.dg_kwh
        recharged = sum(r.amount for r in recharges if s0.taken_at < r.at <= s1.taken_at)
        actual = s0.balance + recharged - s1.balance
        flags: list[str] = []

        if d_eb < 0 or d_dg < 0:
            flags.append("REGISTER_BACKWARDS: a kWh register decreased (meter reset/replaced, or bad reading)")

        # Tariff: energy at the closing day's rate; fixed charges per day.
        covered_days = [d0 + timedelta(days=i) for i in range(1, days + 1)]
        tariffs = [cfg.tariff_on(d) for d in covered_days]
        if any(t is None for t in tariffs):
            flags.append("NO_TARIFF: no tariff configured for part of this interval")
            exp_energy = exp_fixed = expected = None
        else:
            t_end = tariffs[-1]
            if len({t.effective_from for t in tariffs}) > 1:
                flags.append("TARIFF_CHANGED: tariff changed inside this interval; energy priced at the new rate")
            exp_energy = d_eb * t_end.eb_rate + d_dg * t_end.dg_rate
            exp_fixed = sum(t.fixed_total for t in tariffs)
            expected = exp_energy + exp_fixed

        if actual < -cfg.tolerance:
            flags.append("BALANCE_ROSE: balance went up more than recorded recharges (unrecorded recharge or refund?)")
        if expected is not None and abs(actual - expected) > cfg.tolerance * days:
            direction = "OVER" if actual > expected else "UNDER"
            flags.append(f"{direction}_CHARGED: deduction differs from tariff by Rs {actual - expected:+.2f}")
        if d_eb == 0 and d_dg == 0 and exp_fixed is not None and actual > exp_fixed + cfg.tolerance:
            flags.append("CHARGED_WITHOUT_USAGE: no units consumed but more than fixed charges deducted")
        if days > 1:
            flags.append(f"GAP: {days} days between closes; per-day attribution is approximate")

        if d_dg > 0:
            window = [s for s in ordered if s0.taken_at <= s.taken_at <= s1.taken_at and s.supply is not None]
            if window and not any(s.supply == "DG" for s in window):
                flags.append("DG_UNOBSERVED: DG units recorded but no snapshot saw DG supply (may just be a short run between polls)")

        out.append(Interval(s0, s1, d0, d1, days, d_eb, d_dg, recharged, actual,
                            expected, exp_energy, exp_fixed, flags))
    return out


@dataclass
class RateFit:
    eb_rate: float
    dg_rate: float | None  # None when there was no DG usage to fit against
    fixed_per_day: float
    n: int
    r_squared: float
    max_abs_residual: float


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for a small square system."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            raise ValueError("singular system: not enough variation in the data to separate the rates")
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def infer_rates(intervals: list[Interval]) -> RateFit:
    """Least-squares fit of actual = eb*dEB + dg*dDG + fixed*days.

    Only clean intervals are used (no register reset, no unexplained balance rise).
    Needs more observations than unknowns, and some day-to-day variation in usage.
    """
    rows = [
        iv for iv in intervals
        if not any(f.startswith(("REGISTER_BACKWARDS", "BALANCE_ROSE")) for f in iv.flags)
    ]
    use_dg = any(iv.dg_kwh > 0 for iv in rows)
    k = 3 if use_dg else 2
    if len(rows) <= k:
        raise ValueError(f"need more than {k} clean daily intervals to infer rates, have {len(rows)}")

    xs = [[iv.eb_kwh, iv.dg_kwh, iv.days] if use_dg else [iv.eb_kwh, iv.days] for iv in rows]
    ys = [iv.actual for iv in rows]
    ata = [[sum(x[i] * x[j] for x in xs) for j in range(k)] for i in range(k)]
    aty = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(k)]
    coef = _solve(ata, aty)

    preds = [sum(c * xi for c, xi in zip(coef, x)) for x in xs]
    resid = [y - p for y, p in zip(ys, preds)]
    mean_y = sum(ys) / len(ys)
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum(r * r for r in resid)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0

    if use_dg:
        eb, dg, fixed = coef
    else:
        (eb, fixed), dg = coef, None
    return RateFit(eb, dg, fixed, len(rows), r2, max(abs(r) for r in resid))
