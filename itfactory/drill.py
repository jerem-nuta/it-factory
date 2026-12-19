"""2.5f: the failover drill (Maintenance, Deployment and recovery; scripts/ha.sh drill): how long, and is anything lost?

Asked for 2.3 (item 12, "Failover drill and tests of the scenarios with the add-ons"; the sample is demo-2.3). The server whose database takes
changes is stopped at once, as if its VM were lost, and the other one takes over. To know what was lost, the database gets a mark five times a
second until then: each one counts when the database says it is committed. The number found where changes are taken after, against the last one
committed before, is the answer. ha.sh runs these two in containers of their own: python -m itfactory drill-marks, then drill-mark.
"""

import json
import time

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

EVERY = 0.2  # seconds between two marks
MOST = 180  # seconds: the drill stopped before the loss
KEY = "drill_mark"


def write(engine, most: float = MOST, say=None) -> int:
    """Marks until the database is lost. Gives the number of the last one that was committed; say is called at the first one."""
    n, end = 0, time.monotonic() + most
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
            while time.monotonic() < end:
                c.execute(text("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value"),
                          {"k": KEY, "v": json.dumps({"n": n + 1})})
                n += 1
                if n == 1 and say:
                    say()
                time.sleep(EVERY)
    except SQLAlchemyError:  # the database is gone: what the drill waits for
        pass
    return n


def read(engine, wait: float = 0) -> int:
    """The mark found where the database takes changes now, then taken away; -1 when there is none. wait: seconds to try again while nothing answers."""
    end = time.monotonic() + wait
    while True:
        try:
            with engine.begin() as c:
                row = c.execute(text("SELECT value ->> 'n' FROM setting WHERE key = :k"), {"k": KEY}).scalar()
                c.execute(text("DELETE FROM setting WHERE key = :k"), {"k": KEY})
            return int(row) if row else -1
        except SQLAlchemyError:
            if time.monotonic() >= end:
                raise
            engine.dispose()
            time.sleep(2)
