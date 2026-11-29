# server_log.py: what the app prints while it answers (replies, tool calls, what a check sent back) is for a developer's terminal. In production
# (HRM_ENV=production) none of it is printed: server logs are kept, read by whoever runs the server, and would hold people's conversations.
# What matters there is in the database already (guard_events, the audit tables). `say` is used as `print` in the modules that answer people.
import os


def say(*args, **kwargs):
    if os.getenv("HRM_ENV") != "production":
        print(*args, **kwargs)
