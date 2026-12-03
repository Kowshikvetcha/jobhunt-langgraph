---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/tracker/nodes.py, src/jobhunt/tracker/prompts.py
milestone: M8
aliases: [batch classification, several items per call, cross-talk, MailBatch]
---
# Batched classification

> **In one sentence:** sorting many items with an LLM by putting several in one call (here 6 emails), then checking every answer item by item for gaps, duplicates and cross-talk.

## Why it matters here
One call per email pays the system prompt per email; `abatch` hides everything in one node. Batches over `Send` keep per-batch retries and traces while paying instructions once per batch ([[ADR-037-tracker-rules-batched-llm-code-match]]).

## How jobhunt uses it
- `screen` cuts pending mail into chunks of `[tracker] batch_size` (6); `route_classify` sends one `Send("classify", ClassifyTask)` per **batch** ([[tracker-nodes]]).
- `classify` → `sort_texts(services, role, texts)`: one `with_structured_output(MailBatch)` call on masked excerpts with short ids (`e1`); also the target of the mail eval.
- `prompts.check` ([[tracker-prompts]]): every id answered exactly once; each answer's quote must appear in **that** email; a company or title the email lacks is blanked.
- A failing answer is asked again **alone**, once; still wrong → `unclassified`. `classify_failed` leaves the batch pending.

## The shape
| Option | Good | Watch out |
|---|---|---|
| `Send` per item | per-item policies | most tokens |
| `model.abatch` | little code | one node, one failure policy |
| several per call | cheapest | left-out items, cross-talk |

## Gotchas
- `--batch 14 --repeat 3` in the mail eval: 42/42, no cross-talk — measured, not argued.
- Budget mid-run: checked answers are kept, unsorted mail stays `pending`.

## Learn more
[[Ch15-classification-streaming]] · [[ADR-037-tracker-rules-batched-llm-code-match]] · [[Test suite#test_tracker.py]]

## Related
[[Send fan-out]] · [[Rules-first funnel]] · [[Prompt injection defence]] · [[Tracker (graph)]] · [[Job progress stages]]
