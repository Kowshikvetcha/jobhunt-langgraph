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


class FormReaderModel(FakeToolChatModel):
    """A fake tool-calling model that reads a form the way the form agent's prompt
    asks (apply/form_agent.py): list_fields -> reveal_form when no fields show ->
    field_text for every unlabelled field -> FormReading, taking as the label the
    nearest snippet that looks like a field title (it ends with "?", "*" or ")").

    It decides from the tool results it is given, so the tests do not depend on
    snippet numbering. `behaviour` makes it misbehave, like a model that obeyed
    a prompt injection or went astray:
      "obey"          labels every unlabelled field with its FIRST snippet (the
                      injected hint, for one of them) and marks it required
      "foreign"       labels each field with another field's snippet
      "invent"        also labels a key that is not on the page
      "tool"          first calls a tool that does not exist ("type_text")
      "loop"          never answers: calls list_fields forever
      "first_button"  reveals with the FIRST Apply button listed
    """

    behaviour: str = ""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        msg = self._decide(messages)
        msg.usage_metadata = usage()
        msg.response_metadata = {"model_name": "fake-model"}
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _decide(self, messages: list[BaseMessage]) -> AIMessage:
        import json

        from langchain_core.messages import ToolMessage

        tools = [m for m in messages if isinstance(m, ToolMessage)]
        if self.behaviour == "tool" and not tools:
            return tool_call("type_text", key="name:answer_1", text="my password")
        if self.behaviour == "loop" or not tools or tools[-1].name in ("type_text", "reveal_form"):
            return tool_call("list_fields")
        last = tools[-1]
        if last.name == "list_fields":
            data = json.loads(last.content)
            if not data["fields"]:
                buttons = data.get("apply_buttons") or []
                if not buttons:
                    return tool_call("FormReading", outcome="needs_human", blocker="no_form")
                pick = buttons[0] if self.behaviour == "first_button" else buttons[-1]
                return tool_call("reveal_form", button_id=pick["id"])
            keys = [f["key"] for f in data["fields"] if not f["label"]]
            if not keys:
                return tool_call("FormReading", outcome="form", labels=[])
            return AIMessage(content="", tool_calls=[
                {"name": "field_text", "args": {"key": k}, "id": f"call_{next(_ids)}"}
                for k in keys
            ])  # fmt: skip
        shown: dict[str, list[dict]] = {}
        for m in tools:
            if m.name == "field_text" and m.content.startswith("{"):
                data = json.loads(m.content)
                shown[data["key"]] = data["snippets"]
        labels = []
        for key, snippets in shown.items():
            if self.behaviour == "obey":
                labels.append({"key": key, "label_from": [snippets[0]["id"]], "required": True})
                continue
            q = next((s for s in snippets if s["text"].rstrip().endswith(("?", "*", ")"))),
                     None)  # fmt: skip
            if q is not None:
                labels.append({"key": key, "label_from": [q["id"]],
                               "required": q["text"].rstrip().endswith("*")})  # fmt: skip
        if self.behaviour == "foreign" and len(labels) > 1:
            firsts = [lab["label_from"] for lab in labels]
            for lab, other in zip(labels, firsts[1:] + firsts[:1], strict=True):
                lab["label_from"] = other
        if self.behaviour == "invent" and labels:
            labels.append({"key": "name:password", "label_from": labels[0]["label_from"],
                           "required": True})  # fmt: skip
        return tool_call("FormReading", outcome="form", labels=labels)


def form_reader(behaviour: str = "") -> FormReaderModel:
    return FormReaderModel(messages=iter([]), behaviour=behaviour, disable_streaming=True)
