# Which writer can accept changes after recovery?

Run `python cutover.py` and `python -m unittest -v test_cutover` with Python 3.11+. No AWS account, network or credentials are needed.

```mermaid
flowchart TD
 A["Virginia backup fixture"] --> B["Stage Oregon copy"]
 B --> C{"Fresh, complete and intact?"}
 C -->|No| D["Keep current writer"]
 C -->|Yes| E{"Same lease and revision?"}
 E -->|No| D
 E -->|Yes| F["Change lease inside transaction"]
 F --> G{"Readiness probe?"}
 G -->|No| H["Roll back transaction"]
 H --> D
 G -->|Yes| I["Commit new writer epoch"]
```

## Decision record 02 · Keep one writer

A hostname change alone leaves existing clients connected. Each simulated write must present the current region and a monotonically increasing lease number. A conditional update checks that no write or competing promotion happened since validation. Returning to Virginia increments the number again. An old Virginia client cannot silently resume.

The script reuses the file drill for eligibility and uses two local SQLite connections in the tests. The fixture always checks an east-to-west copy. Returning the lease simulates control of writes only. SQLite supplies one shared authority. It cannot demonstrate quorum during a regional partition or replication of application data. A failed probe is injected before commit.

## Proposed AWS exercise and release plan

1. Platform owner inventories the Virginia AMI, encrypted EBS snapshots, key permissions, network dependencies and Oregon capacity. Keep the destination isolated and block inbound customer traffic. Agree a 60-minute maximum data age and 300-second recovery target as exercise assumptions.
2. Storage owner checks copy completion and access to the destination key. Restore into a restricted subnet, compare checksums and a business record watermark. Start the recovery clock at incident declaration and stop after a verified client write. The local stopwatch covers a smaller interval.
3. Incident lead pauses writes, fences the old writer and verifies the final watermark. If the authoritative lease is unavailable, keep writes paused. Test the destination through a canary before changing routing. Track successful requests, duplicate writes, stale reads, errors and elapsed time.
4. Before new writes, revert routing on failure. After new writes, pause again, reconcile the journal, replicate back and validate a fresh recovery point before switching. Never restore a stale primary over newer changes. Send an impact and next-update time every 15 minutes while unresolved.
5. In a future approved lab, inventory temporary copies, instances and storage before and after the drill. Backup storage, inter-region transfer and idle compute could incur charges. This exercise provisions nothing.

Observed locally: stale, incomplete and corrupt fixtures blocked promotion. The healthy fixture moved the lease from epoch 1 to 2. The old writer was rejected and the return advanced to 3. Six tests also cover concurrent intent, a late write, an unknown scenario and an injected probe failure.

This is an independent extension of the Intellipaat AWS training discussed in [the project overview](README.md). No additional credential or live failover is claimed.
