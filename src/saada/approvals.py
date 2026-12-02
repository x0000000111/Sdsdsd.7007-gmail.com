"""SQLite-backed, single-use, operation-scoped approval records."""
import secrets
import sqlite3
from datetime import datetime, timezone

class ApprovalStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS approvals (
            approval_id TEXT PRIMARY KEY, subject TEXT NOT NULL, action TEXT NOT NULL,
            resource TEXT NOT NULL, approved_by TEXT NOT NULL, expires_at TEXT NOT NULL,
            consumed INTEGER NOT NULL DEFAULT 0
        )""")
        self.db.commit()

    def issue(self, *, subject, action, resource, approved_by, expires_at):
        if not all(isinstance(v, str) and v.strip() for v in
                   (subject, action, resource, approved_by)):
            raise ValueError("approval_fields_required")
        if expires_at.tzinfo is None:
            raise ValueError("timezone_aware_expiry_required")
        approval_id = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,0)",
                        (approval_id, subject, action, resource, approved_by,
                         expires_at.astimezone(timezone.utc).isoformat()))
        self.db.commit()
        return type("Approval", (), {"approval_id": approval_id})()

    def consume(self, approval_id, *, subject, action, resource):
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute("BEGIN IMMEDIATE")
        row = self.db.execute("""SELECT approval_id FROM approvals
            WHERE approval_id=? AND subject=? AND action=? AND resource=?
            AND approved_by<>subject AND expires_at>? AND consumed=0""",
            (approval_id, subject, action, resource, now)).fetchone()
        if row is None:
            self.db.rollback()
            return False
        updated = self.db.execute(
            "UPDATE approvals SET consumed=1 WHERE approval_id=? AND consumed=0",
            (approval_id,)).rowcount
        self.db.commit()
        return updated == 1

    def close(self):
        self.db.close()
