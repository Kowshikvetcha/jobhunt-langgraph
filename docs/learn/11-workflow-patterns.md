# 11 — Workflow patterns: evaluator-optimizer, and a subgraph called from a node

## The problem

Every application should carry a résumé shaped for that job: the relevant work
first, the job's vocabulary where your experience really matches it. The old
pipeline did this with rules only — it reordered your bullets by keyword hits.
Safe, but weak: it could not shorten a bullet, merge two, or write a summary
for the role.

An LLM writes much better. It also does the one thing a résumé must never do:
it **invents**. Asked to tailor for a job that wants Kubernetes, a model will
happily add Kubernetes. It turns "helped build" into "led", 40% into 60%, one
team's work into "company-wide". A résumé with one invented claim is worse
than an untailored one: it falls apart in the first interview.

So the requirement is: let a model write, make every claim **checkable**,
**check** it, send what fails **back** to the writer, and **never ship** what
still fails at the end.

Official docs: [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents)
(the patterns), [Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs)
(the section on invoking a graph from a node).

```mermaid
flowchart LR
    S((START)) --> load_master
    load_master -- "LLM on" --> rewrite
    load_master -. "LLM off / no JD" .-> compose
    load_master -. "no master résumé" .-> E((END))
    rewrite -- "draft with citations" --> check
    rewrite -. "budget / unreadable" .-> compose
    check -- "findings, rounds left" --> rewrite
    check -- "passes, or no rounds left" --> compose
    compose --> render --> E
```

## The concepts

### 1. Five workflow patterns, and where each lives in this repo

The LangGraph docs name five workflow patterns (fixed code paths, LLMs inside
them) before they get to agents. This project now uses all five:

| Pattern | What it is | Here |
|---|---|---|
| **Prompt chaining** | Steps in a fixed order, each working on the last one's output | `tailor`: load → rewrite → check → compose → render; `jd_summary` (M0) |
| **Routing** | A step decides which branch runs next | triage's verdict routes; `route_after_load` here |
| **Parallelization** | Independent steps at the same time, joined after | discover's `Send` fan-out (M1); `tailor` ∥ `answers` in each application (M3) |
| **Orchestrator–worker** | One step splits work into tasks for workers, then collects | `answers`: one `resolve` task per form question (M4) |
| **Evaluator–optimizer** | One LLM produces, another grades; findings go back until it passes | **`tailor` (this chapter)**; the M0 toy in `jd_summary` |

The sixth thing in the docs — an **agent**, where the model chooses the next
step itself — appears exactly once, in M6c, for forms nothing else can fill
([ADR-002](../decisions/ADR-002-hybrid-workflow.md)).

### 2. Evaluator–optimizer, done so it can be trusted

The shape is simple: **writer → evaluator → (findings) → writer → … → done**.
What makes it trustworthy is five decisions around that loop
([ADR-024](../decisions/ADR-024-tailor-evaluator-optimizer.md)):

**a. Make the output checkable.** The writer (role `smart`) returns structured
output in which every bullet *cites* the master bullets it states:

```python
class DraftBullet(BaseModel):
    text: str
    sources: list[str]  # e.g. ["r1.b2", "r1.b4"]: ids of YOUR bullets, same role
```

Without citations, checking a bullet means comparing it with your whole
résumé. With them, it means comparing it with one or two lines.

**b. Evaluate in layers, cheapest first.** The `check` node runs rules in code,
and calls the judge (role `judge`) only when they all pass:

| Code checks (free, certain) | The judge checks (paid, semantic) |
|---|---|
| every role kept, 2+ bullets each, none longer than the limit | ownership inflated ("led" for "helped") |
| citations exist and belong to the **same role** | scope widened ("company-wide", "production") |
| no number the cited bullets lack | two facts merged into a claim neither makes |
| no tech term the cited bullets lack (a skill listed under Skills is **not** evidence for a role's bullet) | anything else a careful reader would call unsupported |
| no job keyword your résumé never uses | |
| no private placeholder its sources lack | |

A draft that breaks a rule never costs a judge call: the rules' findings go
straight back to the writer.

**c. Specific feedback, with the draft.** The second prompt carries the
writer's own previous draft and item-level findings:

```text
A CHECK FOUND THESE PROBLEMS. Return the whole draft again with every problem fixed ...
- r1.d2: states 60; its sources do not
```

**d. A bounded loop.** `round` counts rewrites; `max_rounds` (default 2) is
copied into state when the run starts, so a settings change cannot stretch a
run in progress. The routing function reads only state:

```python
def route_after_check(state):
    if state.get("stopped") or not state["problems"]:
        return "compose"
    return "rewrite" if state["round"] < state["max_rounds"] else "compose"
```

LangGraph's `recursion_limit` (chapter 01) is the backstop, not the plan.

**e. A terminal policy that fails closed.** What if round 2 still fails?
Shipping the best draft would ship an unchecked claim; throwing the whole
draft away would waste the parts that passed. `compose` does neither: every
**failing item goes back to your own wording** (the bullets it cited),
everything that passed stays. The judge is fail-closed too: an item it
returns no verdict for counts as failing, and an unreadable verdict fails
every item.

### 3. Rules where rules suffice

Only prose goes to the model: the summary and the experience bullets. The
rest stays deterministic, ported from the old pipeline (`tailor/select.py`):
the job's top keywords, which projects get a slot (only for a *specific* tag
match, at most two), the "Core stack for this role" line (skills you list
that the job names), and the **baseline** — your bullets reordered by keyword
hits. The baseline is also the fallback whenever no LLM runs: tailoring
switched off, no job description, or the daily budget reached. The packet
says which you got: `tailored`, `tailored_with_reverts` or `baseline`.

### 4. Masking you can undo

Triage masks private values with a fixed token (chapter 05,
[ADR-016](../decisions/ADR-016-profile-minimisation.md)). A rewrite needs them
back, so tailoring uses a **reversible** masker
([ADR-027](../decisions/ADR-027-reversible-masking.md)):

```python
m = Masker(patterns)           # values from data/private_values.txt
m.mask("Data Engineer — Acme Ltd")   # -> "Data Engineer — [private-1]"
m.unmask("... at [private-1]")       # -> "... at Acme Ltd"
```

The header (name, contacts) is never sent at all. Graph state holds only
masked text; `render` rebuilds the masker from the file and puts the values
back when it writes. And because placeholders are numbered, a rule can catch
a bullet that moved `[private-1]` (an employer) into another role.

### 5. A subgraph called from a node: explicit state mapping

Chapter 10 added the answers subgraph **as a node**, sharing keys with the
parent through input/output schemas. The tailor subgraph shares **no** keys
with the application: its state is drafts, findings and a round counter. So
the application's `tailor` node **calls** it and maps state both ways
([ADR-026](../decisions/ADR-026-subgraph-called-from-node.md)):

```python
# apply/nodes.py
async def tailor(state: ApplicationState) -> dict:
    out = await tailor_graph.ainvoke({"job_id": state["job_id"], "job": state["job"]})
    t = out["tailored"]
    return {"tailored": t, "events": [f"{utc_now()} tailor: {t['status']} ..."]}
```

What carries over without being passed: the run's **context** (services,
models, budget), the **checkpointer** (the child's steps are saved in the
parent's thread under the namespace `tailor:<task id>`) and tracing
callbacks. The spike `scripts/spikes/subgraph_in_node.py` confirmed all three
before the code relied on them, plus the one that matters for money: when the
parallel `answers` branch pauses and the thread resumes days later, the
finished tailor call is **not** run again.

| | Added as a node (ch. 10) | Called from a node (here) |
|---|---|---|
| State | shared keys, via input/output schemas | its own; the node maps in and out |
| Extra parent writes | none | the node can add its own (`events`) |
| Use when | the child naturally works on the parent's keys | different schemas, or you post-process the result |

### 6. Side effects last, and content-addressed

`render` is the only node that writes files, and it is safe to run twice:
the output folder is named by the tailored Markdown's own hash, so a retry
rewrites the same files. The PDF comes from a **separate headless Chrome**
launched through Playwright for the job and closed after it — never the
automation Chrome M6 drives ([ADR-025](../decisions/ADR-025-pdf-and-artifacts.md)).
The packet carries the PDF's SHA-256, so your approval (bound to the packet
hash, [ADR-020](../decisions/ADR-020-approval-binding.md)) is an approval of
that exact file; M6 will refuse to upload anything else.

### 7. A version for paused threads

The application graph changed again (the tailor node now calls a subgraph),
so `GRAPH_VERSION` is `application-v3`.

## What a real run looked like

The top qualified job on a copy of your state (a data-engineering role, fit
88), with your master résumé (2 roles, 10 bullets):

| | |
|---|---|
| rounds | **1** — the rules passed, the judge supported every item |
| model calls | 1 `smart` + 1 `judge`, **$0.0146** |
| summary | rewritten for the role, in plainer words than the master's own summary |
| bullets | 8 of 10 kept (2 dropped as less relevant), 5 rewritten, 3 in your wording |
| extras | a core-stack line (6 skills), one project added by tag |
| file | `Name_Company.pdf`, **one page** (normal layout) |

## In this repo

| File | What to look at |
|---|---|
| [tailor/graph.py](../../src/jobhunt/tailor/graph.py) | the loop: `check -> rewrite` is just a conditional edge pointing back |
| [tailor/nodes.py](../../src/jobhunt/tailor/nodes.py) | `load_master`, `rewrite`, `check` (rules then judge), `route_after_check`, `compose`, `render`, `file_stem` |
| [tailor/checks.py](../../src/jobhunt/tailor/checks.py) | `check_draft` (every rule), `repair` (revert failing items), `baseline_final` |
| [tailor/prompts.py](../../src/jobhunt/tailor/prompts.py) | `Draft` with citations, `FactCheck`, the writer's and the judge's rules |
| [tailor/select.py](../../src/jobhunt/tailor/select.py) | the ported rules: keywords, coverage, stack line, projects, baseline order |
| [tailor/resume.py](../../src/jobhunt/tailor/resume.py) | parsing the master résumé, ids, the masked view |
| [tailor/render.py](../../src/jobhunt/tailor/render.py) | Markdown → HTML → PDF, the one-page fit |
| [core/pii.py](../../src/jobhunt/core/pii.py) | `Masker` |
| [apply/nodes.py](../../src/jobhunt/apply/nodes.py) | `tailor`: the subgraph call and the state mapping |
| [tests/test_tailor_rules.py](../../tests/test_tailor_rules.py) | one test per rule, repair, masking, escaping |
| [tests/test_tailor_graph.py](../../tests/test_tailor_graph.py) | the loop with fake models; nothing private reaches a model; no re-run on resume; a real PDF |

## Gotchas we hit

- **`"40".rstrip("0")` is `"4"`.** The number rule normalised "4.0" to "4" by
  stripping zeros — from every number. Zeros are now stripped only after a
  decimal point; a test with "40%" caught it.
- **Whole words cut both ways.** "spark" does not match "PySpark", so a bullet
  saying "Spark" for a source saying "PySpark" is flagged. That is deliberate:
  the writer is told and uses your wording.
- **A listed skill is not evidence.** "Kafka" under Technical Skills does not
  let a role's bullet claim Kafka work; tech terms must be in the *cited*
  bullets. The summary is the exception: it may draw on the whole résumé.
- **xray found the called subgraph.** LangGraph inspects a node's function for
  compiled graphs it uses, so `get_graph(xray=1)` (and Studio) draw the tailor
  loop inside the application even though it is not added as a node.
- **PDFs are not byte-reproducible** (Chrome writes a creation date). The
  folder is named by the Markdown's hash; the packet carries the PDF's own.
- **Board slugs make poor file names.** Greenhouse companies arrive as
  `acme`; `file_stem` capitalises an all-lowercase name, keeps "YipitData".
- **Blocking I/O in async code.** `ruff`'s `ASYNC240` flagged
  `Path.write_bytes` in the async renderer; it now runs in `asyncio.to_thread`
  (chapter 02: `langgraph dev` reports blocking calls as errors).

## Try it

```powershell
uv run jobhunt tailor <job-id> --no-llm --no-pdf   # rules only: the baseline, free
uv run jobhunt tailor <job-id>                     # the loop; prints every change and the cost
uv run jobhunt apply <job-id>                      # inside an application thread...
uv run jobhunt review 1                            # ...the résumé changes in the approval packet
uv run python scripts/spikes/subgraph_in_node.py   # context, checkpoints, no re-run on resume
uv run jobhunt diagrams                            # docs/graphs/tailor.md, application_xray.md
uv run langgraph dev                               # the "tailor" graph in Studio
```

Experiments:
1. Set `max_rounds = 1` in `data/preferences.toml` under `[tailor]` and tailor
   a job whose description names a tool you lack. How often does a bullet get
   reverted now?
2. Delete the `term` rule in `checks._content_checks` and run
   `tests/test_tailor_graph.py`. Which test catches the invented "Kubernetes",
   and would the judge alone have caught it?
3. In `apply/graph.py`, add `tailor_graph` itself as the `"tailor"` node. It
   runs: its input (`job_id`, `job`) and output (`tailored`) schemas happen to
   use the application's own key names. What do you lose (look at `events`),
   and what would break if the tailor called its input `posting` instead?
