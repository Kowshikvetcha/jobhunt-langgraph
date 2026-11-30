# ADR-027: Reversible masking for text an LLM rewrites; the résumé header is never sent

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M5

## Context
Triage and answers mask private values with a fixed token before any LLM call
(ADR-016): the model only judges, so nothing has to come back. Tailoring is
different: the model's output *becomes* the résumé, and role headings or
bullets may name an employer listed in `data/private_values.txt`. A fixed
token cannot be put back; sending the real values would break ADR-016.

## Options considered
1. **Send unmasked text.** Simplest; private values reach the provider and traces.
2. **Fixed token, then forbid it in the output.** Any bullet naming a private value could never be rewritten.
3. **Numbered placeholders** (`[private-1]`, `[private-2]`), one per distinct value, restored after the model answers.

## Decision
Option 3: `core.pii.Masker`.
- `mask()` replaces each distinct value (case-insensitive, numbers in any spelling, e-mail addresses) with a stable numbered placeholder; `unmask()` restores them.
- The master résumé is masked in a fixed order (summary, then each role heading and its bullets), so the same file always yields the same placeholders: `render` rebuilds the Masker from the file instead of storing the mapping in graph state.
- The header (name, contact lines) is never sent at all.
- A rule rejects any rewritten item using a placeholder its cited sources lack (a value cannot move to another role).
- If the master file changes mid-run (its hash differs), `render` uses the current file's baseline rather than a draft that cites old lines.

## Consequences
- Graph state and checkpoints hold only masked résumé text; real values exist only in the files under `state/artifacts/` (gitignored).
- Masking quality still depends on `data/private_values.txt` listing the values (as for traces and the pre-commit guard).

## Links
- `src/jobhunt/core/pii.py` (`Masker`), `src/jobhunt/tailor/resume.py` (`master_view`)
- `tests/test_tailor_rules.py::test_masker_is_consistent_and_reversible`, `tests/test_tailor_graph.py::test_a_faithful_draft_passes_in_one_round`
- ADR-006, ADR-016
