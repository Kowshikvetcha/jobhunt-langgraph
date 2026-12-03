---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/storage]
source: src/jobhunt/tailor/nodes.py, src/jobhunt/tailor/render.py
milestone: M5
aliases: [content-addressed, hash-named folder, sha256 résumé]
---
# Content-addressed artifacts

> **In one sentence:** a tailored résumé's folder is named by the SHA-256 of its own Markdown, so writing it again rewrites the same files instead of piling up copies.

## Why it matters here
`render` is the tailor's only side-effect node and may run twice (retry, resumed crash). Naming output by content makes that harmless, and hashing the PDF binds your approval to that exact file ([[ADR-025-pdf-and-artifacts]]).

## How jobhunt uses it
- `render` in [[tailor-nodes]]: `artifacts/resumes/<job>/<md sha[:10]>/` holds `.md`, `.html`, `.diff` and the PDF from a separate headless Chrome ([[tailor-render]], [[Artifacts folder]]).
- The tailored record carries the PDF's own `sha256`; it goes into the packet, so the [[Approval packet hash]] covers that file.
- `submit` refuses if the résumé file's hash changed since you approved ([[apply-submit]], gate 5).

## The shape
```python
md_sha = hashlib.sha256(tailored_md.encode("utf-8")).hexdigest()
folder = settings.paths.artifacts / "resumes" / safe_name(state["job_id"]) / md_sha[:10]
```

## Gotchas
- PDFs are not byte-reproducible (Chrome writes a creation date): the folder uses the **Markdown** hash, the packet the **PDF** hash.
- If `data/resume_source.md` changed mid-run, `render` uses the current file as baseline rather than a stale draft.

## Learn more
[[Ch11-workflow-patterns]] · [[ADR-025-pdf-and-artifacts]] · [[Test suite#test_tailor_graph.py]]

## Related
[[Artifacts folder]] · [[Approval packet hash]] · [[Tailor (subgraph)]] · [[At most once]]
