---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/mail]
source: src/jobhunt/core/gmail.py, src/jobhunt/apply/submit.py, src/jobhunt/core/attempts.py
milestone: M6b
aliases: [OTP, security code, verification code, otp_codes, receipt mail]
---
# Security codes

> **In one sentence:** when a site answers a submit with "enter the code we emailed you", jobhunt reads it from Gmail under strict rules and types it in; a receipt mail can also confirm an unconfirmed submit.

## Why it matters here
Some Greenhouse boards send an 8-character code after Submit. Reading the wrong code, or treating an expired token as "no mail yet", would leave submits in limbo ([[ADR-031-gmail-security-codes]]).

## How jobhunt uses it
- `GmailReader.security_code(since_epoch, company, used)` in [[core-gmail]]: only mail since the click (5 s slack), `OTP_QUERY` subjects, `otp_from_message` — a code within 80 characters after "security code" / "verification code", from a mail naming the company in subject or body, never one already used.
- [[table-otp_codes]] via `AttemptStore.otp_used` / `record_otp` ([[core-attempts]]).
- `_wait_for_code` and `_wait_for_receipt` in [[apply-submit]]; the Greenhouse channel enters it ([[apply-channels-greenhouse]]). `is_receipt` checks the ATS's "thank you" mail.
- `GmailReader.health()` is submit gate 8 (not for Naukri).

## The shape
```python
for code in otp_from_message(text, company, _header(payload, "Subject")):
    if code not in used:
        return code
```

## Gotchas
- The first live code was turned away: the company was named only in the **subject**; now subject + body are checked (code still read from the body).
- After a code, the page often still spun when the wait ended; now 60 s after a code (45 s otherwise), then the receipt mail confirms before you are asked.

## Learn more
[[Ch13-side-effects]] · [[ADR-031-gmail-security-codes]] · [[Runbook - Gmail login]] · [[Test suite#test_submit_flow.py]]

## Related
[[At most once]] · [[Attempt lifecycle]] · [[table-otp_codes]] · [[lib-google-api-python-client]]
