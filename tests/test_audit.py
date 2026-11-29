import base64
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from nyla_audit.audit import infer_rates, reconcile
from nyla_audit.cli import main
from nyla_audit.client import _encrypt, snapshot_from_live
from nyla_audit.config import Config, Tariff
from nyla_audit.store import Recharge, Snapshot

IST = ZoneInfo("Asia/Kolkata")
EB, DG, FIXED = 8.24, 30.0, 5.0


def cfg(tariffs=None) -> Config:
    return Config(
        tariffs=tariffs or [Tariff(date(2026, 1, 1), EB, DG, {"maintenance": FIXED})],
        timezone=IST, tolerance=1.0, db_path=Path(":memory:"), server=None,
    )


def at(day: int, hour: int = 23) -> datetime:
    return datetime(2026, 11, day, hour, 50, tzinfo=IST)


def honest_series(usage, start_balance=1000.0):
    """Snapshots for a server that charges exactly the tariff. usage = [(eb, dg), ...] per day."""
    snaps, eb, dg, bal = [Snapshot(at(1), 100.0, 10.0, start_balance)], 100.0, 10.0, start_balance
    for i, (u_eb, u_dg) in enumerate(usage, start=2):
        eb, dg = eb + u_eb, dg + u_dg
        bal -= u_eb * EB + u_dg * DG + FIXED
        snaps.append(Snapshot(at(i), eb, dg, bal))
    return snaps


def test_honest_server_has_no_flags():
    ivs = reconcile(honest_series([(5, 0), (7, 1.5), (4, 0)]), [], cfg())
    assert len(ivs) == 3
    assert all(not iv.flags for iv in ivs)
    assert all(abs(iv.gap) < 1e-9 for iv in ivs)


def test_overcharge_is_flagged_with_amount():
    snaps = honest_series([(5, 0), (5, 0)])
    snaps[-1] = Snapshot(snaps[-1].taken_at, snaps[-1].eb_kwh, snaps[-1].dg_kwh, snaps[-1].balance - 20)
    ivs = reconcile(snaps, [], cfg())
    assert ivs[-1].flags and ivs[-1].flags[0].startswith("OVER_CHARGED")
    assert ivs[-1].gap == pytest.approx(20)


def test_recharge_is_accounted_and_unrecorded_rise_is_flagged():
    snaps = honest_series([(5, 0), (5, 0)])
    snaps[2] = Snapshot(snaps[2].taken_at, snaps[2].eb_kwh, snaps[2].dg_kwh, snaps[2].balance + 500)
    recorded = reconcile(snaps, [Recharge(at(3, 10), 500.0)], cfg())
    assert not recorded[1].flags
    unrecorded = reconcile(snaps, [], cfg())
    assert any(f.startswith("BALANCE_ROSE") for f in unrecorded[1].flags)


def test_charged_without_usage():
    snaps = [Snapshot(at(1), 100, 10, 500), Snapshot(at(2), 100, 10, 480)]
    flags = reconcile(snaps, [], cfg())[0].flags
    assert any(f.startswith("CHARGED_WITHOUT_USAGE") for f in flags)


def test_last_snapshot_of_day_is_the_close_and_gaps_charge_fixed_per_day():
    snaps = honest_series([(5, 0)])
    snaps.insert(1, Snapshot(at(1, 9), 99.0, 10.0, 1010.0))  # earlier same-day reading is ignored
    later = Snapshot(at(5), snaps[-1].eb_kwh + 6, snaps[-1].dg_kwh, snaps[-1].balance - 6 * EB - 3 * FIXED)
    ivs = reconcile(snaps + [later], [], cfg())
    assert ivs[0].start.taken_at == at(1)
    assert ivs[1].days == 3 and ivs[1].expected_fixed == pytest.approx(3 * FIXED)
    assert [f.split(":")[0] for f in ivs[1].flags] == ["GAP"]


def test_tariff_change_inside_interval_is_flagged():
    tariffs = [Tariff(date(2026, 1, 1), EB, DG, {}), Tariff(date(2026, 11, 3), 9.0, DG, {})]
    snaps = [Snapshot(at(1), 0, 0, 100), Snapshot(at(4), 10, 0, 10)]
    assert any(f.startswith("TARIFF_CHANGED") for f in reconcile(snaps, [], cfg(tariffs))[0].flags)


def test_infer_rates_recovers_the_applied_tariff():
    usage = [(5, 0), (7, 1.5), (4, 0), (9, 2.0), (6, 0.5), (3, 0)]
    fit = infer_rates(reconcile(honest_series(usage), [], cfg()))
    assert fit.eb_rate == pytest.approx(EB)
    assert fit.dg_rate == pytest.approx(DG)
    assert fit.fixed_per_day == pytest.approx(FIXED)
    assert fit.r_squared == pytest.approx(1.0)


def test_infer_rates_needs_enough_data():
    with pytest.raises(ValueError):
        infer_rates(reconcile(honest_series([(5, 0)]), [], cfg()))


def test_encrypt_matches_app_wire_format():
    key, iv = b"0" * 32, b"1" * 16
    token = _encrypt({"MeterID": 7}, key, iv)
    assert token.endswith("\n")
    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = dec.update(base64.b64decode(token)) + dec.finalize()
    unpad = padding.PKCS7(128).unpadder()
    assert json.loads(unpad.update(padded) + unpad.finalize()) == {"MeterID": 7}


def test_client_truncates_key_and_iv_like_the_app():
    # The app uses SecretKey.substring(0,32) and IV.substring(0,16); feeding the
    # full 32-char IV string must give the same ciphertext as the 16-char one.
    from nyla_audit.client import ELNetClient
    key = b"A29C4A3EA99E7DE9F2AE3C7D21050D26"
    full_iv = b"D9A3DEFBD3B38144C3C7088735C601C7"
    c_full = ELNetClient("http://h", "u", "p", key, full_iv)
    c_short = ELNetClient("http://h", "u", "p", key, full_iv[:16])
    assert c_full.iv == full_iv[:16] == b"D9A3DEFBD3B38144"
    body = {"Access": "Live", "FCMID": "", "Password": "p", "UserName": "u"}
    assert _encrypt(body, c_full.key, c_full.iv) == _encrypt(body, c_short.key, c_short.iv)


def test_snapshot_from_live_maps_supply():
    s = snapshot_from_live({"EB": "120.5", "DG": 3, "Balance": 994.11, "Supply": 0, "PresentLoad": 1.2})
    assert (s.eb_kwh, s.dg_kwh, s.balance, s.supply, s.source) == (120.5, 3.0, 994.11, "EB", "api")
    assert snapshot_from_live({"EB": 1, "Balance": 1, "Supply": 1}).supply == "DG"


def test_cli_manual_entry_end_to_end(tmp_path, capsys):
    conf = tmp_path / "config.toml"
    conf.write_text(
        '[audit]\ndb_path = "a.sqlite3"\n\n'
        f'[[tariff]]\neffective_from = 2026-01-01\neb_rate = {EB}\ndg_rate = {DG}\n'
        f'fixed_per_day = {{ maintenance = {FIXED} }}\n'
    )
    run = lambda *a: main(["-c", str(conf), *a])
    assert run("add-snapshot", "--eb", "100", "--dg", "10", "--balance", "1000", "--at", "2026-11-01T23:50") == 0
    assert run("add-snapshot", "--eb", "105", "--dg", "10", "--balance", str(1000 - 5 * EB - FIXED - 12),
               "--at", "2026-11-02T23:50") == 0
    html_out = tmp_path / "r.html"
    assert run("audit", "--html", str(html_out), "--fail-on-gap") == 1
    assert "OVER_CHARGED" in html_out.read_text()
    assert "unexplained Rs +12.00" in capsys.readouterr().err
