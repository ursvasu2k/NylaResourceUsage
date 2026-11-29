"""Config loading: server settings and a versioned tariff table.

Secrets never live in the config file. The password and the app's AES
key/IV are read from environment variables (see config.example.toml).
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Tariff:
    effective_from: date
    eb_rate: float  # Rs per kWh on grid
    dg_rate: float  # Rs per kWh on DG
    fixed_per_day: dict[str, float] = field(default_factory=dict)  # named daily charges

    @property
    def fixed_total(self) -> float:
        return sum(self.fixed_per_day.values())


@dataclass(frozen=True)
class ServerConfig:
    base_url: str
    username: str


@dataclass(frozen=True)
class ReportingIssue:
    utility: str
    since: date
    through: date | None = None


@dataclass(frozen=True)
class Config:
    tariffs: list[Tariff]
    timezone: ZoneInfo
    tolerance: float
    db_path: Path
    server: ServerConfig | None
    reporting_issues: list[ReportingIssue] = field(default_factory=list)

    def tariff_on(self, day: date) -> Tariff | None:
        """Tariff in force on `day`: the latest one whose effective_from <= day."""
        applicable = [t for t in self.tariffs if t.effective_from <= day]
        return applicable[-1] if applicable else None


def load_config(path: str | Path) -> Config:
    path = Path(path)
    with path.open("rb") as fh:
        raw = tomllib.load(fh)

    tariffs = sorted(
        (
            Tariff(
                effective_from=date.fromisoformat(str(t["effective_from"])),
                eb_rate=float(t["eb_rate"]),
                dg_rate=float(t["dg_rate"]),
                fixed_per_day={k: float(v) for k, v in t.get("fixed_per_day", {}).items()},
            )
            for t in raw.get("tariff", [])
        ),
        key=lambda t: t.effective_from,
    )
    if not tariffs:
        raise ValueError(f"{path}: at least one [[tariff]] entry is required")
    dates = [t.effective_from for t in tariffs]
    if len(set(dates)) != len(dates):
        raise ValueError(f"{path}: two tariffs share the same effective_from date")

    audit = raw.get("audit", {})
    server_raw = raw.get("server")
    server = None
    if server_raw:
        server = ServerConfig(
            base_url=str(server_raw["base_url"]).rstrip("/"),
            username=str(server_raw.get("username") or os.environ.get("NYLA_USERNAME", "")),
        )

    db_path = Path(audit.get("db_path", "nyla_audit.sqlite3"))
    if not db_path.is_absolute():
        db_path = path.parent / db_path

    return Config(
        tariffs=tariffs,
        timezone=ZoneInfo(audit.get("timezone", "Asia/Kolkata")),
        tolerance=float(audit.get("tolerance_rupees", 2.0)),
        db_path=db_path,
        server=server,
        reporting_issues=[ReportingIssue(
            utility=str(issue["utility"]),
            since=date.fromisoformat(str(issue["since"])),
            through=date.fromisoformat(str(issue["through"])) if issue.get("through") else None,
        ) for issue in raw.get("reporting_issue", [])],
    )


def reporting_issues_for(server: str, username: str) -> list[ReportingIssue]:
    """Use local incident annotations only for their configured account."""
    path = Path("config.toml")
    if not path.exists():
        path = Path(__file__).resolve().parent.parent / "config.toml"
    if not path.exists():
        return []
    cfg = load_config(path)
    if cfg.server and cfg.server.base_url.rstrip("/").casefold() == server.rstrip("/").casefold() and cfg.server.username.casefold() == username.casefold():
        return cfg.reporting_issues
    return []
