PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS requests (
    analysis_id TEXT PRIMARY KEY,
    tenant TEXT NOT NULL,
    case_id TEXT NOT NULL,
    profile TEXT NOT NULL,
    idempotency_key TEXT,
    body_hash TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    UNIQUE (tenant, idempotency_key)
);
CREATE TABLE IF NOT EXISTS analyses (
    analysis_id TEXT PRIMARY KEY REFERENCES requests (analysis_id),
    status TEXT NOT NULL CHECK (status IN ('ok','invalid','error','timeout','no_suggestion')),
    duration_ms INTEGER NOT NULL,
    tokens_in INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    raw_output TEXT,
    error TEXT,
    recorded_at TEXT,
    envelope_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
