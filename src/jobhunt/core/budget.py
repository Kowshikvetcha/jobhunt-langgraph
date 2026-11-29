"""Daily LLM budget with a hard stop.

Every LLM call made inside `budget.track(role)` is measured with LangChain's
usage-metadata callback, priced with that role's price from models.toml, and
written to the `llm_usage` table. Before each call the day's spend is checked;
at the cap, `BudgetExceeded` is raised and the node decides what to do (e.g.
leave a job untriaged until tomorrow).

LEARN: `get_usage_metadata_callback()` is a context manager that registers a
callback handler for every chat model invoked inside it — including models
invoked deep inside a LangGraph node — and sums `AIMessage.usage_metadata`
(input/output tokens) per model name. No provider-specific code needed.
Docs: https://docs.langchain.com/oss/python/langchain/models (token usage)
See docs/decisions/ADR-008-llm-budget.md.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import sqlite3
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass

from langchain_core.callbacks import UsageMetadataCallbackHandler, get_usage_metadata_callback

from jobhunt.core.models import Price


class BudgetExceeded(RuntimeError):
    """Today's LLM spend reached the cap; no more LLM calls today."""


@dataclass
class UsageRow:
    role: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class BudgetTracker:
    def __init__(
        self,
        conn: sqlite3.Connection,
        daily_usd_cap: float,
        prices: dict[str, Price],
        today: Callable[[], dt.date] = dt.date.today,
    ) -> None:
        self._conn = conn
        self._lock = threading.Lock()  # sqlite3 connection shared across to_thread calls
        self.cap = daily_usd_cap
        self.prices = prices
        self._today = today

    # ---------- queries ----------
    def spent_today(self) -> float:
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) FROM llm_usage WHERE day = ?",
                (self._today().isoformat(),),
            ).fetchone()
        return float(row[0])

    def remaining(self) -> float:
        return max(0.0, self.cap - self.spent_today())

    def by_role_today(self) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                """SELECT role, model, SUM(input_tokens) AS input_tokens,
                          SUM(output_tokens) AS output_tokens, SUM(cost_usd) AS cost_usd,
                          COUNT(*) AS calls
                   FROM llm_usage WHERE day = ? GROUP BY role, model ORDER BY role""",
                (self._today().isoformat(),),
            ).fetchall()

    # ---------- enforcement ----------
    def ensure_available(self) -> None:
        spent = self.spent_today()
        if spent >= self.cap:
            raise BudgetExceeded(f"daily LLM budget reached: ${spent:.4f} of ${self.cap:.2f}")

    def record(self, role: str, handler: UsageMetadataCallbackHandler) -> list[UsageRow]:
        price = self.prices.get(role, Price())
        rows = [
            UsageRow(
                role=role,
                model=model,
                input_tokens=int(usage.get("input_tokens", 0)),
                output_tokens=int(usage.get("output_tokens", 0)),
                cost_usd=price.cost(
                    int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
                ),
            )
            for model, usage in handler.usage_metadata.items()
        ]
        if rows:
            day = self._today().isoformat()
            with self._lock, self._conn:
                self._conn.executemany(
                    "INSERT INTO llm_usage(day, role, model, input_tokens, output_tokens, cost_usd)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        (day, r.role, r.model, r.input_tokens, r.output_tokens, r.cost_usd)
                        for r in rows
                    ],
                )
        return rows

    @contextmanager
    def track(self, role: str) -> Iterator[UsageMetadataCallbackHandler]:
        """Sync version: check the cap, measure calls inside the block, record them."""
        self.ensure_available()
        with get_usage_metadata_callback() as handler:
            try:
                yield handler
            finally:
                self.record(role, handler)

    @asynccontextmanager
    async def atrack(self, role: str) -> AsyncIterator[UsageMetadataCallbackHandler]:
        """Async version for async nodes: the SQLite I/O runs in a worker thread.

        LEARN: `langgraph dev` runs with *blocking-call detection* — a sync DB or
        file call made directly inside an async node raises an error there.
        `asyncio.to_thread` moves that I/O off the event loop.
        """
        await asyncio.to_thread(self.ensure_available)
        with get_usage_metadata_callback() as handler:
            try:
                yield handler
            finally:
                await asyncio.to_thread(self.record, role, handler)
