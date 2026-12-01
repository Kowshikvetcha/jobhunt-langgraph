# Decision records (ADRs)

Each file records one decision: the context, the options, what was chosen and
what it costs. They are written in the milestone where the decision is first
used. Template: [ADR-000](ADR-000-template.md).

| ADR | Decision | Milestone |
|---|---|---|
| [001](ADR-001-graph-api.md) | LangGraph **Graph API** (`StateGraph`), not the Functional API | M0 |
| [002](ADR-002-hybrid-workflow.md) | **Hybrid workflow**: deterministic graph + LLM nodes + one agent; no multi-agent supervisor | M0 |
| [003](ADR-003-model-roles.md) | **Model roles** (`fast`/`smart`/`judge`/`embeddings`) via `init_chat_model`; OpenAI by default | M0 |
| [004](ADR-004-own-environment.md) | **uv + project-owned Python + project-owned env vars** | M0 |
| [005](ADR-005-async-first.md) | **Async-first** nodes; browser work never inside `langgraph dev` | M0 |
| [006](ADR-006-personal-data.md) | **Public repo, private data**: gitignored `data/`, overrides, PII pre-commit guard | M0 |
| [007](ADR-007-tracing.md) | **LangSmith tracing only through an anonymizer** | M0 |
| [008](ADR-008-llm-budget.md) | **Daily LLM budget with a hard stop** | M0 |
| [009](ADR-009-sqlite.md) | **SQLite** for all local state; domain DB separate from checkpoints | M0 |
| [010](ADR-010-http-client.md) | **httpx** async client: per-host throttle, compressed response cache, **no retries of its own** | M1 |
| [011](ADR-011-postings-out-of-state.md) | **Postings go straight to the DB** in the map step; state carries counts; JD text in its own table | M1 |
| [012](ADR-012-fan-out-failures.md) | **Fan-out failures**: expected → data, transient → `RetryPolicy`, rest → `error_handler` | M1 |
| [013](ADR-013-board-registry.md) | **Board registry**: curated file + discovered boards in the DB, verified by ≥ 1 posting | M1 |
| [014](ADR-014-rules-first-llm-facts.md) | **Triage funnel**: rules first; the LLM extracts facts, code decides; judge only for borderline | M2 |
| [015](ADR-015-llm-cache.md) | **LLM cache** via `CachePolicy` + `SqliteCache`; pure LLM nodes; failures raised, never cached | M2 |
| [016](ADR-016-profile-minimisation.md) | **The LLM sees a minimised, masked profile** (`data/profile.md`) | M2 |
| [017](ADR-017-home-country-gates.md) | **Configurable home country** for the gates; personal tuning in `data/preferences.toml` | M2 |
| [018](ADR-018-thread-per-attempt.md) | **One top-level thread per application attempt**, `durability="sync"`, history read-only | M3 |
| [019](ADR-019-applications-table-leases.md) | **`applications` table mirrors each thread**; leases stop two processes advancing one thread | M3 |
| [020](ADR-020-approval-binding.md) | **Approval bound to a packet hash**; mode fixed in state; validated human answers | M3 |
| [021](ADR-021-answer-bank-store.md) | **Answer bank in the Store**, searched by meaning behind a compatibility guard; exact only for sensitive questions | M4 |
| [022](ADR-022-facts-and-sensitive-answers.md) | **Facts file first**; legal, salary and self-identification never answered by an LLM; strict option fitting | M4 |
| [023](ADR-023-answers-subgraph.md) | **Answers as a subgraph** of the application thread; one batched pause after the fan-in | M4 |
| [024](ADR-024-tailor-evaluator-optimizer.md) | **Tailoring as evaluator-optimizer**: cited drafts, rules then judge, bounded loop, failing items revert to your wording | M5 |
| [025](ADR-025-pdf-and-artifacts.md) | **PDFs from a separate headless Chrome** (Playwright); content-addressed artifacts; the file's hash in the approval | M5 |
| [026](ADR-026-subgraph-called-from-node.md) | **Tailor subgraph called from a node** with explicit state mapping | M5 |
| [027](ADR-027-reversible-masking.md) | **Reversible masking** (numbered placeholders) for text an LLM rewrites; résumé header never sent | M5 |
| [028](ADR-028-browser-layer.md) | **Form browser** as an injected provider: launch by default, CDP attach for logged-in sites, one cross-process lock, failure snapshots | M6a |
| [029](ADR-029-greenhouse-dry-run-fill.md) | **Greenhouse dry-run fill**: approved answers only, everything read back (fail closed), unplanned required fields reported, the form as read back in the packet | M6a |
| [030](ADR-030-live-submit-protocol.md) | **Live submit at most once**: write-ahead attempts, a partial unique index, gates before the claim, a refill that must match, unknowns resolved by you | M6b |
| [031](ADR-031-gmail-security-codes.md) | **Gmail security codes**: a configured token, anchored extraction, company check, errors propagate | M6b |
| [032](ADR-032-portal-forms-read-from-the-page.md) | **Other ATS forms read from the page** by code: field keys, labels in the accessible-name order and the field's own block, same-site only | M6c |
| [033](ADR-033-form-agent-constrained-reader.md) | **The form agent reads, never fills**: read-only tools, snippet ids instead of text, every claim checked, call limits | M6c |
| [034](ADR-034-handoff-to-you.md) | **Hand-off to you** for forms nothing here should fill; your "applied" recorded as a confirmed attempt | M6c |
| [035](ADR-035-naukri-scan-in-the-browser.md) | **Naukri searched in your logged-in Chrome** as a site source in discover: its own node, an idle timeout with heartbeats, a posting saved only with its full description | M7 |
| [036](ADR-036-naukri-apply-after-approval.md) | **Naukri: approval before the Apply click**; the drawer answered only from your approved answers, rules and saved answers; any other question closes it before its Save (checked live: nothing sent) and comes back to you | M7 |
| [037](ADR-037-tracker-rules-batched-llm-code-match.md) | **The tracker**: rules screen the mail, an LLM sorts what is left in checked batches (ids, a quote from that email, re-asked alone), code matches it to your application; progress moves forward only | M8 |
| [038](ADR-038-mail-privacy.md) | **Mail privacy**: metadata first (ignored mail never downloaded), masked and trimmed excerpts to the model, no body stored or in graph state | M8 |
| [039](ADR-039-daily-runner.md) | **The daily run** is plain Python that calls the graphs step by step (discover, triage, continue, apply within caps, queued decisions, tracker): a time limit and a record per step, one run at a time, never submits; a Windows task and toast | M9 |
| [040](ADR-040-web-console.md) | **A local web console** over the same driver: background resumes, decisions queued when the run holds the lease (never a live approval), 127.0.0.1 + Host check + form token + escaping | M9 |
| [041](ADR-041-evaluations.md) | **Evaluations**: fictional labelled suites, targets that call the production code, code evaluators, LangSmith's `aevaluate` local by default (no network) and uploaded with `--langsmith`; every run saved and compared | M10 |
| [042](ADR-042-gmail-login.md) | **Gmail access**: jobhunt's own OAuth client and a `gmail.readonly` token from `jobhunt gmail-login` (installed-app flow), not another app's token | after M10 |
| [043](ADR-043-forms-in-your-chrome.md) | **Forms in your automation Chrome**: attach mode as your setting (a persistent, real profile; the throwaway one drew a security code on every Greenhouse submit), Chrome started on demand; no stealth tricks | after M10 |
| [044](ADR-044-console-redesign.md) | **The console redesigned**: an "applied vs not" dashboard and a not-applied list, one local stylesheet and script (no CDN, no build), SVG charts from a view model, a Content-Security-Policy with no inline code | after M10 |
