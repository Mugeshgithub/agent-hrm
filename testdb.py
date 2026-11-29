# testdb.py: where the tests and the evals keep their data: a schema of their own in the TEST database (TEST_DATABASE_URL), made new and
# dropped at the end. Never DATABASE_URL: a test run cannot reach the app's data, whatever .env says.
import atexit
import os
import re

import db

DEFAULT = "postgresql://postgres:test@127.0.0.1:55439/test"      # docker compose up -d testdb (README)


def use(name):
    """Every connection of this process, and of the processes it starts, goes to a new empty schema. Returns its name."""
    schema = f"t_{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}_{os.getpid()}"
    os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or DEFAULT
    os.environ["HRM_DB_SCHEMA"] = os.environ["HRM_LAW_SCHEMA"] = schema
    os.environ.pop("HRM_ENV", None)
    db.SCHEMA = schema
    drop(schema)
    atexit.register(drop, schema)
    import migrate
    migrate.run()
    return schema


def drop(schema):
    assert schema.startswith("t_"), schema
    db.close_pools()
    with db.raw_connection() as conn:
        conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    db.forget_tables()
