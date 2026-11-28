# db.py: the app's one database, Postgres. DATABASE_URL says where it is; the app's tables live in the schema "app" (the labour code's are in
# "public", labour_code/store.py), so both share one database. The tables are made and changed by the numbered files in migrations/ (migrate.py).
# The rest of the app writes plain SQL with ? for a value, reads a column by name or position, and saves with `with conn:`; what that needs from
# psycopg is all in this file:
#   - ? becomes %s (never inside a quoted text), and the values are put in by psycopg, escaped (ClientCursor): no SQL is ever built from them
#   - an INSERT into a table with an id gives it back as cur.lastrowid (INSERT ... RETURNING id)
#   - `with conn:` commits, or rolls back on an error, and does not close; close() gives the connection back to the pool, rolled back
# READ COMMITTED, so every check that a write depends on takes a row lock (SELECT ... FOR UPDATE) or is one statement: see tools.lock_employee and the parallel tests.
import atexit
import functools
import os
import re
import threading

import psycopg
from psycopg_pool import ConnectionPool

Error = psycopg.Error
IntegrityError = psycopg.IntegrityError
POOL_MAX = int(os.getenv("HRM_DB_POOL", "20"))
LOCK_TIMEOUT = "10s"        # a row someone else is changing: wait this long, then fail (nothing is saved)

SCHEMA = os.getenv("HRM_DB_SCHEMA", "app")     # the tests and the eval workers each use their own
_pools, _pools_lock, _id_tables = {}, threading.Lock(), {}

# starting data
SEED_EMPLOYEES = [
    # id, name, role, manager_id, email, casual, sick, paid (congés payés, earned 2.5 days a month)
    ("C001", "Mugesh",  "manager",  None,   "mugesh@cognivexai.eu",  12, 6, 25),
    ("M001", "Lucas",   "manager",  "C001", "lucas@cognivexai.eu",   10, 6, 20),
    ("E001", "Emma",   "employee", "M001", "emma@cognivexai.eu",    8, 5, 12.5),
    ("E002", "Hugo", "employee", "M001", "hugo@cognivexai.eu",  2, 4, 7.5),
    ("E003", "Clara",   "employee", "M001", "clara@cognivexai.eu",    0, 1, 2.5),
    ("H001", "Narmadha", "hr",       "C001", "narmadha@cognivexai.eu", 10, 6, 15),   # NEW: the HR person
]



def load_env():
    """For the files run as a command (the server and the agent load .env themselves): DATABASE_URL from .env. Never on import: a test that
    imports one of them must not get the real keys."""
    try:
        from dotenv import load_dotenv
    except ImportError:                  # CI's unit-test job has no dotenv
        return
    load_dotenv()


def url():
    found = os.getenv("DATABASE_URL")
    if not found:
        raise RuntimeError("DATABASE_URL is not set: the address of the Postgres database (see README, Run it locally).")
    return found


def schema():
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", SCHEMA):          # it goes into SQL text
        raise ValueError(f"Not a schema name: {SCHEMA!r}")
    return SCHEMA


def law_schema():
    """Where the labour code's tables are: public, the schema its own connections use (labour_code/). The tests use their own."""
    found = os.getenv("HRM_LAW_SCHEMA", "public")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", found):
        raise ValueError(f"Not a schema name: {found!r}")
    return found


def _options():
    return f"-c search_path={schema()} -c lock_timeout={LOCK_TIMEOUT}"


def raw_connection():
    return psycopg.connect(url(), options=_options())


def _pool():
    key = (url(), schema())
    with _pools_lock:
        if key not in _pools:
            _pools[key] = ConnectionPool(url(), min_size=1, max_size=POOL_MAX, timeout=15, open=True,
                                         kwargs={"options": _options(), "cursor_factory": psycopg.ClientCursor}, check=ConnectionPool.check_connection)
        return _pools[key]


def close_pools():
    with _pools_lock:
        for pool in _pools.values():
            pool.close()
        _pools.clear()


atexit.register(close_pools)       # or a command waits 20 seconds at its end for the pool's threads


def forget_tables():
    _id_tables.clear()


class Row(tuple):
    """A row read by position or by column name, like sqlite3.Row: row[0], row["name"], dict(row), and it unpacks into its values."""
    __slots__ = ()

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return tuple.__getitem__(self, self._at[key])
            except KeyError:
                raise IndexError(f"No item with that key: {key}") from None
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._at)


@functools.lru_cache(maxsize=500)
def _row_class(names):
    return type("Row", (Row,), {"__slots__": (), "_at": {name: i for i, name in enumerate(names)}})


def _rows_of(cur):
    if cur.description is None:
        return lambda values: values
    make = _row_class(tuple(c.name for c in cur.description))
    return lambda values: make(values)


@functools.lru_cache(maxsize=2000)
def translate(sql):
    """? -> %s outside quoted text and comments; a literal % -> %%."""
    out = []
    for part in re.split(r"('(?:[^']|'')*'|--[^\n]*)", sql):
        quoted = part.startswith("'") or part.startswith("--")
        part = part.replace("%", "%%")
        out.append(part if quoted else part.replace("?", "%s"))
    return "".join(out)


def _plain(value):
    return int(value) if isinstance(value, bool) else value          # SQLite kept True as 1, and the columns are integers


_INSERT = re.compile(r"\s*INSERT\s+INTO\s+(\w+)", re.I)


class Cursor:
    def __init__(self, cur, lastrowid=None):
        self._cur, self.lastrowid, self.rowcount = cur, lastrowid, cur.rowcount

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur)


class Conn:
    def __init__(self, pool):
        self._pool, self._conn = pool, pool.getconn()

    def _has_id(self, table):
        key = (self._pool.conninfo, SCHEMA)
        if key not in _id_tables:
            rows = self._conn.execute("SELECT table_name FROM information_schema.columns WHERE table_schema = current_schema() "
                                      "AND column_name = 'id' AND is_identity = 'YES'").fetchall()
            _id_tables[key] = {r[0] for r in rows}
        return table.lower() in _id_tables[key]

    def execute(self, sql, params=()):
        text, insert = translate(sql), _INSERT.match(sql)
        returning = bool(insert and "RETURNING" not in sql.upper() and self._has_id(insert.group(1)))
        if returning:
            text = text.rstrip().rstrip(";") + " RETURNING id"
        cur = self._conn.cursor(row_factory=_rows_of)
        cur.execute(text, tuple(_plain(p) for p in params))
        if returning:
            row = cur.fetchone() if cur.rowcount else None
            return Cursor(cur, row[0] if row else None)
        return Cursor(cur)

    def executemany(self, sql, many):
        cur = self._conn.cursor(row_factory=_rows_of)
        cur.executemany(translate(sql), [tuple(_plain(p) for p in row) for row in many])
        return Cursor(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        conn, self._conn = self._conn, None
        if conn is not None:
            if not conn.closed:
                conn.rollback()             # nothing unsaved goes back to the pool
            self._pool.putconn(conn)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if self._conn is not None:
            self._conn.rollback() if kind else self._conn.commit()
        return False

    def __del__(self):                      # dropped without close(): back to the pool all the same
        if getattr(self, "_conn", None) is not None:
            try:
                self.close()
            except Exception:
                pass


def get_conn():
    # a connection of one's own, closed by the caller, so it never moves between the server's threads
    return Conn(_pool())


def production():
    return os.getenv("HRM_ENV") == "production"


def init_db(reset=False, staff=True):
    """The newest tables (migrate.py) and, except on a production server, the demo staff."""
    import migrate
    migrate.run()
    if reset and production():
        raise RuntimeError("A production database is never reset.")
    conn = get_conn()
    with conn:
        if reset:
            conn.execute("TRUNCATE employees, leave_requests, hr_tickets RESTART IDENTITY CASCADE")
        if staff and not production():          # adds any demo person who is missing, never overwrites existing people
            conn.executemany("""INSERT INTO employees (id, name, role, manager_id, email, casual_balance, sick_balance, paid_balance)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""", SEED_EMPLOYEES)
    conn.close()


def ticket_number(ticket_id):
    # turns 1 into "HR-0001"
    return f"HR-{ticket_id:04d}"


# test block: build a fresh database and print who is in it
if __name__ == "__main__":
    init_db(reset=True)
    conn = get_conn()
    for row in conn.execute("SELECT * FROM employees"):
        print(dict(row))
    conn.close()