"""Tests for the core layer: env isolation, layered settings, model roles, DB, budget."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.db import connect, migrate
from jobhunt.core.env import activate_project_env
from jobhunt.core.models import ModelRegistry, Price, UnknownRole, parse_models_config
from jobhunt.core.settings import deep_merge, load_settings
from tests.fakes import fake_model, usage


# ---------------- environment isolation ----------------
def test_env_keeps_project_values_and_drops_inherited(tmp_path: Path):
    (tmp_path / ".env").write_text("OPENAI_API_KEY=from-project\nJOBHUNT_TRACING=false\n")
    environ = {
        "OPENAI_API_KEY": "from-system",
        "ANTHROPIC_BASE_URL": "http://system-proxy",
        "LANGSMITH_TRACING": "true",
        "PATH": "/usr/bin",
        "JOBHUNT_HOME": str(tmp_path),
    }
    report = activate_project_env(tmp_path, environ=environ)

    assert environ["OPENAI_API_KEY"] == "from-project"
    assert "ANTHROPIC_BASE_URL" not in environ  # inherited, not in .env -> removed
    assert "LANGSMITH_TRACING" not in environ  # can't bypass the anonymizer
    assert environ["PATH"] == "/usr/bin"  # unrelated vars untouched
    assert environ["JOBHUNT_HOME"] == str(tmp_path)
    assert report.removed_inherited == ["ANTHROPIC_BASE_URL", "LANGSMITH_TRACING"]
    assert report.loaded == ["JOBHUNT_TRACING", "OPENAI_API_KEY"]


# ---------------- layered settings ----------------
def test_deep_merge_merges_tables_and_replaces_values():
    base = {"budget": {"daily_usd_cap": 2.0}, "caps": {"portal_per_day": 10, "naukri_per_day": 5}}
    over = {"caps": {"naukri_per_day": 2}}
    assert deep_merge(base, over) == {
        "budget": {"daily_usd_cap": 2.0},
        "caps": {"portal_per_day": 10, "naukri_per_day": 2},
    }


def test_private_preferences_override_public_defaults(home: Path):
    (home / "data" / "preferences.toml").write_text("[budget]\ndaily_usd_cap = 0.5\n")
    (home / "data" / "models.toml").write_text(
        '[roles.fast]\nmodel = "anthropic:claude-haiku-5-5"\n'
    )
    s = load_settings(home)
    assert s.budget.daily_usd_cap == 0.5
    assert s.caps.portal_per_day == 10  # untouched default
    roles = parse_models_config(s.models_raw)
    assert roles["fast"].model == "anthropic:claude-haiku-5-5"
    assert roles["fast"].price.input == 0.10  # price kept from the public file


# ---------------- model registry ----------------
def test_public_models_config_defines_all_roles(home: Path):
    roles = parse_models_config(load_settings(home).models_raw)
    assert {"fast", "smart", "judge", "embeddings"} <= set(roles)
    for cfg in roles.values():
        assert ":" in cfg.model, "models must be 'provider:model' strings"


def test_registry_returns_injected_model_and_rejects_unknown_role(home: Path):
    fake = fake_model("hi")
    reg = ModelRegistry(
        parse_models_config(load_settings(home).models_raw), overrides={"fast": fake}
    )
    assert reg.chat("fast") is fake
    with pytest.raises(UnknownRole):
        reg.chat("nonexistent")


def test_price_cost():
    assert Price(input=2.0, output=10.0).cost(1_000_000, 100_000) == pytest.approx(3.0)


# ---------------- domain DB ----------------
def test_migrations_are_idempotent(tmp_path: Path):
    conn = connect(tmp_path / "x.db")
    v1 = migrate(conn)
    v2 = migrate(conn)
    assert v1 == v2 >= 1
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


# ---------------- budget ----------------
async def test_budget_records_usage_from_callbacks(make_services):
    services = make_services(
        fast=fake_model(
            AIMessage("ok", usage_metadata=usage(1000, 200), response_metadata={"model_name": "m"})
        )
    )
    async with services.budget.atrack("fast"):
        await services.models.chat("fast").ainvoke("hello")

    rows = services.budget.by_role_today()
    assert len(rows) == 1
    assert rows[0]["input_tokens"] == 1000 and rows[0]["output_tokens"] == 200
    # fast price in config/models.toml: $0.10 in / $0.50 out per 1M tokens
    assert services.budget.spent_today() == pytest.approx((1000 * 0.10 + 200 * 0.50) / 1e6)


async def test_budget_hard_stop(make_services):
    msg = AIMessage(
        "ok", usage_metadata=usage(10_000_000, 0), response_metadata={"model_name": "m"}
    )
    services = make_services(cap=0.5, fast=fake_model(msg))
    async with services.budget.atrack("fast"):  # costs $1.00 > cap
        await services.models.chat("fast").ainvoke("hello")
    with pytest.raises(BudgetExceeded):
        async with services.budget.atrack("fast"):
            pass


def test_budget_is_per_day(make_services):
    day1 = make_services(cap=0.5, today=dt.date(2026, 1, 1))
    day1.budget._conn.execute(
        "INSERT INTO llm_usage(day, role, model, input_tokens, output_tokens, cost_usd)"
        " VALUES ('2026-01-01', 'fast', 'm', 1, 1, 9.9)"
    )
    assert day1.budget.remaining() == 0
    day1.budget._today = lambda: dt.date(2026, 1, 2)
    assert day1.budget.remaining() == 0.5
