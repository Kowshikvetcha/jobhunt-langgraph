---
type: library
tags: [jobhunt/library, jobhunt/validation]
source: pyproject.toml, uv.lock
milestone: M0
aliases: [pydantic, BaseModel]
---

# lib-pydantic

> **Data validation: typed settings, the schemas LLMs must answer in, and the shape of every human answer to an interrupt.**

## Version
- `pydantic>=2.9` (runtime); locked **2.14.4**.

## Three jobs here
| Job | Modules | Examples |
|---|---|---|
| Settings | [[core-settings]], [[answers-facts]] | `AppSettings` built from merged TOML; `Field(ge=, le=, gt=)` bounds; `model_validator`; the `Facts` model for `facts.toml` |
| LLM output schemas | [[triage-prompts]], [[tracker-prompts]], [[tailor-prompts]], [[answers-prompts]], [[playground-jd-summary]], [[apply-form-agent]] | `FitAssessment`, `JudgeVerdict`, `MailBatch`, `Draft`, `FactCheck`, `Proposal`, `AnswerCheck`, `JDSummary`, `FormReading` |
| Interrupt resume values | [[apply-state]], [[answers-state]], [[apply-submit]] | `Decision`, `HandoffAnswer`, `QuestionsReply`, `SentAnswer` passed as `interrupt(..., response_schema=...)` |

## Why
- [[ADR-006-personal-data]]: public defaults plus private overrides, validated in one place.
- [[ADR-014-rules-first-llm-facts]]: the LLM returns structured facts and code decides.
- [[ADR-020-approval-binding]]: `Decision.packet_hash` binds an approval to a packet.

## Gotchas
- State stores `model_dump()` dicts, not model objects, so checkpoints stay JSON-serialisable.
- An invalid resume value raises `ValidationError`, nothing is saved, and the thread keeps waiting. [[apply-driver]] doesn't record it as an error.
- [[tailor-nodes]] catches `ValidationError` / `OutputParserException` from a malformed draft.

## Related
- [[Structured output]]
- [[Interrupts]]
- [[config-settings]]
- [[lib-pydantic-settings]]
- [[lib-langchain]]
