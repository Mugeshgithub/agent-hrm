# onboarding_jobs.py: the daily onboarding check. Run by a scheduler (cron), not by people.
#   python onboarding_jobs.py          -> prepare what is due today: reminders, the first-day information, first-week
#                                          check-ins, trial period reminders (safe to run more than once a day)
# Example crontab line (08:00 every day):
#   0 8 * * *  cd /path/to/agent-hrm && python onboarding_jobs.py
# Nothing is emailed from here: each message is put in the outbox for HR to copy, and a notification is added in the app.
import os
import sys

import db
import checkins
import job_locks


if __name__ == "__main__":
    db.load_env()
    # one run at a time, even from two copies at the same second (job_locks.py)
    with job_locks.only_one("onboarding-daily") as mine:
        if not mine:
            print("Another copy is running the onboarding check right now: nothing done.")
            sys.exit(0)
        done = checkins.run_daily()
    for kind, names in done.items():
        print(f"{kind}: {', '.join(names) if names else 'nobody'}")
    sys.exit(0)
