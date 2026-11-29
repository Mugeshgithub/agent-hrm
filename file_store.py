# file_store.py: where the private files are (CVs, contracts, new-hire documents, the collective agreement): one place for all of them.
#   - HRM_S3_BUCKET set: the S3 bucket (AWS). Nothing is public and no link is ever made: the app checks who may open a file, logs it, reads the
#     bytes and sends them itself. The server's IAM role gives access: there is no key here or in .env. Encrypted at rest (SSE-S3).
#   - not set: the folder HRM_FILES_DIR (default ./private_files, ignored by git), each file 0600. Development and the tests.
# With HRM_ENV=production the bucket is required: a server's own disk is lost with the server (the server does not start without it).
# Deleting: the row and the intent to delete are saved together (forget, in the caller's transaction), then the file is deleted (sweep). When the
# storage does not answer, the name waits in file_deletions and the daily job tries again: an erased candidate's CV is never left behind.
# Names are random, made by the app. No AI; boto3 is imported only when the bucket is used.
import os
import re
import threading

import db

PREFIX = "files/"
UNAVAILABLE = "Files aren't available right now. Try again in a moment."
CLIENT = None            # tests put a fake S3 client here
_NAME = re.compile(r"[A-Za-z0-9_-]{8,80}\.[a-z0-9]{2,5}")
_lock = threading.Lock()


class FileStoreError(Exception):
    """The storage could not be reached or refused. Its text says nothing about the file."""


def bucket():
    """The bucket's name, or None for the folder. In production never the folder, also in the daily jobs: there, a file in S3 would look already deleted."""
    name = os.environ.get("HRM_S3_BUCKET") or None
    if name is None and db.production():
        raise FileStoreError("NoBucket")
    return name


def files_dir():
    return os.environ.get("HRM_FILES_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "private_files")


def _valid(name):
    if not _NAME.fullmatch(str(name or "")):
        raise ValueError("not a stored file name")
    return name


def _client():
    global CLIENT
    with _lock:
        if CLIENT is None:
            import boto3                       # imported here: development and the tests need neither the package nor AWS
            from botocore.config import Config
            CLIENT = boto3.client("s3", config=Config(connect_timeout=3, read_timeout=15, retries={"max_attempts": 3, "mode": "standard"}))
        return CLIENT


def _code(error):
    return str(((getattr(error, "response", None) or {}).get("Error") or {}).get("Code") or type(error).__name__)


def put(name, data, media_type="application/octet-stream"):
    """Keep the bytes under a new name; never over a file already there."""
    _valid(name)
    if bucket():
        try:
            _client().put_object(Bucket=bucket(), Key=PREFIX + name, Body=data, ContentType=media_type, ServerSideEncryption="AES256", IfNoneMatch="*")
        except Exception as e:
            raise FileStoreError(_code(e)) from None
        return
    os.makedirs(files_dir(), mode=0o700, exist_ok=True)
    with open(os.open(os.path.join(files_dir(), name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)


def get(name):
    """The bytes, or None when there is no such file. FileStoreError when the storage cannot say."""
    if not name:
        return None
    _valid(name)
    if bucket():
        try:
            return _client().get_object(Bucket=bucket(), Key=PREFIX + name)["Body"].read()
        except Exception as e:
            if _code(e) in ("NoSuchKey", "404"):
                return None
            raise FileStoreError(_code(e)) from None
    try:
        with open(os.path.join(files_dir(), name), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def text(name):
    data = get(name)
    return None if data is None else data.decode("utf-8")


def _delete(name):
    if bucket():
        _client().delete_object(Bucket=bucket(), Key=PREFIX + _valid(name))       # deleting a missing file is not an error
        return
    try:
        os.remove(os.path.join(files_dir(), _valid(name)))
    except FileNotFoundError:
        pass


def forget(conn, *names):
    """In the transaction that removes the last mention of these files: they must be deleted. Call sweep(names) once it is saved."""
    for name in names:
        if name:
            conn.execute("INSERT INTO file_deletions (file_name) VALUES (?) ON CONFLICT (file_name) DO NOTHING", (name,))


def sweep(names=None):
    """Delete the files waiting in file_deletions (only `names` when given). Never raises for a file: what fails waits for the next time.
    Returns {"deleted", "waiting"}."""
    conn = db.get_conn()
    try:
        with conn:
            rows = [r["file_name"] for r in conn.execute("SELECT file_name FROM file_deletions ORDER BY attempts, asked_at LIMIT 1000").fetchall()]
        waiting = [n for n in rows if names is None or n in names]
        deleted = 0
        for name in waiting:
            try:
                _delete(name)
            except Exception as e:
                with conn:
                    conn.execute("UPDATE file_deletions SET attempts = attempts + 1, last_error = ? WHERE file_name = ?",
                                 (str(e) if isinstance(e, FileStoreError) else _code(e), name))
                continue
            with conn:
                conn.execute("DELETE FROM file_deletions WHERE file_name = ?", (name,))
            deleted += 1
        return {"deleted": deleted, "waiting": len(waiting) - deleted}
    finally:
        conn.close()


def discard(*names):
    """Files just written whose row could not be saved: delete them, now or at the next sweep."""
    names = [n for n in names if n]
    conn = db.get_conn()
    try:
        with conn:
            forget(conn, *names)
    finally:
        conn.close()
    sweep(names)
