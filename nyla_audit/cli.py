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
    eb_rate, dg_rate = 8.5, 40.0
    t = cfg.tariffs[-1]
    eb_rate, dg_rate = t.eb_rate, t.dg_rate
    print(f"Bill {b.month or f'{y}-{m:02d}'}")
    print(f"  EB (grid): {b.cons_eb:.2f} units  charged Rs {b.cost_eb:.2f}  (units x {eb_rate} = Rs {b.cons_eb*eb_rate:.2f})")
    print(f"  DG       : {b.cons_dg:.2f} units  charged Rs {b.cost_dg:.2f}  (units x {dg_rate} = Rs {b.cons_dg*dg_rate:.2f})")
    if b.cost_solar:
        print(f"  Solar    : {b.cons_solar:.2f} units  charged Rs {b.cost_solar:.2f}")
    if b.cost_others:
        print(f"  OTHERS   : Rs {b.cost_others:.2f}   <-- not tied to EB/DG/Solar; ask what this is")
    print(f"  TOTAL    : Rs {b.total:.2f}")
    if b.pdf_url:
        print(f"  PDF      : {b.pdf_url}")
    return 0


def cmd_report(cfg: Config, store: Store, args) -> int:
    from . import multi
    if args.probe_dir:
        data = _load_probe_dir(args.probe_dir)
    else:
        try:
            client = _client(cfg)
            client.login()
            data = {"home": client.home(), "tariff": client.tariff(),
                    "resources": client.resources(), "resources_cost": client.resources(in_cost=True)}
            from datetime import date
            t = date.today()
            data["bill"] = client.bill(t.year, t.month)
        except ELNetError as err:
            print(f"live fetch failed: {err}; use --probe-dir with saved JSON", file=sys.stderr)
            return 1
    rep = multi.build(data)
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(multi.render_html(rep))
    print(multi.render_text(rep))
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
    bl.add_argument("--out", help="also save the raw bill JSON here")

    rp = sub.add_parser("report", help="consolidated gas/water/power usage and charges")
    rp.add_argument("--probe-dir", help="build from saved probe JSON instead of fetching live")
    rp.add_argument("--html", help="write an HTML report here")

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
