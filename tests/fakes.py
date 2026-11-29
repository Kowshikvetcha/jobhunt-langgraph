"""Fake chat models for offline tests.

LEARN: LangChain ships `GenericFakeChatModel`, which replays a queue of
AIMessages. It does not implement `bind_tools`, and `with_structured_output`
is built on `bind_tools` (the schema is offered to the model as a tool and the
tool call's arguments are parsed into the pydantic object). So we subclass it,
make `bind_tools` a no-op, and queue AIMessages that carry a tool call shaped
like the schema. The same fake then works for structured output AND for agents.
Docs: https://docs.langchain.com/oss/python/langgraph/test
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import BaseModel, Field

_ids = itertools.count(1)


class FakeToolChatModel(GenericFakeChatModel):
    """GenericFakeChatModel that accepts bind_tools() and therefore with_structured_output()."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> FakeToolChatModel:  # type: ignore[override]
        return self


def usage(input_tokens: int = 100, output_tokens: int = 20) -> dict:
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
    }


def structured(
    schema: type[BaseModel], *, model_name: str = "fake-model", **fields: Any
) -> AIMessage:
    """An AIMessage that with_structured_output(schema) parses into schema(**fields)."""
    schema(**fields)  # fail fast if the test data doesn't match the schema
    return AIMessage(
        content="",
        tool_calls=[{"name": schema.__name__, "args": fields, "id": f"call_{next(_ids)}"}],
        usage_metadata=usage(),
        response_metadata={"model_name": model_name},
    )


def tool_call(name: str, *, model_name: str = "fake-model", **args: Any) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"call_{next(_ids)}"}],
        usage_metadata=usage(),
        response_metadata={"model_name": model_name},
    )


def fake_model(*messages: AIMessage | str) -> FakeToolChatModel:
    # disable_streaming: LangGraph may stream model output when a streaming
    # callback is attached; the fake's streaming path would drop tool calls.
    return FakeToolChatModel(messages=iter(messages), disable_streaming=True)


class RoutedFakeChatModel(FakeToolChatModel):
    """Answers by content, not by order: the first route whose key appears in the
    last message wins. Parallel tasks (Send) call a model in no fixed order, so
    a queue of answers would hand job A's answer to job B."""

    routes: dict[str, Any] = Field(default_factory=dict)
    calls: list[str] = Field(default_factory=list)

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        text = str(messages[-1].content)
        for key, answer in self.routes.items():
            if key in text:
                self.calls.append(key)
                return ChatResult(generations=[ChatGeneration(message=answer.model_copy())])
        raise ValueError(f"RoutedFakeChatModel: no route matches {text[:120]!r}")


def routed_model(routes: dict[str, AIMessage]) -> RoutedFakeChatModel:
    return RoutedFakeChatModel(messages=iter([]), routes=routes, disable_streaming=True)


class BagOfWordsEmbeddings(Embeddings):
    """Offline embeddings: words hashed into a vector, so questions that share
    words score high — enough to test semantic lookup without a model."""

    def __init__(self, dims: int = 1536) -> None:
        self.dims = dims

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dims
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dims] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)
