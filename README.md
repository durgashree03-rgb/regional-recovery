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

## Academic origin

**Training provider** · Intellipaat  
**Course** · Online Session-EPGC Cloud-BC=231111 B_(AWS)  
**Assignment** · Assignment – EC2 And EFS

The same unit title occurs in other batches. The saved lab evidence documents **EBS** work. I configured an Apache server in N. Virginia, created an AMI, initiated its copy and verified a second web server in Oregon. I attached two 5 GiB volumes, removed one, expanded the other to 10 GiB and recorded a completed snapshot. The original objective was to reproduce a web server and practise block storage operations. A snapshot alone does not establish cross-region data recovery.

Intellipaat separately lists *EPGC in Cloud Computing and DevOps by IHUB Divasampark IIT Roorkee – Project* under *Executive Post Graduate Certification in Cloud Computing and DevOps Evaluation Quiz*. Its evaluation is pending. The lab above is identified by its own session label.

## Independent engineering extension

The Python drill, Terraform policy and [operating plan](OPERATIONS.md) are independent portfolio work developed with AI assistance. They use synthetic bytes and metadata. Course materials, account screenshots and restricted solutions stay private.

- [Python](recovery.py) checks a staged copy using SHA-256 and an application marker. The timer covers staging and reading up to assessment. The directories represent two regions on one machine.
- [Terraform](main.tf) rejects stale, unencrypted or misrouted recovery plans using the built-in terraform_data resource. Run `terraform init -backend=false` then `terraform test` with Terraform 1.7+. All three cases are plan-only. The policy trusts the supplied metadata.
- [Benchmark](benchmark.py) creates and destroys a fresh fixture each iteration. Run `python benchmark.py`. In one local Python 3.12 run of 100 trials per size, the 1 KiB padding case had median 0.280 ms and p95 0.407 ms. The 1 MiB case had median 2.707 ms and p95 3.220 ms. The p95 is the 95th sorted value. These timings include local setup and cleanup. Network transfer, EBS hydration and DNS propagation are outside the measurement.

**Decision boundary** · A passing check recommends promotion for this single-file exercise. In a real recovery, the incident commander must authorize traffic movement after data reconciliation and dependency checks.
