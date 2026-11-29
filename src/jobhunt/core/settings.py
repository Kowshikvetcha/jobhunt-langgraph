"""Settings: public defaults in config/, personal overrides in data/ (gitignored).

    config/settings.toml   neutral defaults (in git)
  + data/preferences.toml  your tuning (gitignored), merged on top
  = AppSettings            validated by pydantic

Same pattern for models: config/models.toml + data/models.toml.
See docs/decisions/ADR-006-personal-data.md.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


def project_root() -> Path:
    """Repo root. JOBHUNT_HOME overrides it (tests point it at a temp folder)."""
    if home := os.environ.get("JOBHUNT_HOME"):
        return Path(home).resolve()
    # src/jobhunt/core/settings.py -> parents[3] is the repo root
    return Path(__file__).resolve().parents[3]


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge `override` into a copy of `base` (tables merge, values replace)."""
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_layered_toml(public: Path, private: Path) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for path in (public, private):
        if path.exists():
            with path.open("rb") as fh:
                data = deep_merge(data, tomllib.load(fh))
    return data


class BudgetSettings(BaseModel):
    daily_usd_cap: float = Field(2.0, ge=0)


class CapsSettings(BaseModel):
    portal_per_day: int = Field(10, ge=0)
    naukri_per_day: int = Field(5, ge=0)


class TracingSettings(BaseModel):
    project: str = "jobhunt"


class HttpSettings(BaseModel):
    timeout_seconds: float = Field(30.0, gt=0)
    min_gap_seconds: float = Field(1.0, ge=0)
    host_gap_seconds: dict[str, float] = Field(default_factory=dict)
    user_agent: str = "jobhunt/0.1 (personal job-search tool)"


class DiscoverSettings(BaseModel):
    feeds: list[str] = Field(default_factory=lambda: ["remotive", "remoteok", "jobicy"])
    cache_hours: float = Field(6.0, ge=0)
    max_concurrency: int = Field(16, ge=1)
    max_probe: int = Field(25, ge=0)
    reject_retry_days: int = Field(30, ge=0)
    large_board_country: str = ""


class Paths(BaseModel):
    root: Path
    config: Path
    data: Path
    state: Path
    samples: Path

    @classmethod
    def from_root(cls, root: Path) -> Paths:
        return cls(
            root=root,
            config=root / "config",
            data=root / "data",
            state=root / "state",
            samples=root / "samples",
        )

    @property
    def domain_db(self) -> Path:
        return self.state / "jobhunt.db"

    @property
    def private_values(self) -> Path:
        return self.data / "private_values.txt"

    @property
    def http_cache_db(self) -> Path:
        return self.state / "http_cache.db"

    @property
    def boards_file(self) -> Path:
        return self.data / "boards.json"


class AppSettings(BaseModel):
    paths: Paths
    budget: BudgetSettings = BudgetSettings()
    caps: CapsSettings = CapsSettings()
    tracing: TracingSettings = TracingSettings()
    http: HttpSettings = HttpSettings()
    discover: DiscoverSettings = DiscoverSettings()
    tracing_enabled: bool = False  # from JOBHUNT_TRACING in .env
    models_raw: dict[str, Any] = Field(default_factory=dict, repr=False)


def load_settings(root: Path | None = None) -> AppSettings:
    """Read config/*.toml + data/*.toml overrides. Call activate_project_env() first."""
    root = root or project_root()
    paths = Paths.from_root(root)
    app = load_layered_toml(paths.config / "settings.toml", paths.data / "preferences.toml")
    models = load_layered_toml(paths.config / "models.toml", paths.data / "models.toml")
    tracing_on = os.environ.get("JOBHUNT_TRACING", "false").strip().lower() in {"1", "true", "yes"}
    return AppSettings(paths=paths, tracing_enabled=tracing_on, models_raw=models, **app)
