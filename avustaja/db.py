"""SQLite-tallennus viesteille ja audit-lokille. Vaihdettavissa PostgreSQL:ään samalla SQL:llä."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    guest_name TEXT NOT NULL DEFAULT '',
    guest_contact TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    status TEXT NOT NULL,              -- processing | pending_review | needs_human | sent | rejected
    urgent INTEGER NOT NULL DEFAULT 0,
    category TEXT,
    confidence REAL,
    classification_json TEXT,
    sources_json TEXT,
    draft TEXT,
    draft_json TEXT,
    escalation_reasons_json TEXT,
    final_reply TEXT,
    reviewer TEXT,
    reviewed_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT
);
"""

JSON_FIELDS = {"classification_json": "classification", "sources_json": "sources",
               "draft_json": "draft_details", "escalation_reasons_json": "escalation_reasons"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def _row(self, row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        d = dict(row)
        for col, key in JSON_FIELDS.items():
            raw = d.pop(col)
            d[key] = json.loads(raw) if raw else None
        d["urgent"] = bool(d["urgent"])
        return d

    def audit(self, message_id: int, actor: str, action: str, detail: str = "") -> None:
        self.conn.execute("INSERT INTO audit_log(message_id, at, actor, action, detail) VALUES (?,?,?,?,?)",
                          (message_id, now(), actor, action, detail))

    def create_message(self, text: str, guest_name: str, guest_contact: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO messages(created_at, guest_name, guest_contact, text, status) VALUES (?,?,?,?, 'processing')",
            (now(), guest_name, guest_contact, text))
        self.audit(cur.lastrowid, "system", "received")
        return cur.lastrowid

    def save_processing_result(self, message_id: int, *, status: str, urgent: bool, classification: dict | None,
                               sources: list[dict], draft: dict | None, reasons: list[str]) -> None:
        self.conn.execute(
            """UPDATE messages SET status=?, urgent=?, category=?, confidence=?, classification_json=?,
               sources_json=?, draft=?, draft_json=?, escalation_reasons_json=? WHERE id=? AND status='processing'""",
            (status, int(urgent),
             classification["category"] if classification else None,
             classification["confidence"] if classification else None,
             json.dumps(classification, ensure_ascii=False) if classification else None,
             json.dumps(sources, ensure_ascii=False),
             draft["reply"] if draft and draft.get("answerable") else None,
             json.dumps(draft, ensure_ascii=False) if draft else None,
             json.dumps(reasons, ensure_ascii=False),
             message_id))
        self.audit(message_id, "assistant", status, "; ".join(reasons))

    def get(self, message_id: int) -> dict | None:
        return self._row(self.conn.execute("SELECT * FROM messages WHERE id=?", (message_id,)).fetchone())

    def list(self, status: str | None = None, limit: int = 200) -> list[dict]:
        # Kiireelliset ensin, sitten uusimmat.
        q = "SELECT * FROM messages {} ORDER BY urgent DESC, id DESC LIMIT ?"
        rows = (self.conn.execute(q.format("WHERE status=?"), (status, limit)) if status
                else self.conn.execute(q.format(""), (limit,)))
        return [self._row(r) for r in rows.fetchall()]

    def history(self, message_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT at, actor, action, detail FROM audit_log WHERE message_id=? ORDER BY id", (message_id,))]

    def mark_reviewed(self, message_id: int, *, from_statuses: tuple[str, ...], status: str,
                      reviewer: str, final_reply: str | None, detail: str = "") -> bool:
        """Atominen tilasiirtymä: palauttaa False, jos joku muu ehti käsitellä viestin ensin."""
        placeholders = ",".join("?" * len(from_statuses))
        cur = self.conn.execute(
            f"UPDATE messages SET status=?, final_reply=?, reviewer=?, reviewed_at=? "
            f"WHERE id=? AND status IN ({placeholders})",
            (status, final_reply, reviewer, now(), message_id, *from_statuses))
        if cur.rowcount:
            self.audit(message_id, reviewer, status, detail)
        return bool(cur.rowcount)
