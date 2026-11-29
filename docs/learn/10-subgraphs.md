# 10 — Subgraphs: a graph as a node, and one pause for many questions

## The problem

Answering a form is a small workflow of its own: read the form, work out each
question in parallel, ask you for whatever is left, save your answers. It has
its own working state (the questions, one result per question, your replies)
that the application thread never needs to see.

We want that workflow to be:

- **its own graph**: tested alone, opened alone in Studio, reused by the
  Naukri channel later (M7);
- **inside the application thread**: when it waits for you, the application
  waits; when you answer, the application carries on from there;
- **one conversation with you**: a form with 26 questions must not pause seven
  times for seven unanswered ones.

Official docs: [Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs),
[Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job -- qualified --> tailor & answers
    tailor --> prepare
    subgraph answers [answers subgraph]
        collect_questions -- "Send x N" --> resolve
        resolve --> ask_you{{"ask_you: ONE pause"}}
        ask_you --> save
    end
    answers --> prepare
    prepare -- abandoned --> record
    prepare --> approve{{approve: pause}}
    approve --> submit --> record
    record --> E((END))
```

## The concepts

### 1. A compiled graph is a node

```python
# apply/graph.py
builder.add_node("answers", build_answers().compile())
builder.add_edge(["tailor", "answers"], "prepare")   # the join from chapter 08
```

A compiled graph is a runnable, so it can be added like any node function.
The alternative is to call it *inside* a node function
(`await sub.ainvoke(...)`), which lets you translate state by hand. We add it
directly because the two graphs share the keys they exchange.

### 2. What crosses the boundary: input and output schemas

```python
StateGraph(AnswersState, input_schema=AnswersInput, output_schema=AnswersOutput, ...)
# AnswersInput  = {job_id, job, channel}   read from the parent's state
# AnswersOutput = {answers}                 written back to the parent's state
```

The subgraph receives the parent's keys named in its **input schema** and
returns only the keys in its **output schema**. Its working keys (`questions`,
`resolved`, `given`, `abandoned`) never reach the application state (spike
finding 6). The parent's `answers` key holds one summary:
`{"status", "source", "counts", "items"}`.

### 3. It runs on the parent's checkpointer, store and context

The subgraph is compiled **without** a checkpointer. Inside a checkpointed
parent it is saved in the parent's thread, under its own checkpoint namespace
(`answers:<task id>`). The same goes for the rest of the plumbing:

- `runtime.store` in a subgraph node is the store given to the parent's
  `compile()` (chapter 09);
- `runtime.context` is the parent run's `AppContext` (HTTP client, mode).

Give the subgraph a checkpointer of its own and its history is kept apart
from the application thread: not what we want.

### 4. A pause inside the subgraph pauses the parent

When `ask_you` calls `interrupt()`:

- the parent's `ainvoke` returns with `"__interrupt__"`, as for `approve`;
- `aget_state(parent_config).next == ("answers",)`, and its `.interrupts`
  carry the subgraph's payload, so the driver and CLI read it the same way as
  every other pause;
- `aget_state(parent_config, subgraphs=True)` also shows the subgraph's own
  state (`next == ("ask_you",)`).

You resume **the parent**, by its thread id, from any process:
`graph.ainvoke(Command(resume={"answers": {...}}), parent_config)`. The
subgraph continues from its own last checkpoint: `collect_questions` and the
`resolve` tasks are **not** run again (no second LLM call), and neither is the
parallel `tailor` branch, which finished in the same super-step. The test
counts both.

This is also why every application is its own **top-level** thread
([ADR-018](../decisions/ADR-018-thread-per-attempt.md)): a pause anywhere
inside a graph pauses all of it. One big daily graph would wait for you as a
whole.

### 5. One pause, after the fan-in

The obvious design puts the question to you where the problem is found:
inside `resolve`, one `Send` task per question. Then seven questions are seven
interrupts in one super-step. LangGraph 1.x can resume those (a dict of
interrupt id → value), but you would answer fragments, and each re-run would
replay the others.

Instead:

1. `collect_questions` fetches the form (Greenhouse publishes it as JSON) and
   `route_questions` returns one `Send("resolve", ...)` per question;
2. each `resolve` task returns one item, `ok`, `ask` or `skip`, never
   pausing. An `operator.add` reducer collects them;
3. `ask_you` runs **once**, after every task has finished, and puts every `ask`
   item in **one** payload: label, options, why it is asked, and the LLM's
   suggestion if the judge rejected it;
4. `save` writes your answers to the bank and builds the output.

The rule: **decide in parallel, ask in one place.**

### 6. Validating many answers at once

The pattern from chapter 08, applied to a dict:

```python
while True:
    reply = interrupt(payload, response_schema=QuestionsReply)  # shape: {answers, abandon}
    if reply.abandon:
        return {"abandoned": True, "given": {}}
    given, errors = _validate(asks, reply.answers)               # required? one of the options?
    if not errors:
        return {"given": given}
    payload = {**payload, "errors": errors}                      # ask again, with the errors
```

- An answer of the wrong *shape* (not a dict, a number for `abandon`) raises
  `ValidationError`, and nothing is saved.
- A wrong *value* ("Delhi" for a Pune/Mumbai list, a required question left
  out) comes back as the same pause, with one error per question. In the real
  run, one invalid and six missing answers produced seven error lines at once.
- `abandon` (from `jobhunt reject`) ends the subgraph; `route_after_prepare`
  sends the application straight to `record` as `rejected_at_questions`.

### 7. A version for paused threads

Adding a subgraph node changes the graph that paused threads were saved with.
`GRAPH_VERSION` went from `application-v1` to `application-v2`, and is written
into every checkpoint's metadata, so a thread started by an older layout can
be spotted (chapter 07).

## What a real form looked like

A real Greenhouse posting (a data-engineering role, 26 questions), run on a
copy of your state:

| Result | Questions |
|---|---|
| answered from your facts | 15 |
| answered: skill named on your profile | 2 |
| résumé file, acknowledgement | 2 |
| **asked of you, in one pause** | **7** |

The seven: comfort level with SQL, preferred city, offers in hand, last working
day, hybrid work, a gender question with no "decline" option, and an
employment-history declaration. None of them can be answered safely from what
the system knows; once you answer, the bank covers the same questions next
time. Before two fixes from this run (option ranges with units, a clearer
reason for self-identification questions) it asked ten.

## In this repo

| File | What to look at |
|---|---|
| [answers/graph.py](../../src/jobhunt/answers/graph.py) | the subgraph: schemas, `Send` fan-out, one pause |
| [answers/state.py](../../src/jobhunt/answers/state.py) | `AnswersInput` / `AnswersOutput` / `AnswersState`, `QuestionsReply` |
| [answers/nodes.py](../../src/jobhunt/answers/nodes.py) | `collect_questions`, `route_questions`, `resolve_question`, `ask_you`, `save` |
| [answers/questions.py](../../src/jobhunt/answers/questions.py) | reading a Greenhouse form; the standard questions for other forms (until M6) |
| [apply/graph.py](../../src/jobhunt/apply/graph.py) | `add_node("answers", build_answers().compile())`, the join, `route_after_prepare` |
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `answer_questions` (resume the parent), `decide` (reject = abandon) |
| [tests/test_answers_flow.py](../../tests/test_answers_flow.py) | one pause, nothing re-run, the bank answers the next form, invalid answers, reject |

## Gotchas we hit

- **Code before `interrupt()` runs again on every resume** (chapter 08), so
  `ask_you` only builds the payload; writing to the bank happens in `save`.
- **No questions, no pause.** With no form to read, `route_questions` goes
  straight to `ask_you`, which returns without calling `interrupt()`.
- **The budget can run out in the middle of the fan-out.** `BudgetExceeded`
  in one `resolve` task turns that question into an `ask`, not a failed run.
- **Diagrams of subgraphs.** `get_graph(xray=1)` draws the inner nodes, with
  ids like `answers\3asave` (an escaped `:`) that some Mermaid renderers reject;
  `jobhunt diagrams` rewrites them to `answers__save`.
- **A partial `--set` used to prompt for the rest**, and with no keyboard it
  aborted. Now `--set` sends only what you give, and the graph's own
  validation asks again for the rest: the same path the web console will use.

## Try it

```powershell
uv run jobhunt apply --top 1
uv run jobhunt review 1                                  # the questions, why each is asked
uv run jobhunt answer 1                                  # prompts for each (option numbers work)
uv run jobhunt answer 1 --set question_123=2 --set question_456="30 days"
uv run jobhunt reject 1                                  # abandon at the questions
uv run jobhunt diagrams                                  # docs/graphs/application_xray.md
uv run langgraph dev                                     # the "answers" graph in Studio
```

Experiments:
1. Move the `interrupt()` into `resolve_question` and run
   `tests/test_answers_flow.py`. What does the parent's `.interrupts` hold now,
   and how would the driver have to resume it?
2. Add `print(await graph.aget_state(cfg, subgraphs=True))` for a paused
   application. Find the subgraph's `next` and its checkpoint namespace.
3. Compile the subgraph with its own `InMemorySaver()` in `apply/graph.py`
   and run `tests/test_answers_flow.py`, where every step opens a new graph
   (a new process). What is lost between the pause and the resume?
