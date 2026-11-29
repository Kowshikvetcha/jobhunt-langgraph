# 09 — The Store: long-term memory for your answers

## The problem

Application forms ask screening questions, and the same ones come back from
company after company in different words: "What is your notice period?",
"How soon can you join?", "Are you comfortable with a hybrid model?". The
first time, only you can answer some of them. After that, the pipeline should
remember.

Checkpoints cannot do this: they belong to **one thread** (one application
attempt, chapter 07). What you answered for Acme has to be readable by the
thread for Globex. That is **long-term memory**, shared by every thread.

A second problem hides inside the first: some questions *look* alike and must
**never** share an answer. "Are you authorized to work in India?" and "... in
the United States?" differ by one word.

Official docs:
[Persistence: memory store](https://docs.langchain.com/oss/python/langgraph/persistence#memory-store),
[Memory overview](https://docs.langchain.com/oss/python/concepts/memory),
[Add memory](https://docs.langchain.com/oss/python/langgraph/add-memory).

## The concepts

### 1. Two kinds of memory

| | Checkpointer (chapter 07) | Store (this chapter) |
|---|---|---|
| Scope | one thread | every thread, every graph that is given it |
| Holds | the graph's state after each super-step | whatever you put there: JSON documents |
| Addressed by | `thread_id` (+ `checkpoint_id`) | `namespace` (a tuple of strings) + `key` |
| Written | automatically, by LangGraph | only when your code calls `aput` |
| Here | `state/checkpoints.db` | `state/store.db`, the **answer bank** |

### 2. Namespace, key, value

```python
ns = ("answers", "openai_text-embedding-3-small")
await store.aput(ns, key, {"question": "...", "answer": "...", "source": "you"})
item = await store.aget(ns, key)              # exact read, or None
hits = await store.asearch(ns, query="...")   # by meaning (needs an index)
await store.adelete(ns, key)
```

- A **namespace** is a folder-like tuple. Ours includes the embedding model,
  because vectors from two different models cannot be compared. Switch the
  `embeddings` role and you start a new namespace; `jobhunt answers reindex`
  copies the answers across, and the new model embeds them again.
  **Labels may not contain `.`** (LangGraph refuses), so model names are
  sanitised.
- The **key** is a hash of the normalised question
  (`bank_key("Notice period?") == bank_key("notice  period")`). The same
  question always lands on the same item: saving twice replaces, never
  duplicates. That also makes saving safe to repeat (section 6).

### 3. Search by meaning: the index

Give the store an embedding model and it can search by meaning:

```python
index = {
    "dims": 1536,                  # the model's vector size
    "embed": embeddings,           # a LangChain Embeddings object (the `embeddings` role)
    "text_fields": ["question"],   # which field(s) of the value to embed
}
AsyncSqliteStore.from_conn_string("state/store.db", index=index)
```

`aput` embeds the `question` field and stores the vector (sqlite-vec does the
vector search inside SQLite). `asearch(ns, query=...)` embeds the query and
returns `SearchItem`s with a **score** (1 is identical, lower is less similar).

Embed only what you search *by*. Here that is the question. The answer, the
source and the date would only blur the match (see Gotchas: this cost us a
lot).

### 4. How a node reaches the store

```python
graph = builder.compile(checkpointer=saver, store=store)

async def resolve_question(task, runtime: Runtime[AppContext]):
    hit = await bank.lookup(runtime.store, ns, task["question"]["label"], ...)
```

The store is passed to `compile()` once and appears as `runtime.store` in every
node, **subgraph nodes included** (chapter 10). Nothing in the state refers to
it, so it is not checkpointed: the thread stores its *result* (the answers it
used), not the bank.

### 5. A score is a hint, not a proof

What real questions scored against your real bank (OpenAI
`text-embedding-3-small`):

| Question asked | Closest saved question | Score | Reused? |
|---|---|---|---|
| Are you at least 18 years of age? | (the same) | 1.000 | yes (exact key) |
| Tell us about yourself | tell us about yourself | 0.946 | yes |
| Do you have any other offers in hand? | Are you currently holding any other offers? | 0.792 | no |
| Are you comfortable with a hybrid work model? | Are you comfortable with a Hybrid work model (2-3 days per week ...) | 0.757 | no |
| What is your official notice period? | notice period | 0.678 | no (the facts answer it anyway) |
| Are you legally authorized to work in the United States? | (an unrelated question) | 0.472 | no |

So a similar question is reused only if **all** of these hold
(`bank.lookup`):

1. **an exact key match**, or a score ≥ `answers.bank_min_score` (0.85 by
   default, deliberately strict);
2. **`compatible(a, b)`**: both questions name the same numbers, the same
   countries and the same negation. "authorized to work in India?" and "...
   in the US?" can score 0.9 and still fail this test;
3. for **sensitive** questions (legal, salary, self-identification), only an
   exact key match counts: a near miss on "expected salary in EUR" must not
   reuse your answer for "expected salary in INR".

A miss costs one question asked of you, once; a wrong reuse could submit a
false answer. The threshold leans toward asking.

### 6. Where the bank sits in the answer order

`resolve_question` tries, for one question:

1. **rules over your facts** (`data/facts.toml`: identity, work, authorization,
   salary, self-identification, skill years);
2. **the bank** (your past answers);
3. **an LLM proposal checked by the judge** (non-sensitive questions only);
4. otherwise **ask you** (required) or **leave blank** (optional).

Facts come before the bank on purpose: when your notice period changes, you
edit one line in `facts.toml` and every form follows. A bank answer saved last
month would not.

Your answers are written to the bank **after** the pause, in the `save` node
(a side effect after `interrupt()`, never before it: chapter 08). If `save`
runs twice, the same key is overwritten with the same answer.

## In this repo

| File | What to look at |
|---|---|
| [answers/bank.py](../../src/jobhunt/answers/bank.py) | `namespace`, `bank_key`, `compatible`, `lookup`, `save` (`index=["question"]`) |
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `open_store` (the index config), `open_graph` (`compile(store=...)`) |
| [answers/nodes.py](../../src/jobhunt/answers/nodes.py) | `resolve_question` (the order above), `save` (writes after the pause) |
| [answers/resolvers.py](../../src/jobhunt/answers/resolvers.py) | rules over facts; `match_option` (fitting an answer to a form's options) |
| [answers/facts.py](../../src/jobhunt/answers/facts.py) | the `Facts` model for `data/facts.toml` |
| [cli.py](../../src/jobhunt/cli.py) | `answers list / add / delete / import / reindex` |
| [scripts/spikes/store_subgraph.py](../../scripts/spikes/store_subgraph.py) | the spike that settled how the Store behaves |
| [tests/test_answers_bank.py](../../tests/test_answers_bank.py) | exact vs similar, the compatibility guard, only the question embedded |

Tests use `BagOfWordsEmbeddings` (tests/fakes.py): words hashed into a vector,
so similar wording gives similar vectors with no network and no cost.

## Gotchas we hit

- **`fields` is silently ignored by the SQLite store.** The generic
  `IndexConfig` documents `fields`; `SqliteStore` reads `text_fields`. With the
  wrong key nothing fails: the store embeds the **whole JSON value**. A
  reworded question then scored 0.488 instead of 0.913, because the answer,
  source and date were part of every vector. Fixed in the config, plus
  `index=["question"]` on every `aput`, plus a test
  (`test_only_the_question_is_embedded`).
- **No dots in namespace labels.** `("answers", "text-embedding-3.small")` is
  refused; sanitise anything taken from config.
- **High similarity ≠ same question.** Country, numbers and "not" change the
  meaning and barely move the vector. That is what `compatible()` is for.
- **Fitting an answer to options is its own problem.** A real form offered
  `0-3yrs / 3-5yrs / 5-7yrs`, `4yrs+` and `15 Days - 30 days`. The first
  version parsed none of them (units glued to numbers) and could not decide
  a value on a shared boundary. The rule now: years you *have* take the range
  that starts there (5 → `5-7yrs`); days you must *wait* take the range that
  ends there (30 → `15 Days - 30 days`); any other overlap is asked.
- **Embedding calls are not in the LLM budget.** They cost a fraction of a cent
  per run; the budget tracks chat models only.
- **Opening the store builds the embeddings client**, so even read-only
  commands that open the application graph (`review`, `history`) need the API
  key in `.env`.

## Try it

```powershell
uv run jobhunt answers list
uv run jobhunt answers list --search "notice period"     # closest first, with scores
uv run jobhunt answers add "Are you open to relocation?" "Yes"
uv run jobhunt answers import data\my_answers.json       # {"question": "answer", ...}
uv run jobhunt answers delete <key>
uv run jobhunt answers reindex                           # after switching the embeddings role
```

Experiments:
1. Search for a question in three wordings (`--search`) and note the scores.
   Where would you put `bank_min_score`?
2. In `tests/test_answers_bank.py`, add a pair that scores high but must not
   share an answer (two currencies, two countries). Does `compatible()` catch
   it? If not, what would?
3. Change `text_fields` back to `fields` in `open_store` and run
   `test_only_the_question_is_embedded`.
