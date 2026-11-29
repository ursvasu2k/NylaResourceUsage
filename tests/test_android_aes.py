import base64
import json
import os
import secrets
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "androidapp"))
import aes  # noqa: E402
import elnet  # noqa: E402

crypto = pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import padding  # noqa: E402
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: E402


def _ref(pt, key, iv):
    p = padding.PKCS7(128).padder()
    d = p.update(pt) + p.finalize()
    e = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return e.update(d) + e.finalize()


@pytest.mark.parametrize("ks", [16, 32])
def test_pure_aes_matches_reference(ks):
    for _ in range(100):
        key, iv = secrets.token_bytes(ks), secrets.token_bytes(16)
        pt = secrets.token_bytes(secrets.randbelow(48))
        assert aes.encrypt_cbc(pt, key, iv) == _ref(pt, key, iv)


def test_pure_aes_matches_app_cipher():
    key, iv = b"A29C4A3EA99E7DE9F2AE3C7D21050D26", b"D9A3DEFBD3B38144"
    pt = json.dumps({"Access": "Live", "FCMID": "", "Password": "test-password-only", "UserName": "TEST-FLAT"},
                    separators=(",", ":")).encode()
    assert base64.b64encode(aes.encrypt_cbc(pt, key, iv)) == base64.b64encode(_ref(pt, key, iv))


def test_encrypt_wire_format_has_trailing_newline():
    token = elnet._encrypt({"MeterID": 7})
    assert token.endswith("\n")


def test_forbidden_endpoint_refused():
    c = elnet.Client("http://h", "u", "p")
    c.token, c.meter_id = "t", 1
    with pytest.raises(elnet.ELNetError):
        c._post("RelayOnOff", {}, auth=True)


def test_parse_bill_and_tolerant_keys():
    raw = {"Data": {"BillingMonth": "Oct-26", "Consumption": {"EB": 208.59, "DG": 0.36},
                    "Cost": {"EB": 1773.03, "DG": 14.38, "Others": 1373.80}, "TotalAmount": 3161.21}}
    b = elnet.parse_bill(raw)
    assert b["others"] == 1373.80 and b["total"] == 3161.21 and b["month"] == "Oct-26"
    # tolerant lookup: PascalCase / m-prefix
    assert elnet._num(elnet._get({"mEB": "5"}, "EB")) == 5.0


def test_prev_month_wraps():
    assert elnet.prev_month(2026, 1) == (2025, 12)
    assert elnet.prev_month(2026, 11) == (2026, 10)
