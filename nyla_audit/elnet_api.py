"""Read-only access to the ELNet PPS server's dashboard endpoints.

Extends the login/live client with the other GET-style endpoints that the
Android app calls, so a resident can pull their own consumption and charge
data for gas, water and power (EB/DG). Every endpoint here only reads.

Trending request fields were verified against the supplied v3.0 APK and a
community server. Cost endpoint availability varies by backend.
`probe` captures actual responses for compatibility checks.
Endpoints that change state (relays, power on/off,
orders, password, complaints) are deliberately absent and refused.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

from .client import ELNetClient, ELNetError

# Read-only endpoints, keyed by a short name. Values are the server path under
# /api/Dashboard/. Anything that mutates state is intentionally excluded.
READ_ENDPOINTS: dict[str, str] = {
    "home": "HomeData",
    "live": "GetLiveUpdates",
    "balance": "GetLiveBalance",
    "tariff": "TariffMaster",
    "slabs": "SlabDetails",
    "deductions": "DeductionOption",
    "bill": "BillingDetails",
    "recharges": "RechargeHistory",
    "energy": "GetEnergyDashboard",
    "energy_cost": "GetEnergyDashboardInCost",
    "resources": "GetResourcesDetails",
    "resources_cost": "GetResourcesDetailsInCost",
    "analysis": "GetComparativeAnalysis",
}

# Endpoints that must never be called by this tool.
FORBIDDEN = {
    "RelayOnOff", "UpdatePowerOnOff", "poweronoff", "CreateOrder", "UpdatePassword",
    "ValidateOTPPassword", "NewComplaints", "UpdateComplaints", "ProfileUpdate",
    "SaveGoalsAmount", "Registration", "ResponseCallBackurlRazorpay",
}


class ReadOnlyELNet(ELNetClient):
    """ELNetClient that can call the read-only dashboard endpoints."""

    def _require_safe(self, path: str) -> None:
        if path not in READ_ENDPOINTS.values():
            raise ELNetError(f"refusing endpoint outside the read-only list: {path!r}")

    def call(self, path: str, payload: dict) -> dict:
        self._require_safe(path)
        if not self.token:
            self.login()
        result = self._post(path, payload, auth=True)
        if not isinstance(result, dict):
            raise ELNetError(f"{path}: invalid response")
        status = result.get("Status", result.get("status"))
        if status is not None and str(status).lower() != "success":
            raise ELNetError(f"{path}: server did not return success")
        return result

    # --- payload builders ---------------------------------------------------
    def _mid(self) -> dict:
        if not self.token:
            self.login()
        return {"MeterID": self.meter_id}

    def home(self) -> dict:
        return self.call("HomeData", self._mid())

    def tariff(self) -> dict:
        return self.call("TariffMaster", self._mid())

    def slabs(self) -> dict:
        return self.call("SlabDetails", self._mid())

    def deductions(self) -> dict:
        return self.call("DeductionOption", self._mid())

    def bill(self, year: int, month: int) -> dict:
        mid = self._mid()
        # BillInput serialises as MeterID / BillMonth / BillYear (not Month/Year).
        return self.call("BillingDetails",
                         {**mid, "BillMonth": month, "BillYear": year})

    def recharges(self, year: int, month: int) -> dict:
        return self.call("RechargeHistory", {**self._mid(), "Month": month, "Year": year})

    def energy(self, period_code: int = 7, in_cost: bool = False,
               start: str = "", end: str = "") -> dict:
        return self.trend(1, period_code, in_cost, start, end)

    def resources(self, period_code: int = 7, in_cost: bool = False,
                  start: str = "", end: str = "") -> dict:
        return self.trend(2, period_code, in_cost, start, end)

    def trend(self, resource_type: int, period_code: int = 7, in_cost: bool = False,
              start: str = "", end: str = "") -> dict:
        """Mirror ELNetPPS v3 TrendingUserFragment / TrendUserInput.

        Type 1 = power, 2 = digital resources; Input 1 = custom dates,
        24 = last 24 hours, 7 = 7 days, 30 = 30 days.
        Both types use GetResourcesDetails[InCost], not EnergyDashboard.
        """
        mid = self._mid()
        if self.user_id is None:
            raise ELNetError("Trending history requires UserID from the login response")
        path = "GetResourcesDetailsInCost" if in_cost else "GetResourcesDetails"
        result = self.call(path, {**mid, "UserId": self.user_id, "Type": resource_type, "Input": period_code,
                                  "StartDate": start, "EndDate": end})
        result["_nyla_query"] = {"Type": resource_type, "Input": period_code, "StartDate": start, "EndDate": end}
        return result


@dataclass
class ProbeResult:
    name: str
    path: str
    ok: bool
    status: str = ""
    message: str = ""
    error: str = ""
    raw: dict | None = None


def prev_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


# (name, path, payload-builder) for a one-shot read-only sweep.
def _probe_plan(meter_id, year: int, month: int, user_id=None):
    mid = {"MeterID": meter_id}
    ed = {"MeterID": meter_id, "UserId": user_id, "Type": 1, "Input": 7, "StartDate": "", "EndDate": ""}
    resources = {**ed, "Type": 2}
    ym = {"MeterID": meter_id, "Month": month, "Year": year}
    # A bill for the current month usually isn't generated until the cycle
    # closes, so fetch the previous month, which should exist.
    by, bm = prev_month(year, month)
    bill_ym = {"MeterID": meter_id, "BillMonth": bm, "BillYear": by}
    return [
        ("home", "HomeData", mid),
        ("live", "GetLiveUpdates", mid),
        ("tariff", "TariffMaster", mid),
        ("slabs", "SlabDetails", mid),
        ("deductions", "DeductionOption", mid),
        ("bill", "BillingDetails", bill_ym),
        ("recharges", "RechargeHistory", ym),
        ("energy", "GetResourcesDetails", ed),
        ("energy_cost", "GetResourcesDetailsInCost", ed),
        ("resources", "GetResourcesDetails", resources),
        ("resources_cost", "GetResourcesDetailsInCost", resources),
    ]


def probe(client: ReadOnlyELNet, year: int, month: int) -> list[ProbeResult]:
    """Call each read-only endpoint once and capture the raw response.

    Never raises for a single endpoint failure: the point is to learn which
    endpoints work and what they return, so partial failure is expected.
    """
    if not client.token:
        client.login()
    results: list[ProbeResult] = []
    for name, path, payload in _probe_plan(client.meter_id, year, month, client.user_id):
        try:
            raw = client.call(path, payload)
            results.append(ProbeResult(
                name, path, ok=True,
                status=str(raw.get("Status") or raw.get("status") or ""),
                message=str(raw.get("Message") or raw.get("message") or ""),
                raw=raw,
            ))
        except ELNetError as err:
            results.append(ProbeResult(name, path, ok=False, error=str(err)))
    return results


def save_probe(results: list[ProbeResult], out_dir: str) -> str:
    import os
    os.makedirs(out_dir, exist_ok=True)
    index = []
    for r in results:
        if r.raw is not None:
            with open(os.path.join(out_dir, f"{r.name}.json"), "w", encoding="utf-8") as fh:
                json.dump(r.raw, fh, indent=2)
        index.append({"name": r.name, "path": r.path, "ok": r.ok,
                      "status": r.status, "message": r.message, "error": r.error})
    with open(os.path.join(out_dir, "_index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=2)
    return out_dir
