-- 0003: files whose row is gone (erased, replaced, deleted) and that still have to be deleted from storage. Written in the same transaction as the
-- change, so a file is never left behind when S3 does not answer (file_store.py). The names are random: no personal data here.
CREATE TABLE file_deletions (
    file_name  TEXT COLLATE "C" PRIMARY KEY,
    asked_at   TEXT COLLATE "C" NOT NULL DEFAULT now_text(),
    attempts   INTEGER NOT NULL DEFAULT 0,
    last_error TEXT COLLATE "C"                 -- the error's kind, never its text
);
