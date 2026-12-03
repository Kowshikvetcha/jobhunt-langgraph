# jobhunt — a job-application pipeline built on LangGraph

`jobhunt` finds job postings on company career boards and Naukri, decides which
ones fit, tailors the résumé, answers the application form and fills it in a
real browser, sends it **only after a human approves it**, and follows the
replies in Gmail.

It is built on **[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)**
as a learning and portfolio project: mostly a deterministic *workflow*, with LLM
nodes where judgment helps, one tightly boxed *agent*, and a human wherever a
guess could cost something. Every LangGraph concept, library and design
decision is documented next to the code that uses it.

**Status: all ten milestones built** (M0–M10). See the [roadmap](docs/learn/00-roadmap.md).

## Highlights

- **Parallel discovery with errors as data** — ~115 boards and feeds fetched with LangGraph's `Send` fan-out (~19,000 postings in under 40 s); a failing board is a health record, never "no jobs".
- **Rules first, LLM facts, code verdicts** — free regex gates cut 19,383 postings to 36; a cheap model extracts requirements and evidence; code computes the verdict; a stronger judge sees only the borderline band. ~$0.25 a run, cached.
- **Threads that wait for you** — one checkpointed thread per application, paused with `interrupt()`, resumed days later from another process; approvals bound to a hash of exactly what you saw.
- **Long-term memory** — your answers in LangGraph's Store, searched by meaning, reused only when the numbers and countries match.
- **Evaluator–optimizer résumé tailoring** — the writer must cite your original bullets; code rules, then a judge, check every claim; what still fails goes back to your wording.
- **At-most-once submits** — write-ahead attempt rows, a partial unique index, the click recorded before it is made, a refill that must read back what you approved, and "did it go through?" instead of a retry.
- **An agent that only reads** — `create_agent` with read-only tools reads forms code cannot; it answers with field keys and text ids that code verifies, so a page that tries to instruct it gets nowhere.
- **Serving graphs** — a daily run that calls each graph with its own limits and never submits; a local web console over the same driver; Server-Sent Events from `astream`.
- **Measured** — three evaluation suites on LangSmith's evaluator API; the latest run: fit 8/8, answers 12/12 with no false answers, mail 14/14.

## Architecture

```mermaid
flowchart LR
    subgraph daily["daily run (jobhunt run, a Windows task)"]
        direction LR
        D["discover<br/>Send fan-out over boards,<br/>Naukri in your Chrome"] --> T["triage<br/>rules → LLM facts → code verdict<br/>→ judge (borderline)"]
        T --> A["application threads<br/>one per job, checkpointed"]
        A --> TR["tracker<br/>Gmail: rules → batched LLM sort<br/>→ code match"]
    end
    subgraph thread["one application thread"]
        direction LR
        L[load_job] --> TL["tailor (subgraph)<br/>rewrite → rules → judge"]
        L --> RF["read_form<br/>(+ read-only form agent)"] --> AN["answers (subgraph)<br/>facts → Store → LLM+judge"]
        TL --> FF["fill_form<br/>fill + read back"]
        AN --> FF
        FF --> AP{{"approve<br/>interrupt"}} --> S["submit<br/>at most once"]
    end
    A -.-> thread
    you(("you")) <--> C["console / CLI<br/>every pause, every decision"]
    C <--> thread
```

Graphs: `discover`, `triage`, `application` (with the `answers` and `tailor`
subgraphs and the form agent inside), `tracker`. They never call each other;
they share a SQLite domain database, and each application is its own thread in
the checkpointer. Details: [architecture](docs/architecture.md),
[generated graph diagrams](docs/graphs/), and a [code walkthrough](docs/walkthrough.md).

## A day with jobhunt

1. **09:30** — the daily run fetches every board and feed, reads Naukri in your logged-in Chrome, and triages what is new.
2. It starts the best-fitting applications within the day's caps (~10 portal + 5 Naukri). Each one tailors your résumé, reads the form (Greenhouse's API, or the page itself for Lever, Ashby, Workable…), answers what it can from your facts and past answers, fills the form in a headless browser and reads every field back. Then it **pauses**.
3. A notification says what waits for you. In the console you see each packet: the résumé changes and their sources, every answer and where it came from, a screenshot of the filled form. You answer the few questions it could not, approve or reject.
4. A live application is sent only when you tick "send it" and type the company name. Naukri's questions, which only appear after Apply, are answered only from what you approved or confirmed; anything else stops before it is sent.
5. Replies arrive: the tracker sorts them (confirmation, assessment, interview, offer, rejection), ties each to its application, and `jobhunt progress` shows where every job stands.

## By the numbers

| | |
|---|---|
| **~115 sources, 37 s** | a full parallel sweep (52 s before fixing database writes) |
| **19,383 → 1,455 → 36** | postings → past the title rules → past every rule, to the LLM (~$0.25 a full run) |
| **26 → 19 + 7** | a real application form: answered from facts and rules, asked in one pause |
| **15 / 15** | fields read back as approved on a live Greenhouse form (after two fixes the live run revealed) |
| **4 / 4** | real ATS forms read by code alone (the agent runs only where code can't name a field) |
| **9 / 9** | Naukri drawers closed before their Save that still offer "Apply" (closing sends nothing) |
| **100 %** | latest evaluation run: fit 8/8, answers 12/12 (0 false answers), mail 14/14, ~$0.02 |
| **6 / 6** | live applications on the first live day, each sent only after my approval and confirmed |
| **444 + 5** | offline tests (real headless Chrome against local copies of the forms, fake models) + live tests |

## Safety by design

- **A human approves every submit**, bound to a hash of the packet on screen; a scheduled run can prepare but never send (the permission lives in the run's context, not the thread).
- **At most once**: the click is recorded before it is made; a recorded click is never repeated; anything uncertain becomes a question to you.
- **Prompt injection**: the only agent has no tool that can type, navigate or submit, and every claim it makes is checked; mail and pages are data, never instructions.
- **No guessing**: rules answer only from confirmed facts; an LLM answer needs a judge's check and never covers legal, salary or self-identification questions.
- **Captchas are never solved or bypassed**: those applications are handed to you.

## Evaluations

```powershell
uv run jobhunt eval                      # fit, answers, mail: real model calls, ~$0.02, results kept locally
uv run jobhunt eval mail --batch 14      # all mail in one call: does batching hurt?
uv run jobhunt eval answers --repeat 3   # the same cases three times: consistency
uv run jobhunt eval --langsmith          # the same run as a LangSmith dataset + experiment (needs a key)
```

Three suites of fictional, labelled cases ([samples/](samples/)) run the
production code path through LangSmith's `aevaluate` with code evaluators:
verdict accuracy for triage, accuracy and the **false-answer rate** for
answer proposals, category and company accuracy for mail (including an email
that tries to instruct the model). Every run is saved and compared with the
previous one ([chapter 17](docs/learn/17-evaluating-llm-systems.md)).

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
uv run jobhunt run                       # the daily run: every step in order, never submits
uv run jobhunt console --open            # dashboard + every decision: http://127.0.0.1:8765
uv run jobhunt schedule                  # the Windows task that runs it daily (prints the command)
```

<details><summary>Every command</summary>

```powershell
uv run jobhunt hello                     # runs the first learning graph
uv run jobhunt discover                  # fetches every board and feed in parallel (M1)
uv run jobhunt discover --only site:naukri   # Naukri, in your automation Chrome ([naukri] enabled) (M7)
uv run jobhunt jobs --new                # postings first seen in the last run
uv run jobhunt boards                    # each board's last result and failure streak
uv run jobhunt triage                    # rules, then LLM fit, then a judge (M2)
uv run jobhunt jobs --status qualified   # best fit first
uv run jobhunt show <job id>             # why: requirements, evidence, judge
uv run jobhunt tailor <job id>           # a résumé for one job: every change + cost (M5)
uv run jobhunt apply --top 3             # one thread per job, each pauses for you (M3)
uv run jobhunt pending                   # what waits for your decision
uv run jobhunt review 1 --open           # the questions or packet behind #1 (--open: form screenshot)
uv run jobhunt answer 1                  # answer its open questions (saved to your bank) (M4)
uv run jobhunt approve 1                 # or: reject 1 --note "why"
uv run jobhunt apply <job id> --live     # a LIVE attempt (M6b); approve it with --submit
uv run jobhunt attempts                  # live submit attempts; `sent <#> confirmed|not_sent`
uv run jobhunt done 2 applied            # you applied by hand to a form nothing here fills (M6c)
uv run jobhunt gmail-login               # once: a read-only Gmail token (docs/gmail-setup.md)
uv run jobhunt track                     # replies about your applications, from Gmail (M8)
uv run jobhunt mail list --unmatched     # mail it could not tie to a job; `mail link <mail> <job>`
uv run jobhunt progress                  # where each job you applied to stands
uv run jobhunt eval                      # the evaluation suites (M10)
uv run jobhunt answers list              # your answer bank; --search "notice period"
uv run jobhunt answers import file.json  # seed it: {"question": "answer", ...}
uv run jobhunt history 1                 # its checkpoints (time travel, read-only)
uv run pytest                            # offline tests (fake models)
uv run pytest -m live                    # one real call per model role
uv run langgraph dev                     # LangGraph Studio for the graphs in langgraph.json
```

</details>

## Learn LangGraph with this repo

| Read | What you learn |
|---|---|
| [Code walkthrough](docs/walkthrough.md) | One job's journey through the code, function by function: start here |
| [Explaining the project](docs/interview-prep.md) | Pitch, numbers, stories and practice Q&A for explaining this project |
| [Knowledge vault](docs/vault/README.md) | An Obsidian vault linking every graph, module, table, setting, command, ADR, chapter and concept: open `docs/vault` as a vault |
| [00 Roadmap](docs/learn/00-roadmap.md) | Milestones and which concept each one teaches |
| [01 Mental model](docs/learn/01-langgraph-mental-model.md) | State, nodes, edges, super-steps, context, structured output |
| [02 Tooling](docs/learn/02-tooling.md) | uv, Studio, `langgraph dev`, LangSmith, diagrams, Windows notes |
| [03 Parallelism](docs/learn/03-parallelism.md) | `Send` fan-out, reducers, map-reduce, `max_concurrency`, input/output schemas |
| [04 Reliability](docs/learn/04-reliability.md) | `RetryPolicy`, `TimeoutPolicy`, node error handlers, errors as data, idempotent writes; idle timeouts and heartbeats for a long node |
| [05 LLM nodes](docs/learn/05-llm-nodes.md) | rules-first funnel, structured output as facts, code verdicts, a judge, prompt iteration with an eval set |
| [06 Models, judges, cost](docs/learn/06-models-judges-cost.md) | model roles, `CachePolicy` + `SqliteCache`, budget as an exception, retries vs SDK retries |
| [07 Checkpoints and threads](docs/learn/07-checkpoints-threads.md) | `AsyncSqliteSaver`, thread per attempt, durability, crash recovery, time travel |
| [08 Interrupts](docs/learn/08-interrupts.md) | `interrupt()` + `response_schema`, `Command(resume=)`, resuming from another process, leases |
| [09 The Store](docs/learn/09-store-memory.md) | long-term memory across threads, namespaces, an embedding index, why a similarity score is not enough |
| [10 Subgraphs](docs/learn/10-subgraphs.md) | a compiled graph as a node, input/output schemas, a pause inside a subgraph, one batched interrupt |
| [11 Workflow patterns](docs/learn/11-workflow-patterns.md) | the five patterns, evaluator-optimizer with cited drafts and rules before the judge, a subgraph called from a node, reversible masking |
| [12 Browser nodes](docs/learn/12-browser-nodes.md) | the browser as a dependency, side effects in their own node, launch vs CDP attach, fail-closed read-back, testing with `page.route` |
| [13 Side effects](docs/learn/13-side-effects.md) | at most once: write-ahead attempts, a partial unique index, permission in context vs mode in state, a human for the unknown; a click that may itself apply |
| [14 Agents](docs/learn/14-agents.md) | `create_agent`, tools with `ToolRuntime`, `ToolStrategy`, middleware, prompt injection, an agent that only reads |
| [15 Classification and streaming](docs/learn/15-classification-streaming.md) | rules before the model, several items per LLM call and checking the answers, `Send` over batches, stream modes, privacy for mail |
| [16 Serving graphs](docs/learn/16-serving-graphs.md) | a runner that calls graphs, leases and a queue between processes, resuming threads from a web request, SSE, your own server vs the Agent Server, a safe local console |
| [17 Evaluating LLM systems](docs/learn/17-evaluating-llm-systems.md) | labelled cases, targets that call production code, code evaluators vs LLM judges, summary metrics, LangSmith experiments offline and online, regressions |
| [Glossary](docs/learn/glossary.md) | Every LangGraph/LangChain term used here |
| [Decisions](docs/decisions/README.md) | Why each library and design choice was made (ADRs) |

Code comments marked `# LEARN:` explain why a LangGraph construct is used at that spot.

## Models

Nodes ask for a **role** (`fast`, `smart`, `judge`, `embeddings`), never a model
name. Roles map to `provider:model` strings in [config/models.toml](config/models.toml),
so switching to Claude, Gemini or a local Ollama model is a config change
([ADR-003](docs/decisions/ADR-003-model-roles.md)); `jobhunt eval` then shows
whether the switch made anything worse. A daily spend cap stops LLM calls when
reached ([ADR-008](docs/decisions/ADR-008-llm-budget.md)).

## Privacy

This repo is public; the person using it is not. Personal data lives only in
gitignored `data/`, `state/` and `.env`. A pre-commit hook rejects commits that
contain any value from `data/private_values.txt`, and LangSmith traces pass
through an anonymizer built from the same list. Text an LLM rewrites (your
résumé) is sent with numbered placeholders and restored locally; mail is read
metadata-first and sent masked; evaluation sets are fictional
([ADR-006](docs/decisions/ADR-006-personal-data.md), [ADR-007](docs/decisions/ADR-007-tracing.md),
[ADR-027](docs/decisions/ADR-027-reversible-masking.md), [ADR-038](docs/decisions/ADR-038-mail-privacy.md)).

## License

MIT
