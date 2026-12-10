"""SQLite audit store. Transactions arbitrate concurrent idempotency."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from .adapters import native_output
from .engine import Outcome, ProviderMetadata, REASONS, no_suggestion


class Conflict(Exception):
    pass


def pending(analysis_id: str) -> dict:
    return {"analysis_id": analysis_id, "status": "pending",
            "status_url": f"/api/v1/analyses/{analysis_id}"}


class Store:
    def __init__(self, path: Path):
        self.path = path
        with self.connection() as con:
            con.execute("PRAGMA journal_mode = WAL")
            con.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    @contextmanager
    def connection(self):
        con = sqlite3.connect(self.path, timeout=2)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA foreign_keys = ON")
            with con:
                yield con
        finally:
            con.close()

    def reserve(self, tenant: str, key: str | None, body: dict, case_id: str,
                profile: str, meta: ProviderMetadata, timeout: float):
        digest = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
        analysis_id = f"ANL-{uuid4()}"
        now = datetime.now(UTC)
        with self.connection() as con:
            inserted = con.execute(
                "INSERT INTO requests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(tenant, idempotency_key) DO NOTHING",
                (analysis_id, tenant, case_id, profile, key, digest, meta.provider, meta.model,
                 meta.prompt_version, now.isoformat(), (now + timedelta(seconds=timeout + 10)).isoformat()),
            )
            if inserted.rowcount == 1:
                return analysis_id, True
            existing = con.execute(
                "SELECT analysis_id, body_hash FROM requests WHERE tenant = ? AND idempotency_key = ?",
                (tenant, key),
            ).fetchone()
            if existing["body_hash"] != digest:
                raise Conflict
            return existing["analysis_id"], False

    def get(self, tenant: str, analysis_id: str) -> dict | None:
        with self.connection() as con:
            row = con.execute(
                "SELECT r.*, a.envelope_json FROM requests r LEFT JOIN analyses a USING(analysis_id) "
                "WHERE r.tenant = ? AND r.analysis_id = ?", (tenant, analysis_id)
            ).fetchone()
        if row is None:
            return None
        if row["envelope_json"]:
            return json.loads(row["envelope_json"])
        if datetime.now(UTC) > datetime.fromisoformat(row["deadline_at"]):
            return self.finish(analysis_id, no_suggestion(row["case_id"], "interrupted", "error"))
        return pending(analysis_id)

    def finish(self, analysis_id: str, outcome: Outcome) -> dict:
        run = outcome.recording
        with self.connection() as con:
            row = con.execute("SELECT * FROM requests WHERE analysis_id = ?", (analysis_id,)).fetchone()
            now = datetime.now(UTC).isoformat()
            meta = {key: row[key] for key in ("provider", "model", "profile", "created_at")}
            meta.update(duration_ms=run.duration_ms, tokens_in=run.tokens_in, tokens_out=run.tokens_out)
            analysis = native_output(outcome.analysis)
            envelope = {"analysis_id": analysis_id, "status": analysis["status"],
                        "analysis": analysis, "meta": meta}
            if outcome.error_code:
                envelope["error"] = {"code": outcome.error_code, "message": REASONS[outcome.error_code]}
            con.execute(
                "INSERT INTO analyses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(analysis_id) DO UPDATE SET raw_output = COALESCE(analyses.raw_output, excluded.raw_output), "
                "recorded_at = COALESCE(analyses.recorded_at, excluded.recorded_at)",
                (analysis_id, outcome.audit_status, run.duration_ms, run.tokens_in, run.tokens_out,
                 run.raw_text, outcome.error_code, run.recorded_at, json.dumps(envelope), now),
            )
            final = con.execute(
                "SELECT envelope_json FROM analyses WHERE analysis_id = ?", (analysis_id,)
            ).fetchone()
            return json.loads(final["envelope_json"])
