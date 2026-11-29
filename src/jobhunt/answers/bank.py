"""The answer bank: your past answers in LangGraph's Store, searchable by meaning.

LEARN: a Store is LangGraph's LONG-TERM memory. Checkpoints belong to one
thread; the Store is shared by every thread — the answer you gave for one job
is there for the next one. Items live under a namespace (a tuple of strings)
and a key; with an embedding index, `asearch(namespace, query=...)` finds items
by meaning, with a similarity score (docs/learn/09-store-memory.md).

* namespace = ("answers", <embedding model>): vectors from different models are
  not comparable, so switching the embeddings role starts a new namespace
  (`jobhunt answers reindex` copies the answers over). Labels may not contain
  ".", so the model name is sanitised.
* key = hash of the normalised question: the same question always lands on the
  same item (saving twice overwrites, never duplicates).
* A similar question is reused only above a score AND if both questions name
  the same numbers and countries: "authorized to work in India?" and
  "... in the US?" embed almost identically and must never share an answer.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from langgraph.store.base import BaseStore

from jobhunt.answers.resolvers import norm_label
from jobhunt.core.jobs import utc_now
from jobhunt.triage.rules import COUNTRY_NAMES

_NUM = re.compile(r"\d+(?:\.\d+)?")
_COUNTRY = re.compile(
    r"(?<![a-z0-9])("
    + "|".join(re.escape(c) for c in sorted(COUNTRY_NAMES, key=len, reverse=True))
    + r"|us|usa|uk|uae|eu)(?![a-z0-9])"
)
_NEGATION = {"not", "never", "no"}


def namespace(embedding_model: str) -> tuple[str, str]:
    return ("answers", re.sub(r"[^A-Za-z0-9_-]+", "_", embedding_model))


def bank_key(question: str) -> str:
    return hashlib.sha256(norm_label(question).encode()).hexdigest()[:16]


def compatible(a: str, b: str) -> bool:
    """Could an answer to question `b` answer question `a`? Same numbers, same
    countries, same negation — whatever the embedding score says."""
    na, nb = norm_label(a), norm_label(b)
    return (
        set(_NUM.findall(na)) == set(_NUM.findall(nb))
        and set(_COUNTRY.findall(na)) == set(_COUNTRY.findall(nb))
        and bool(_NEGATION & set(na.split())) == bool(_NEGATION & set(nb.split()))
    )


@dataclass
class BankHit:
    key: str
    question: str
    answer: Any
    score: float
    exact: bool


async def lookup(
    store: BaseStore, ns: tuple[str, str], question: str, *, min_score: float, exact_only: bool
) -> BankHit | None:
    item = await store.aget(ns, bank_key(question))
    if item is not None:
        return BankHit(item.key, item.value["question"], item.value["answer"], 1.0, True)
    if exact_only:
        return None
    for hit in await store.asearch(ns, query=question, limit=3):
        if (
            hit.score is not None
            and hit.score >= min_score
            and compatible(question, hit.value["question"])
        ):
            return BankHit(hit.key, hit.value["question"], hit.value["answer"], hit.score, False)
    return None


async def save(
    store: BaseStore, ns: tuple[str, str], question: str, answer: Any, source: str
) -> str:
    key = bank_key(question)
    await store.aput(
        ns,
        key,
        {
            "question": question.strip(),
            "answer": answer,
            "source": source,
            "saved_at": utc_now(),
        },
        # Embed the QUESTION only. Without this (and with a misnamed index
        # config key) the store embeds the whole JSON value, and every saved
        # answer and date dilutes the match (chapter 09, gotchas).
        index=["question"],
    )
    return key


async def all_items(
    store: BaseStore, ns: tuple[str, str], query: str | None = None, limit: int = 500
):
    return await store.asearch(ns, query=query, limit=limit)
