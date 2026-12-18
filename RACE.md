# Can we switch while writes are arriving?

**Decision: hold the switch if the data changes during validation.** Finish the pending writes, read the new revision and run validation again. A blind retry could transfer ownership on outdated evidence.

This independent Python exercise uses synthetic records and separate SQLite connections sharing one local file. Region names label simulated writers. All measurements are local.

## Evidence

Four writers and a promotion attempt start at one barrier. Across [30 trials](race_results.jsonl), a writer committed first every time. The original promotion stopped each time. All four writes then completed and a fresh promotion succeeded. After switching back, both expired writer tokens were rejected in every trial. Each restored copy matched the source manifest at revision 7 and accepted revision 8 in isolation.

The median time from starting restore through checking the next write was 0.7715 ms. The nearest-rank 95th percentile was 1.174 ms. This tiny seven-record fixture excludes detection, backup, traffic changes and network delay. It cannot establish a cloud recovery time objective.

The barrier does not guarantee both event orders. A [separate controlled test](test_race_lab.py) switches first and confirms all four previous writers are blocked. Another launches two concurrent promotions and requires exactly one winner. See [18 local checks](test_results.txt) covering cutover, journal recovery and concurrency.

## Proposed release decision

| Observation | Owner and action | Evidence before proceeding |
|---|---|---|
| Revision changed | Service owner pauses promotion and drains writes | Recheck current revision and ownership |
| Old token still writes or two promotions win | Engineering lead stops the release and isolates writes | Reconcile the journal before choosing one authority |
| Restored copy differs | Recovery lead discards the candidate and preserves the backup | Compare trusted manifest, revision and next write in isolation |
| Local checks pass | Delivery lead authorises an isolated rehearsal only | Require independent replicas, a partition drill and measured traffic switching before production |

Example stakeholder update: “The switch paused because new records arrived. The original service retained ownership. We will confirm the latest revision and repeat validation before moving traffic.”

## Reproduce

From this directory on Linux with Python 3.12 and a filesystem supporting hard links:

    python -m unittest -v
    python race_lab.py > fresh_results.jsonl

A failed invariant stops the run with a nonzero exit. Confirm 30 complete records. Timing and event order can vary. Each trial removes its temporary databases. No account, cloud resources or additional packages are required.

