# migrate.py: brings the database to the newest version, with the numbered files in migrations/ (0001_initial.sql, 0002_...sql).
#   python migrate.py           -> applies every file that has not run yet, in order
#   python migrate.py status    -> which have run, and which are waiting
# The server runs it when it starts, so a deployment upgrades the database by itself. Rules:
#   - each file runs in ONE transaction, with its row in schema_migrations: it is applied whole or not at all
#   - {law} in a file is the schema of the labour code's tables
#   - one copy of the app at a time (an advisory lock): two copies starting together do not both run it
#   - a file that has run is never edited: its checksum is kept, and a changed or missing one stops the app
import hashlib
import os
import re
import sys

import db

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations")


class MigrationError(Exception):
    pass


def files(folder=None):
    """[(number, name, sql)] in order. Numbers start at 1 with no gap and no double: two branches that both add 0007 are noticed."""
    found = []
    for name in sorted(os.listdir(folder or FOLDER)):
        if name.endswith(".sql"):
            m = re.fullmatch(r"(\d{4})_[a-z0-9_]+\.sql", name)
            if not m:
                raise MigrationError(f"{name}: a migration is named 0002_what_it_does.sql")
            with open(os.path.join(folder or FOLDER, name), encoding="utf-8") as f:
                found.append((int(m.group(1)), name, f.read()))
    if [n for n, _, _ in found] != list(range(1, len(found) + 1)):
        raise MigrationError(f"The migration numbers must run 1, 2, 3... with no gap and no double: {[name for _, name, _ in found]}")
    return found


def _sum(sql):
    return hashlib.sha256(sql.encode()).hexdigest()


def _done(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (number INTEGER PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL,
                                                                  applied_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    return {r[0]: (r[1], r[2]) for r in conn.execute("SELECT number, name, checksum FROM schema_migrations").fetchall()}


def _check(done, every):
    known = {n: (name, _sum(sql)) for n, name, sql in every}
    for n, (name, checksum) in sorted(done.items()):
        if n not in known:
            raise MigrationError(f"The database has migration {name}, which this version of the app does not have: the app is older than its database.")
        if known[n] != (name, checksum):
            raise MigrationError(f"{known[n][0]} was changed after it ran ({name}). Put it back, and write the change as the next migration.")


def run(folder=None):
    """Applies what is waiting. Returns the names applied."""
    every, applied = files(folder), []
    with db.raw_connection() as conn:                                 # its own plain connection: no pool, no SQL translation
        conn.execute("SET lock_timeout = 0")                           # the other copy may be upgrading a big table: wait for it
        conn.execute("SELECT pg_advisory_lock(hashtext(%s))", ("agent-hrm migrations",))      # held until the connection closes
        conn.commit()
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{db.schema()}"')   # after the lock: two copies creating it at once would fail
        conn.commit()
        done = _done(conn)
        conn.commit()
        _check(done, every)
        for n, name, sql in every:
            if n in done:
                continue
            try:
                conn.execute(sql.replace("{law}", db.law_schema()))
                conn.execute("INSERT INTO schema_migrations (number, name, checksum) VALUES (%s, %s, %s)", (n, name, _sum(sql)))
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise MigrationError(f"{name} failed and nothing of it was kept: {e}") from e
            applied.append(name)
    if applied:
        db.forget_tables()
    return applied


if __name__ == "__main__":
    db.load_env()
    try:
        if sys.argv[1:] == ["status"]:
            with db.raw_connection() as conn:
                conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{db.schema()}"')
                done = _done(conn)
                _check(done, files())
            for n, name, _ in files():
                print("applied" if n in done else "waiting", name)
        else:
            print("Applied: " + ", ".join(done) if (done := run()) else "Nothing to do: the database is up to date.")
    except (MigrationError, db.Error) as e:
        sys.exit(str(e))
