-- 0002: the labour code's tables, so an empty database gets everything. They were made by labour_code/store.py and sync.py until now.
-- {law} is their schema: public (the tests put them in their own, migrate.py). IF NOT EXISTS: a database the sync already filled keeps its
-- tables and data. The nightly sync builds chunks_next beside chunks, with the same columns and indexes (store.schema), and swaps them.
-- The data itself is not in a migration: the sync loads it.
CREATE EXTENSION IF NOT EXISTS vector SCHEMA public;

CREATE TABLE IF NOT EXISTS {law}.chunks (
    chunk_id    text PRIMARY KEY,
    num         text NOT NULL,
    part        text,
    path        text,
    etat        text,
    date_fin    date,
    text        text NOT NULL,
    search_text text NOT NULL,
    embedding   public.vector(1536) NOT NULL,
    article_id  text,           -- Légifrance LEGIARTI id: a new version of an article gets a new one
    cid         text,           -- the article's id across its versions
    text_hash   text,           -- sha256 of search_text: an unchanged chunk keeps its vector
    tsv tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('french', coalesce(text, '')), 'A') ||
        setweight(to_tsvector('french', coalesce(path, '')), 'D')
    ) STORED
);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON {law}.chunks USING hnsw (embedding public.vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON {law}.chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_num_idx ON {law}.chunks (num);

CREATE TABLE IF NOT EXISTS {law}.law_sync_runs (
    id              serial PRIMARY KEY,
    ran_at          timestamptz NOT NULL DEFAULT now(),
    live_table      text NOT NULL,
    legifrance_date date,
    env             text,
    result          text NOT NULL,          -- applied | no change | review | held | failed
    reason          text NOT NULL DEFAULT '',
    articles        int,
    added           int,
    changed         int,
    removed         int,
    recall          jsonb,
    cost_usd        numeric(10, 4) NOT NULL DEFAULT 0,
    checks          jsonb,                  -- self-check and generated questions
    costs           jsonb,                  -- tonight's cost, step by step
    fingerprint     text                    -- what a review night built: approve switches only that
);
-- the recall check's model answers: the same request at temperature 0 gets the same answer, so it is paid for once
CREATE TABLE IF NOT EXISTS {law}.law_sync_cache (key text PRIMARY KEY, answer text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
