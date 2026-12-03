---
type: library
tags: [jobhunt/library, jobhunt/tooling]
source: pyproject.toml
milestone: M0
aliases: [hatchling, build backend]
---

# lib-hatchling

> **The PEP 517 build backend. It builds `src/jobhunt` into the package that uv installs (editable) into `.venv`, together with the `jobhunt` console script.**

## Version
- `[build-system] requires = ["hatchling"]`, `build-backend = "hatchling.build"`. There is no version range, and `uv.lock` doesn't record it (build requirements aren't locked there). The project itself is locked as `source = { editable = "." }`.

## Configuration
- `[tool.hatch.build.targets.wheel] packages = ["src/jobhunt"]` (the src layout). The package includes the console's templates and static files under `src/jobhunt/web/`.
- `[project.scripts] jobhunt = "jobhunt.cli:app"`: the installer creates `.venv\Scripts\jobhunt.exe`, which the scheduled task calls.

## Why
- No ADR. It is the default backend for a pure-Python src-layout project, with nothing to compile.

## Related
- [[lib-uv]]
- [[config-pyproject]]
- [[Repository layout]]
- [[lib-typer]]
