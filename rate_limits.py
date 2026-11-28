# rate_limits.py: at most `limit` tries per `seconds` for a key (a person, an address, a link), counted in the database, so every copy of the
# server counts the same tries and a restart forgets none. Each try is one row in rate_events; rows older than the window are deleted as it goes.
import time

from db import get_conn


class Throttle:
    def __init__(self, bucket, limit, seconds):
        self.bucket, self.limit, self.seconds = bucket, limit, seconds

    def allow(self, key, now=None):
        """Counts this try and says yes, or says no and counts nothing (so asking again does not push the wait back).
        Held by a lock on the key while it counts: two copies cannot both take the last try."""
        now = time.time() if now is None else now
        conn = get_conn()
        with conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(?))", (f"rate {self.bucket} {key}",))       # one try of this key at a time
            conn.execute("DELETE FROM rate_events WHERE bucket = ? AND key = ? AND at <= ?", (self.bucket, str(key), now - self.seconds))
            counted = conn.execute("""INSERT INTO rate_events (bucket, key, at)
                                      SELECT ?, ?, ? WHERE (SELECT COUNT(*) FROM rate_events WHERE bucket = ? AND key = ? AND at > ?) < ?""",
                                   (self.bucket, str(key), now, self.bucket, str(key), now - self.seconds, self.limit)).rowcount
        conn.close()
        return counted == 1

    def clear(self):
        """Forget every try of this limit (the tests start each one from nothing)."""
        conn = get_conn()
        with conn:
            conn.execute("DELETE FROM rate_events WHERE bucket = ?", (self.bucket,))
        conn.close()

    def wait(self, key, now=None):
        """Seconds until `key` may try again: 0 when it may now."""
        now = time.time() if now is None else now
        conn = get_conn()
        recent = [r["at"] for r in conn.execute("SELECT at FROM rate_events WHERE bucket = ? AND key = ? AND at > ? ORDER BY at",
                                                (self.bucket, str(key), now - self.seconds))]
        conn.close()
        return 0 if len(recent) < self.limit else recent[len(recent) - self.limit] + self.seconds - now
