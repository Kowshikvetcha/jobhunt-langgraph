---
type: table
tags: [jobhunt/table, jobhunt/apply]
source: src/jobhunt/core/db.py
milestone: M6
aliases: [otp_codes]
---

# table-otp_codes

> **Security codes already entered into a form, so an old emailed code is never used twice.**

Added by migration **5** (M6b) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `code` | TEXT PK | the code as read from Gmail |
| `attempt_id` | INTEGER, FK → [[table-attempts]] | the submit it was used for |
| `used_at` | TEXT NOT NULL | when |

## Indexes

Primary key only.

## Who reads / writes

- **Writes:** `AttemptStore.record_otp()` in [[core-attempts]], from [[apply-submit]] after entering a code.
- **Reads:** `AttemptStore.otp_used()` — [[apply-submit]] skips any code in this set when polling Gmail via [[core-gmail]].

## Why

Some ATSs (notably Greenhouse) email a security code after the submit click. Polling the inbox can see an
older mail with a code from an earlier attempt; excluding used codes makes the newest *unused* code the
only candidate ([[Security codes]], [[ADR-031-gmail-security-codes]]).

## Related

- [[Security codes]]
- [[ADR-031-gmail-security-codes]]
- [[table-attempts]]
- [[core-gmail]]
- [[apply-submit]]
- [[Domain database]]
