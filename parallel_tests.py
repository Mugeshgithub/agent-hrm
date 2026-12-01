# parallel_tests.py: what happens when two people (or two copies of the app) act at the same moment, and that the database upgrades itself.
# Every race starts together on a barrier and runs several rounds; each thread has its own connection, as each copy of the server does. No AI.
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone

import db
import testdb
testdb.use("parallel")          # its own schema in the test database, dropped at the end

import accounts
import conversations
import demo_data
import employees
import hr_queries
import job_locks
import leave_admin
import migrate
import outbox
import payslips
import rate_limits
import tools
import employees_tests as et     # its helpers: a drafted contract, an interview candidate (its tests do not run from here)
testdb.use("parallel")           # back to this file's own schema, whatever that import chose

TESTS = []
ROUNDS = 6


def test(fn):
    TESTS.append(fn)
    return fn


def fresh():
    with contextlib.redirect_stdout(io.StringIO()):
        demo_data.init_all(reset=True)


def race(*calls):
    """Runs every call at the same moment. Returns their results in order; an exception is a result too."""
    start, got = threading.Barrier(len(calls)), [None] * len(calls)

    def run(i, call):
        start.wait()
        try:
            got[i] = call()
        except Exception as e:
            got[i] = e
    threads = [threading.Thread(target=run, args=(i, c)) for i, c in enumerate(calls)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not any(t.is_alive() for t in threads), "a deadlock"
    assert not [g for g in got if isinstance(g, Exception)], got
    return got


def one(sql, params=()):
    conn = db.get_conn()
    row = conn.execute(sql, params).fetchone()
    conn.close()
    return row[0]


def change(sql, params=()):
    conn = db.get_conn()
    with conn:
        conn.execute(sql, params)
    conn.close()


def balance(emp_id, kind="casual"):
    return one(f"SELECT {kind}_balance FROM employees WHERE id = ?", (emp_id,))


def workdays(n, start=date(2031, 3, 3)):           # Mondays to Thursdays, no public holiday
    days = [start + timedelta(days=i) for i in range(60)]
    return [d.isoformat() for d in days if d.weekday() < 4][:n]


def ok(results):
    return [r for r in results if r.get("success") or r.get("cancelled")]


# ---------- booking ----------

@test
def the_same_day_booked_eight_times_at_once_is_booked_once():
    for _ in range(ROUNDS):
        fresh()
        got = race(*[lambda: tools.apply_leave("E001", "casual", "2031-03-03", "2031-03-03")] * 8)
        assert len(ok(got)) == 1 and one("SELECT COUNT(*) FROM leave_requests") == 1, got


@test
def eight_different_days_booked_at_once_never_pass_the_balance():
    for _ in range(ROUNDS):
        fresh()                                                           # Hugo has 2 casual days
        got = race(*[lambda d=d: tools.apply_leave("E002", "casual", d, d) for d in workdays(8)])
        assert len(ok(got)) == 2 and one("SELECT COALESCE(SUM(days), 0) FROM leave_requests") == 2, got


@test
def a_booking_and_hr_taking_the_days_away_at_once_never_leave_more_booked_than_there_is():
    for _ in range(ROUNDS):
        fresh()
        race(lambda: tools.apply_leave("E002", "casual", "2031-03-03", "2031-03-04"), lambda: leave_admin.adjust_balance("H001", "E002", "casual", -2, "error"))
        assert one("SELECT COALESCE(SUM(days), 0) FROM leave_requests WHERE status != 'cancelled'") <= balance("E002")


@test
def hr_adjustments_at_once_all_count():
    fresh()
    before = balance("E001", "paid")
    race(*[lambda: leave_admin.adjust_balance("H001", "E001", "paid", 0.5, "bonus")] * 8)
    assert balance("E001", "paid") == before + 4 and one("SELECT COUNT(*) FROM leave_adjustments WHERE emp_id = 'E001'") == 8


@test
def floating_holidays_chosen_at_once_never_pass_the_yearly_number():
    year = date.today().year + 1
    for _ in range(ROUNDS):
        fresh()
        pid = leave_admin.plan_id_of("E001")
        for d in workdays(6, date(year, 3, 1)):
            change("INSERT INTO holidays (plan_id, day, name, kind) VALUES (?, ?, 'Test day', 'floater') ON CONFLICT DO NOTHING", (pid, d))
        got = race(*[lambda d=d: leave_admin.request_floater("E001", d) for d in workdays(6, date(year, 3, 1))])
        quota = one("SELECT floater_quota FROM holiday_plans WHERE id = ?", (pid,))
        assert len(ok(got)) == quota == one("SELECT COUNT(*) FROM leave_requests"), got
        change("DELETE FROM holidays WHERE name = 'Test day'")


# ---------- approving and cancelling ----------

def booked(emp="E001", kind="casual", days=2):
    d = workdays(days)
    return tools.apply_leave(emp, kind, d[0], d[-1])["request"]["id"]


@test
def a_request_approved_eight_times_at_once_is_approved_and_paid_for_once():
    for _ in range(ROUNDS):
        fresh()
        rid = booked()
        got = race(*[lambda: tools.decide_leave("M001", rid, "approve")] * 8)
        assert len(ok(got)) == 1 and balance("E001") == 8 - 2, got


@test
def approve_and_reject_at_once_leave_one_decision_and_the_matching_balance():
    for _ in range(ROUNDS):
        fresh()
        rid = booked()
        got = race(*([lambda: tools.decide_leave("M001", rid, "approve")] * 3 + [lambda: tools.decide_leave("M001", rid, "reject", "busy week")] * 3))
        status = one("SELECT status FROM leave_requests WHERE id = ?", (rid,))
        assert len(ok(got)) == 1 and balance("E001") == {"approved": 6, "rejected": 8}[status], (got, status)


@test
def two_requests_of_one_person_approved_at_once_both_count_and_never_go_below_zero():
    for _ in range(ROUNDS):
        fresh()
        a, b = [tools.apply_leave("E002", "casual", d, d)["request"]["id"] for d in workdays(2)]
        change("UPDATE employees SET casual_balance = 1 WHERE id = 'E002'")
        got = race(lambda: tools.decide_leave("M001", a, "approve"), lambda: tools.decide_leave("M001", b, "approve"))
        assert len(ok(got)) == 1 and balance("E002") == 0, got


@test
def approved_leave_cancelled_eight_times_at_once_gives_the_days_back_once():
    for _ in range(ROUNDS):
        fresh()
        rid = booked()
        assert tools.decide_leave("M001", rid, "approve")["success"] and balance("E001") == 6
        got = race(*[lambda: tools.cancel_leave("E001", rid)] * 8)
        assert len(ok(got)) == 1 and balance("E001") == 8, got


@test
def approving_and_cancelling_at_once_end_with_the_balance_the_status_says():
    for _ in range(ROUNDS * 2):
        fresh()
        rid = booked()
        race(lambda: tools.decide_leave("M001", rid, "approve"), lambda: tools.cancel_leave("E001", rid), lambda: tools.cancel_leave("E001", rid))
        status = one("SELECT status FROM leave_requests WHERE id = ?", (rid,))
        assert balance("E001") == {"approved": 6, "cancelled": 8}[status], status


@test
def the_monthly_credit_and_the_yearly_reset_run_once_however_many_start_them():
    for _ in range(3):
        fresh()
        before = balance("E001", "paid")
        got = race(*[lambda: leave_admin.run_month_accrual(2026, 10, today=date(2026, 11, 7))] * 5)
        assert len(ok(got)) == 1 and balance("E001", "paid") == before + 2.5, got
        got = race(*[lambda: leave_admin.run_year_start(2027, today=date(2027, 1, 1))] * 5)
        assert len(ok(got)) == 1 and one("SELECT COUNT(*) FROM leave_adjustments WHERE emp_id = 'E001' AND reason = '2027 casual allowance'") == 1, got


@test
def a_contract_approved_and_rejected_at_once_gets_one_decision():
    for _ in range(3):
        et.fresh()
        _, draft = et.drafted()
        assert et.contracts.submit("H001", draft)["success"]
        got = race(*([lambda: et.contracts.decide("M001", draft, "approve")] * 3 + [lambda: et.contracts.decide("M001", draft, "reject", "salary")] * 3))
        assert len(ok(got)) == 1, got
        assert one("SELECT COUNT(*) FROM employee_changes WHERE old_value = 'pending_approval' AND changed_by = 'M001'") >= 1
        change("DELETE FROM employee_changes")


# ---------- the spending cap ----------

@test
def messages_at_once_claim_the_daily_cap_one_after_the_other():
    noon = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)          # a fixed time: the test once ran across midnight UTC
    for _ in range(ROUNDS):
        fresh()
        got = race(*[lambda: conversations.claim_spend("default", "E001", 0.20, noon)] * 15)
        assert len([g for g in got if g]) == 4 and abs(conversations.spent_today("default", "E001", noon) - 0.20) < 1e-9, got     # 4 x 0.05
        day = next(g for g in got if g)
        race(*[lambda: conversations.settle_spend("default", "E001", day, 0.01)] * 4)
        assert abs(conversations.spent_today("default", "E001", noon) - 0.04) < 1e-9                  # settled to what they cost
        assert conversations.claim_spend("default", "E001", 0.20, noon) and conversations.claim_spend("default", "E002", 0.20, noon)
        change("UPDATE daily_spend SET dollars = 0.20 WHERE user_id = 'E001'")
        assert conversations.claim_spend("default", "E001", 0.20, noon) is None


@test
def a_message_that_fails_gives_its_claim_back_and_counts_what_it_cost():
    import unit_tests
    testdb_schema = db.SCHEMA
    try:
        fresh()
        with contextlib.redirect_stdout(io.StringIO()):
            agent = unit_tests.load_agent()

            def down(**request):
                raise ConnectionError("the API is down")
            agent.client = type("C", (), {"messages": type("M", (), {"create": staticmethod(down)})})()
            with agent.using(agent.Conversation("E001")):
                try:
                    agent.handle_message("How many casual days do I have?")
                except ConnectionError:
                    pass
        assert conversations.spent_today(conversations.TENANT, "E001") == 0
    finally:
        db.SCHEMA = testdb_schema


@test
def a_confirmation_card_pressed_ten_times_at_once_runs_once():
    for _ in range(ROUNDS):
        fresh()
        change("DELETE FROM pending_actions"), change("DELETE FROM conversation_messages"), change("DELETE FROM conversations")
        c = conversations.open_conversation("E001", lambda user: (None, []))
        c.pending = {"tool": "apply_leave"}
        conversations.save(c)
        got = race(*([lambda: conversations.claim_card(c.tenant, "E001", c.card_id, True)] * 5 + [lambda: conversations.claim_card(c.tenant, "E001", c.card_id, False)] * 5))
        assert len([g for g in got if g]) == 1, got


@test
def two_first_messages_at_once_start_one_conversation():
    for _ in range(ROUNDS):
        change("DELETE FROM pending_actions"), change("DELETE FROM conversation_messages"), change("DELETE FROM conversations")
        got = race(*[lambda: conversations.open_conversation("E001", lambda user: (None, []))] * 6)
        assert len([g for g in got if g]) == 1 and one("SELECT COUNT(*) FROM conversations") == 1


# ---------- job locks, rate limits, sign-in ----------

@test
def a_job_started_ten_times_at_once_runs_once_and_so_does_the_take_over_of_a_dead_one():
    for _ in range(ROUNDS):
        change("DELETE FROM job_locks")
        assert len([g for g in race(*[lambda: job_locks.take("year")] * 10) if g]) == 1
        later = datetime.now(timezone.utc) + timedelta(minutes=job_locks.STALE_MINUTES + 1)
        assert len([g for g in race(*[lambda: job_locks.take("year", now=later)] * 10) if g]) == 1


@test
def a_run_another_took_over_from_does_not_free_the_others_lock():
    change("DELETE FROM job_locks")
    slow = job_locks.take("year", now=datetime.now(timezone.utc) - timedelta(minutes=job_locks.STALE_MINUTES + 1))
    other = job_locks.take("year")
    assert slow and other
    job_locks.release("year", slow)
    assert job_locks.take("year") is None
    job_locks.release("year", other)
    assert job_locks.take("year")


@test
def twenty_tries_at_once_never_pass_a_rate_limit():
    limit = rate_limits.Throttle("parallel", 3, 60)
    for _ in range(ROUNDS):
        limit.clear()
        assert race(*[lambda: limit.allow("E001")] * 20).count(True) == 3


@test
def wrong_passwords_at_once_all_count_and_lock_the_account():
    fresh()
    change("INSERT INTO logins (emp_id, password_hash) VALUES ('E001', ?)", (accounts.hash_password("right password 1"),))
    got = race(*[lambda: accounts.sign_in("emma@cognivexai.eu", "wrong")] * (accounts.MAX_WRONG + 4))
    assert [g["status"] for g in got].count(401) == accounts.MAX_WRONG, got          # no guess is checked once the account is locked
    assert accounts.sign_in("emma@cognivexai.eu", "right password 1").get("status") == 429


# ---------- email ----------

@test
def two_clicks_on_send_send_one_email():
    for _ in range(ROUNDS):
        emp_id, mail, *_rest = et.a_welcome_email()
        with et.ses() as fake:
            real = fake.send_email
            fake.send_email = lambda **given: (time.sleep(0.05), real(**given))[1]          # still leaving when the other click looks
            got = race(*[lambda: outbox.send("H001", mail["id"]) for _ in range(5)], lambda: outbox.mark_sent("H001", mail["id"]))
            assert len(ok(got)) == 1 and len(fake.sent) <= 1, (got, len(fake.sent))
            assert one("SELECT COUNT(*) FROM outbox WHERE id = ? AND sent_at IS NOT NULL AND sending_since IS NULL", (mail["id"],)) == 1


# ---------- migrations ----------

@contextlib.contextmanager
def empty_database(name):
    mine = db.SCHEMA
    db.close_pools()
    try:
        db.SCHEMA = os.environ["HRM_LAW_SCHEMA"] = f"t_{name}_{os.getpid()}"
        testdb.drop(db.SCHEMA)
        yield
    finally:
        testdb.drop(db.SCHEMA)
        db.SCHEMA = os.environ["HRM_LAW_SCHEMA"] = mine


def folder(**files):
    path = tempfile.mkdtemp()
    for name, sql in files.items():
        with open(os.path.join(path, f"{name[1:]}.sql"), "w") as f:
            f.write(sql)
    return path


@test
def five_copies_starting_at_once_upgrade_the_database_once():
    with empty_database("five"):
        got = race(*[migrate.run] * 5)
        assert sorted(map(len, got)) == [0, 0, 0, 0, len(migrate.files())], got
        assert one("SELECT COUNT(*) FROM schema_migrations") == len(migrate.files()) and migrate.run() == []
        with contextlib.redirect_stdout(io.StringIO()):
            race(*[demo_data.init_all] * 5)                                  # the whole start, on an empty database
        assert one("SELECT COUNT(*) FROM holiday_plans") == 2 and one("SELECT COUNT(*) FROM employees") == len(db.SEED_EMPLOYEES)


@test
def a_later_migration_upgrades_a_filled_database_and_keeps_its_data():
    with empty_database("upgrade"):
        first = folder(_0001_people="CREATE TABLE people (id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, name TEXT);")
        assert migrate.run(first) == ["0001_people.sql"]
        change("INSERT INTO people (name) VALUES ('Emma')")
        with open(os.path.join(first, "0002_email.sql"), "w") as f:
            f.write("ALTER TABLE people ADD COLUMN email TEXT NOT NULL DEFAULT ''; UPDATE people SET email = lower(name) || '@x.eu';")
        assert migrate.run(first) == ["0002_email.sql"] and migrate.run(first) == []
        assert one("SELECT email FROM people WHERE name = 'Emma'") == "emma@x.eu"


@test
def a_migration_that_fails_leaves_nothing_behind_and_the_earlier_ones_stay():
    with empty_database("fails"):
        path = folder(_0001_a="CREATE TABLE a (id INT);", _0002_b="CREATE TABLE b (id INT); INSERT INTO a VALUES (1); SELECT nothing_here;")
        try:
            migrate.run(path)
            raise AssertionError("it should have failed")
        except migrate.MigrationError as e:
            assert "0002_b.sql failed and nothing of it was kept" in str(e)
        assert one("SELECT COUNT(*) FROM a") == 0 and one("SELECT to_regclass('b') IS NULL") is True and one("SELECT MAX(number) FROM schema_migrations") == 1


@test
def a_changed_migration_a_gap_and_an_older_app_are_refused():
    with empty_database("refused"):
        path = folder(_0001_a="CREATE TABLE a (id INT);", _0002_b="CREATE TABLE b (id INT);")
        migrate.run(path)

        def refused(where):
            try:
                migrate.run(where)
            except migrate.MigrationError as e:
                return str(e)
        assert "was changed after it ran" in refused(folder(_0001_a="CREATE TABLE a (id BIGINT);", _0002_b="CREATE TABLE b (id INT);"))
        assert "older than its database" in refused(folder(_0001_a="CREATE TABLE a (id INT);"))
        assert "no gap" in refused(folder(_0001_a="SELECT 1;", _0003_c="SELECT 1;"))
        assert "is named" in refused(folder(_2_bad="SELECT 1;"))


# ---------- the labour code's tables (migrations/0002) ----------

def shape(table):
    """The columns and indexes of a table, whatever its name, to compare two tables that must be alike."""
    with db.raw_connection() as conn:
        columns = conn.execute("""SELECT column_name, udt_name, is_nullable, coalesce(column_default, ''), coalesce(generation_expression, '')
                                  FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = %s ORDER BY ordinal_position""", (table,)).fetchall()
        indexes = conn.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() AND tablename = %s", (table,)).fetchall()
        size = conn.execute("SELECT atttypmod FROM pg_attribute WHERE attrelid = to_regclass(%s) AND attname = 'embedding'", (table,)).fetchone()
    return columns, sorted(i[0].replace(f"{db.schema()}.", "").replace(table, "T") for i in indexes), size


def store_schema():
    # labour_code/store.py's table text, without importing it (it needs the OpenAI library and a key)
    import ast
    tree = ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "labour_code", "store.py"), encoding="utf-8").read())
    space = {}
    exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "schema"], []), "store", "exec"), space)
    return space["schema"]


def law_sql(sql, params=()):
    with db.raw_connection() as conn:
        conn.execute(f'SET search_path = "{db.schema()}", public')
        return conn.execute(sql, params).fetchall() if sql.lstrip().upper().startswith("SELECT") else conn.execute(sql, params).rowcount


ARTICLE = """INSERT INTO chunks (chunk_id, num, text, search_text, embedding) VALUES ('a', 'L3141-3', 'Le salarié a droit à un congé', 'x',
             array_fill(0.1, ARRAY[1536])::vector)"""


@test
def an_empty_database_gets_the_labour_code_tables_the_sync_would_build():
    with empty_database("law"):
        assert migrate.run() == [name for _, name, _ in migrate.files()]
        law_sql(store_schema()("chunks_next"))                                                # what the sync builds beside it
        assert shape("chunks") == shape("chunks_next") and len(shape("chunks")[0]) == 13 and len(shape("chunks")[1]) == 4, shape("chunks")
        assert law_sql("SELECT count(*) FROM law_sync_runs") == law_sql("SELECT count(*) FROM law_sync_cache") == [(0,)]
        law_sql(ARTICLE)
        assert law_sql("SELECT num FROM chunks WHERE tsv @@ to_tsquery('french', 'congés') ORDER BY embedding <=> array_fill(0.2, ARRAY[1536])::vector") == [("L3141-3",)]


@test
def a_database_the_sync_already_filled_keeps_its_articles_also_after_a_switch():
    with empty_database("filled"):
        with db.raw_connection() as conn:
            conn.execute(f'CREATE SCHEMA "{db.schema()}"')
        law_sql("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
        law_sql(store_schema()("chunks"))                                                     # made before the migration existed
        law_sql(ARTICLE)
        assert "0002_labour_code.sql" in migrate.run() and law_sql("SELECT num FROM chunks") == [("L3141-3",)]
        law_sql("ALTER TABLE chunks RENAME TO chunks_prev")                                    # a switch night: the indexes are renamed with it
        for old in ("pkey", "embedding_idx", "tsv_idx", "num_idx"):
            law_sql(f"ALTER INDEX chunks_{old} RENAME TO chunks_prev_{old}")
        law_sql(store_schema()("chunks"))
        assert migrate.run() == [] and shape("chunks") == shape("chunks_prev")


@test
def sync_writes_its_row_into_the_migrated_tables():
    with empty_database("syncrow"):
        migrate.run()
        source = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "labour_code", "sync.py"), encoding="utf-8").read()
        assert "CREATE TABLE" not in source                                                    # one place makes them
        import re
        wrote = re.search(r"INSERT INTO law_sync_runs\s*\(([^)]*)\)", source).group(1)
        have = {c[0] for c in shape("law_sync_runs")[0]}
        assert {c.strip() for c in wrote.split(",")} <= have, wrote


# ---------- the database layer (db.py) ----------

@test
def the_sql_the_app_writes_means_the_same_on_postgres():
    assert db.translate("SELECT '?', x FROM t WHERE a = ? AND b LIKE 'accrual-%' -- why?") == "SELECT '?', x FROM t WHERE a = %s AND b LIKE 'accrual-%%' -- why?"
    fresh()
    assert employees.find_colleagues("hUGo")["people"][0]["name"] == "Hugo"                                # any case, as before
    conn = db.get_conn()
    assert tuple(conn.execute("SELECT ?, ?", ("Robert'); DROP TABLE employees; --", "100% ? %s")).fetchone()) == ("Robert'); DROP TABLE employees; --", "100% ? %s")
    with conn:
        cur = conn.execute("INSERT INTO notifications (employee_id, message) VALUES (?, ?)", ("E001", "hello"))
        again = conn.execute("INSERT INTO notifications (employee_id, message) VALUES (?, ?)", ("E001", "hello"))
    row = conn.execute("SELECT * FROM notifications WHERE id = ?", (cur.lastrowid,)).fetchone()
    assert again.lastrowid == cur.lastrowid + 1 and row["message"] == row[2] == "hello" and dict(row)["is_read"] == 0
    try:
        row["nothing"]
        raise AssertionError("an unknown column must fail")
    except IndexError:
        pass
    # unsaved work is rolled back when the connection is closed, and the connection is clean for the next one
    conn.execute("UPDATE employees SET name = 'X' WHERE id = 'E001'")
    conn.close()
    assert one("SELECT name FROM employees WHERE id = 'E001'") == "Emma"
    # an error inside `with conn:` saves nothing, and the connection still works after it
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("UPDATE employees SET name = 'X' WHERE id = 'E001'")
            conn.execute("INSERT INTO employees (id, name, role, casual_balance, sick_balance) VALUES ('E001', 'Twice', 'employee', 1, 1)")
        raise AssertionError("a doubled id must fail")
    except db.IntegrityError:
        pass
    assert conn.execute("SELECT name FROM employees WHERE id = 'E001'").fetchone()[0] == "Emma"
    conn.close()


@test
def references_are_checked_now_and_every_text_column_compares_byte_by_byte():
    fresh()
    try:
        change("INSERT INTO leave_requests (employee_id, manager_id, leave_type, start_date, end_date, days, status) VALUES ('E999', 'M001', 'casual', '', '', 1, '')")
        raise AssertionError("a request of nobody must fail")
    except db.IntegrityError:
        pass
    assert one("""SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = current_schema() AND data_type = 'text'
                  AND table_name NOT IN ('schema_migrations', 'chunks', 'law_sync_runs', 'law_sync_cache') AND collation_name IS DISTINCT FROM 'C'""") == 0          # dates are text until #83
    assert len(one("SELECT now_text()")) == 19 and abs((datetime.strptime(one("SELECT now_text()"), "%Y-%m-%d %H:%M:%S") - datetime.now(timezone.utc).replace(tzinfo=None)).total_seconds()) < 5


@test
def a_production_start_adds_no_demo_people_and_never_touches_payslips():
    with empty_database("production"):
        env = {**os.environ, "HRM_ENV": "production", "HRM_SESSION_SECRET": "x" * 32, "HRM_DEMO_LOGIN": "", "HRM_DB_SCHEMA": db.SCHEMA}
        here = os.path.dirname(os.path.abspath(__file__))
        start = lambda: subprocess.run([sys.executable, "-c", "from demo_data import init_all; init_all()"], env=env, cwd=here, capture_output=True, text=True, timeout=60)
        assert (r := start()).returncode == 0, r.stderr[-500:]
        assert one("SELECT COUNT(*) FROM employees") == one("SELECT COUNT(*) FROM profiles") == one("SELECT COUNT(*) FROM payslip_lines") == 0
        assert one("SELECT COUNT(*) FROM holiday_plans") == 2                                              # what every company needs
        change("INSERT INTO payslip_lines (emp_id, month, kind, label, amount_cents) VALUES ('E777', '2027-01', 'earning', 'Base salary', 300000)")
        assert start().returncode == 0 and one("SELECT COUNT(*) FROM payslip_lines") == 1                  # a restart keeps a real payslip
        for script in ("demo_data.py", "generate_people.py"):
            r = subprocess.run([sys.executable, script], env=env, cwd=here, capture_output=True, text=True, timeout=60)
            assert r.returncode != 0 and "never on a production server" in r.stderr, (script, r.stderr[-300:])
        r = subprocess.run([sys.executable, "-c", "import db; db.init_db(reset=True)"], env=env, cwd=here, capture_output=True, text=True, timeout=60)
        assert "A production database is never reset" in r.stderr


if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as ex:
            failed += 1
            print(f"FAIL {t.__name__}: {ex!r}"[:700])
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} passed")
    sys.exit(1 if failed else 0)
