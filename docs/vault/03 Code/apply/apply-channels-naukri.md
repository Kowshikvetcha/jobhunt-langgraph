---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/naukri, jobhunt/browser]
source: src/jobhunt/apply/channels/naukri.py
milestone: M7
aliases: [apply/channels/naukri.py, jobhunt.apply.channels.naukri, Naukri drawer, run_drawer, DrawerResult]
---

# apply-channels-naukri

> **Naukri's Apply button and its chat drawer of recruiter questions, driven only after your approval and stopped before any Save it may not make.**

## Purpose

On Naukri the questions are not known before applying: **Apply** either applies at once or opens a drawer that asks questions one by one, each sent with **Save**; the last Save applies. So the approval comes before the Apply click, the click is recorded first (it may be the application), drawer answers may come only from what you approved, rules over your facts or your saved answers, and any other question closes the drawer **before** its Save. A read-only check in M7 showed that every drawer the old system closed still offered Apply on its job page: closing sends nothing.

## Where it sits

- Driven by `_apply_on_naukri` in [[apply-submit]], which passes in the `answer` callable (`_drawer_answerer`) and records the click via [[core-attempts]].
- Reuses `APPLY`, `SETTLE_MS`, `body_text`, `job_page` from [[discover-sources-naukri]] (the job page classifier also used by `read_form` in [[apply-nodes]]).
- Not part of `channels.module()`: Naukri has its own path in both `fill_form` and `submit`.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `PANEL`, `SUCCESS_RE`, `GREETING_RE`, `RESUME_STEP_RE` | const | the drawer selector; "Applied to …"; the greeting; a résumé-upload step (word-bounded) |
| `DrawerQuestion` | dataclass | `label`, `kind` (text / select / multiselect / file), `options`, `optional` ("Skip this question" shown) |
| `Answerer` | type | `async (DrawerQuestion) -> (value, source)`; `(None, why)` when nothing may answer |
| `DrawerResult` | dataclass | `outcome: applied \| stopped \| unclear`, `evidence`, `steps`, `stopped_at` |
| `norm` | function | casefold, punctuation out, whitespace collapsed |
| `READ_JS`, `read_drawer` | const / async | recruiter messages, the current widget (radios, checkboxes, chips, text box), skip link, uploader |
| `success_text` | async | the "Applied to …" evidence |
| `wait_next(page, seen, wait_s)` | async | `applied`, the first **new** stable question, or `nothing` |
| `_click_option`, `CHECKED_JS`, `write` | async | put an answer in; return what the drawer then holds |
| `landed(kind, value, got)` | function | the read-back check for the drawer |
| `click_save`, `click_skip`, `close_drawer`, `click_apply`, `reread` | async | the page actions (Save clicks its wrapper, forced if needed) |
| `_stopped(steps, why, q, ask)` | function | a `stopped` result; `ask=True` when the question goes to you |
| `run_drawer(page, answer, resume=..., max_steps, wait_s)` | async | the loop after the Apply click; never raises for a page surprise |

## How `run_drawer` works

```mermaid
flowchart TD
    W[wait_next] -- applied --> A([applied])
    W -- nothing --> U([unclear])
    W -- question --> N{too many steps?}
    N -- yes --> C1[close drawer] --> S([stopped])
    N -- no --> R{résumé step?}
    R -- yes --> UP[upload tailored PDF, Save] --> W
    R -- no --> Q[answer q]
    Q -- nothing & optional --> SK[Skip] --> W
    Q -- nothing & required --> C2[close before Save] --> S2([stopped, ask you])
    Q -- value --> WR[write + landed?]
    WR -- no --> C3[close] --> S
    WR -- yes --> SV[Save unless chip] --> W
```

[[apply-submit]] then reads the job page again: "Applied" → confirmed; stopped and the page offers Apply → withdrawn (not sent), and an `ask` stop becomes `new_questions` for `answers_again`; anything else → unconfirmed, and you are asked.

## Design decisions

[[ADR-036-naukri-apply-after-approval]] · [[ADR-035-naukri-scan-in-the-browser]] · [[ADR-030-live-submit-protocol]] · [[ADR-028-browser-layer]]

## Concepts used

[[At most once]] · [[Write-ahead record]] · [[Read-back]] · [[Launch vs attach]] · [[Answer bank]] · [[Facts file]] · [[Fail closed]]

## Libraries

[[lib-playwright]] · [[lib-chrome-cdp]] · [[lib-python-stdlib]]

## Config and data

[[config-settings]] (`[naukri] drawer_max_steps`, `drawer_wait_seconds`)

## Tests

[[Test suite#test_naukri_flow.py]] · [[Test fakes and fixtures]] (a drawer fixture built from Naukri's own markup)

## Gotchas

- `# LEARN:` the fix for the old stale-read race: `seen` counts the recruiter messages on screen when we answered; only a message beyond them is the next question, and only once it stayed the same for two polls (the drawer renders the greeting first).
- A chip may send itself: there is nothing to read back and no Save to click.
- Naukri's Save is a `div` whose wrapper intercepts pointer events: click the wrapper, forced if needed.
- The résumé step uploads the tailored PDF you approved; otherwise Naukri sends the résumé on your Naukri profile.

## Related

[[pkg-apply-channels]] · [[apply-submit]] · [[discover-sources-naukri]] · [[answers-nodes]] · [[Ch13-side-effects]] · [[Ch08-interrupts]] · [[ADR-036-naukri-apply-after-approval]]
