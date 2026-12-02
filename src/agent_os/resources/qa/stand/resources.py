"""Durable single-host lease. An interrupted holder cannot expire or be evicted."""
import os
import socket
import sqlite3
from contextlib import closing
from pathlib import Path
from .protocol import Invalid, now


def connect(store):
    database = Path(store).expanduser().resolve()
    database.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    con = sqlite3.connect(database, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS resources(
        id TEXT PRIMARY KEY, host TEXT NOT NULL, state TEXT NOT NULL,
        holder TEXT, updated TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS history(
        id TEXT, host TEXT, state TEXT, holder TEXT, updated TEXT)""")
    return con


def record(con, key):
    con.execute("INSERT INTO history SELECT id,host,state,holder,updated FROM resources WHERE id=?", (key,))


def register(store, key):
    with closing(connect(store)) as con, con:
        con.execute("INSERT INTO resources VALUES(?,?,'AVAILABLE',NULL,?)", (key, socket.gethostname(), now()))
        record(con, key)


def acquire(store, key, holder):
    if not store:
        return False
    with closing(connect(store)) as con, con:
        n = con.execute("""UPDATE resources SET state='ACTIVE',holder=?,updated=?
            WHERE id=? AND host=? AND state='AVAILABLE'""", (holder, now(), key, socket.gethostname())).rowcount
        if n:
            record(con, key)
        return n == 1


def finish(store, key, holder, restored):
    state = "AVAILABLE" if restored else "QUARANTINED"
    with closing(connect(store)) as con, con:
        n = con.execute("""UPDATE resources SET state=?,updated=?,holder=?
            WHERE id=? AND host=? AND state='ACTIVE' AND holder=?""",
                        (state, now(), None if restored else holder, key, socket.gethostname(), holder)).rowcount
        if n != 1:
            raise Invalid("Resource owner changed; recovery remains unknown")
        record(con, key)


def status(store):
    path = Path(store).expanduser().resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute("SELECT * FROM resources ORDER BY id")]
