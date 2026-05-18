"""SQLite database for analysis history and comparisons."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .config import get_config


def _get_db_path(config: dict | None = None) -> Path:
    """Resolve database file path."""
    cfg = config or get_config()
    raw = cfg.get("database", {}).get("path", "data/resume_analyzer.db")
    p = Path(raw)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent / p
    return p


def _init_db(conn: sqlite3.Connection) -> None:
    """Create tables if they do not exist."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            resume_name TEXT NOT NULL,
            resume_text_hash TEXT,
            resume_text TEXT,
            job_description TEXT,
            score_result TEXT,
            match_result TEXT,
            suggestions_result TEXT,
            analysis_result TEXT,
            tokens_used INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS comparisons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            resume_a_name TEXT NOT NULL,
            resume_b_name TEXT NOT NULL,
            job_description TEXT,
            comparison_result TEXT,
            tokens_used INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at);
        CREATE INDEX IF NOT EXISTS idx_analyses_name ON analyses(resume_name);
        CREATE INDEX IF NOT EXISTS idx_comparisons_created ON comparisons(created_at);
    """)


def get_connection(config: dict | None = None) -> sqlite3.Connection:
    """Get a database connection, initializing if needed."""
    db_path = _get_db_path(config)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    return conn


def save_analysis(
    resume_name: str,
    resume_text: str,
    job_description: str | None,
    score_result: dict | None,
    match_result: dict | None,
    suggestions_result: dict | None,
    analysis_result: dict | None,
    tokens_used: int = 0,
    config: dict | None = None,
) -> int:
    """Save an analysis record to the database.

    Returns the inserted row ID.
    """
    import hashlib
    conn = get_connection(config)
    try:
        text_hash = hashlib.sha256(resume_text.encode()).hexdigest()[:16]
        cursor = conn.execute(
            """INSERT INTO analyses
               (resume_name, resume_text_hash, resume_text, job_description,
                score_result, match_result, suggestions_result, analysis_result,
                tokens_used, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                resume_name,
                text_hash,
                resume_text,
                job_description,
                json.dumps(score_result) if score_result else None,
                json.dumps(match_result) if match_result else None,
                json.dumps(suggestions_result) if suggestions_result else None,
                json.dumps(analysis_result) if analysis_result else None,
                tokens_used,
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def save_comparison(
    resume_a_name: str,
    resume_b_name: str,
    job_description: str | None,
    comparison_result: dict,
    tokens_used: int = 0,
    config: dict | None = None,
) -> int:
    """Save a comparison record. Returns row ID."""
    conn = get_connection(config)
    try:
        cursor = conn.execute(
            """INSERT INTO comparisons
               (resume_a_name, resume_b_name, job_description,
                comparison_result, tokens_used, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                resume_a_name,
                resume_b_name,
                job_description,
                json.dumps(comparison_result),
                tokens_used,
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_history(
    limit: int = 20,
    resume_name: str | None = None,
    config: dict | None = None,
) -> list[dict]:
    """Retrieve analysis history records."""
    conn = get_connection(config)
    try:
        if resume_name:
            rows = conn.execute(
                "SELECT * FROM analyses WHERE resume_name = ? ORDER BY created_at DESC LIMIT ?",
                (resume_name, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_comparison_history(
    limit: int = 20,
    config: dict | None = None,
) -> list[dict]:
    """Retrieve comparison history records."""
    conn = get_connection(config)
    try:
        rows = conn.execute(
            "SELECT * FROM comparisons ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_analysis_by_id(record_id: int, config: dict | None = None) -> dict | None:
    """Retrieve a single analysis record by ID."""
    conn = get_connection(config)
    try:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id = ?", (record_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def delete_analysis(record_id: int, config: dict | None = None) -> bool:
    """Delete an analysis record by ID."""
    conn = get_connection(config)
    try:
        cursor = conn.execute("DELETE FROM analyses WHERE id = ?", (record_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
