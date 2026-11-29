"""Live smoke tests: one real call per model role. Costs a fraction of a cent.

Run:  uv run pytest -m live
They use the real config/models.toml + your .env, so after switching a role to
another provider, this is the test that proves the switch works.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from jobhunt.core.models import CHAT_ROLES
from jobhunt.core.services import build_services

pytestmark = pytest.mark.live


class Echo(BaseModel):
    word: str


@pytest.fixture(scope="module")
def services():
    return build_services()


@pytest.mark.parametrize("role", CHAT_ROLES)
async def test_chat_role_structured_output(services, role):
    async with services.budget.atrack(role) as usage:
        model = (await services.models.achat(role)).with_structured_output(Echo)
        out = await model.ainvoke("Return the word 'pong' in the field `word`.")
    assert out.word.lower() == "pong"
    assert usage.usage_metadata, "provider returned no token usage; the budget can't count it"


async def test_embeddings_role(services):
    vec = await services.models.embeddings().aembed_query("Do you require visa sponsorship?")
    assert len(vec) == services.models.config("embeddings").dims
