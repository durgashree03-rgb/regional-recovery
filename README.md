# Can we safely promote the recovery copy?

[![Recovery checks](https://github.com/durgashree03-rgb/regional-recovery/actions/workflows/checks.yml/badge.svg)](https://github.com/durgashree03-rgb/regional-recovery/actions)

A completed snapshot answers whether a backup exists. A recovery drill asks whether the copy is recent, intact and usable. This lab stages a synthetic page, checks it and keeps the previous page available if any check fails.

## Try a failure in 30 seconds

Python 3.11+ and a temporary directory are sufficient. No AWS account or network access is needed.

```sh
python -m unittest -v
python recovery.py healthy
python recovery.py corrupt
```

The final command intentionally exits 2. Expect `"decision": "hold"`, alerts for `checksum` and `content_probe`, and `"previous_preserved": true`. Try `pending` and `stale` to isolate the other failure modes.

```mermaid
flowchart TD
  A[Virginia synthetic snapshot] --> B[Oregon staging directory]
  B --> C{Region, completion and age pass?}
  C -->|Yes| D{Checksum, probe and time pass?}
  C -->|No| E[Hold and retain active copy]
  D -->|No| E
  D -->|Yes| F[Atomic local replacement]
  E --> G[Emit JSON alert and exit 2]
```

## What happens when writes continue?

In [30 local trials](RACE.md), a write changed the data during validation. All 30 initial switches stopped. After the writes finished, fresh validation allowed promotion. Both expired writer tokens were rejected in every trial. See the [writer checks](CUTOVER.md) and [restore procedure](RESTORE.md). The exercise uses SQLite on one machine and cannot establish an AWS recovery time.

## Independent engineering extension

The Python drill, Terraform policy and [operating plan](OPERATIONS.md) are independent portfolio work developed with AI assistance. They use synthetic bytes and metadata. Course materials, account screenshots and restricted solutions stay private.

- [Python](recovery.py) checks a staged copy using SHA-256 and an application marker. The timer covers staging and reading up to assessment. The directories represent two regions on one machine.
- [Terraform](main.tf) rejects stale, unencrypted or misrouted recovery plans using the built-in terraform_data resource. Run `terraform init -backend=false` then `terraform test` with Terraform 1.7+. All three cases are plan-only. The policy trusts the supplied metadata.
- [Local benchmark](benchmark.py) includes fixture setup and cleanup. It excludes network transfer, EBS hydration and DNS propagation.

**Decision boundary** · A passing check recommends promotion for this single-file exercise. In a real recovery, the incident commander must authorize traffic movement after data reconciliation and dependency checks.

## Training background

In an Intellipaat AWS lab, I configured Apache on EC2 in N. Virginia, copied an AMI to Oregon, verified a second web server and took an EBS snapshot. The local recovery simulation is my independent extension. No live regional failover is claimed.
