---
type: moc
tags: [jobhunt/moc, jobhunt/adr]
source: docs/decisions/README.md
aliases: [ADR index, Decision records, ADRs]
---

# Decisions MOC

> **All 44 architecture decision records, grouped by theme. Each record states the context, the options, what was chosen and what it costs; it is written in the milestone where the decision is first used.**

Template for new records: `docs/decisions/ADR-000-template.md` (Status, Date, Milestone, Context, Options considered, Decision, Consequences, Links). Every vault ADR note reshapes that into: Status · Context · Decision · Alternatives considered · Consequences · Where in the code · Concepts · Related ADRs.

## Foundations
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-001-graph-api]] | LangGraph **Graph API** (`StateGraph`), not the Functional API | M0 |
| [[ADR-002-hybrid-workflow]] | Hybrid workflow: deterministic graph + LLM nodes + one agent; no multi-agent supervisor | M0 |
| [[ADR-003-model-roles]] | Model roles (`fast`/`smart`/`judge`/`embeddings`) via `init_chat_model` | M0 |
| [[ADR-004-own-environment]] | uv + project-owned Python + project-owned env vars | M0 |
| [[ADR-005-async-first]] | Async-first nodes; browser work never inside `langgraph dev` | M0 |
| [[ADR-006-personal-data]] | Public repo, private data: gitignored `data/`, overrides, PII pre-commit guard | M0 |
| [[ADR-007-tracing]] | LangSmith tracing only through an anonymizer | M0 |
| [[ADR-008-llm-budget]] | Daily LLM budget with a hard stop | M0 |
| [[ADR-009-sqlite]] | SQLite for all local state; domain DB separate from checkpoints | M0 |

## Discovery
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-010-http-client]] | httpx client: per-host throttle, compressed cache, no retries of its own | M1 |
| [[ADR-011-postings-out-of-state]] | Postings written in the map step; state carries counts; JD text in its own table | M1 |
| [[ADR-012-fan-out-failures]] | Expected → data, transient → `RetryPolicy`, rest → `error_handler` | M1 |
| [[ADR-013-board-registry]] | Curated boards in a file, discovered boards in the DB, verified by ≥ 1 posting | M1 |

## Triage and LLM nodes
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-014-rules-first-llm-facts]] | Rules first; the LLM extracts facts, code decides; judge only for borderline | M2 |
| [[ADR-015-llm-cache]] | `CachePolicy` + `SqliteCache`; pure LLM nodes; failures raised, never cached | M2 |
| [[ADR-016-profile-minimisation]] | The LLM sees a minimised, masked profile | M2 |
| [[ADR-017-home-country-gates]] | Configurable home country; personal tuning in preferences | M2 |

## Application threads
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-018-thread-per-attempt]] | One top-level thread per attempt, `durability="sync"`, history read-only | M3 |
| [[ADR-019-applications-table-leases]] | `applications` table mirrors each thread; leases | M3 |
| [[ADR-020-approval-binding]] | Approval bound to a packet hash; mode in state; validated answers | M3 |

## Answers
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-021-answer-bank-store]] | Answer bank in the Store, searched by meaning behind a compatibility guard | M4 |
| [[ADR-022-facts-and-sensitive-answers]] | Facts file first; legal, salary, self-ID never answered by an LLM | M4 |
| [[ADR-023-answers-subgraph]] | Answers as a subgraph; one batched pause after the fan-in | M4 |

## Tailoring
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-024-tailor-evaluator-optimizer]] | Evaluator-optimizer over cited drafts; failing items revert | M5 |
| [[ADR-025-pdf-and-artifacts]] | PDFs from a separate headless Chrome; content-addressed artifacts | M5 |
| [[ADR-026-subgraph-called-from-node]] | Tailor subgraph called from a node, explicit state mapping | M5 |
| [[ADR-027-reversible-masking]] | Numbered placeholders for text an LLM rewrites | M5 |

## Browser and submit
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-028-browser-layer]] | Injected browser provider: launch / attach, one lock, snapshots | M6a |
| [[ADR-029-greenhouse-dry-run-fill]] | Dry-run fill, everything read back, form in the packet | M6a |
| [[ADR-030-live-submit-protocol]] | Live submit at most once: write-ahead attempts, partial unique index, gates | M6b |
| [[ADR-031-gmail-security-codes]] | Gmail security codes: anchored extraction, company check, errors propagate | M6b |
| [[ADR-032-portal-forms-read-from-the-page]] | Other ATS forms read from the page by code | M6c |
| [[ADR-033-form-agent-constrained-reader]] | The form agent reads, never fills | M6c |
| [[ADR-034-handoff-to-you]] | Hand-off to you; your "applied" recorded as a confirmed attempt | M6c |
| [[ADR-043-forms-in-your-chrome]] | Forms in your automation Chrome (attach), started on demand; no stealth | after M10 |

## Naukri
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-035-naukri-scan-in-the-browser]] | Searched in your logged-in Chrome as a discover site source, idle timeout + heartbeats | M7 |
| [[ADR-036-naukri-apply-after-approval]] | Approval before Apply; drawer answered only from approved/rule/bank answers | M7 |

## Tracker and mail
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-037-tracker-rules-batched-llm-code-match]] | Rules screen, LLM sorts checked batches, code matches | M8 |
| [[ADR-038-mail-privacy]] | Metadata first, masked excerpts, no body stored | M8 |
| [[ADR-042-gmail-login]] | jobhunt's own `gmail.readonly` token via `jobhunt gmail-login` | after M10 |

## Serving
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-039-daily-runner]] | The daily run is plain Python calling graphs step by step; never submits | M9 |
| [[ADR-040-web-console]] | Local web console over the same driver; queued decisions; local-only safety | M9 |

## Evaluations
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-041-evaluations]] | Fictional suites, production targets, code evaluators, `aevaluate` local-first | M10 |

## Console
| ADR | Decision | Milestone |
|---|---|---|
| [[ADR-044-console-redesign]] | Dashboard console, own design system, SVG charts, strict CSP | after M10 |

## Threads through the decisions
- **"Never guess"**: [[ADR-002-hybrid-workflow]] → [[ADR-014-rules-first-llm-facts]] → [[ADR-022-facts-and-sensitive-answers]] → [[ADR-024-tailor-evaluator-optimizer]] → [[ADR-033-form-agent-constrained-reader]].
- **Privacy**: [[ADR-006-personal-data]] → [[ADR-007-tracing]] → [[ADR-016-profile-minimisation]] → [[ADR-027-reversible-masking]] → [[ADR-038-mail-privacy]].
- **Irreversible action**: [[ADR-020-approval-binding]] → [[ADR-029-greenhouse-dry-run-fill]] → [[ADR-030-live-submit-protocol]] → [[ADR-036-naukri-apply-after-approval]].
- **Refinements**: ADR-043 refines ADR-028; ADR-044 refines ADR-040.

## Related
- [[Home]]
- [[Learn MOC]]
- [[Safety model]]
- [[Privacy model]]
- [[Milestones and timeline]]
- [[Concepts MOC]]
