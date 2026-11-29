"""Self-contained, read-only ELNet PPS client for the Android app.

No third-party dependencies: urllib + the pure-Python AES in aes.py. Mirrors
the server protocol confirmed from the ELNet PPS v3 APK. Reads only.
"""
from __future__ import annotations

import base64
import json
import math
import urllib.request
import urllib.error

from aes import encrypt_cbc

# Public app constant (same for every user); not a secret.
AES_KEY = b"A29C4A3EA99E7DE9F2AE3C7D21050D26"
AES_IV = b"D9A3DEFBD3B38144"
HEADERS = {"Content-Type": "application/json; charset=UTF-8", "User-Agent": "okhttp/3.14.9"}
FORBIDDEN = {"RelayOnOff", "UpdatePowerOnOff", "CreateOrder", "UpdatePassword",
             "ValidateOTPPassword", "NewComplaints", "UpdateComplaints", "Registration"}
READ_ENDPOINTS = {"login", "HomeData", "BillingDetails", "GetResourcesDetails", "GetResourcesDetailsInCost", "TariffMaster", "SlabDetails"}


class ELNetError(Exception):
    pass


class AuthenticationError(ELNetError):
    """Credentials were rejected; a connection failure is not this error."""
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
        if path not in READ_ENDPOINTS:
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
            if path == 'login' and err.code in (401, 403):
                raise AuthenticationError('Sign-in was rejected') from err
            raise ELNetError(f"{path}: HTTP {err.code}") from err
        except Exception as err:  # noqa: BLE001
            raise ELNetError(f"{path}: {err}") from err
        try:
            result = json.loads(text)
        except json.JSONDecodeError as err:
            raise ELNetError(f"{path}: bad response") from err
        if not isinstance(result, dict):
            raise ELNetError(f"{path}: bad response")
        status = _get(result, "Status")
        if status is not None and str(status).lower() != "success":
            if path == 'login':
                raise AuthenticationError('Sign-in was rejected')
            raise ELNetError("Login failed. Check your flat ID and password." if path == 'login' else f"{path}: information not supplied")
        return result

    def login(self):
        r = self._post("login", {"Access": "Live", "FCMID": "", "Password": self.password,
                                  "UserName": self.username}, auth=False)
        data = r.get("Data") or {}
        if r.get("Status") != "Success":
            raise AuthenticationError('Sign-in was rejected')
        if not data.get("AuthToken"):
            raise ELNetError('Sign-in response has no token')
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

    def resources(self, period_code: int = 7, start="", end="", in_cost=False, resource_type=2) -> dict:
        result = self._post("GetResourcesDetailsInCost" if in_cost else "GetResourcesDetails",
                          {"MeterID": self.meter_id, "UserId": self.user_id,
                           "Input": period_code, "StartDate": start, "EndDate": end,
                           "Type": resource_type}, auth=True)
        result['_nyla_query'] = {'Input': period_code, 'StartDate': start, 'EndDate': end, 'Type': resource_type}
        return result

    def slabs(self):
        return self._post('SlabDetails', {'MeterID': self.meter_id}, auth=True)

    def tariff(self) -> dict:
        return self._post("TariffMaster", {"MeterID": self.meter_id}, auth=True)


# --- tolerant parsing (mirrors nyla_audit.multi, trimmed) --------------------
def _num(v):
    if isinstance(v, bool):
        return None
    try:
        result = float(v)
        return result if math.isfinite(result) else None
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
    if _get(raw, 'Status') not in (None, 'Success', 'success'):
        return None
    d = _get(raw, "Data") if isinstance(_get(raw, "Data"), dict) else raw
    if not isinstance(d, dict):
        return None
    cons, cost = _get(d, "Consumption") or {}, _get(d, "Cost") or {}
    total = _num(_get(d, "TotalAmount"))
    if total is None and not cost:
        return None
    return {
        "month": str(_get(d, "BillingMonth") or ""),
        "eb": _num(_get(cost, "EB")), "dg": _num(_get(cost, "DG")),
        "solar": _num(_get(cost, 'Solar')), "others": _num(_get(cost, "Others")),
        "total": total, 'eb_units': _num(_get(cons, 'EB')), 'dg_units': _num(_get(cons, 'DG')),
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
    """Usage and charged amounts from one HomeData response.

    The original APK uses kWhRec/Del for units and CurrentDay/Month for money.
    """
    g = _get
    return {
        "day_eb": _num(g(home_data, "kWhRecToday")),
        "day_dg": _num(g(home_data, "kWhDelToday")),
        "month_eb": _num(g(home_data, "kWhRecMonth")),
        "month_dg": _num(g(home_data, "kWhDelMonth")),
        "day_eb_charge": _num(g(home_data, 'CurrentDay_EB')),
        "day_dg_charge": _num(g(home_data, 'CurrentDay_DG')),
        "month_eb_charge": _num(g(home_data, 'CurrentMonth_EB')),
        "month_dg_charge": _num(g(home_data, 'CurrentMonth_DG')),
        "day_solar_charge": _num(g(home_data, 'CurrentDay_Solar')),
        "month_solar_charge": _num(g(home_data, 'CurrentMonth_Solar')),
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
