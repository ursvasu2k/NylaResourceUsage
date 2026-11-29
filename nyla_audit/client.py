"""Minimal read-only client for an ELNet PPS server, using your own login.

Protocol as documented by the unofficial Home Assistant integration
https://github.com/dreadedlama/elmeasure (api.py): each request body is
{"InputType": base64(AES-CBC(json)) + "\\n"} POSTed to /api/Dashboard/<endpoint>.

The AES key and IV are the ones embedded in the Android app. They are NOT
stored in this repo; supply them via NYLA_AES_KEY / NYLA_AES_IV.

Only two endpoints are called: login and GetLiveUpdates. Nothing is written.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .store import Snapshot

HEADERS = {"Content-Type": "application/json; charset=UTF-8", "User-Agent": "okhttp/3.14.9"}


class ELNetError(Exception):
    pass


def _encrypt(payload: dict, key: bytes, iv: bytes) -> str:
    plaintext = json.dumps(payload, separators=(",", ":")).encode()
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return base64.b64encode(enc.update(padded) + enc.finalize()).decode() + "\n"


class ELNetClient:
    def __init__(self, base_url: str, username: str, password: str, key: bytes, iv: bytes, timeout: float = 20):
        if not username or not password:
            raise ELNetError("username and password are required")
        self.base_url = base_url.rstrip("/")
        self.username, self.password = username, password
        # The app uses SecretKey.substring(0,32) and IV.substring(0,16) as raw
        # ASCII bytes (AES-256-CBC). Mirror that truncation so pasting either the
        # 16- or 32-char IV string from the APK works.
        self.key, self.iv, self.timeout = key[:32], iv[:16], timeout
        self.token: str | None = None
        self.meter_id = None
        self.user_id = None
        if self.base_url.startswith("http://"):
            print("warning: server URL is plain http; your password crosses the network unencrypted",
                  file=sys.stderr)

    @classmethod
    def from_env(cls, base_url: str, username: str) -> "ELNetClient":
        try:
            key = os.environ["NYLA_AES_KEY"].encode()
            iv = os.environ["NYLA_AES_IV"].encode()
            password = os.environ["NYLA_PASSWORD"]
        except KeyError as missing:
            raise ELNetError(f"environment variable {missing} is not set") from None
        return cls(base_url, username, password, key, iv)

    def _post(self, endpoint: str, payload: dict, auth: bool) -> dict:
        headers = dict(HEADERS)
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        body = json.dumps({"InputType": _encrypt(payload, self.key, self.iv)}).encode()
        req = urllib.request.Request(f"{self.base_url}/api/Dashboard/{endpoint}", data=body,
                                     headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                text = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            raise ELNetError(f"{endpoint}: HTTP {err.code}") from err
        except urllib.error.URLError as err:
            raise ELNetError(f"{endpoint}: {err.reason}") from err
        except OSError as err:
            raise ELNetError(f"{endpoint}: connection failed or timed out") from err
        try:
            return json.loads(text)
        except json.JSONDecodeError as err:
            raise ELNetError(f"{endpoint}: response is not JSON") from err

    def login(self) -> None:
        result = self._post("login", {"Access": "Live", "FCMID": "", "Password": self.password,
                                      "UserName": self.username}, auth=False)
        data = result.get("Data") or {}
        if result.get("Status") != "Success" or not data.get("AuthToken"):
            raise ELNetError(f"login failed: {result.get('Message', 'no message')}")
        self.token, self.meter_id = data["AuthToken"], data.get("FlatId")
        self.user_id = data.get("UserID", data.get("UserId"))
        if self.meter_id is None:
            raise ELNetError("login response has no FlatId")

    def live(self) -> dict:
        if not self.token:
            self.login()
        result = self._post("GetLiveUpdates", {"MeterID": self.meter_id}, auth=True)
        data = result.get("Data")
        if not isinstance(data, dict):
            raise ELNetError(f"GetLiveUpdates returned no data: {result.get('Message', '')}")
        return data


def snapshot_from_live(data: dict, taken_at: datetime | None = None) -> Snapshot:
    """Map GetLiveUpdates fields to a Snapshot. Supply 0 = grid, anything else = DG."""
    try:
        eb, dg, bal = float(data["EB"]), float(data.get("DG") or 0), float(data["Balance"])
    except (KeyError, TypeError, ValueError) as err:
        raise ELNetError(f"unexpected GetLiveUpdates payload: {err}") from err
    supply = data.get("Supply")
    load = data.get("PresentLoad")
    return Snapshot(
        taken_at=taken_at or datetime.now(timezone.utc),
        eb_kwh=eb, dg_kwh=dg, balance=bal,
        supply=None if supply is None else ("EB" if supply == 0 else "DG"),
        present_load=None if load is None else float(load),
        source="api",
    )
