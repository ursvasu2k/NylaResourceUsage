"""nyla-audit command line."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from .audit import infer_rates, reconcile
from .client import ELNetClient, ELNetError, snapshot_from_live
from .config import Config, load_config
from .report import summary, write_csv, write_html
from .store import Recharge, Snapshot, Store


def _when(value: str | None, cfg: Config) -> datetime:
    """Parse an ISO timestamp; naive values are taken as local (config timezone)."""
    if value is None:
        return datetime.now(cfg.timezone)
    ts = datetime.fromisoformat(value)
    return ts if ts.tzinfo else ts.replace(tzinfo=cfg.timezone)


def cmd_poll(cfg: Config, store: Store, args) -> int:
    if cfg.server is None:
        print("config has no [server] section", file=sys.stderr)
        return 2
    try:
        client = ELNetClient.from_env(cfg.server.base_url, cfg.server.username)
        data = client.live()
        snap = snapshot_from_live(data)
    except ELNetError as err:
        print(f"poll failed: {err}", file=sys.stderr)
        return 1
    store.add_snapshot(snap, raw=data)
    print(f"{snap.taken_at.astimezone(cfg.timezone):%Y-%m-%d %H:%M} EB {snap.eb_kwh:.2f} kWh, "
          f"DG {snap.dg_kwh:.2f} kWh, balance Rs {snap.balance:.2f}, supply {snap.supply}")
    return 0


def cmd_add_snapshot(cfg: Config, store: Store, args) -> int:
    store.add_snapshot(Snapshot(_when(args.at, cfg), args.eb, args.dg, args.balance,
                                supply=args.supply, source="manual"))
    return 0


def cmd_add_recharge(cfg: Config, store: Store, args) -> int:
    store.add_recharge(Recharge(_when(args.at, cfg), args.amount, args.note or ""))
    return 0


def _fit(intervals):
    try:
        return infer_rates(intervals)
    except ValueError as err:
        print(f"rate inference skipped: {err}", file=sys.stderr)
        return None


def cmd_audit(cfg: Config, store: Store, args) -> int:
    intervals = reconcile(store.snapshots(), store.recharges(), cfg)
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            write_csv(intervals, fh)
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            write_html(intervals, _fit(intervals), fh)
    if not args.csv and not args.html:
        write_csv(intervals, sys.stdout)
    s = summary(intervals)
    print(f"deducted Rs {s['actual']:.2f}, tariff explains Rs {s['expected']:.2f}, "
          f"unexplained Rs {s['gap']:+.2f}; {s['flagged']} of {s['intervals']} intervals flagged",
          file=sys.stderr)
    return 1 if args.fail_on_gap and any(iv.flags for iv in intervals) else 0


def cmd_infer(cfg: Config, store: Store, args) -> int:
    fit = _fit(reconcile(store.snapshots(), store.recharges(), cfg))
    if fit is None:
        return 1
    print(json.dumps(fit.__dict__, indent=2))
    return 0


def _client(cfg: Config):
    from .elnet_api import ReadOnlyELNet
    if cfg.server is None:
        raise ELNetError("config has no [server] section")
    base = ELNetClient.from_env(cfg.server.base_url, cfg.server.username)
    return ReadOnlyELNet(base.base_url, base.username, base.password, base.key, base.iv)


def cmd_probe(cfg: Config, store: Store, args) -> int:
    from datetime import date
    from .elnet_api import probe, save_probe
    try:
        client = _client(cfg)
    except ELNetError as err:
        print(err, file=sys.stderr)
        return 2
    today = date.today()
    results = probe(client, args.year or today.year, args.month or today.month)
    save_probe(results, args.out)
    for r in results:
        mark = "ok " if r.ok else "FAIL"
        print(f"  {mark} {r.name:14} {r.path:28} {r.status or r.error}")
    print(f"raw responses written to {args.out}/ (review before sharing)", file=sys.stderr)
    return 0


def _load_probe_dir(path: str) -> dict:
    import os
    data = {}
    for name in os.listdir(path):
        if name.endswith(".json") and not name.startswith("_"):
            with open(os.path.join(path, name), encoding="utf-8") as fh:
                data[name[:-5]] = json.load(fh)
    return data


def _bill_trend(client, cfg, y: int, m: int, n: int) -> int:
    from . import multi
    from .elnet_api import prev_month
    rows = []
    for _ in range(n):
        try:
            b = multi.parse_bill(client.bill(y, m))
        except ELNetError:
            b = None
        if b:
            rows.append((f"{y}-{m:02d}", b))
        y, m = prev_month(y, m)
    if not rows:
        print("no bills returned", file=sys.stderr)
        return 1
    rows.reverse()
    print(f"{'Month':9} {'EB Rs':>10} {'DG Rs':>9} {'Others Rs':>11} {'Total Rs':>10} {'Others%':>8}")
    for label, b in rows:
        pct = (100 * b.cost_others / b.total) if b.total else 0
        print(f"{label:9} {b.cost_eb:>10.2f} {b.cost_dg:>9.2f} {b.cost_others:>11.2f} "
              f"{b.total:>10.2f} {pct:>7.0f}%")
    others = [b.cost_others for _, b in rows]
    print(f"\n'Others' ranges Rs {min(others):.2f}-{max(others):.2f} across {len(rows)} months "
          f"with no itemisation. Ask the committee for the split (water, gas, maintenance, "
          f"common-area, fixed charges) and the basis for each.")
    return 0


def cmd_bill(cfg: Config, store: Store, args) -> int:
    from datetime import date
    from .elnet_api import prev_month
    from . import multi
    try:
        client = _client(cfg)
        client.login()
    except ELNetError as err:
        print(err, file=sys.stderr)
        return 2
    if args.year and args.month:
        y, m = args.year, args.month
    else:
        t = date.today()
        y, m = prev_month(t.year, t.month)  # default: last month

    if args.months and args.months > 1:
        return _bill_trend(client, cfg, y, m, args.months)

    try:
        raw = client.bill(y, m)
    except ELNetError as err:
        print(f"bill {y}-{m:02d} failed: {err}", file=sys.stderr)
        return 1
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(raw, fh, indent=2)
    b = multi.parse_bill(raw)
    if not b:
        print(json.dumps(raw, indent=2))
        return 0
    # Prefer the server's own tariff; fall back to config. Also show the rate
    # the bill *implies* (charge / units), which is what actually matters.
    from . import multi
    eb_rate = dg_rate = None
    try:
        tariff = multi.parse_tariff(client.tariff())
        eb_rate, dg_rate = tariff.rate("EB", "Grid", "Mains"), tariff.rate("DG", "Generator")
    except ELNetError:
        pass
    if eb_rate is None:
        eb_rate = cfg.tariffs[-1].eb_rate
    if dg_rate is None:
        dg_rate = cfg.tariffs[-1].dg_rate

    def line(label, units, cost, rate):
        implied = (cost / units) if units else 0.0
        note = ""
        if units and rate and abs(implied - rate) > 0.05:
            note = f"  !! implied Rs {implied:.2f}/unit vs tariff Rs {rate:.2f}"
        elif units:
            note = f"  (Rs {implied:.2f}/unit)"
        print(f"  {label:9}: {units:.2f} units  charged Rs {cost:.2f}{note}")

    print(f"Bill {b.month or f'{y}-{m:02d}'}")
    line("EB (grid)", b.cons_eb, b.cost_eb, eb_rate)
    line("DG", b.cons_dg, b.cost_dg, dg_rate)
    if b.cost_solar:
        line("Solar", b.cons_solar, b.cost_solar, 0)
    if b.cost_others:
        pct = (100 * b.cost_others / b.total) if b.total else 0
        print(f"  OTHERS   : Rs {b.cost_others:.2f}   <-- {pct:.0f}% of the bill, NO breakdown; demand itemisation")
    print(f"  TOTAL    : Rs {b.total:.2f}")
    if b.pdf_url:
        print(f"  PDF      : {b.pdf_url}")
    return 0


def cmd_report(cfg: Config, store: Store, args) -> int:
    from datetime import date
    from . import transparency
    selected = args.date or date.today()
    errors = []
    if args.probe_dir:
        data = _load_probe_dir(args.probe_dir)
        observed = args.as_of
        source = "Saved server responses" + (f" · capture date supplied: {observed}" if observed else " · capture date unknown")
    else:
        try:
            client = _client(cfg)
            data, errors = transparency.collect(client, selected)
            observed = date.today()
            source = "Retrieved " + datetime.now(cfg.timezone).strftime("%d %b %Y %H:%M %Z") + " (meter update time unverified)"
        except ELNetError as err:
            print(f"live fetch failed: {err}; use --probe-dir with saved JSON", file=sys.stderr)
            return 1
    for bill_path in [args.bill_file] if args.bill_file else []:
        with open(bill_path, encoding="utf-8") as fh:
            raw_bill = json.load(fh)
        from . import multi
        bill = multi.parse_bill(raw_bill)
        if not bill:
            print(f"no usable bill in {bill_path}", file=sys.stderr)
            return 1
        # Let the statement match the bill's own month label to a calendar date.
        data["bill"] = raw_bill
    rep = transparency.build(data, selected, observed, source, errors, issues=cfg.reporting_issues)
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(transparency.render_html(rep, args.period))
    print(transparency.render_text(rep, args.period))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="nyla-audit", description=__doc__)
    p.add_argument("-c", "--config", default="config.toml")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("poll", help="fetch one live reading from the ELNet server and store it")

    a = sub.add_parser("add-snapshot", help="record a reading copied from the app by hand")
    a.add_argument("--eb", type=float, required=True, help="cumulative EB kWh register")
    a.add_argument("--dg", type=float, required=True, help="cumulative DG kWh register")
    a.add_argument("--balance", type=float, required=True)
    a.add_argument("--supply", choices=["EB", "DG"])
    a.add_argument("--at", help="ISO time, e.g. 2026-11-29T23:55 (default: now, local)")

    r = sub.add_parser("add-recharge", help="record a recharge so it is not mistaken for a refund")
    r.add_argument("--amount", type=float, required=True)
    r.add_argument("--at", help="ISO time (default: now, local)")
    r.add_argument("--note")

    au = sub.add_parser("audit", help="reconcile deductions against the tariff")
    au.add_argument("--csv", help="write daily ledger CSV here (default: stdout)")
    au.add_argument("--html", help="write an HTML report here")
    au.add_argument("--fail-on-gap", action="store_true", help="exit 1 if any interval is flagged")

    sub.add_parser("infer-rates", help="estimate the EB/DG/fixed rates the server actually applies")

    pr = sub.add_parser("probe", help="fetch raw JSON from every read-only endpoint (for first-run discovery)")
    pr.add_argument("--out", default="probe", help="directory to write raw responses")
    pr.add_argument("--year", type=int)
    pr.add_argument("--month", type=int)

    bl = sub.add_parser("bill", help="fetch and itemise a monthly bill (default: last month)")
    bl.add_argument("--year", type=int)
    bl.add_argument("--month", type=int)
    bl.add_argument("--months", type=int, help="show a trend of the last N months")
    bl.add_argument("--out", help="also save the raw bill JSON here")

    rp = sub.add_parser("report", help="consolidated gas/water/power usage and charges")
    rp.add_argument("--probe-dir", help="build from saved probe JSON instead of fetching live")
    rp.add_argument("--html", help="write an HTML report here")
    from datetime import date
    rp.add_argument("--date", type=date.fromisoformat, help="selected date, YYYY-MM-DD (default: today)")
    rp.add_argument("--as-of", type=date.fromisoformat, help="known capture date of saved home data, YYYY-MM-DD")
    rp.add_argument("--period", choices=["all", "current", "day", "week", "month"], default="all")
    rp.add_argument("--bill-file", help="include a saved monthly bill JSON file")

    args = p.parse_args(argv)
    cfg = load_config(args.config)
    store = Store(cfg.db_path)
    try:
        handler = {"poll": cmd_poll, "add-snapshot": cmd_add_snapshot, "add-recharge": cmd_add_recharge,
                   "audit": cmd_audit, "infer-rates": cmd_infer, "probe": cmd_probe,
                   "bill": cmd_bill, "report": cmd_report}[args.cmd]
        return handler(cfg, store, args)
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
