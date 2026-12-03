---
type: module
tags: [jobhunt/module, jobhunt/discover]
source: src/jobhunt/discover/sources/text.py
milestone: M1
aliases: [discover/sources/text.py, jobhunt.discover.sources.text, html_to_text]
---
# discover-sources-text

> HTML to plain text for job descriptions, with a fast path for the entity-heavy, double-escaped HTML some boards return.

## Purpose
Every board and feed delivers its description as HTML. Triage's regexes and the LLM prompts want
plain text with paragraph breaks kept. Ported from the old repo's `html_to_text`, then made faster
after profiling showed HTML conversion was a real share of a discover run ([[Ch03-parallelism]]).

## Where it sits
- Used by [[discover-sources-boards]] and [[discover-sources-feeds]] (every JD) and the JD fetchers.
- Also used by [[core-gmail]] to turn HTML mail bodies into text for the tracker.

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `_COMMON_ENTITIES` | const | `&lt;`, `&gt;`, `&quot;`, `&#39;` and their characters |
| `_fast_unescape(text)` | function | same result as `html.unescape`, much faster on entity-heavy input: plain `str.replace` for the common entities first, `unescape` only if an `&` remains |
| `html_to_text(html)` | function | unescape → `<br>` and closing block tags (`p`, `li`, `ul`, `ol`, `div`, `h1-6`, `tr`) become newlines → strip all tags → unescape text entities → collapse spaces and 3+ newlines |

## How it works
Greenhouse returns entity-escaped HTML (`&lt;p&gt;...`), so the text is unescaped *first* (tags
become real tags), stripped, and unescaped *again* for entities inside the text.

## Design decisions
- [[ADR-011-postings-out-of-state]] — the same performance review (profiling the first real runs) that moved JDs into their own table.

## Libraries
[[lib-python-stdlib]] (`re`, `html.unescape`).

## Tests
[[Test suite#test_sources.py]] — `test_greenhouse_double_escaped_html_becomes_text`, `test_fast_unescape_matches_stdlib`.

## Gotchas
- `html.unescape` calls a Python function per entity; it profiled at about 4 million calls per discover run. `str.replace` runs in C.
- `&amp;` is deliberately left to `unescape`, and the replaced characters cannot start a new entity, so nothing is decoded twice (`&amp;lt;` stays `&lt;`).
- Async parallelism hides *waiting*, not CPU *work*: this was one of the two real costs the profiler found.

## Related
[[pkg-discover-sources]] · [[discover-sources-boards]] · [[discover-sources-feeds]] · [[core-gmail]] · [[Ch03-parallelism]]
