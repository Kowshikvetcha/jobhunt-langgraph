# 06 — Models, judges and cost: caching, budgets, retries

## The problem

LLM calls are slow, cost money and occasionally fail. A pipeline that runs
every day must:

- never pay twice for the same question;
- stop at a spending limit without losing work;
- retry what's worth retrying;
- let you switch models without touching graph code.

## The concepts

### 1. Model roles keep the graph model-agnostic

Nodes ask for a **role**: `services.models.achat("fast")` or `achat("judge")`
([ADR-003](../decisions/ADR-003-model-roles.md)). `config/models.toml` maps
each role to a `provider:model` string. Triage uses two:

| Role | Used for | Default | Why |
|---|---|---|---|
| `fast` | fit assessment, every job that passes the rules | `openai:gpt-6-luna` | many calls, extraction task |
| `judge` | second opinion, borderline jobs only | `openai:gpt-6.2-sol` | few calls, needs careful reading |

To use a judge from a different provider family, set `[roles.judge] model =
"anthropic:..."` in `data/models.toml` and install that LangChain package.
Different families make different mistakes, which is what a second opinion is
for.

### 2. `CachePolicy`: never pay twice

```python
builder.add_node("assess_fit", assess_fit,
                 cache_policy=CachePolicy(key_func=fit_cache_key, ttl=30 * DAY), ...)
graph = build().compile(cache=SqliteCache(path="state/llm_cache.db"))
```

- LangGraph computes `key_func(node_input)`. On a hit, **the node does not
  run**: its stored update is replayed into the state, so the model isn't
  called at all.
- The key holds everything that changes the answer: job id, title, company,
  location, a hash of the JD, a hash of your (masked) profile, the model name
  and `PROMPT_VERSION`. Nothing else goes in.
- `SqliteCache` persists across runs, so a re-run, or a run after a crash,
  reuses yesterday's answers.

Measured: `jobhunt triage --retriage` re-checked all 19,383 jobs in 20 s for
**$0.0000**, with identical verdicts
([ADR-015](../decisions/ADR-015-llm-cache.md)).

Two rules make caching safe:

- **Cached nodes must be pure.** `assess_fit` and `judge` only read, call the
  model and return. On a cache hit the body never runs, so a database write
  inside it would be skipped. The writes happen in `review` and `finish`.
- **Failures must not be cached.** See the next section.

### 3. The budget: raise, don't return

In M0 the budget stop was *returned* as data (`{"error": ...}`). In a cached
node that would be a bug: the "budget exhausted" result would be cached and
replayed tomorrow, so the job would never get assessed. So `assess_fit` lets
`BudgetExceeded` **raise**. Exceptions are never cached, and the error handler
records the job as `pending / budget_exhausted`. Tomorrow it is asked again.
`scripts/spikes/cache_policy_send.py` proves both halves.

The cap is checked *before* each call, so with 8 calls in flight the day can
overshoot by at most 8 calls' worth (~$0.05 for judges).

### 4. Retries: the SDK's or the graph's, not both

The OpenAI SDK already retries 429 and 5xx (`max_retries` in `models.toml`),
and it reads the provider's `Retry-After` header. Retrying those again with a
LangGraph `RetryPolicy` would multiply attempts (3 × 3). So LLM nodes retry
only `NodeTimeoutError` (a hung call), and HTTP nodes keep the discover
policy (chapter 04). Pick one layer per failure kind.

### 5. Rate limits and concurrency

- `max_concurrency` (8 for triage) caps the tasks in flight.
- `requests_per_second` per role in `models.toml` is a client-side token
  bucket (`InMemoryRateLimiter`) shared by every call to that role.

Waiting for the token bucket counts toward the node's `TimeoutPolicy`, so the
LLM nodes allow 300 s.

### 6. Where the money goes, and the knobs

A full real run cost about $0.25: **judge ~$0.22, fit assessments ~$0.03.** The judge uses
the expensive model, its prompt is the longest (profile + JD + assessment),
and 22 of 36 jobs landed in the 45–69 borderline band. If cost matters more
than the second opinion, you can, in `data/preferences.toml` /
`data/models.toml`:

- narrow the band (`skip_below = 50`, `qualify_at = 65`);
- point the `judge` role at a cheaper model;
- set `judge_borderline = false` (borderline jobs come to you instead).

Two things keep daily cost low anyway:

- **Only new and pending jobs are triaged.** A second run on the same day was
  free: 0 jobs.
- **Prompt-prefix caching.** The profile comes first in every prompt and is
  identical across jobs, so providers that cache prompt prefixes (OpenAI does,
  automatically, above ~1,024 tokens) bill the repeated part at a lower rate.

## In this repo

| File | What to look at |
|---|---|
| [triage/graph.py](../../src/jobhunt/triage/graph.py) | `CachePolicy`, `LLM_RETRY` (timeouts only), `LLM_TIMEOUT` |
| [triage/nodes.py](../../src/jobhunt/triage/nodes.py) | `fit_cache_key`, `judge_cache_key`, `assess_failed` (budget → pending) |
| [core/budget.py](../../src/jobhunt/core/budget.py) | the daily cap, `atrack()` |
| [core/models.py](../../src/jobhunt/core/models.py) | roles, rate limiters |
| [scripts/spikes/cache_policy_send.py](../../scripts/spikes/cache_policy_send.py) | cache + Send + error handler behaviour, verified |
| [cli.py](../../src/jobhunt/cli.py) `triage` | compiling with `SqliteCache` |

## Gotchas we hit

- **`get_graph()` calls your cache key function.** Drawing a diagram (and
  Studio) dry-runs the graph with placeholder input. `fit_cache_key` did
  `task["job_id"]` and crashed with `KeyError`. Key functions must tolerate
  missing fields (`task.get(...)`).
- **`SqliteCache` has no `close()`.** On Windows its file stays locked until
  the object is garbage-collected, and a temp folder holding it can't be
  deleted. The CLI keeps one per process; the spike ignores the cleanup error.
- **A changed prompt is a different question.** `PROMPT_VERSION` is in the
  cache key *and* in the verdict stamp. Bumping it re-asks the model (cost)
  and re-checks every job.
- **The judge leans towards "apply".** It recommended qualified for 12 of 21
  borderline jobs on the first run. That's acceptable here, because every
  submit needs your approval (M3). It is still a calibration question for M10's
  evaluations.

## Try it

```powershell
uv run jobhunt budget                          # spend today, per role and model
uv run jobhunt triage --retriage               # everything again, from the cache: $0
uv run python scripts/spikes/cache_policy_send.py
uv run pytest tests/test_triage_graph.py -k "cache or budget" -v
```

Experiments:
1. Set `daily_usd_cap = 0.01` in `data/preferences.toml` (`[budget]`), rename
   `state/llm_cache.db`, and run `jobhunt triage --retriage`. Jobs go
   `pending / budget_exhausted`. Restore the cap and the cache file, and run
   again: the pending jobs are answered from the cache, for $0.
2. Point `[roles.judge]` at `fast`'s model in `data/models.toml`, run
   `jobhunt eval-triage`, and compare accuracy and `jobhunt budget`.
