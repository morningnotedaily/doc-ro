"""SQLite (WAL) database management with append-only audit log immutability triggers."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from app.config import DATA_DIR, settings


def get_db_path() -> Path:
    url = settings.database_url
    if url.startswith("sqlite:///"):
        return Path(url.replace("sqlite:///", "", 1))
    return DATA_DIR / "docro.db"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS classrooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    grade INTEGER NOT NULL,
    semester INTEGER NOT NULL,
    school_name TEXT NOT NULL,
    dialect_profile TEXT NOT NULL DEFAULT 'south_hcm',
    teacher_name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    classroom_id INTEGER NOT NULL REFERENCES classrooms(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    student_code TEXT NOT NULL UNIQUE,
    preferred_dialect_override TEXT,
    parent_name TEXT NOT NULL,
    parent_zalo_phone TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    grade INTEGER NOT NULL,
    semester INTEGER NOT NULL,
    word_count INTEGER NOT NULL,
    text_vi TEXT NOT NULL,
    text_ko_summary TEXT NOT NULL,
    difficulty_level TEXT NOT NULL,
    target_phonemes_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS screening_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    passage_id INTEGER NOT NULL REFERENCES passages(id) ON DELETE RESTRICT,
    dialect_profile TEXT NOT NULL,
    duration_sec REAL NOT NULL,
    audio_filename TEXT,
    asr_provider TEXT NOT NULL,
    raw_transcript TEXT NOT NULL,
    wcpm REAL NOT NULL,
    accuracy_pct REAL NOT NULL,
    risk_band TEXT NOT NULL,
    effective_correct_count INTEGER NOT NULL DEFAULT 0,
    total_ref_words INTEGER NOT NULL DEFAULT 0,
    dialect_excluded_count INTEGER NOT NULL DEFAULT 0,
    self_correction_count INTEGER NOT NULL DEFAULT 0,
    error_summary_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_review',
    created_at TEXT NOT NULL,
    reviewed_at TEXT
);

CREATE TABLE IF NOT EXISTS token_alignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES screening_sessions(id) ON DELETE CASCADE,
    seq_index INTEGER NOT NULL,
    ref_word TEXT,
    hyp_word TEXT,
    start_ms INTEGER,
    end_ms INTEGER,
    asr_confidence REAL,
    auto_category TEXT NOT NULL,
    dialect_rule_code TEXT,
    teacher_override_category TEXT,
    effective_category TEXT NOT NULL,
    teacher_note TEXT,
    ref_phonology_json TEXT,
    hyp_phonology_json TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES screening_sessions(id) ON DELETE CASCADE,
    token_id INTEGER,
    actor_name TEXT NOT NULL,
    action_type TEXT NOT NULL,
    previous_value_json TEXT,
    new_value_json TEXT NOT NULL,
    reason TEXT,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parent_report_tokens (
    token TEXT PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    session_id INTEGER NOT NULL REFERENCES screening_sessions(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    view_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_sessions_student ON screening_sessions(student_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tokens_session ON token_alignments(session_id, seq_index);
CREATE INDEX IF NOT EXISTS idx_audit_session ON audit_logs(session_id, id);

-- Enforce strict append-only immutability on audit_logs at the database engine level
CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_update
BEFORE UPDATE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit_logs is strictly append-only: UPDATE forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_delete
BEFORE DELETE ON audit_logs
BEGIN
    SELECT RAISE(ABORT, 'audit_logs is strictly append-only: DELETE forbidden');
END;
"""


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA_SQL)


def append_audit_log(
    conn: sqlite3.Connection,
    *,
    session_id: int,
    actor_name: str,
    action_type: str,
    new_value: Dict[str, Any],
    previous_value: Optional[Dict[str, Any]] = None,
    token_id: Optional[int] = None,
    reason: Optional[str] = None,
    created_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Append an immutable, SHA-256 hash-chained audit record."""
    ts = created_at or utc_now_iso()
    last = conn.execute(
        "SELECT entry_hash FROM audit_logs WHERE session_id = ? ORDER BY id DESC LIMIT 1",
        (session_id,),
    ).fetchone()
    prev_hash = last["entry_hash"] if last else "GENESIS"

    prev_json = json.dumps(previous_value, ensure_ascii=False, sort_keys=True) if previous_value is not None else None
    new_json = json.dumps(new_value, ensure_ascii=False, sort_keys=True)

    payload_str = f"{prev_hash}|{session_id}|{token_id}|{actor_name}|{action_type}|{prev_json}|{new_json}|{reason or ''}|{ts}"
    entry_hash = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()[:24]

    cur = conn.execute(
        """
        INSERT INTO audit_logs
            (session_id, token_id, actor_name, action_type, previous_value_json, new_value_json, reason, prev_hash, entry_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (session_id, token_id, actor_name, action_type, prev_json, new_json, reason, prev_hash, entry_hash, ts),
    )
    return {
        "id": cur.lastrowid,
        "session_id": session_id,
        "token_id": token_id,
        "actor_name": actor_name,
        "action_type": action_type,
        "previous_value": previous_value,
        "new_value": new_value,
        "reason": reason,
        "prev_hash": prev_hash,
        "entry_hash": entry_hash,
        "created_at": ts,
    }


def verify_audit_chain(conn: sqlite3.Connection, session_id: int) -> bool:
    """Verify cryptographic hash-chain integrity of all audit entries for a session."""
    rows = conn.execute(
        "SELECT * FROM audit_logs WHERE session_id = ? ORDER BY id ASC",
        (session_id,),
    ).fetchall()
    expected_prev = "GENESIS"
    for r in rows:
        if r["prev_hash"] != expected_prev:
            return False
        payload_str = (
            f"{r['prev_hash']}|{r['session_id']}|{r['token_id']}|{r['actor_name']}|"
            f"{r['action_type']}|{r['previous_value_json']}|{r['new_value_json']}|"
            f"{r['reason'] or ''}|{r['created_at']}"
        )
        recomputed = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()[:24]
        if recomputed != r["entry_hash"]:
            return False
        expected_prev = r["entry_hash"]
    return True
