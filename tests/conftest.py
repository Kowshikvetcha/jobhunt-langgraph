"""Shared fixtures. Every test runs against a throwaway project home in tmp_path,
so tests never read your real data/ or .env and never write to state/."""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

import pytest

from jobhunt.core.applications import ApplicationStore
from jobhunt.core.attempts import AttemptStore
from jobhunt.core.budget import BudgetTracker
from jobhunt.core.db import open_domain_db
from jobhunt.core.jobs import JobsRepo
from jobhunt.core.mail_store import MailStore
from jobhunt.core.models import ModelRegistry, parse_models_config
from jobhunt.core.services import Services
from jobhunt.core.settings import load_settings
from jobhunt.core.triage_store import TriageStore
from tests.browser_fakes import need_chrome  # noqa: F401 - shared fixture

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fake project root with the real config/ and samples/, empty data/ and state/."""
    shutil.copytree(REPO / "config", tmp_path / "config")
    shutil.copytree(REPO / "samples", tmp_path / "samples")
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("JOBHUNT_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def make_services(home: Path):
    """Build Services with injected fake models: make_services(fast=..., judge=...)."""

    def _make(cap: float = 2.0, today: dt.date | None = None, **models) -> Services:
        settings = load_settings(home)
        configs = parse_models_config(settings.models_raw)
        conn = open_domain_db(":memory:")
        budget = BudgetTracker(
            conn,
            daily_usd_cap=cap,
            prices={role: cfg.price for role, cfg in configs.items()},
            today=(lambda: today) if today else dt.date.today,
        )
        jobs = JobsRepo(open_domain_db(home / "state" / "jobhunt.db"))
        return Services(
            settings=settings,
            models=ModelRegistry(configs, overrides=models),
            budget=budget,
            jobs=jobs,
            triage=TriageStore(jobs),
            applications=ApplicationStore(open_domain_db(home / "state" / "jobhunt.db")),
            attempts=AttemptStore(open_domain_db(home / "state" / "jobhunt.db")),
            mail=MailStore(open_domain_db(home / "state" / "jobhunt.db")),
        )

    return _make


@pytest.fixture
def jobs_repo(tmp_path: Path) -> JobsRepo:
    return JobsRepo(open_domain_db(tmp_path / "jobs.db"))
