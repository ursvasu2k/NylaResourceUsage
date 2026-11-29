"""Self-contained, read-only ELNet PPS client for the Android app.

No third-party dependencies: urllib + the pure-Python AES in aes.py. Mirrors
the server protocol confirmed from the ELNet PPS v3 APK. Reads only.
"""
from __future__ import annotations

import base64
import json
import urllib.request
import urllib.error

from aes import encrypt_cbc

# Public app constant (same for every user); not a secret.
AES_KEY = b"A29C4A3EA99E7DE9F2AE3C7D21050D26"
AES_IV = b"D9A3DEFBD3B38144"
HEADERS = {"Content-Type": "application/json; charset=UTF-8", "User-Agent": "okhttp/3.14.9"}
FORBIDDEN = {"RelayOnOff", "UpdatePowerOnOff", "CreateOrder", "UpdatePassword",
             "ValidateOTPPassword", "NewComplaints", "UpdateComplaints", "Registration"}


class ELNetError(Exception):
    pass


def _encrypt(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.b64encode(encrypt_cbc(raw, AES_KEY[:32], AES_IV[:16])).decode() + "\n"


class Client:
    def __init__(self, base_url: str, username: str, password: str, timeout: float = 20):
        self.base_url = base_url.rstrip("/")
        self.username, self.password, self.timeout = username, password, timeout
        self.token = self.meter_id = self.user_id = None

    def _post(self, path: str, payload: dict, auth: bool) -> dict:
        if path in FORBIDDEN:
            raise ELNetError(f"refusing state-changing endpoint {path}")
        headers = dict(HEADERS)
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        body = json.dumps({"InputType": _encrypt(payload)}).encode()
        req = urllib.request.Request(f"{self.base_url}/api/Dashboard/{path}", body, headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                text = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            raise ELNetError(f"{path}: HTTP {err.code}") from err
        except Exception as err:  # noqa: BLE001
            raise ELNetError(f"{path}: {err}") from err
        try:
            return json.loads(text)
        except json.JSONDecodeError as err:
            raise ELNetError(f"{path}: bad response") from err

    def login(self):
        r = self._post("login", {"Access": "Live", "FCMID": "", "Password": self.password,
                                  "UserName": self.username}, auth=False)
        data = r.get("Data") or {}
        if r.get("Status") != "Success" or not data.get("AuthToken"):
            raise ELNetError(r.get("Message") or "login failed")
        self.token = data["AuthToken"]
        self.meter_id = data.get("FlatId")
        self.user_id = data.get("UserID", data.get("UserId"))
        if self.meter_id is None:
            raise ELNetError("login response has no FlatId")

    def home(self) -> dict:
        return self._post("HomeData", {"MeterID": self.meter_id}, auth=True)

    def bill(self, year: int, month: int) -> dict:
        return self._post("BillingDetails",
                          {"MeterID": self.meter_id, "BillMonth": month, "BillYear": year}, auth=True)


# --- tolerant parsing (mirrors nyla_audit.multi, trimmed) --------------------
def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _get(d, *names):
    if not isinstance(d, dict):
        return None
    norm = {str(k).lower().replace("_", "").lstrip("m"): v for k, v in d.items()}
    for n in names:
        key = n.lower().replace("_", "").lstrip("m")
        if key in norm:
            return norm[key]
    return None


def parse_bill(raw):
    d = _get(raw, "Data") if isinstance(_get(raw, "Data"), dict) else raw
    if not isinstance(d, dict):
        return None
    cons, cost = _get(d, "Consumption") or {}, _get(d, "Cost") or {}
    total = _num(_get(d, "TotalAmount"))
    if total is None and not cost:
        return None
    return {
        "month": str(_get(d, "BillingMonth") or ""),
        "eb": _num(_get(cost, "EB")) or 0.0, "dg": _num(_get(cost, "DG")) or 0.0,
        "others": _num(_get(cost, "Others")) or 0.0,
        "total": total or 0.0,
    }


def prev_month(y, m):
    return (y - 1, 12) if m == 1 else (y, m - 1)
