# ADR-034: Forms nothing here should fill are handed to you, and your "applied" is recorded

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6c

## Context
Some applications cannot or should not be automated: Workday and similar sites
want an account and several steps; a form may ask for a password; a site may
show a bot check (captcha), which this project never solves or works around;
the form agent may give up. Until M6c such jobs went to the ordinary approval
with "not supported" and, if approved, ended as "approved, nothing submitted":
nothing recorded that you then applied yourself, so the same job could be
started again later.

## Options considered
1. **Skip them** (record and end). You lose jobs you may want.
2. **The ordinary approval** with a note. "Approve" would mean nothing here.
3. **A pause of its own**: you apply by hand with the tailored résumé, then say "applied" or "skipped"; "applied" is recorded like a confirmed submit.

## Decision
Option 3.
- `fill_form` reports `handoff` (with the reason) for channel `handoff`: set by `load_job` for an unsupported ATS, or by `read_form` for an account, a captcha, an off-site form, or an agent that could not read the form.
- `route_after_prepare` sends it to the `handoff` interrupt (`HandoffAnswer`: `applied` | `skipped`, a note). The node only builds the payload and reads the answer (chapter 08); `record` does the rest.
- `applied` -> outcome `applied_by_you`, stage `done`, and `AttemptStore.record_manual`: a `confirmed` attempt ("applied by hand"), safe to repeat. The partial unique index and `already_applied` (ADR-030) then refuse this job, and the same role at the same company under another id.
- `skipped` -> outcome `skipped_by_you`, stage `rejected`, nothing recorded as sent.
- CLI: `jobhunt done <#> applied|skipped [--note]`; `approve`/`reject` on a hand-off explain this command.
- No answers are resolved for a hand-off (no questions pause before it); the tailored résumé is still built.

## Consequences
- Every job ends in a known state, including the ones you send yourself.
- The daily runner (M9) can prepare hand-offs; they wait for you like approvals.
- `jobhunt attempts` lists hand-applied jobs next to submitted ones.

## Links
- `src/jobhunt/apply/nodes.py` (`handoff`, `_record_handoff`), `src/jobhunt/core/attempts.py` (`record_manual`)
- `tests/test_portal_flow.py` (Workday hand-off, skip, a form that needs an account)
- ADR-030 (attempts), ADR-032, ADR-033
