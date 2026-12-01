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
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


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


class TriageGates(BaseModel):
    """Deterministic gates (ported from the old jh/rules.py). Lists of regex
    fragments are OR-ed; place lists are plain words. Empty usually means "off"."""

    title_include: list[str] = Field(
        default_factory=lambda: ["engineer", "developer", "scientist", "analyst"]
    )
    title_exclude: list[str] = Field(
        default_factory=lambda: [r"\bintern(ship)?\b", r"\btrainee\b", r"\bsales\b"]
    )
    title_leadership: list[str] = Field(
        default_factory=lambda: [r"\b(lead|principal|staff|manager|head|director)\b"]
    )
    max_years: int = Field(0, ge=0)  # your years of experience; 0 = no years gate
    remote_required: bool = False  # True: on-site/hybrid only inside onsite_ok_places
    home_names: list[str] = Field(default_factory=list)  # e.g. ["india"]; [] = no country gates
    home_places: list[str] = Field(default_factory=list)  # cities/regions of your country
    remote_words: list[str] = Field(
        default_factory=lambda: ["remote", "anywhere", "worldwide", "global"]
    )
    onsite_ok_places: list[str] = Field(default_factory=list)  # where on-site is fine
    foreign_place_patterns: list[str] = Field(default_factory=list)  # regex fragments
    workmode_default: Literal["presume_onsite", "escalate"] = "presume_onsite"
    staffing_patterns: list[str] = Field(default_factory=list)  # company-name regex fragments
    services_policy: Literal["allow", "skip", "needs_me"] = "allow"
    score_base: float = 3.0
    min_stack_score: float = 0.0  # skip below this keyword score (0 = off)
    weights: dict[str, float] = Field(default_factory=dict)
    negative_weights: dict[str, float] = Field(default_factory=dict)


class TriageLLM(BaseModel):
    enabled: bool = True
    qualify_at: int = Field(70, ge=0, le=100)  # fit score >= this: qualified
    skip_below: int = Field(45, ge=0, le=100)  # fit score < this: skipped; between: judge
    judge_borderline: bool = True
    max_jd_chars: int = Field(6000, ge=500)
    max_concurrency: int = Field(8, ge=1)
    cache_days: int = Field(30, ge=0)

    @model_validator(mode="after")
    def _band(self) -> TriageLLM:
        if self.skip_below > self.qualify_at:
            raise ValueError("triage.llm: skip_below must be <= qualify_at")
        return self


class TriageSettings(BaseModel):
    gates: TriageGates = TriageGates()
    llm: TriageLLM = TriageLLM()


class AnswersSettings(BaseModel):
    # A saved answer is reused for a new question only at or above this
    # similarity (cosine, 0..1), and only if both questions name the same
    # numbers and countries (answers/bank.py).
    bank_min_score: float = Field(0.85, ge=0, le=1)
    # Let an LLM propose answers from your profile for questions no rule or
    # saved answer covers (never for legal, salary or EEO questions).
    llm: bool = True


class TailorSettings(BaseModel):
    """Résumé tailoring (M5, ADR-024/025)."""

    # false: the deterministic reorder only (the old pipeline's behaviour), no LLM.
    llm: bool = True
    # Rewrite -> check rounds. Bullets still failing after the last round are
    # put back in your master wording (never sent unchecked).
    max_rounds: int = Field(2, ge=1, le=5)
    min_bullets_per_role: int = Field(2, ge=1)
    max_bullet_words: int = Field(45, ge=10)
    # How many of the job's keywords to rank (and to measure coverage with).
    keywords: int = Field(25, ge=5)
    # Write a PDF (headless browser). false: Markdown + HTML only.
    pdf: bool = True
    # Playwright browser channel for the PDF: "chrome" = your installed Google
    # Chrome (downloads nothing); "" = Playwright's own Chromium.
    browser_channel: str = "chrome"


class BrowserSettings(BaseModel):
    """The browser that fills application forms (M6, ADR-028)."""

    # "launch": a separate Chrome started for each form and closed after it
    #           (public ATS forms need no login; your own Chrome is never touched).
    # "attach": your logged-in automation Chrome over CDP. Naukri always
    #           attaches (it needs your session), whatever this says (M7).
    mode: Literal["launch", "attach"] = "launch"
    cdp_url: str = "http://127.0.0.1:9222"
    channel: str = "chrome"  # launch mode: "chrome" = installed Chrome; "" = Playwright's
    headless: bool = True  # launch mode only
    # Live submits in launch mode: a VISIBLE window by default (bot checks score
    # headless browsers worse, and you can watch the click). Dry runs use `headless`.
    submit_headless: bool = False
    # Wait this long for another process to finish with the browser, then give up.
    lock_timeout_seconds: float = Field(120.0, ge=0)
    navigation_timeout_seconds: float = Field(90.0, gt=0)
    # Failure snapshots (screenshot + HTML) older than this are deleted.
    snapshot_keep_days: int = Field(14, ge=1)


class SubmitSettings(BaseModel):
    """Live submission (M6b, ADR-030). Every submit also needs your approval."""

    # The master switch. false: an approved live application is NOT submitted
    # (outcome "submit_disabled"). Set it to true in data/preferences.toml.
    enabled: bool = False
    # Unresolved "did it go through?" attempts allowed before submitting stops.
    max_open_blockers: int = Field(2, ge=0)
    # Refuse to submit when Gmail cannot be read (a security code may be emailed).
    require_gmail: bool = True
    confirm_timeout_seconds: float = Field(45.0, gt=0)
    otp_timeout_seconds: float = Field(480.0, gt=0)
    # after an emailed code is entered, the form takes longer to finish
    after_code_timeout_seconds: float = Field(60.0, gt=0)
    # no confirmation page: look this long for the ATS's "thank you for
    # applying" mail (received after the click, naming the company); 0 = never
    receipt_timeout_seconds: float = Field(120.0, ge=0)
    otp_poll_seconds: float = Field(8.0, gt=0)
    # A 'started' attempt older than this never clicked (the click is recorded
    # first): it is closed as not_sent so the job can be tried again.
    stale_started_minutes: int = Field(30, ge=1)


class GmailSettings(BaseModel):
    # An authorized-user token file (gmail.readonly is enough). Empty: no Gmail.
    token_path: str = ""


class TrackerSettings(BaseModel):
    """The tracker (M8, ADR-037/038): replies about your applications, read from Gmail."""

    # The first run reads this many days back; later runs start where the last ended.
    lookback_days: int = Field(30, ge=1)
    # Messages read per run (the oldest first; the rest wait for the next run).
    max_messages: int = Field(300, ge=1)
    # An LLM sorts the job-related mail (role below); false: nothing is sorted,
    # job-related mail waits as "pending" for a run with the LLM on.
    llm: bool = True
    role: str = "fast"
    batch_size: int = Field(6, ge=1, le=20)  # emails per LLM call
    max_concurrency: int = Field(4, ge=1)  # LLM calls at the same time
    excerpt_chars: int = Field(1500, ge=200)  # of each body, after masking
    # Senders whose mail is about applications (ATS and job sites), in
    # addition to mail naming a company you applied to.
    ats_domains: list[str] = Field(default_factory=lambda: [
        "greenhouse.io", "greenhouse-mail.io", "lever.co", "ashbyhq.com", "workable.com",
        "workablemail.com", "smartrecruiters.com", "recruitee.com", "breezy.hr",
        "myworkday.com", "myworkdayjobs.com", "icims.com", "taleo.net", "successfactors.com",
        "avature.net", "jobvite.com", "naukri.com",
    ])  # fmt: skip
    # Subjects that are never about one of your applications (alerts, codes).
    ignore_subjects: list[str] = Field(default_factory=lambda: [
        r"security code", r"verification code", r"verify your (e-?mail|account)",
        r"one[- ]time password|\botp\b", r"job alert", r"jobs? (for|matching|recommended)",
        r"recommended jobs", r"new jobs", r"newsletter", r"webinar", r"password reset",
    ])  # fmt: skip


RunnerStep = Literal["discover", "triage", "continue", "apply", "requests", "track"]


class RunnerSettings(BaseModel):
    """The daily run, `jobhunt run` (M9, ADR-039)."""

    # In this order; leave one out to skip it.
    steps: list[RunnerStep] = Field(default_factory=lambda: [
        "discover", "triage", "continue", "apply", "requests", "track"])  # fmt: skip
    # Threads the run starts. "live": still sent only when YOU approve with
    # --submit (or the console's submit box); the run itself never submits.
    mode: Literal["dry_run", "live"] = "dry_run"
    # A step taking longer than this is stopped (minutes); the run goes on.
    step_minutes: dict[str, float] = Field(default_factory=lambda: {
        "discover": 45, "triage": 30, "continue": 30, "apply": 90, "requests": 30,
        "track": 15})  # fmt: skip
    toast: bool = True  # a Windows notification: problems, and decisions waiting for you
    # When Naukri is on and the automation Chrome is not running: this command
    # starts it (e.g. ["C:/Program Files/Google/Chrome/Application/chrome.exe",
    # "--remote-debugging-port=9222", "--user-data-dir=...", "about:blank"]).
    # Empty: Naukri is skipped for the day, with a problem saying why.
    chrome_command: list[str] = Field(default_factory=list)
    chrome_wait_seconds: float = Field(60.0, gt=0)


class ConsoleSettings(BaseModel):
    """The web console, `jobhunt console` (M9, ADR-040). Always on 127.0.0.1 only."""

    port: int = Field(8765, ge=1024, le=65535)


class FormAgentSettings(BaseModel):
    """The form agent (M6c, ADR-033): reads a form whose own labels do not explain it."""

    # false: such a form goes straight to you (apply by hand).
    enabled: bool = True
    role: str = "fast"  # model role from config/models.toml
    max_model_calls: int = Field(8, ge=2)
    max_tool_calls: int = Field(20, ge=1)


class NaukriSettings(BaseModel):
    """Naukri (M7, ADR-035/036): searched and applied to in your logged-in
    automation Chrome ([browser] cdp_url), whatever [browser] mode says."""

    # false: discover never opens Naukri, and Naukri jobs are handed to you.
    enabled: bool = False
    # Search pages: one per keyword x city ("data engineer" in "pune" ->
    # naukri.com/data-engineer-jobs-in-pune). search_urls, if set, replaces them.
    keywords: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)
    experience: int = Field(0, ge=0)  # Naukri's experience filter, in years; 0 = none
    search_urls: list[str] = Field(default_factory=list)
    # Postings older than this are not saved (also sent as Naukri's freshness filter).
    max_age_days: int = Field(3, ge=1)
    # Per run: search pages read (rotated daily so every page gets its turn),
    # and postings opened to read their full description.
    pages_per_run: int = Field(12, ge=1)
    max_new_per_run: int = Field(40, ge=0)
    # Random pauses in seconds [min, max]: people do not read 30 pages in 30
    # seconds, and neither should this.
    page_delay_seconds: tuple[float, float] = (4.0, 9.0)
    job_delay_seconds: tuple[float, float] = (2.0, 4.0)
    # The scan stops when no page has loaded for this long, or after this long in all.
    scan_idle_seconds: float = Field(180.0, gt=0)
    scan_max_minutes: float = Field(40.0, gt=0)
    # Applying: drawer questions handled before giving up, and how long to wait
    # for the next question or for "Applied to ...".
    drawer_max_steps: int = Field(12, ge=1)
    drawer_wait_seconds: float = Field(10.0, gt=0)

    @model_validator(mode="after")
    def _delays(self) -> NaukriSettings:
        for name in ("page_delay_seconds", "job_delay_seconds"):
            lo, hi = getattr(self, name)
            if not 0 <= lo <= hi:
                raise ValueError(f"naukri.{name}: need 0 <= min <= max")
        return self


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

    @property
    def profile(self) -> Path:
        return self.data / "profile.md"

    @property
    def llm_cache_db(self) -> Path:
        return self.state / "llm_cache.db"

    @property
    def checkpoints_db(self) -> Path:
        return self.state / "checkpoints.db"

    @property
    def store_db(self) -> Path:
        return self.state / "store.db"

    @property
    def facts(self) -> Path:
        return self.data / "facts.toml"

    @property
    def resume_source(self) -> Path:
        """Your master résumé: the ONLY source of facts for tailoring."""
        return self.data / "resume_source.md"

    @property
    def projects(self) -> Path:
        return self.data / "projects.json"

    @property
    def artifacts(self) -> Path:
        """Generated files: résumés (M5), filled-form screenshots and failure snapshots (M6)."""
        return self.state / "artifacts"

    @property
    def browser_lock(self) -> Path:
        return self.state / "browser.lock"

    @property
    def runner_lock(self) -> Path:
        """Held by `jobhunt run` for its whole duration (M9): one daily run at a time."""
        return self.state / "runner.lock"

    @property
    def run_status(self) -> Path:
        """The last daily run's outcome (M9): steps, problems, what waits for you."""
        return self.state / "run_status.json"

    @property
    def run_history(self) -> Path:
        return self.state / "run_history.jsonl"


class AppSettings(BaseModel):
    paths: Paths
    budget: BudgetSettings = BudgetSettings()
    caps: CapsSettings = CapsSettings()
    tracing: TracingSettings = TracingSettings()
    http: HttpSettings = HttpSettings()
    discover: DiscoverSettings = DiscoverSettings()
    triage: TriageSettings = TriageSettings()
    answers: AnswersSettings = AnswersSettings()
    tailor: TailorSettings = TailorSettings()
    browser: BrowserSettings = BrowserSettings()
    submit: SubmitSettings = SubmitSettings()
    gmail: GmailSettings = GmailSettings()
    form_agent: FormAgentSettings = FormAgentSettings()
    naukri: NaukriSettings = NaukriSettings()
    tracker: TrackerSettings = TrackerSettings()
    runner: RunnerSettings = RunnerSettings()
    console: ConsoleSettings = ConsoleSettings()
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
