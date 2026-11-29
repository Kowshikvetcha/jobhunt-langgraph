# 02 — Tooling: uv, LangGraph Studio, LangSmith, diagrams (and Windows notes)

## The problem

Before any real pipeline work we need: a reproducible Python environment that
belongs to this project only, a way to *see* graphs run step by step, traces of
every LLM call that don't leak personal data, and confidence that the pieces we
will rely on (async browser automation, SQLite vector search) actually work on
Windows.

## 1. uv and the project's own environment

[ADR-004](../decisions/ADR-004-own-environment.md).

- `uv sync` creates `.venv` from `pyproject.toml` + `uv.lock` (exact versions).
- `[tool.uv] python-preference = "only-managed"` means the venv is built on a
  CPython that **uv downloaded for this project**, not on any Python installed
  on the machine. `uv run jobhunt doctor` shows the interpreter path.
- Run everything through `uv run ...` so the project's venv is always used.
- `src/jobhunt/core/env.py` does the same for **environment variables**: at
  startup it loads `.env` and *removes* inherited provider/tracing variables
  (`OPENAI_*`, `ANTHROPIC_*`, `LANGSMITH_*`, ...) that `.env` doesn't set. On
  the development machine this removed a system-wide `ANTHROPIC_BASE_URL`,
  which would otherwise have silently redirected Claude calls.

## 2. `langgraph.json`, `langgraph dev` and Studio

Docs: [Run a local server](https://docs.langchain.com/oss/python/langgraph/local-server),
[Studio](https://docs.langchain.com/oss/python/langgraph/studio),
[Application structure](https://docs.langchain.com/oss/python/langgraph/application-structure).

```json
{
  "dependencies": ["."],
  "graphs": {
    "jd_summary": "./src/jobhunt/playground/jd_summary.py:graph",
    "loop_probe": "./src/jobhunt/playground/loop_probe.py:graph"
  },
  "env": ".env",
  "python_version": "3.12"
}
```

- `uv run langgraph dev` starts a local **Agent Server** on
  `http://127.0.0.1:2024` that serves every graph listed under `graphs`.
- **Studio** is a web UI (opened from the URL the command prints, on
  smith.langchain.com) that connects to that local server: you see the graph,
  start runs, watch each node's input/output, edit state, and later answer
  interrupts. It needs a (free) LangSmith account.
- The dev server brings **its own persistence**, so graphs exported for it are
  compiled *without* a checkpointer (`graph = build().compile()`).
- You can also call the server's HTTP API directly, which is how the M0 spike
  checked it: `POST /runs/wait {"assistant_id": "loop_probe", "input": {}}`.

## 3. LangSmith tracing — through an anonymizer

[ADR-007](../decisions/ADR-007-tracing.md). Docs:
[Observability](https://docs.langchain.com/oss/python/langgraph/observability),
[Prevent logging of sensitive data](https://docs.langchain.com/langsmith/mask-inputs-outputs).

A trace records every node and model call of a run: inputs, outputs, tokens,
latency. It is the best debugging tool for LLM apps — and it would upload your
resume and contact details. So:

- `LANGSMITH_TRACING` is **not** used (env isolation removes it). That variable
  turns on automatic tracing with a default client that does no masking.
- `JOBHUNT_TRACING=true` in `.env` makes `jobhunt.core.tracing.traced()` wrap a
  run in `tracing_v2_enabled(client=Client(anonymizer=...))`. The anonymizer
  replaces every value from `data/private_values.txt` (and any e-mail address)
  before anything is sent.
- Runs started from Studio are traced by the dev server itself, not through our
  wrapper — so use Studio with the synthetic data in `samples/`.

## 4. Graph diagrams

`uv run jobhunt diagrams` writes `docs/graphs/<name>.md` using
`graph.get_graph().draw_mermaid()`, which works offline. (`draw_mermaid_png()`
sends the graph to the public mermaid.ink service by default — avoided.) GitHub
renders the Mermaid blocks. Docs: [Visualize your graph](https://docs.langchain.com/oss/python/langgraph/graph-api-visualize).

## 5. Tests

Docs: [Test](https://docs.langchain.com/oss/python/langgraph/test).

- `uv run pytest` — offline, fake models, a throwaway project home per test
  (`tests/conftest.py`), so tests never touch your `data/` or `state/`.
- `uv run pytest -m live` — one real call per model role
  (`tests/test_live_models.py`). Run it after switching a provider.

## 6. The M0 spikes — what we verified on Windows

| Question | How we checked | Result |
|---|---|---|
| Can async Playwright attach over CDP to an already-running Chrome? | `scripts/spikes/win_playwright_cdp.py` starts a throwaway headless Chrome on port 9333 with its own profile, attaches, fills a form, reads it back | ✅ works (ProactorEventLoop) |
| Can a separate headless Chrome print PDFs? | same script, `page.pdf()` | ✅ works, using installed Chrome (`channel="chrome"`), nothing downloaded |
| Can the web console (FastAPI/uvicorn) drive Playwright in-process? | `scripts/spikes/win_uvicorn_playwright.py`: uvicorn without reload, a request launches a browser | ✅ works, loop is ProactorEventLoop |
| Which event loop does `langgraph dev` give nodes? | `loop_probe` graph called through the dev server API | ⚠️ **`_WindowsSelectorEventLoop`** |
| Does SQLite load the `sqlite-vec` extension in our Python? | `jobhunt doctor` | ✅ sqlite 3.50.4, vec 0.1.9 |
| Can an agent run inside a node without writing to the parent's checkpoints? | `tests/test_spike_agent_in_node.py` | ✅ with `create_agent(..., checkpointer=False)`; the default (None) inherits the parent's checkpointer |

**Why the event loop matters.** On Windows, starting a subprocess from asyncio
(which is how Playwright launches or connects to a browser driver) only works
on the *Proactor* loop. The dev server runs nodes on the *Selector* loop, so
**browser nodes cannot run inside `langgraph dev`**. Decision: graphs served to
Studio get a fake browser and dry-run context; real browser work runs from the
CLI, the runner, or the web console — all verified to use Proactor.

**Chrome 136+** ignores `--remote-debugging-port` on the *default* profile, so
the automation Chrome always needs its own `--user-data-dir`. `jobhunt doctor`
will check this from M6.

## Try it

```powershell
uv run jobhunt doctor
uv run langgraph dev            # open the printed Studio URL, run "jd_summary"
uv run python scripts/spikes/win_playwright_cdp.py
uv run python scripts/spikes/win_uvicorn_playwright.py
```
