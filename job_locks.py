# job_locks.py: one run of a scheduled job at a time, even when two copies of the app start it at the same second (cron on each copy).
# The jobs are already safe to run again one after the other (each checks what was done), but those checks read first and write after:
# two runs at the same moment could both pass them. The first run inserts the job's row; the PRIMARY KEY refuses the second, which does
# nothing. The row is deleted when the run ends; a copy that died mid-run leaves it, and after STALE_MINUTES the next run takes over.
# The law sync does the same with a Postgres advisory lock (labour_code/sync.py).
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from db import get_conn

STALE_MINUTES = 60     # far longer than any of these jobs takes


def _stamp(moment):
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def take(job, now=None):
    """The stamp of the one run that may go ahead now; None while another run of this job is going. ONE statement: the insert wins, or the
    update of a row left by a copy that died (older than STALE_MINUTES); of two runs at the same moment the second finds the first's row."""
    now = now or datetime.now(timezone.utc)
    mine = f"{_stamp(now)} {secrets.token_hex(8)}"
    conn = get_conn()
    try:
        with conn:
            won = conn.execute("""INSERT INTO job_locks (job, started_at) VALUES (?, ?)
                                  ON CONFLICT (job) DO UPDATE SET started_at = excluded.started_at WHERE job_locks.started_at < ?""",
                               (job, mine, _stamp(now - timedelta(minutes=STALE_MINUTES)))).rowcount
        return mine if won else None
    finally:
        conn.close()


def release(job, mine):
    """Gives back this run's own lock: a run that took so long that another took over must not free the other's."""
    conn = get_conn()
    with conn:
        conn.execute("DELETE FROM job_locks WHERE job = ? AND started_at = ?", (job, mine))
    conn.close()


@contextmanager
def only_one(job):
    """with only_one("onboarding-daily") as mine: if mine, do the work. The lock is given back however the run ends."""
    mine = take(job)
    try:
        yield bool(mine)
    finally:
        if mine:
            release(job, mine)
