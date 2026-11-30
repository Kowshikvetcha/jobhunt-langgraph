# 08 — Interrupts: pausing for a human and resuming from another process

## The problem

Every application must wait for your decision twice at most:

- **review** — triage could not qualify the job (needs_me, skipped,
  untriaged): continue at all?
- **approve** — here is the packet (job, fit, résumé, answers, form): submit it?

The wait can last days, and the answer comes from a different process (a later
`jobhunt approve`, a web console in M9). Nothing may be held in memory.

Official docs: [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts),
[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job -- qualified --> tailor & answers
    load_job -- else --> review{{review: pause}}
    review -- approve --> tailor & answers
    review -- reject --> record
    tailor --> prepare
    answers --> prepare
    prepare --> approve{{approve: pause}}
    approve -- approve --> submit --> record
    approve -- reject --> record
    record --> E((END))
```

## The concepts

### 1. `interrupt()` pauses; `Command(resume=...)` continues

```python
def approve(state):
    answer = interrupt({"kind": "approve", "packet": ..., "packet_hash": ...},
                       response_schema=Decision)
    return {"approval": answer.model_dump()}
```

- The first call raises `GraphInterrupt`. The checkpointer saves the thread,
  and `ainvoke` returns (its result has an `"__interrupt__"` key). The payload
  you passed is in `snapshot.interrupts[0].value`.
- Later — any process — runs `graph.ainvoke(Command(resume=value), config)`.
- **The paused node runs again from its first line**, and this time
  `interrupt()` returns `value` instead of pausing. In the spike, `ask` ran
  three times: first pause, an invalid answer, the valid answer.

### 2. Rule: nothing before `interrupt()` may have a side effect

Because the node re-runs, anything above the `interrupt()` call happens once
per resume. Our interrupt nodes (`review`, `approve`) only build a payload and
read the answer. Effects live in their own nodes after the pause: `record`
writes the applications row; `submit` (M6b) will click submit — each written to
be safe if it runs twice.

### 3. Validating the human's answer

Two layers:

- **Shape** — `interrupt(..., response_schema=Decision)` (a pydantic model).
  LangGraph shows it to clients as JSON Schema and validates the resume value:
  `{"decision": "maybe"}` raises `pydantic.ValidationError` from `ainvoke`,
  **nothing is saved**, and the thread keeps waiting
  (`test_invalid_answer_changes_nothing`).
- **Rules that need the state** — is this approval for the packet on screen?
  The node checks and calls `interrupt()` **again** with an error message.
  Resume values are matched to `interrupt()` calls *by order* within a node, so
  each resume replays the earlier answers and the loop moves on
  (`test_approval_for_another_packet_asks_again`).

### 4. The approval is bound to a packet

`prepare` hashes the packet; the approval carries the hash of the packet you
were shown; `submit` refuses if they differ
([ADR-020](../decisions/ADR-020-approval-binding.md)). In M3 they always
match; from M6 a re-prepared form (a new question appeared) changes the hash,
so an old approval can never submit a new form.

### 5. `mode` lives in state, not in the run's context

Whether an attempt may ever submit is decided when its thread starts and saved
with it (`state["mode"]`). Context is not checkpointed — a later resume could
pass a different one. `submit` requires **both** the thread's mode and the
current run's mode to be `"live"`; M3 creates only dry-run threads.

### 6. Resuming from another process, safely

Each CLI command is its own process. What connects them:

1. **the checkpointer** — `approve` reopens the thread by its id and reads the
   pending payload from the checkpoint, never from memory;
2. **the applications row** — after every run the driver copies "waiting for
   approve/review, since when" into it, so `jobhunt pending` is a single query;
3. **a lease** — before running a thread the driver takes it with a
   conditional `UPDATE ... WHERE lease_owner IS NULL OR lease_until < now`. If a
   scheduled run holds it, your `approve` fails with "being run by …" instead
   of advancing the same thread twice. A crashed holder's lease simply expires.

### 7. Parallel branches and a join

`route_after_load` returns `["tailor", "answers"]`: both start in the same
super-step (a fan-out over *nodes*; `Send` in M1 fans out over *data*).
`add_edge(["tailor", "answers"], "prepare")` is a **join**: `prepare` waits for
both. Since M4, `answers` is a subgraph that may itself pause for days for
your answers ([chapter 10](10-subgraphs.md)); `tailor` is a stub until M5.

### 8. A question that turns up after your approval (M7)

Naukri shows its questions only after **Apply**, so the approval comes first
([ADR-036](../decisions/ADR-036-naukri-apply-after-approval.md)). When the
drawer asks something nothing may answer, `submit` closes it before its Save
and returns `new_questions`; the thread must then ask you and come back to
`approve` with a new packet:

```text
approve -> submit --(new_questions)--> answers_again -> fill_form -> prepare -> approve
```

Why `answers_again`, a second node holding the **same compiled subgraph**,
instead of routing back into `answers`? Because the way out of `answers` is
the join `add_edge(["tailor", "answers"], "fill_form")`. A join fires when
**every** source has finished **since it last fired**; `tailor` will not run
again in this thread, so `fill_form` would wait forever. A second node with a
plain edge to `fill_form` has no such wait. Each run of either node gets its
own checkpoint namespace, so the second run starts with clean subgraph state.

The loop is safe because it goes through `approve` every time: each round is
a new packet with a new hash, and nothing is sent without your answer to it.

## In this repo

| File | What to look at |
|---|---|
| [apply/nodes.py](../../src/jobhunt/apply/nodes.py) | `review`, `approve` (interrupts), `submit` (the two gates), `record` |
| [apply/state.py](../../src/jobhunt/apply/state.py) | `Decision` (the response schema), `ApplicationState` |
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `start`, `decide` (`Command(resume=...)`), `waiting_payload` |
| [cli.py](../../src/jobhunt/cli.py) | `apply`, `pending`, `review`, `approve`, `reject`, `continue` |
| [tests/test_application.py](../../tests/test_application.py) | every pause, both answers, invalid answers, leases |
| [apply/graph.py](../../src/jobhunt/apply/graph.py) | `answers_again`: the loop back to your approval (M7) |
| [tests/test_naukri_flow.py](../../tests/test_naukri_flow.py) | `test_an_unknown_question_closes_the_drawer_comes_to_you_and_back` (M7) |

## Gotchas we hit

- **Code before `interrupt()` runs again — even on an invalid answer.** The
  node ran three times for one decision in the spike.
- **A finished thread cannot be resumed** — the driver refuses (`Finished`) and
  a new attempt gets a new thread, so one attempt's record never changes later.
- **Pending work must be listable without opening threads.** Opening every
  thread to ask "are you waiting?" does not scale to a console listing
  hundreds; mirroring the waiting state into SQL after each run does.
- **When the lease is held** (M9): the console queues your decision
  (`resume_requests`) and the daily run applies it when it is free; a live
  approval is never queued ([chapter 16](16-serving-graphs.md)). The CLI is
  told to try again.

## Try it

```powershell
uv run jobhunt apply --top 3          # three threads, paused
uv run jobhunt pending
uv run jobhunt review 1               # the packet and its hash
uv run jobhunt approve 1 --note "good fit"
uv run jobhunt reject 2 --note "too much Kafka"
uv run jobhunt threads --all
```

Experiments:
1. In a second terminal, run `uv run jobhunt approve 3 --yes` while the first
   terminal's `uv run jobhunt approve 3` is still at its confirmation prompt.
   Then answer the first. What happens, and why does the lease not stop it?
   (Hint: the lease covers a run, not a prompt — the `Finished` check does.)
2. Remove `response_schema=Decision` from `approve` and run
   `test_invalid_answer_changes_nothing`.
3. (M7) In `apply/submit.py`, make `route_after_submit` return `"answers"`
   instead of `"answers_again"` (and list `"answers"` in the graph's edge
   list). Run `test_an_unknown_question_closes_the_drawer_comes_to_you_and_back`:
   where does the thread stop, and what does `graph.aget_state(...).next` say?
