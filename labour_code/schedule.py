# labour_code/schedule.py: runs the nightly labour-code sync (sync.py) on this Mac at 02:30, with launchd. Until the app has a server (then the
# server's scheduler runs sync.py, decisions entry 13). launchd, not cron: a night the Mac sleeps through runs when it wakes, cron skips it.
#   python labour_code/schedule.py install   -> writes ~/Library/LaunchAgents/<LABEL>.plist for this folder and loads it
#   python labour_code/schedule.py status    -> whether it is loaded, and the last lines of labour_code/sync.log
#   python labour_code/schedule.py remove    -> unloads it and deletes the file
# The run needs the labour-code database (Docker, LABOUR_DB_URL) and the PISTE keys in .env. A failed, held or review night is in sync.log
# (and a GitHub issue when LAW_SYNC_GITHUB_TOKEN is set): sync.py decides that, this file only starts it.
import os
import plistlib
import subprocess
import sys

LABEL = "eu.cognivexai.agent-hrm.law-sync"
HOUR, MINUTE = 2, 30                       # local time, every night
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PLIST = os.path.expanduser(f"~/Library/LaunchAgents/{LABEL}.plist")
LOG = os.path.join(HERE, "sync.log")       # git-ignored


def _quote(path):
    return "'" + path.replace("'", "'\\''") + "'"


def job(repo=REPO, python=sys.executable):
    """The launchd job: cd to the repository, run sync.py with this Python, append to sync.log. `env -u OPENAI_API_KEY` so an old key exported
    by a shell profile can never win over the one in .env."""
    command = (f"cd {_quote(repo)} && env -u OPENAI_API_KEY {_quote(python)} labour_code/sync.py "
               f">> {_quote(os.path.join(repo, 'labour_code', 'sync.log'))} 2>&1")
    return {"Label": LABEL, "ProgramArguments": ["/bin/sh", "-c", command],
            "StartCalendarInterval": {"Hour": HOUR, "Minute": MINUTE}, "RunAtLoad": False}


def _launchctl(*args):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def install():
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    _launchctl("bootout", f"gui/{os.getuid()}", PLIST)            # an older copy: replaced, not doubled
    with open(PLIST, "wb") as f:
        plistlib.dump(job(), f)
    done = _launchctl("bootstrap", f"gui/{os.getuid()}", PLIST)
    if done.returncode:
        sys.exit(f"launchctl could not load {PLIST}: {done.stderr.strip()}")
    print(f"Scheduled: every night at {HOUR:02d}:{MINUTE:02d} (local time), from {REPO}. Log: {LOG}")


def status():
    loaded = _launchctl("print", f"gui/{os.getuid()}/{LABEL}").returncode == 0
    print(f"{LABEL}: {'loaded' if loaded else 'not loaded'}{'' if os.path.exists(PLIST) else ' (no plist file)'}")
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8", errors="replace") as f:
            print("".join(f.readlines()[-10:]).rstrip() or "(sync.log is empty)")
    else:
        print("No run yet: labour_code/sync.log does not exist.")


def remove():
    _launchctl("bootout", f"gui/{os.getuid()}", PLIST)
    if os.path.exists(PLIST):
        os.remove(PLIST)
    print(f"Removed {LABEL}.")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"install": install, "status": status, "remove": remove}.get(action, lambda: sys.exit(f"unknown action {action!r}: install, status or remove"))()
