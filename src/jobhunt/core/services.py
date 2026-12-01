"""Services: the long-lived dependencies graph nodes need (settings, models, budget).

LEARN: LangGraph separates three kinds of data a node can see:
  * state    — what the graph is working on; checkpointed; changes every step
  * context  — static per-run dependencies passed as `context=` to invoke();
               NOT checkpointed (docs: "Runtime context")
  * config   — thread_id, recursion_limit, callbacks; plumbing
`Services` lives in the context (see core/context.py). Tests inject fakes; the
CLI and LangGraph Studio fall back to `default_services()` built from config.
"""

from __future__ import annotations

import asyncio
import functools
from dataclasses import dataclass
from pathlib import Path

from jobhunt.core.applications import ApplicationStore
from jobhunt.core.attempts import AttemptStore
from jobhunt.core.browser import BrowserProvider
from jobhunt.core.budget import BudgetTracker
from jobhunt.core.db import open_domain_db
from jobhunt.core.env import EnvReport, activate_project_env
from jobhunt.core.gmail import GmailReader
from jobhunt.core.jobs import JobsRepo
from jobhunt.core.mail_store import MailStore
from jobhunt.core.models import ModelRegistry, parse_models_config
from jobhunt.core.settings import AppSettings, load_settings, project_root
from jobhunt.core.triage_store import TriageStore


@dataclass
class Services:
    settings: AppSettings
    models: ModelRegistry
    budget: BudgetTracker
    jobs: JobsRepo | None = None
    triage: TriageStore | None = None
    applications: ApplicationStore | None = None
    # The browser that fills forms (M6). Tests hand in a fixture browser.
    browser: BrowserProvider | None = None
    # Live submit attempts (M6b): own connection, synchronous=FULL.
    attempts: AttemptStore | None = None
    # Gmail (security codes after a submit; the tracker, M8). None without a token.
    gmail: GmailReader | None = None
    # The tracker's record: mail seen, runs, where each job stands (M8).
    mail: MailStore | None = None
    env: EnvReport | None = None


def gmail_token(settings: AppSettings) -> Path:
    """[gmail] token_path. A relative path is read from the project root, not
    from wherever the command started (the scheduled task starts elsewhere)."""
    p = Path(settings.gmail.token_path).expanduser()
    return p if p.is_absolute() else settings.paths.root / p


def build_services() -> Services:
    root = project_root()
    env = activate_project_env(root)  # must run before any provider client is created
    settings = load_settings(root)
    configs = parse_models_config(settings.models_raw)
    conn = open_domain_db(settings.paths.domain_db)
    budget = BudgetTracker(
        conn,
        daily_usd_cap=settings.budget.daily_usd_cap,
        prices={role: cfg.price for role, cfg in configs.items()},
    )
    # A second connection for job data: each repo serialises its own connection
    # with its own lock; WAL lets the two connections work side by side.
    jobs = JobsRepo(open_domain_db(settings.paths.domain_db))
    return Services(
        settings=settings,
        models=ModelRegistry(configs),
        budget=budget,
        jobs=jobs,
        triage=TriageStore(jobs),
        # its own connection, default synchronous=FULL (see core/applications.py)
        applications=ApplicationStore(open_domain_db(settings.paths.domain_db)),
        browser=BrowserProvider(
            settings.browser,
            settings.paths.browser_lock,
            chrome_command=settings.runner.chrome_command,
            chrome_wait_seconds=settings.runner.chrome_wait_seconds,
        ),
        attempts=AttemptStore(open_domain_db(settings.paths.domain_db)),
        gmail=GmailReader(gmail_token(settings)) if settings.gmail.token_path else None,
        mail=MailStore(open_domain_db(settings.paths.domain_db)),
        env=env,
    )


@functools.cache
def default_services() -> Services:
    return build_services()


async def adefault_services() -> Services:
    # Building services reads files and opens SQLite: do it off the event loop.
    return await asyncio.to_thread(default_services)
