"""ModelRegistry: role name -> LangChain chat model / embeddings, from config.

LEARN: `init_chat_model("openai:gpt-6.2-sol", **options)` returns a
`BaseChatModel` — the same interface whichever provider you name. Everything
LangGraph nodes do with a model (`ainvoke`, `with_structured_output`,
`bind_tools`) is defined on that interface, so the graph code never imports a
provider package. That is what makes this project provider-agnostic.
Docs: https://docs.langchain.com/oss/python/langchain/models
See docs/decisions/ADR-003-model-roles.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter

CHAT_ROLES = ("fast", "smart", "judge")


@dataclass(frozen=True)
class Price:
    input: float = 0.0  # USD per 1M input tokens
    output: float = 0.0  # USD per 1M output tokens

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input + output_tokens * self.output) / 1_000_000


@dataclass(frozen=True)
class RoleConfig:
    role: str
    model: str  # "provider:model", e.g. "openai:gpt-6-luna"
    price: Price = Price()
    requests_per_second: float | None = None
    options: Mapping[str, Any] = field(default_factory=dict)
    dims: int | None = None  # embeddings only

    @property
    def provider(self) -> str:
        return self.model.split(":", 1)[0] if ":" in self.model else "?"


class UnknownRole(KeyError):
    pass


def parse_models_config(raw: Mapping[str, Any]) -> dict[str, RoleConfig]:
    """Turn the merged models.toml dict into RoleConfig objects (keyed by role)."""
    roles: dict[str, RoleConfig] = {}
    for role, spec in (raw.get("roles") or {}).items():
        roles[role] = _role_config(role, spec)
    if emb := raw.get("embeddings"):
        roles["embeddings"] = _role_config("embeddings", emb)
    return roles


def _role_config(role: str, spec: Mapping[str, Any]) -> RoleConfig:
    if "model" not in spec:
        raise ValueError(f"models.toml: role '{role}' has no 'model'")
    price = spec.get("price_per_mtok") or {}
    return RoleConfig(
        role=role,
        model=str(spec["model"]),
        price=Price(float(price.get("input", 0)), float(price.get("output", 0))),
        requests_per_second=spec.get("requests_per_second"),
        options=dict(spec.get("options") or {}),
        dims=spec.get("dims"),
    )


class ModelRegistry:
    """Builds (and caches) one model object per role.

    `overrides` lets tests inject fake models: ModelRegistry(configs, overrides={"fast": fake}).
    """

    def __init__(
        self,
        configs: Mapping[str, RoleConfig],
        overrides: Mapping[str, BaseChatModel | Embeddings] | None = None,
    ) -> None:
        self.configs = dict(configs)
        self._cache: dict[str, Any] = dict(overrides or {})

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any]) -> ModelRegistry:
        return cls(parse_models_config(raw))

    def config(self, role: str) -> RoleConfig:
        try:
            return self.configs[role]
        except KeyError:
            raise UnknownRole(f"no model role '{role}' in config/models.toml") from None

    def chat(self, role: str) -> BaseChatModel:
        """The chat model for a role ("fast", "smart", "judge")."""
        if role not in self._cache:
            from langchain.chat_models import init_chat_model

            cfg = self.config(role)
            kwargs = dict(cfg.options)
            if cfg.requests_per_second:
                # LEARN: a client-side token bucket shared by every call that
                # uses this role, so a fan-out of 200 jobs can't burst past the
                # provider's rate limit.
                kwargs["rate_limiter"] = InMemoryRateLimiter(
                    requests_per_second=cfg.requests_per_second,
                    check_every_n_seconds=0.1,
                    max_bucket_size=max(1, int(cfg.requests_per_second)),
                )
            self._cache[role] = init_chat_model(cfg.model, **kwargs)
        return self._cache[role]

    async def achat(self, role: str) -> BaseChatModel:
        """Async-friendly chat(): the first build happens in a worker thread.

        LEARN: creating a provider client reads files (TLS certificates). Inside
        `langgraph dev`, blocking I/O on the event loop is reported as an error,
        so async nodes should use `await models.achat(role)`.
        """
        if role in self._cache:
            return self._cache[role]
        import asyncio

        return await asyncio.to_thread(self.chat, role)

    def embeddings(self, role: str = "embeddings") -> Embeddings:
        if role not in self._cache:
            from langchain.embeddings import init_embeddings

            cfg = self.config(role)
            self._cache[role] = init_embeddings(cfg.model, **dict(cfg.options))
        return self._cache[role]

    def describe(self) -> list[RoleConfig]:
        return [self.configs[r] for r in sorted(self.configs)]
