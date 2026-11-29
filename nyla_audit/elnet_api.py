"""Read-only access to the ELNet PPS server's dashboard endpoints.

Extends the login/live client with the other GET-style endpoints that the
Android app calls, so a resident can pull their own consumption and charge
data for gas, water and power (EB/DG). Every endpoint here only reads.

The exact request payloads and the Gson field spellings are reconstructed
from the decompiled app and are NOT yet confirmed against a live server.
`probe` exists to capture the real responses on first run so the parsers in
multi.py can be finalised. Endpoints that change state (relays, power on/off,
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
        if path in FORBIDDEN:
            raise ELNetError(f"refusing to call state-changing endpoint {path!r}")

    def call(self, path: str, payload: dict) -> dict:
        self._require_safe(path)
        if not self.token:
            self.login()
        return self._post(path, payload, auth=True)

    # --- payload builders (best-effort; confirm with probe) -------------------
    def _mid(self) -> dict:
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
        # BillInput serialises as MeterID / BillMonth / BillYear (not Month/Year).
        return self.call("BillingDetails",
                         {"MeterID": self.meter_id, "BillMonth": month, "BillYear": year})

    def recharges(self, year: int, month: int) -> dict:
        return self.call("RechargeHistory", {"MeterID": self.meter_id, "Month": month, "Year": year})

    def energy(self, period_code: int = 7, in_cost: bool = False,
               start: str = "", end: str = "") -> dict:
        path = "GetEnergyDashboardInCost" if in_cost else "GetEnergyDashboard"
        return self.call(path, {"MeterID": self.meter_id, "Input": period_code,
                                "StartDate": start, "EndDate": end})

    def resources(self, period_code: int = 7, in_cost: bool = False,
                  start: str = "", end: str = "") -> dict:
        path = "GetResourcesDetailsInCost" if in_cost else "GetResourcesDetails"
        return self.call(path, {"MeterID": self.meter_id, "Input": period_code,
                                "StartDate": start, "EndDate": end})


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
def _probe_plan(meter_id, year: int, month: int):
    mid = {"MeterID": meter_id}
    ed = {"MeterID": meter_id, "Input": 7, "StartDate": "", "EndDate": ""}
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
        ("energy", "GetEnergyDashboard", ed),
        ("energy_cost", "GetEnergyDashboardInCost", ed),
        ("resources", "GetResourcesDetails", ed),
        ("resources_cost", "GetResourcesDetailsInCost", ed),
    ]


def probe(client: ReadOnlyELNet, year: int, month: int) -> list[ProbeResult]:
    """Call each read-only endpoint once and capture the raw response.

    Never raises for a single endpoint failure: the point is to learn which
    endpoints work and what they return, so partial failure is expected.
    """
    if not client.token:
        client.login()
    results: list[ProbeResult] = []
    for name, path, payload in _probe_plan(client.meter_id, year, month):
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
