# 01 — The LangGraph mental model

## The problem

Every later stage of the pipeline is a sequence of steps that share data, branch
on results, sometimes loop ("the judge rejected it, try again"), and call LLMs
in some steps but not others. We need a way to describe that *shape* explicitly,
so it can be tested, drawn, paused, resumed and traced. That is what a LangGraph
graph is.

The M0 learning graph, [`jd_summary`](../../src/jobhunt/playground/jd_summary.py),
summarizes a job description and lets a second model (a *judge*) send it back:

```mermaid
flowchart LR
    S((START)) --> clean --> summarize --> judge
    judge -- "grounded, or out of tries" --> E((END))
    judge -- "not grounded" --> summarize
```

## The concepts

Official docs: [Graph API overview](https://docs.langchain.com/oss/python/langgraph/graph-api),
[State](https://docs.langchain.com/oss/python/langgraph/graph-api-state),
[Control flow](https://docs.langchain.com/oss/python/langgraph/graph-api-control-flow).

### 1. State: the graph's shared memory

```python
class JDSummaryState(TypedDict):
    jd_text: str
    summary: NotRequired[dict | None]
    verdict: NotRequired[dict | None]
    attempts: NotRequired[int]
    error: NotRequired[str | None]
```

- The state schema lists every key the graph can hold. `TypedDict` is the
  default choice; the docs suggest a `dataclass` when you want defaults, and
  Pydantic only when you need input validation (it validates only the input to
  the first node, and is slower).
- A node **never mutates** state. It returns a **partial update** — a dict with
  only the keys it changes.
- How an update is applied is decided per key by a **reducer**. With no reducer
  (all keys here), the new value **replaces** the old one. Chapter 03 adds
  reducers like `Annotated[list, operator.add]` to *merge* updates that arrive
  from parallel branches.
- We keep state **JSON-friendly** (`summary.model_dump()`, not the pydantic
  object). From M3 on, a checkpointer saves state after every step, and plain
  data serializes reliably.

### 2. Nodes: functions

```python
def clean(state):                                   # sync, no LLM
    ...
    return {"jd_text": text, "attempts": 0}

async def summarize(state, runtime: Runtime[AppContext]):   # async, uses an LLM
    ...
    return {"summary": summary.model_dump(), "attempts": state["attempts"] + 1}
```

A node is any function that takes the state (and optionally `runtime` or
`config`) and returns an update. Sync and async nodes can mix. Our convention:
nodes that do I/O are `async` (ADR-005).

### 3. Edges: who runs next

```python
builder.add_edge(START, "clean")
builder.add_edge("clean", "summarize")
builder.add_edge("summarize", "judge")
builder.add_conditional_edges("judge", after_judge)
```

- `add_edge(a, b)`: after `a`, always run `b`.
- `add_conditional_edges(a, fn)`: after `a`, call `fn(state)` and go to the
  node name it returns. `END` (the string `"__end__"`) stops the graph.
- The `Literal["summarize", "__end__"]` return annotation on `after_judge` tells
  LangGraph which targets are possible, so the drawn diagram is correct.
- A **loop** is just a conditional edge that points backwards. Always bound it:
  `after_judge` stops after `MAX_ATTEMPTS`. (LangGraph also has a global
  `recursion_limit` that raises `GraphRecursionError` as a last resort.)

### 4. Super-steps: how execution really works

LangGraph runs a graph in **super-steps**: every node that is ready runs (in
parallel if there are several), *then* all their updates are applied to the
state together, *then* edges decide the next set of nodes. In `jd_summary` each
super-step has one node, so it looks sequential. In M1, one super-step runs
dozens of board fetches at once.

Consequences you will meet later:
- A super-step is **transactional**: if one parallel branch raises, none of that
  step's updates are applied.
- Updates from parallel branches arrive in no fixed order — reducers must not
  care about order.

### 5. Compile, then run

```python
builder = StateGraph(JDSummaryState, context_schema=AppContext)
...
graph = builder.compile()            # validates the wiring; returns a runnable
await graph.ainvoke({"jd_text": text}, context=AppContext(...))
async for chunk in graph.astream(inputs, context=..., stream_mode="updates"): ...
```

`build()` returns the *uncompiled* builder on purpose: tests and Studio compile
it without persistence; real runs (M3+) compile it with a checkpointer.

### 6. Runtime context vs state

Docs: [Runtime context](https://docs.langchain.com/oss/python/concepts/context).

| | State | Context | Config |
|---|---|---|---|
| What | the work in progress | per-run dependencies | plumbing |
| Example here | `jd_text`, `summary` | `AppContext(mode, services)` | `thread_id`, `recursion_limit` |
| Changes during run? | yes, every step | no | no |
| Saved in checkpoints? | yes | **no** | thread id only |

Our nodes get models and the budget from `runtime.context.services`
([core/context.py](../../src/jobhunt/core/context.py)). Tests inject fake models
there. Because context is *not* checkpointed, anything that must survive a
pause — like "may this thread really submit?" — will live in state (M3, M6b).

### 7. Structured output

```python
model = (await services.models.achat("fast")).with_structured_output(JDSummary)
summary: JDSummary = await model.ainvoke(messages)
```

`with_structured_output(Schema)` makes the model return a validated pydantic
object instead of text. Field descriptions in the schema are sent to the model,
so they are part of the prompt. Docs:
[Structured output](https://docs.langchain.com/oss/python/langchain/structured-output).

### 8. LLM-as-judge

`judge` uses a *different role* (`judge`) to check the writer's output against
the source and returns a verdict with feedback. The conditional edge turns a
rejection into a retry that includes the feedback. This is the smallest form of
the **evaluator–optimizer** pattern; M5 uses it for resume tailoring, where an
invented claim would be a real problem.

### 9. Expected failures are data

When the daily budget is spent, `budget.atrack()` raises `BudgetExceeded`. The
node catches it and returns `{"error": ...}`; routing then ends the run cleanly.
Rule of thumb used throughout this repo: **raise for bugs, return data for
expected failures** — an exception fails the whole super-step (and, in M1's
fan-out, every sibling branch with it).

## In this repo

| File | What to look at |
|---|---|
| [playground/jd_summary.py](../../src/jobhunt/playground/jd_summary.py) | the whole graph, heavily commented |
| [core/context.py](../../src/jobhunt/core/context.py) | `AppContext` and `get_services()` |
| [core/models.py](../../src/jobhunt/core/models.py) | how a role becomes a model |
| [core/budget.py](../../src/jobhunt/core/budget.py) | counting tokens with a callback |
| [tests/test_jd_summary.py](../../tests/test_jd_summary.py) | testing a node alone, the loop, the budget stop |
| [tests/fakes.py](../../tests/fakes.py) | fake models that support structured output |
| [docs/graphs/jd_summary.md](../graphs/jd_summary.md) | the diagram LangGraph draws from the compiled graph |

## Gotchas we hit

- **Fakes and structured output.** LangChain's `GenericFakeChatModel` has no
  `bind_tools`, and `with_structured_output` is built on tool calling. The
  fake in `tests/fakes.py` adds a no-op `bind_tools` and replies with a tool
  call shaped like the schema.
- **Check the budget before building the client.** Creating an OpenAI client
  with no key fails immediately, so the budget check must come first (it does:
  the model is created *inside* `async with budget.atrack(...)`).
- **The judge must grade against the writer's contract.** The first live run
  looped until it ran out of attempts: the writer was told "use `unknown` when
  the JD doesn't say", the judge wasn't, so it rejected `seniority: "unknown"` as
  "not stated in the source". Fix: the judge prompt now states the same
  convention. Lesson for M2/M5: write the rubric once and give it to both.
- **The judge catches real inferences.** After that fix, a live run showed the
  loop doing its job: the writer inferred `seniority: "mid"` from "3+ years",
  the judge rejected it as not stated, the rewrite said `unknown`, and the
  judge accepted. `jobhunt hello` prints the judge's feedback on each rejection.
- **Blocking I/O in async nodes.** `langgraph dev` reports blocking calls made
  on the event loop as errors. Building a provider client reads TLS certificate
  files, so async nodes use `await models.achat(role)`, which builds it in a
  worker thread. See chapter 02.

## Try it

```powershell
uv run jobhunt hello                       # needs OPENAI_API_KEY in .env
uv run jobhunt hello --jd path\to\any_jd.txt
uv run jobhunt budget                      # what that cost
uv run jobhunt diagrams                    # regenerates docs/graphs/*.md
uv run pytest tests/test_jd_summary.py -v
```

Experiments:
1. Set `MAX_ATTEMPTS = 1` and re-run `test_judge_rejection_loops_back_once`. Why does it fail?
2. In `data/models.toml` set `[roles.judge] model = "..."` to a different provider and run `uv run pytest -m live`.
3. Add a `classify_seniority` node between `clean` and `summarize` and redraw the diagram.
