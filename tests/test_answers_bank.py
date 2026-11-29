"""answers/bank.py: the Store as a bank of answers, searched by meaning."""

from __future__ import annotations

import pytest
from langgraph.store.sqlite.aio import AsyncSqliteStore

from jobhunt.answers import bank
from tests.fakes import BagOfWordsEmbeddings

NS = bank.namespace("openai:text-embedding-3-small")


@pytest.fixture
async def store(tmp_path):
    index = {"dims": 256, "embed": BagOfWordsEmbeddings(256), "text_fields": ["question"]}
    async with AsyncSqliteStore.from_conn_string(str(tmp_path / "store.db"), index=index) as s:
        await s.setup()
        yield s


def test_namespace_labels_have_no_dots():
    assert NS == ("answers", "openai_text-embedding-3-small")


@pytest.mark.parametrize(
    ("a", "b", "ok"),
    [
        (
            "Are you legally authorized to work in India?",
            "Are you authorized to work in India?",
            True,
        ),
        ("Are you authorized to work in India?", "Are you authorized to work in the US?", False),
        ("Do you have 3+ years of Python?", "Do you have 5+ years of Python?", False),
        ("Will you require sponsorship?", "Will you not require sponsorship?", False),
        ("What is your notice period?", "Your notice period, please", True),
    ],
)
def test_compatible(a, b, ok):
    assert bank.compatible(a, b) is ok


async def test_exact_and_semantic_lookup(store):
    await bank.save(store, NS, "What is your official notice period?", "30 days", "you")
    await bank.save(store, NS, "Are you authorized to work in India?", "Yes", "you")
    exact = await bank.lookup(store, NS, "what is your OFFICIAL notice period", min_score=0.9,
                              exact_only=True)  # fmt: skip
    assert exact and exact.exact and exact.answer == "30 days"  # same normalised question
    similar = await bank.lookup(store, NS, "What is your notice period?", min_score=0.7,
                                exact_only=False)  # fmt: skip
    assert similar and not similar.exact and similar.answer == "30 days"
    # embeds almost identically, but names another country: never reused
    us = await bank.lookup(store, NS, "Are you authorized to work in the US?", min_score=0.5,
                           exact_only=False)  # fmt: skip
    assert us is None
    # a sensitive question accepts only an exact match
    assert await bank.lookup(store, NS, "What is your notice period?", min_score=0.5,
                             exact_only=True) is None  # fmt: skip


async def test_only_the_question_is_embedded(store):
    long_answer = "lots of unrelated words " * 30
    await bank.save(store, NS, "What is your official notice period?", long_answer, "you")
    [hit] = await store.asearch(NS, query="What is your notice period?", limit=1)
    assert hit.score > 0.9  # the answer's words do not dilute the match


async def test_saving_twice_overwrites(store):
    k1 = await bank.save(store, NS, "Preferred location?", "Pune", "you")
    k2 = await bank.save(store, NS, "preferred   LOCATION", "Bengaluru", "you")
    assert k1 == k2
    items = await bank.all_items(store, NS)
    assert [i.value["answer"] for i in items] == ["Bengaluru"]
