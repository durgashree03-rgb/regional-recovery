"""Offline recovery drill for an immutable synthetic website backup."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

PRIMARY = "us-east-1"
STANDBY = "us-west-2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assess(manifest, candidate, age_minutes, elapsed_seconds):
    failures = []
    if manifest["source"] != PRIMARY or manifest["destination"] != STANDBY:
        failures.append("wrong_region")
    if manifest["status"] != "completed":
        failures.append("snapshot_unavailable")
    if not 0 <= age_minutes <= 60:
        failures.append("recovery_point")
    if not 0 <= elapsed_seconds <= 300:
        failures.append("recovery_time")
    if digest(candidate) != manifest["sha256"]:
        failures.append("checksum")
    if b"<h1>Ready</h1>" not in candidate:
        failures.append("content_probe")
    return failures


def restore(root, manifest, age_minutes, clock=perf_counter):
    """Stage bytes on the destination filesystem and atomically switch only after checks."""
    start = clock()
    destination = root / STANDBY
    source = root / PRIMARY / "snapshot"
    if not source.is_file():
        return ["snapshot_missing"]
    with TemporaryDirectory(dir=destination) as scratch:
        staged = Path(scratch) / "index.html"
        staged.write_bytes(source.read_bytes())
        failures = assess(manifest, staged.read_bytes(), age_minutes, clock() - start)
        if not failures:
            os.replace(staged, destination / "index.html")
        return failures


def drill(scenario, size=1024):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for region in (PRIMARY, STANDBY):
            (root / region).mkdir()
        active = root / STANDBY / "index.html"
        active.write_bytes(b"previous version")
        page = b"<h1>Ready</h1>" + b" " * size
        manifest = {"source": PRIMARY, "destination": STANDBY,
                    "status": "completed", "sha256": digest(page)}
        (root / PRIMARY / "snapshot").write_bytes(b"damaged" if scenario == "corrupt" else page)
        if scenario == "pending":
            manifest["status"] = "pending"
        failures = restore(root, manifest, 90 if scenario == "stale" else 30)
        return {"scenario": scenario, "decision": "hold" if failures else "promote",
                "alerts": failures, "previous_preserved": active.read_bytes() == b"previous version"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["healthy", "stale", "corrupt", "pending"])
    args = parser.parse_args()
    outcome = drill(args.scenario)
    print(json.dumps(outcome))
    raise SystemExit(2 if outcome["alerts"] else 0)
