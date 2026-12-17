# Recovery decision record and delivery plan

## ADR 001 · Stage before switching

Choose a staged copy and a same-filesystem atomic rename. Overwriting the active page while copying risks serving a partial file. This costs temporary disk space. A single rename offers no transaction across multiple files, no post-switch rollback history and no protection against a compromised manifest. Keep a separate trusted, versioned manifest and a previous release in a real environment.

## Proposed AWS design

```mermaid
flowchart TD
  A[Virginia EC2 and EBS] --> B[Application-consistent snapshot]
  B --> C[Copy with Oregon KMS key]
  C --> D[Restore in isolated Oregon subnet]
  E[Versioned AMI] --> D
  D --> F{Read-only verification}
  F -->|Fail| G[Keep existing route and alert]
  F -->|Pass| H[Owner approves Route 53 change]
```

The diagram is a proposal. This repository makes zero AWS calls. A cold standby avoids idle compute but increases recovery time. Account for retained snapshots, cross-region copying, keys and test compute before authorizing a live exercise.

## Incident runbook

1. The on-call engineer records incident start, last good write and backup timestamp in UTC. Page the incident commander on any failed gate. A missing file or IO exception also blocks release.
2. Stop writes or establish a single writer. Check copying has completed, the target role can decrypt, and the target region has the correct image and dependencies. Treat 60 minutes of data loss and five minutes to restore as exercise targets pending owner approval.
3. Restore into isolation. Verify an independent hash, read-only application checks and record counts. Measure recovery until clients can read the service. The local timer covers only part of this interval.
4. The delivery lead communicates impact, decision and next update time. After explicit approval, shift a small share of traffic, observe error rate and reconcile writes before widening traffic.
5. Roll back routing on failed checks while writes are frozen. Once new writes exist, pause and reconcile before reversing. Confirm one writer, record the timeline, retain evidence and remove temporary resources after review.

## Risk register and milestones

| Risk | Owner | Control and exit evidence |
| --- | --- | --- |
| Stale or corrupt copy | Platform | Repeat blocked and healthy cases in CI |
| Lost key access | Security | Demonstrate least-privilege restore in a separately approved sandbox |
| Conflicting writes | Application lead | Fence the old writer and reconcile the journal |
| Unexpected charges | Delivery lead | Keep the exercise offline until a cost review approves cloud use |

Phase one covers local restore and policy tests. Phase two requires independently signed manifests, structured alert routing and restore from a versioned backup. A cloud exercise depends on budget and access approval. Report actual times only after the incident owner signs off.

**Example update** · The recovery copy failed validation. Traffic stays on the current version. Platform engineering is checking the previous backup. The next update is due in 15 minutes.
