---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/apply/nodes.py, src/jobhunt/apply/submit.py, src/jobhunt/apply/state.py
milestone: M3
aliases: [packet, packet_hash, approval binding, Decision.packet_hash]
---
# Approval packet hash

> **In one sentence:** `prepare` hashes everything the approval shows (the packet), your approval carries the hash of the packet you saw, and `submit` refuses if they differ.

## Why it matters here
The form or résumé can change between your look and the click (a new question, a refill). An old approval must never send a new form ([[ADR-020-approval-binding]]).

## How jobhunt uses it
- `prepare` in [[apply-nodes]] builds the packet — job, triage verdict, channel, tailored résumé (including its PDF `sha256`), answers, the form **as read back**, mode — and `packet_hash(packet)` = SHA-256 of sorted JSON, first 16 hex chars.
- `approve` loops: an approval whose `packet_hash` does not match is re-asked with an error ([[Interrupts]]).
- `submit` gate 1 ([[apply-submit]]) checks again; `claim` stores the hash on the attempt ([[table-attempts]]).
- `jobhunt review` and the console show the hash; `Decision.packet_hash` ([[apply-state]]) carries it back.

## The shape
```python
def packet_hash(packet: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest()[:16]
```

## Gotchas
- Every loop back to approval (form changed, Naukri asked a new question) produces a new packet and hash: nothing is sent without your answer to *that* packet.
- `approve` resets `outcome` to `None` on every decision so a stale outcome cannot survive a re-approval.

## Learn more
[[Ch08-interrupts]] · [[Ch12-browser-nodes]] · [[ADR-020-approval-binding]] · [[Test suite#test_application.py]]

## Related
[[Read-back]] · [[Content-addressed artifacts]] · [[At most once]] · [[Interrupts]] · [[Safety model]]
