# 12 — Browser nodes: acting on a real site, and proving what you did

## The problem

Answers and a tailored résumé are not an application until they are in the
company's form. That form lives on someone else's site, in a real browser,
and everything about it is awkward for a graph:

- a browser page is **live state**: it cannot be saved in a checkpoint, and a
  thread may wait days between steps;
- the site is **someone else's code**: it re-renders, hides fields until
  others are answered, and changes its layout without notice;
- a wrong value in a submitted form is a **real-world mistake** you cannot
  take back.

M6a fills the form for real — in a **dry run**: fill, read everything back,
screenshot, never submit — and puts what the form *actually holds* into the
packet you approve. M6b adds the guarded submit on top.

Official docs: [Playwright for Python](https://playwright.dev/python/docs/intro)
(locators, `page.route`, `connect_over_cdp`), and in LangGraph:
[Runtime context](https://docs.langchain.com/oss/python/concepts/context),
[Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution).

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job --> tailor & answers
    tailor --> fill_form
    answers --> fill_form
    fill_form["fill_form: browser — fill, read back, scan, screenshot"] --> prepare
    prepare --> approve{{"approve (pause): résumé + answers + the form as read back"}}
    approve --> submit["submit (dry run until M6b)"] --> record --> E((END))
```

## The concepts

### 1. The browser is a dependency, not state

Like the models (chapter 06), the browser comes from the run's **context**:
`services.browser.page()` hands a node one page for the length of an
`async with`, and tests hand in a `FixtureBrowser` instead
([ADR-028](../decisions/ADR-028-browser-layer.md)):

```python
async with services.browser.page() as page:      # lock -> browser -> our own tab
    report = await greenhouse.fill_form(page, url, plan, ...)
                                                  # tab closed, lock released
```

Nothing about the page goes into state: no handle, no HTML, no screenshot
bytes. State gets a **report** (each field's wanted and read-back value) and
**paths** (`state/artifacts/forms/<job>/<time>/form.png`). A page never
outlives the node that opened it.

### 2. Where a side effect goes in a graph

`fill_form` is a node of its own, after the join and before `prepare`:

- **not inside `approve`** — code before `interrupt()` runs again on every
  resume (chapter 08); a browser there would refill the form each time you
  looked at the packet;
- **not inside `prepare`** — `prepare` stays a pure function of state, so the
  packet and its hash are cheap to rebuild and easy to test;
- **safe to repeat** — a dry run changes nothing on the site, so if the
  process dies mid-fill, `jobhunt continue` simply fills again.

Two kinds of failure, two treatments (as in chapter 04):

| Failure | Example | Treatment |
|---|---|---|
| the environment | browser busy, Chrome not running | **raise**: the run stops, the reason is on the applications row, `continue` retries |
| the form | a field not found, a value that does not stick | **data**: the report says `problems`, you see it in the packet |

### 3. Two ways to get a browser, one lock

| Mode | What | When |
|---|---|---|
| `launch` (default) | a fresh Chrome per form, closed after it, its own empty profile | public ATS forms (Greenhouse) — your own browsers are never touched |
| `attach` | your logged-in automation Chrome over CDP; our own tab, closed after; your tabs never navigated | sites that need your session (Naukri, M7) |

Both sit behind a **cross-process file lock** (`state/browser.lock`, ported
from the old pipeline): the daily runner, the CLI and the console can all
reach `fill_form`, and only one may drive a form at a time. The OS drops the
lock if a process dies, so a crash never leaves it stuck. When something goes
wrong, `snapshot()` saves a full-page screenshot and the HTML under
`state/artifacts/snapshots/<date>/`, so a layout change can be diagnosed
instead of guessed.

### 4. Fill, read back, scan: fail closed

A fill call proves nothing. The filler ([ADR-029](../decisions/ADR-029-greenhouse-dry-run-fill.md)):

1. **fills only from the plan** — your approved answers (`apply/form.py`
   turns them into `FieldPlan`s); it never types anything else;
2. waits for the page to settle, then **reads every field back** — the text
   in an input, the committed value of a dropdown, the checked boxes, the
   attached file's name — and anything it *cannot* read counts as wrong (the
   old pipeline's read-back skipped fields on errors: fail open);
3. **scans the page** for required controls that are still empty and are not
   in the plan, and reports them instead of guessing;
4. takes a screenshot and stops. Self-identification the form does not
   require is "voluntary": if it fails, that is a warning, never a blocker.

The packet carries every field as read back, so your approval (bound to the
packet hash, [ADR-020](../decisions/ADR-020-approval-binding.md)) covers what
the form *held*, not what the code *meant* to type.

### 5. The API is not the page

Greenhouse publishes each form as JSON, and the answers subgraph reads it
(chapter 10). Probing live forms showed what the JSON does not say:

| On the page | In the API |
|---|---|
| a required **Country** picker beside the phone, showing "+91" once chosen | not listed at all |
| the city as a geocoded combobox, `#candidate-location` | under `location_questions`, named `location` |
| the résumé `<input type="file">` **replaced** by the file's name once chosen | `input_file` |
| a Hispanic/Latino select; race appears only after it is answered | one question, `race` |
| EEOC selects `#gender`, `#veteran_status`, ... | under `compliance` |

The filler handles each from what the live page showed; the answers
subgraph now asks the city and EEOC questions too.

### 6. Testing browser code without a live site

`page.route("**/*", handler)` lets a test answer every request the page
makes. The `FixtureBrowser` (tests/browser_fakes.py) runs a **real headless
Chrome** and serves `tests/fixtures/greenhouse_form.html` for the real
Greenhouse URL, so the filler runs unchanged — same clicks, same typing, same
read-back — against a page that cannot change under it and whose Submit
button only sets `window.__submitted`. The fixture copies the live DOM and is
deliberately unkind: a lookalike city ("Example City Heights") listed first,
suggestions that arrive late, a field that drops its value after typing, the
file input that disappears.

### 7. A site that needs your session: attach mode (M7)

Naukri answers a real, logged-in browser only, so its code always asks for
`browser.page(attach=True)`: our own tab in your automation Chrome (over
CDP), your cookies, nothing of yours navigated, our tab closed after, the same
cross-process lock. Two kinds of code use it:

- **a long read in discover**: `scan_site` reads search pages and postings
  ([chapter 04](04-reliability.md) for its idle timeout);
- **a short look in an application**: `read_form` opens the job page and
  reads what it offers (`job_page()`: Apply, Apply on company site, Applied,
  or an expired posting that redirected to a search page). Nothing is clicked
  before your approval ([chapter 13](13-side-effects.md)).

Reading a live site you are logged in to, without changing anything, is how
M7's markup was learned: the Apply button is `#apply-button`, the applied
badge `#already-applied`, the description a `job-desc-container` section, and
the drawer's widgets were read from the old repo's saved pages. The fixtures
([naukri_search.html](../../tests/fixtures/naukri_search.html),
[naukri_job.html](../../tests/fixtures/naukri_job.html)) copy that markup,
and [tests/naukri_site.py](../../tests/naukri_site.py) answers like the site:
a job's page shows "Applied" only after its last answer.

## What a real run looked like

A live data-science posting (13 questions, the city field, 3 EEOC questions,
an optional education block), with your real data on a copy of your state:

| | |
|---|---|
| questions asked | **1** (a background-check question); your facts and bank answered the rest |
| first attempt | 13/15 read back: the résumé read-back failed (the file input is replaced after upload) and race was a warning (behind the Hispanic/Latino select) |
| after two fixes | **15/15 read back**, no problems, no warnings; screenshot checked by eye |
| submit | never pressed (dry run) |

Both fixes went into the fixture too, so the tests now copy the live behaviour.

Naukri in M7, read-only, in your logged-in automation Chrome, on a copy of
your state (nothing clicked):

| | |
|---|---|
| search pages | 2 real pages, 23 fresh postings: the old card parser still reads them; ages like "3+ weeks ago" had never been read (fixed: weeks and months) |
| job pages | 23 read by `job_page()`: 20 offer Apply, 3 "Apply on company site"; an old applied job shows Applied; an expired one redirects to a search page |
| triage (rules only) | on card snippets, 3 of 23 qualified; with full descriptions, 7 of 10, so a new posting is now saved only with its description |
| the drawer | not opened: Apply waits for your approval of a specific job |

## In this repo

| File | What to look at |
|---|---|
| [core/browser.py](../../src/jobhunt/core/browser.py) | `BrowserProvider.page()` (launch / attach), `FileLock`, `snapshot()` |
| [apply/channels/greenhouse.py](../../src/jobhunt/apply/channels/greenhouse.py) | `fill_form`, `pick`, `pick_many`, `pick_location` + `place_score`, `file_name`, `unfilled_required`, `_read_back` |
| [apply/form.py](../../src/jobhunt/apply/form.py) | `form_plan` (answers → plan), `calling_code`, `packet_form` |
| [apply/nodes.py](../../src/jobhunt/apply/nodes.py) | `fill_form`: when not to fill, the page, snapshots on problems |
| [answers/questions.py](../../src/jobhunt/answers/questions.py) | `parse_greenhouse`: `location_questions`, `compliance` |
| [tests/fixtures/greenhouse_form.html](../../tests/fixtures/greenhouse_form.html) | the local copy of the form's DOM |
| [tests/browser_fakes.py](../../tests/browser_fakes.py) | `FixtureBrowser`: real Chrome, routed requests |
| [tests/test_greenhouse_form.py](../../tests/test_greenhouse_form.py) | every field kind, dropped values, unplanned required fields, no submit |
| [tests/test_application_form.py](../../tests/test_application_form.py) | questions → answers → filled form in the packet → approval |
| [discover/sources/naukri.py](../../src/jobhunt/discover/sources/naukri.py) | `job_page`, `open_posting`, `scan`, `parse_cards` (M7) |
| [apply/channels/naukri.py](../../src/jobhunt/apply/channels/naukri.py) | the drawer: `wait_next`, `write`, `run_drawer`, `reread` (M7) |
| [tests/naukri_site.py](../../tests/naukri_site.py) | a fake naukri.com that remembers applications (M7) |

## Gotchas we hit

- **A throwaway browser looks like a bot.** "launch" starts Chrome with a fresh
  profile through Playwright, which marks it as automation-controlled
  (`navigator.webdriver` is true). On the first live day every Greenhouse
  submit from it drew an emailed "confirm you're a human" code. Your own
  automation Chrome, attached over CDP, is a normal persistent profile
  (`navigator.webdriver` false); forms now run there (ADR-043), and jobhunt
  starts it when it is not running. Faking a human (stealth patches, fake
  mouse movement) was ruled out: the checks are there to find a person.

- **The file input disappears.** After a file is chosen, Greenhouse replaces
  the `<input type="file">` with the file's name. Reading `input.files`
  found nothing; the read-back now reads the name display.
- **The country shows as "+91".** The read-back accepts the calling code,
  derived from your own facts (`phone` vs `phone_e164`), never a fixed table.
  The old filler hard-coded "India" and "+91".
- **A lookalike city.** Prefix matching took "Example City Heights" for
  "Example City". `place_score` accepts only the city itself (followed by a
  comma) and prefers the suggestion naming your state and country.
- **Values that vanish.** A React re-render can drop a value a moment after
  typing. The filler waits half a second before reading back, so the drop is
  caught rather than read in passing.
- **Waiting for a menu that is already open.** A missing option cost 8 s per
  field; the wait now ends shortly after options appear and none match.
- **Race hides behind another question.** A declined race question is
  declined at the Hispanic/Latino select, and read back there.
- **Real Chrome is slow in tests** (~5 s each): the upload pause is patched
  out, and Chrome availability is checked once per session.
- **The old scheduled task.** `launch` mode never touches your automation
  Chrome, so M6a could run while the old 09:30 task is still on; `attach`
  mode (M7) needs it off.

## Try it

```powershell
uv run jobhunt doctor                              # "form browser: launch (chrome, headless)"
uv run jobhunt apply <greenhouse job id>           # tailor + answers + fill (dry run)
uv run jobhunt review 1 --open                     # every field as read back; opens the screenshot
uv run jobhunt approve 1                           # still a dry run: nothing is submitted
uv run pytest tests/test_greenhouse_form.py        # the filler against the local fixture
```

To watch the browser work, put `headless = false` under `[browser]` in
`data/preferences.toml`.

Experiments:
1. Set `READBACK_SETTLE_MS = 0` in `apply/channels/greenhouse.py` and run
   `test_a_value_the_page_drops_is_caught` a few times. Why does it pass
   *sometimes*, and why is that worse than failing?
2. Replace `place_score` with a plain `startswith` and run the filler tests.
   Which assertion catches it, and what would have been typed on a real form?
3. Add `await page.click("button[type=submit]")` at the end of `fill_form`
   and run the tests. Which assertion fails? (Then remove it.)
