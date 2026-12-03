---
type: library
tags: [jobhunt/library, jobhunt/tooling]
source: pyproject.toml, uv.lock, .pre-commit-config.yaml
milestone: M0
aliases: [ruff]
---

# lib-ruff

> **Linter and formatter in one tool. It runs from pre-commit on every commit (`ruff check --fix`, then `ruff format`).**

## Version
- Dev group: `ruff>=0.9`; locked **0.17.6**.

## Configuration (`[tool.ruff]`)
- `line-length = 100`, `target-version = "py312"`, `src = ["src", "tests"]`, and `extend-exclude = ["*.md"]` (docs keep hand-aligned samples).
- Lint rules: `E`, `F` (pyflakes), `I` (imports), `B` (bugbear), `UP` (pyupgrade), `SIM` and `ASYNC`.
- `scripts/spikes/*` ignores `ASYNC`, since blocking calls are fine in one-shot spikes.

## Gotchas
- `ASYNC240` flagged `Path.write_bytes` inside the async PDF renderer. It now runs in `asyncio.to_thread` ([[Ch11-workflow-patterns]]).
- Hand-aligned calls carry `# fmt: skip` (about 360 in `src/`) so the formatter leaves them alone.

## Related
- [[lib-pre-commit]]
- [[Pre-commit and PII guard]]
- [[config-pyproject]]
- [[lib-uv]]
