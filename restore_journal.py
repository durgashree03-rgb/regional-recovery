"""Validate a private staged copy against a separately retained snapshot manifest."""
import json
import os
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from cutover import create, write, PRIMARY, STANDBY, state


def manifest(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database damaged")
    writer, epoch, revision = state(db)
    if writer not in (PRIMARY, STANDBY) or epoch < 1 or revision < 0:
        raise ValueError("Invalid writer state")
    digest = sha256()
    count = 0
    for count, row in enumerate(db.execute(
            "SELECT revision,epoch,region FROM journal ORDER BY revision"), 1):
        if row[0] != count or not 1 <= row[1] <= epoch or row[2] not in (PRIMARY, STANDBY):
            raise ValueError("Journal discontinuity")
        digest.update(json.dumps(row).encode() + b"\n")
    if count != revision:
        raise ValueError("Watermark mismatch")
    return {"state": [writer, epoch, revision], "sha256": digest.hexdigest()}


def snapshot(db, path):
    if db.in_transaction or path.exists():
        raise ValueError("Require committed source and new backup path")
    with closing(sqlite3.connect(path)) as backup:
        db.backup(backup)
        return manifest(backup)


def recover(path, expected, destination, minimum_revision):
    # Only use trusted, isolated lab files. Never replace a running database.
    if destination.exists() or minimum_revision < 0:
        raise ValueError("Need an unused recovery slot and a valid watermark")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        candidate = Path(tmp) / "candidate.db"
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(candidate)) as target:
                source.backup(target)
                observed = manifest(target)
        if observed != expected or observed["state"][2] < minimum_revision:
            raise ValueError("Reject modified or outdated backup")
        os.link(candidate, destination)
        return observed


def exercise(n):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        source, copy, restored = [root / f"{name}.db" for name in ("primary", "snapshot", "restore")]
        with closing(sqlite3.connect(source)) as db:
            create(db)
            with db:
                db.executemany("INSERT INTO journal VALUES (1,?,?)", ((PRIMARY, i) for i in range(1, n+1)))
                db.execute("UPDATE lease SET revision=?", (n,))
            expected = snapshot(db, copy)
        start = perf_counter()
        recover(copy, expected, restored, n)
        elapsed = (perf_counter() - start) * 1000
        with closing(sqlite3.connect(restored)) as db:
            if manifest(db) != expected:
                raise ValueError("Reopened data differs")
            write(db, PRIMARY, 1)
            if state(db)[2] != n + 1:
                raise ValueError("Isolated write failed")
        return round(elapsed, 3)


if __name__ == "__main__":
    for size in (100, 10000, 100000):
        times = [exercise(size) for _ in range(3)]
        print(json.dumps(dict(rows=size, restore_ms=times, median_ms=sorted(times)[1])))
