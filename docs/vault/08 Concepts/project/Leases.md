---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/concurrency]
source: src/jobhunt/core/applications.py, src/jobhunt/apply/driver.py
milestone: M3
aliases: [lease, take_lease, Busy, lease_owner, lease_until]
---
# Leases

> **In one sentence:** before running an application thread, a process takes a time-limited claim on it with a conditional SQL `UPDATE`, so two processes never advance the same thread at once.

## Why it matters here
The daily run, the console and your CLI can all reach one thread. Advancing it twice in parallel could fill a form twice or race a decision ([[ADR-019-applications-table-leases]]).

## How jobhunt uses it
- `ApplicationStore.take_lease` / `release_lease` in [[core-applications]]: owner is `host:pid`, `LEASE_SECONDS` = 15 min; columns `lease_owner`, `lease_until` in [[table-applications]].
- `apply.driver._run` takes the lease, runs the graph, syncs the row, releases — or raises `Busy` ("being run by …") ([[apply-driver]]).
- The loser: the console **queues** the decision ([[Resume requests queue]]), except a live approval, which is never queued; the CLI is told to try again.
- A crashed holder's lease simply expires.

## The shape
```sql
UPDATE applications SET lease_owner = ?, lease_until = ?
 WHERE id = ? AND (lease_owner IS NULL OR lease_until < ? OR lease_owner = ?)
-- rowcount == 1  ->  the lease is ours
```

## Gotchas
- A lease covers a **run**, not a prompt: two `approve` commands at a confirmation prompt are stopped by the `Finished` check, not the lease.
- The daily run has its own process-wide lock (only one run at a time), separate from per-thread leases.

## Learn more
[[Ch08-interrupts]] · [[Ch16-serving-graphs]] · [[ADR-019-applications-table-leases]] · [[Test suite#test_application.py]]

## Related
[[Threads]] · [[Resume requests queue]] · [[Application stages]] · [[Daily run]] · [[Web console]]
