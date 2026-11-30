# jobhunt — a job-application pipeline built on LangGraph

`jobhunt` finds job postings on company career boards and Naukri, scores how well
each one fits, tailors the resume, fills the application form in a real browser,
and tracks replies from Gmail. Every submit **waits for a human's approval**.

It is built on **[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)**
as a *learning project*: each LangGraph concept, library and design decision is
documented next to the code that uses it.

> **Status: Milestone 9 (daily run + web console).** Discover fetches every configured
> ATS board and remote feed in parallel (~115 sources, ~19,000 postings in under
> 40 s). Triage narrows them with rules, then an LLM fit assessment and a judge
> for borderline cases (~$0.25 a full run; re-runs come from a cache). Each
> application is a checkpointed thread that pauses for your review and approval
> and resumes from any later command. It reads the posting's form and answers
> each question from your facts, your past answers (LangGraph's Store, searched
> by meaning) or a judge-checked LLM proposal, and asks you the rest in one
> pause (on a real 26-question form: 19 answered, 7 asked). In parallel it
> tailors your résumé: an LLM rewrites, code rules and a judge check every
> claim against your master résumé, and anything still unsupported goes back
> to your own wording (one round, $0.015, a one-page PDF on a real posting).
> Then it fills the real Greenhouse form in a headless browser, reads every
> field back and screenshots it, and your approval covers the form as read
> back (15 of 15 fields on a live posting). A live attempt is sent only when
> you approve it with `--submit` and type the company name: the form is filled
> again and must read back exactly what you approved, the click is recorded
> before it is made, an emailed security code is read from Gmail, and anything
> uncertain becomes a question to you, never a retry. Lever, Ashby, Workable and
> other ATS forms are read from the page itself, a read-only form agent helps
> only where code cannot name a field, and forms nothing here should fill are
> handed to you (M6c). Naukri is searched in your logged-in Chrome and applied
> to after your approval: its recruiter questions, shown only after Apply, are
> answered only from what you approved or confirmed; any other question closes
> the drawer before its Save (nothing is sent) and comes back to you (M7). The
> tracker reads your Gmail: rules ignore what is not about an application
> (unread), an LLM sorts the rest in checked batches (masked excerpts), code
> ties each mail to your application, and `jobhunt progress` shows where every
> job stands (M8). A daily run (`jobhunt run`, a Windows scheduled task) calls
> every graph in order within the day's caps, never submits, and says what
> waits for you; a local web console answers every pause in the browser (M9).
> See the [roadmap](docs/learn/00-roadmap.md).

## How it works

A **hybrid** design: a deterministic LangGraph *workflow* runs the pipeline, LLM
nodes are used where judgment helps, and a tool-calling *agent* is used only for
unfamiliar application forms. Where the old system would have had to guess, the
graph pauses with `interrupt()` and asks you.

```mermaid
flowchart LR
    D[discover<br/>fan-out over boards] --> T[triage<br/>rules + LLM fit + judge]
    T --> A1[application thread<br/>one per job]
    A1 --> TL[tailor<br/>rewrite, rules + judge check, PDF]
    A1 --> AN[answers<br/>answer bank + ask you]
    TL --> P[fill form<br/>dry run: fill, read back]
    AN --> P
    P --> AP{{approve?<br/>interrupt}}
    AP -->|yes| S[submit + confirm]
    S --> TR[tracker<br/>Gmail classify]
```

Details: [docs/architecture.md](docs/architecture.md).

## Quick start (Windows, PowerShell)

The project runs on its **own** uv-managed Python in `.venv`, never a system
Python, and reads only its own `.env` ([ADR-004](docs/decisions/ADR-004-own-environment.md)).

```powershell
uv sync                                  # creates .venv on uv-managed CPython 3.12
uv run jobhunt init                      # creates data/, state/, .env and the data/ templates
#   then: put OPENAI_API_KEY in .env, list your private values in data/private_values.txt,
#   the job boards you follow in data/boards.json, your experience in data/profile.md,
#   your gate settings in data/preferences.toml ([triage.gates], see config/settings.toml)
#   your confirmed answers in data/facts.toml (see samples/facts.example.toml)
#   and your master résumé in data/resume_source.md (see samples/resume.example.md)
uv run pre-commit install                # blocks personal data from commits
uv run jobhunt doctor                    # checks Python, .env, models, storage, boards, privacy
uv run jobhunt hello                     # runs the first learning graph
uv run jobhunt discover                  # fetches every board and feed in parallel (M1)
uv run jobhunt jobs --new                # postings first seen in the last run
uv run jobhunt boards                    # each board's last result and failure streak
uv run jobhunt triage                    # rules, then LLM fit, then a judge (M2)
uv run jobhunt jobs --status qualified   # best fit first
uv run jobhunt show <job id>             # why: requirements, evidence, judge
uv run jobhunt eval-triage               # labelled sample set (~$0.01)
uv run jobhunt tailor <job id>           # a résumé for one job: every change + cost (M5)
uv run jobhunt apply --top 3             # one thread per job, each pauses for you (M3)
uv run jobhunt pending                   # what waits for your decision
uv run jobhunt review 1 --open           # the questions or packet behind #1 (--open: form screenshot)
uv run jobhunt answer 1                  # answer its open questions (saved to your bank) (M4)
uv run jobhunt approve 1                 # or: reject 1 --note "why"
uv run jobhunt apply <job id> --live     # a LIVE attempt (M6b); approve it with --submit
uv run jobhunt attempts                  # live submit attempts; `sent <#> confirmed|not_sent`
uv run jobhunt done 2 applied            # you applied by hand to a form nothing here fills (M6c)
uv run jobhunt discover --only site:naukri   # Naukri, in your automation Chrome ([naukri] enabled) (M7)
uv run jobhunt track                     # replies about your applications, from Gmail (M8)
uv run jobhunt mail list --unmatched     # mail it could not tie to a job; `mail link <mail> <job>`
uv run jobhunt progress                  # where each job you applied to stands
uv run jobhunt run                       # the daily run: every step in order, never submits (M9)
uv run jobhunt console --open            # the web console on http://127.0.0.1:8765
uv run jobhunt schedule                  # the Windows task that runs it daily (prints the command)
uv run jobhunt answers list              # your answer bank; --search "notice period"
uv run jobhunt answers import file.json  # seed it: {"question": "answer", ...}
uv run jobhunt history 1                 # its checkpoints (time travel, read-only)
uv run pytest                            # offline tests (fake models)
uv run pytest -m live                    # one real call per model role
uv run langgraph dev                     # LangGraph Studio for the graphs in langgraph.json
```

## Learn LangGraph with this repo

| Read | What you learn |
|---|---|
| [Code walkthrough](docs/walkthrough.md) | One job's journey through the code, function by function: start here |
| [Explaining the project](docs/interview-prep.md) | Pitch, numbers, three stories and practice Q&A for explaining this project |
| [00 Roadmap](docs/learn/00-roadmap.md) | Milestones and which concept each one teaches |
| [01 Mental model](docs/learn/01-langgraph-mental-model.md) | State, nodes, edges, super-steps, context, structured output |
| [02 Tooling](docs/learn/02-tooling.md) | uv, Studio, `langgraph dev`, LangSmith, diagrams, Windows notes |
| [03 Parallelism](docs/learn/03-parallelism.md) | `Send` fan-out, reducers, map-reduce, `max_concurrency`, input/output schemas |
| [04 Reliability](docs/learn/04-reliability.md) | `RetryPolicy`, `TimeoutPolicy`, node error handlers, errors as data, idempotent writes; idle timeouts and heartbeats for a long node (M7) |
| [05 LLM nodes](docs/learn/05-llm-nodes.md) | rules-first funnel, structured output as facts, code verdicts, a judge, prompt iteration with an eval set |
| [06 Models, judges, cost](docs/learn/06-models-judges-cost.md) | model roles, `CachePolicy` + `SqliteCache`, budget as an exception, retries vs SDK retries |
| [07 Checkpoints and threads](docs/learn/07-checkpoints-threads.md) | `AsyncSqliteSaver`, thread per attempt, durability, crash recovery, time travel |
| [08 Interrupts](docs/learn/08-interrupts.md) | `interrupt()` + `response_schema`, `Command(resume=)`, resuming from another process, leases |
| [09 The Store](docs/learn/09-store-memory.md) | long-term memory across threads, namespaces, an embedding index, why a similarity score is not enough |
| [10 Subgraphs](docs/learn/10-subgraphs.md) | a compiled graph as a node, input/output schemas, a pause inside a subgraph, one batched interrupt |
| [11 Workflow patterns](docs/learn/11-workflow-patterns.md) | the five patterns, evaluator-optimizer with cited drafts and rules before the judge, a subgraph called from a node, reversible masking |
| [12 Browser nodes](docs/learn/12-browser-nodes.md) | the browser as a dependency, side effects in their own node, launch vs CDP attach, fail-closed read-back, testing with `page.route` |
| [13 Side effects](docs/learn/13-side-effects.md) | at most once: write-ahead attempts, a partial unique index, permission in context vs mode in state, a human for the unknown; a click that may itself apply (Naukri, M7) |
| [14 Agents](docs/learn/14-agents.md) | `create_agent`, tools with `ToolRuntime`, `ToolStrategy`, middleware, prompt injection, an agent that only reads |
| [15 Classification and streaming](docs/learn/15-classification-streaming.md) | rules before the model, several items per LLM call and checking the answers, `Send` over batches, stream modes, privacy for mail |
| [16 Serving graphs](docs/learn/16-serving-graphs.md) | a runner that calls graphs, leases and a queue between processes, resuming threads from a web request, SSE, your own server vs the Agent Server, a safe local console |
| [Glossary](docs/learn/glossary.md) | Every LangGraph/LangChain term used here |
| [Decisions](docs/decisions/README.md) | Why each library and design choice was made (ADRs) |

Code comments marked `# LEARN:` explain why a LangGraph construct is used at that spot.

## Models

Nodes ask for a **role** (`fast`, `smart`, `judge`, `embeddings`), never a model
name. Roles map to `provider:model` strings in [config/models.toml](config/models.toml),
so switching to Claude, Gemini or a local Ollama model is a config change
([ADR-003](docs/decisions/ADR-003-model-roles.md)). A daily spend cap stops LLM
calls when reached ([ADR-008](docs/decisions/ADR-008-llm-budget.md)).

## Privacy

This repo is public; the person using it is not. Personal data lives only in
gitignored `data/`, `state/` and `.env`. A pre-commit hook rejects commits that
contain any value from `data/private_values.txt`, and LangSmith traces pass
through an anonymizer built from the same list. Text an LLM rewrites (your
résumé) is sent with numbered placeholders and restored locally
([ADR-027](docs/decisions/ADR-027-reversible-masking.md))
([ADR-006](docs/decisions/ADR-006-personal-data.md), [ADR-007](docs/decisions/ADR-007-tracing.md)).

## License

MIT
