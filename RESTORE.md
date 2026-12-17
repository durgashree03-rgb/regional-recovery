# Can the restored database accept the next write?

[The lease exercise](CUTOVER.md) checks which writer can change data. This separate exercise checks the contents of a restored SQLite database. Both run locally using synthetic records.

Run `python -m unittest -v test_restore_journal` followed by `python restore_journal.py` on a local Linux filesystem supporting hard links.

```mermaid
flowchart TD
 A["Committed journal"] --> B["SQLite backup"]
 B --> C["Keep manifest separately"]
 B --> D["Restore to isolated file"]
 C --> E{"Digest, integrity and watermark match?"}
 D --> E
 E -->|No| F["Discard candidate"]
 E -->|Yes| G["Publish to unused slot"]
 G --> H["Reopen and test next write in isolation"]
```

**Decision record 03 · Compare logical records before promotion.** A database can open and still contain outdated or changed records. The manifest includes the expected lease state and a SHA-256 digest over the ordered journal. The restore checks database integrity, contiguous revisions, the manifest and the minimum revision supplied by the operator. A same-filesystem hard link publishes the validated file without overwriting an existing slot. The isolated write uses the restored lease for a disposable test. Never connect this copy to live traffic.

## Local results

| Rows | Median restore and validation time across three trials |
| ---: | ---: |
| 100 | 0.828 ms |
| 10,000 | 21.206 ms |
| 100,000 | 200.798 ms |

[Raw timings](restore_results.jsonl) include copying to the staged database, validation and publishing the file. The timer excludes source preparation, snapshot creation, reopening and the final write. The script verifies those last two steps separately. Six tests cover reopening, stale records, an altered region, a missing journal entry, an existing target and an unreadable backup.

**Operator decision.** If the required revision is ahead of the restored copy, stop and locate newer data. If the digest differs, preserve the original backup for investigation and use a separate known-good copy. A missing trusted manifest blocks acceptance. This lab assumes a trusted manifest in memory. Real use needs independently protected evidence, key access checks, storage durability and traffic tests. These timings cannot establish an AWS recovery target.
