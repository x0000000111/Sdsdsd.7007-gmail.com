"""SQLite-backed, single-use, operation-scoped approval records."""
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from types import SimpleNamespace


class ApprovalStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()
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
        # Canonicalize identifiers before comparison and persistence so
        # whitespace cannot disguise a self-approval or split one identity.
        subject, action, resource, approved_by = (
            value.strip() for value in (subject, action, resource, approved_by)
        )
        if subject == approved_by:
            raise ValueError("self_approval_forbidden")
        if not isinstance(expires_at, datetime) or expires_at.tzinfo is None:
            raise ValueError("timezone_aware_expiry_required")
        expires_at = expires_at.astimezone(timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("approval_expiry_must_be_in_future")
        approval_id = secrets.token_urlsafe(32)
        with self._lock:
            self.db.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,0)",
                            (approval_id, subject, action, resource, approved_by,
                             expires_at.isoformat()))
            self.db.commit()
        return SimpleNamespace(approval_id=approval_id)

    def consume(self, approval_id, *, subject, action, resource, approved_by):
        if not all(isinstance(v, str) and v.strip() for v in
                   (approval_id, subject, action, resource, approved_by)):
            return False
        approval_id, subject, action, resource, approved_by = (
            value.strip() for value in
            (approval_id, subject, action, resource, approved_by)
        )
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute("""SELECT approval_id FROM approvals
                    WHERE approval_id=? AND subject=? AND action=? AND resource=?
                    AND approved_by=? AND approved_by<>subject
                    AND expires_at>? AND consumed=0""",
                    (approval_id, subject, action, resource, approved_by, now)).fetchone()
                if row is None:
                    self.db.rollback()
                    return False
                updated = self.db.execute(
                    "UPDATE approvals SET consumed=1 WHERE approval_id=? AND consumed=0",
                    (approval_id,)).rowcount
                if updated != 1:
                    self.db.rollback()
                    return False
                self.db.commit()
                return True
            except Exception:
                self.db.rollback()
                raise

    def close(self):
        with self._lock:
            self.db.close()
