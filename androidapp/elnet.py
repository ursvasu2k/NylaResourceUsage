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

    def resources(self, period_code: int = 7) -> dict:
        # Type 2 = digital resources (gas / water). Mirrors the v3 trend request.
        return self._post("GetResourcesDetails",
                          {"MeterID": self.meter_id, "UserId": self.user_id, "Type": 2,
                           "Input": period_code, "StartDate": "", "EndDate": ""}, auth=True)

    def tariff(self) -> dict:
        return self._post("TariffMaster", {"MeterID": self.meter_id}, auth=True)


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


def tariff_rates(raw):
    """Map the tariff list to plain per-unit rates keyed by type (lowercased).

    Each value is (cost, unit_text). Missing types are simply absent.
    """
    d = _get(raw, "Data")
    rows = d if isinstance(d, list) else (_get(d, "Data") if isinstance(d, dict) else [])
    out = {}
    for r in rows or []:
        typ = str(_get(r, "TariffType", "Type") or "").strip().lower()
        cost = _num(_get(r, "TariffCost", "Cost"))
        unit = str(_get(r, "TariffUnit", "Unit") or "").strip()
        if typ:
            out[typ] = (cost, unit)
    return out


def rate_line(rates, keys):
    """Human 'Rs X per unit' for the first matching key, else a facilities note."""
    for k in keys:
        if k in rates and rates[k][0] is not None:
            cost, unit = rates[k]
            u = unit.lower()
            per = "per unit" if ("unit" in u or not u) else ("per pulse" if "pulse" in u else f"per {unit}")
            return f"Rs {cost:g} {per}"
    return "Not available - check with Facilities Team"


def home_usage(home_data):
    """Today's and this-month's usage (kWh units) + fixed charges, from HomeData.

    The home screen reports CurrentDay_*/CurrentMonth_* as kWh units (verified
    against the app); it carries no per-source rupee charge.
    """
    g = _get
    return {
        "day_eb": _num(g(home_data, "CurrentDay_EB")),
        "day_dg": _num(g(home_data, "CurrentDay_DG")),
        "month_eb": _num(g(home_data, "CurrentMonth_EB")),
        "month_dg": _num(g(home_data, "CurrentMonth_DG")),
        "fixed_month": _num(g(home_data, "FixedChargesMonth")),
        "fixed_today": _num(g(home_data, "FixedChargesToday")),
    }


def resource_totals(raw):
    """Return (names, totals) for digital inputs (gas/water).

    totals[name] is the summed reading, or None when the server returned no
    usable value for that input.
    """
    d = _get(raw, "Data") if isinstance(_get(raw, "Data"), dict) else raw
    defs = _get(d, "DigitalInputs") or []
    names = [str(_get(x, "Name") or f"Input {i + 1}") for i, x in enumerate(defs)]
    totals = {n: None for n in names}
    rows = _get(d, "Resources") or []
    for row in rows if isinstance(rows, list) else []:
        vals = _get(row, "Value")
        if not isinstance(vals, list):
            continue
        for i, v in enumerate(vals):
            if i >= len(names):
                continue
            val = _num(_get(v, "DIValue", "DI")) if isinstance(v, dict) else _num(v)
            if val is not None:
                totals[names[i]] = (totals[names[i]] or 0) + val
    return names, totals
