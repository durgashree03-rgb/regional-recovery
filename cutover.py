"""Local recovery exercise with a transactional writer lease and stale-client rejection."""
import json
import sqlite3
from recovery import PRIMARY, STANDBY, drill


def create(db):
    db.executescript("""
    CREATE TABLE lease(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                       writer TEXT, epoch INTEGER, revision INTEGER);
    INSERT INTO lease VALUES(1,'us-east-1',1,0);
    CREATE TABLE journal(epoch INTEGER, region TEXT, revision INTEGER PRIMARY KEY);
    """)


def state(db):
    return db.execute("SELECT writer,epoch,revision FROM lease").fetchone()


def write(db, region, epoch):
    with db:
        changed = db.execute("UPDATE lease SET revision=revision+1 WHERE writer=? AND epoch=?",
                             (region, epoch))
        if not changed.rowcount:
            raise PermissionError("Lease expired")
        db.execute("INSERT INTO journal SELECT epoch,writer,revision FROM lease")


def switch(db, expected, scenario="healthy", probe=True):
    if scenario not in ("healthy", "stale", "corrupt", "pending"):
        raise ValueError("Unknown recovery scenario")
    result = drill(scenario)
    if result["alerts"]:
        return result["alerts"]
    target = STANDBY if expected[0] == PRIMARY else PRIMARY
    with db:
        changed = db.execute("""UPDATE lease SET writer=?,epoch=epoch+1
            WHERE writer=? AND epoch=? AND revision=?""", (target, *expected))
        if changed.rowcount != 1:
            raise RuntimeError("Lease or data changed during validation")
        if probe is not True:
            raise ConnectionError("Readiness failed, reverting transaction")
    return []


if __name__ == "__main__":
    db = sqlite3.connect(":memory:")
    create(db)
    write(db, PRIMARY, 1)
    for failure in ("stale", "pending", "corrupt", "healthy"):
        alerts = switch(db, state(db), failure)
        print(json.dumps(dict(fixture=failure, alerts=alerts, lease=state(db))))
    try:
        write(db, PRIMARY, 1)
    except PermissionError:
        print("Rejected old writer")
    write(db, STANDBY, 2)
    switch(db, state(db))
    print("Failback", state(db))
