"""SQLite persistence for approval lifecycle records and audit events.

This is durable local storage, not tamper-proof or identity-authenticating.
The application must authenticate actors and authorize every operation.
"""

import sqlite3
from pathlib import Path
from threading import RLock

from .approvals import (
    ApprovalRequest, create_approval_request, decide_approval, consume_approval,
)
from .audit import AuditEvent, create_audit_event


class SecurityRepository:
    """Persist approvals transactionally and audit events append-only by API."""

    def __init__(self, database_path: str | Path) -> None:
        if not isinstance(database_path, (str, Path)) or not str(database_path).strip():
            raise ValueError("database_path must be a non-empty path")
        self._connection = sqlite3.connect(
            str(database_path), check_same_thread=False, isolation_level=None
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._connection.execute("PRAGMA synchronous = FULL")
        self._connection.execute("PRAGMA recursive_triggers = ON")
        if str(database_path) != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._lock = RLock()
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS approval_requests (
                request_id TEXT PRIMARY KEY,
                requester_id TEXT NOT NULL,
                action TEXT NOT NULL,
                resource_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('pending', 'approved', 'rejected', 'consumed')
                ),
                approver_id TEXT NOT NULL DEFAULT '',
                decided_at TEXT NOT NULL DEFAULT '',
                consumed_at TEXT NOT NULL DEFAULT ''
            );
            CREATE TRIGGER IF NOT EXISTS approval_requests_valid_transition
            BEFORE UPDATE ON approval_requests
            WHEN NOT (
                (
                    OLD.status = 'pending'
                    AND NEW.status IN ('approved', 'rejected')
                    AND NEW.request_id = OLD.request_id
                    AND NEW.requester_id = OLD.requester_id
                    AND NEW.action = OLD.action
                    AND NEW.resource_id = OLD.resource_id
                    AND NEW.expires_at = OLD.expires_at
                    AND NEW.approver_id <> OLD.requester_id
                    AND length(trim(NEW.approver_id)) > 0
                    AND length(trim(NEW.decided_at)) > 0
                    AND NEW.consumed_at = ''
                )
                OR
                (
                    OLD.status = 'approved'
                    AND NEW.status = 'consumed'
                    AND NEW.request_id = OLD.request_id
                    AND NEW.requester_id = OLD.requester_id
                    AND NEW.action = OLD.action
                    AND NEW.resource_id = OLD.resource_id
                    AND NEW.expires_at = OLD.expires_at
                    AND NEW.approver_id = OLD.approver_id
                    AND NEW.decided_at = OLD.decided_at
                    AND length(trim(NEW.consumed_at)) > 0
                )
            )
            BEGIN
                SELECT RAISE(ABORT, 'invalid approval state transition');
            END;
            CREATE TRIGGER IF NOT EXISTS approval_requests_no_delete
            BEFORE DELETE ON approval_requests
            BEGIN
                SELECT RAISE(ABORT, 'approval requests cannot be deleted');
            END;
            CREATE TABLE IF NOT EXISTS audit_events (
                event_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                action TEXT NOT NULL,
                outcome TEXT NOT NULL,
                reason_code TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS audit_events_no_update
            BEFORE UPDATE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit events are append-only');
            END;
            CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit events are append-only');
            END;
            """
        )

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()

    @staticmethod
    def _approval(row) -> ApprovalRequest:
        return ApprovalRequest(**dict(row))

    @staticmethod
    def _audit(row) -> AuditEvent:
        return AuditEvent(**dict(row))

    def create_approval(self, *, request_id, requester_id, action, resource_id,
                        expires_at, now) -> ApprovalRequest:
        request = create_approval_request(
            request_id=request_id, requester_id=requester_id, action=action,
            resource_id=resource_id, expires_at=expires_at, now=now,
        )
        with self._lock:
            try:
                self._connection.execute(
                    """INSERT INTO approval_requests
                    (request_id, requester_id, action, resource_id, expires_at, status,
                     approver_id, decided_at, consumed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        request.request_id, request.requester_id, request.action,
                        request.resource_id, request.expires_at, request.status,
                        request.approver_id, request.decided_at, request.consumed_at,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("approval request ID already exists") from exc
        return request

    def get_approval(self, request_id: str) -> ApprovalRequest | None:
        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("request_id must be a non-empty string")
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM approval_requests WHERE request_id = ?",
                (request_id.strip(),),
            ).fetchone()
        return self._approval(row) if row else None

    def decide(self, request_id: str, *, approver_id: str, decision: str,
               decided_at: str, now: str, audit_event_id: str,
               audit_timestamp: str) -> ApprovalRequest:
        """Decide and append the matching audit event in one transaction."""
        event = create_audit_event(
            event_id=audit_event_id, timestamp=audit_timestamp,
            actor_id=approver_id, action="approval.decide",
            outcome="success" if decision == "approved" else "denied",
            reason_code="approval_approved" if decision == "approved" else "approval_rejected",
        )
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute(
                    "SELECT * FROM approval_requests WHERE request_id = ?",
                    (request_id,),
                ).fetchone()
                if row is None:
                    raise KeyError("approval request not found")
                updated = decide_approval(
                    self._approval(row), approver_id=approver_id, decision=decision,
                    decided_at=decided_at, now=now,
                )
                cursor = self._connection.execute(
                    """UPDATE approval_requests
                    SET status = ?, approver_id = ?, decided_at = ?
                    WHERE request_id = ? AND status = 'pending'""",
                    (updated.status, updated.approver_id, updated.decided_at, request_id),
                )
                if cursor.rowcount != 1:
                    raise ValueError("approval request changed concurrently")
                self._insert_audit(event)
                self._connection.execute("COMMIT")
                return updated
            except Exception:
                self._connection.execute("ROLLBACK")
                raise

    def consume(self, request_id: str, *, action: str, resource_id: str,
                consumed_at: str, now: str, actor_id: str,
                audit_event_id: str, audit_timestamp: str) -> ApprovalRequest:
        """Consume and append the matching audit event in one transaction."""
        event = create_audit_event(
            event_id=audit_event_id, timestamp=audit_timestamp,
            actor_id=actor_id, action="approval.consume",
            outcome="success", reason_code="approval_consumed",
        )
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute(
                    "SELECT * FROM approval_requests WHERE request_id = ?",
                    (request_id,),
                ).fetchone()
                if row is None:
                    raise KeyError("approval request not found")
                updated = consume_approval(
                    self._approval(row), action=action, resource_id=resource_id,
                    consumed_at=consumed_at, now=now,
                )
                cursor = self._connection.execute(
                    """UPDATE approval_requests SET status = 'consumed', consumed_at = ?
                    WHERE request_id = ? AND status = 'approved'""",
                    (updated.consumed_at, request_id),
                )
                if cursor.rowcount != 1:
                    raise ValueError("approval request changed concurrently")
                self._insert_audit(event)
                self._connection.execute("COMMIT")
                return updated
            except Exception:
                self._connection.execute("ROLLBACK")
                raise

    def _insert_audit(self, event: AuditEvent) -> None:
        """Insert an already validated audit event inside the caller's transaction."""
        try:
            self._connection.execute(
                """INSERT INTO audit_events
                (event_id, timestamp, actor_id, action, outcome, reason_code)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (event.event_id, event.timestamp, event.actor_id, event.action,
                 event.outcome, event.reason_code),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("audit event ID already exists") from exc

    def append_audit(self, *, event_id, timestamp, actor_id, action, outcome, reason_code):
        event = create_audit_event(
            event_id=event_id, timestamp=timestamp, actor_id=actor_id, action=action,
            outcome=outcome, reason_code=reason_code,
        )
        with self._lock:
            try:
                try:
                    self._insert_audit(event)
                except sqlite3.IntegrityError as exc:
                    raise ValueError("audit event ID already exists") from exc
            except sqlite3.IntegrityError as exc:
                raise ValueError("audit event ID already exists") from exc
        return event

    def list_audit(self, *, limit: int = 100) -> list[AuditEvent]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1 to 1000")
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM audit_events ORDER BY timestamp DESC, event_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._audit(row) for row in rows]
