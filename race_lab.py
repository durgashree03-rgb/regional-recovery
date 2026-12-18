"""Race independent writers against a switch using one SQLite lease authority."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter

from cutover import create, state, switch, write, PRIMARY, STANDBY
from restore_journal import manifest, snapshot, recover


def race(path, actions):
    start = Barrier(len(actions), timeout=10)

    def attempt(action):
        with closing(sqlite3.connect(path, timeout=10)) as db:
            start.wait()
            try:
                action(db)
                return "committed"
            except PermissionError as error:
                if str(error) != "Lease expired":
                    raise
                return "fenced"
            except RuntimeError as error:
                if str(error) != "Lease or data changed during validation":
                    raise
                return "conflict"

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(attempt, actions))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def trial(workers=4):
    require(1 <= workers <= 16, "Choose 1 to 16 workers")
    with TemporaryDirectory() as folder:
        path, backup, slot = (Path(folder) / name for name in ("active", "backup", "slot"))
        with closing(sqlite3.connect(path)) as db:
            create(db)
            write(db, PRIMARY, 1)
            initial = state(db)

            def promote(conn):
                require(switch(conn, initial) == [], "Unexpected readiness alert")

            def original(conn):
                write(conn, PRIMARY, 1)

            result, *writers = race(path, [promote] + [original] * workers)
            count = writers.count("committed")
            if result == "conflict":
                require(count == workers and state(db) == (PRIMARY, 1, workers + 1),
                        "Conflict left inconsistent ownership")
                # Producers have drained. Validate from the new watermark before retry.
                require(switch(db, state(db)) == [], "Retry failed")
            else:
                require(result == "committed" and writers == ["fenced"] * workers,
                        "Old writer committed after promotion")
            require(state(db) == (STANDBY, 2, count + 1), "Incorrect revision")
            write(db, STANDBY, 2)
            require(not switch(db, state(db)), "Failback failed")
            # Same region, different epoch. The original handle must stay invalid.
            stale = race(path, [original, lambda c: write(c, STANDBY, 2)])
            require(stale == ["fenced", "fenced"], "Expired lease reused after failback")
            write(db, PRIMARY, 3)
            require(state(db) == (PRIMARY, 3, count + 3), "Acknowledged writes differ")
            expected = snapshot(db, backup)
            require(expected == manifest(db), "Snapshot differs from source")
        start = perf_counter()
        recover(backup, expected, slot, count + 3)
        with closing(sqlite3.connect(slot)) as restored:
            require(manifest(restored) == expected, "Restored records differ")
            write(restored, PRIMARY, 3)
            require(manifest(restored)["state"] == [PRIMARY, 3, count + 4],
                    "Next write failed")
        return dict(first_switch=result, original_writes=count, stale_rejected=len(stale),
                    recovered_revision=count + 3,
                    restore_through_next_write_ms=round((perf_counter()-start)*1000, 3))


if __name__ == "__main__":
    for number in range(1, 31):
        print(json.dumps(dict(trial=number, **trial())), flush=True)
