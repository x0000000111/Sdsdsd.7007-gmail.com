"""SQLite audit chain with optional HMAC protection from full-database rewrites.

Set SAADA_AUDIT_HMAC_KEY to a random secret of at least 32 bytes held outside
the database (for example, a secret manager). Without it this is only an
unkeyed tamper-evident hash chain and cannot prevent a full-chain rewrite.
"""
import hashlib
import hmac
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone


class AuditLog:
    def __init__(self, path=":memory:", integrity_key=None):
        configured_key = integrity_key if integrity_key is not None else os.environ.get(
            "SAADA_AUDIT_HMAC_KEY"
        )
        if isinstance(configured_key, str):
            configured_key = configured_key.encode("utf-8")
        if configured_key is not None and (
            not isinstance(configured_key, bytes) or len(configured_key) < 32
        ):
            raise ValueError("audit_hmac_key_must_be_at_least_32_bytes")
        self._integrity_key = configured_key
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()
        self.db.execute("""CREATE TABLE IF NOT EXISTS audit_events (
            seq INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            actor TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL,
            outcome TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL
        )""")
        self.db.commit()

    @property
    def integrity_protected(self):
        return self._integrity_key is not None

    def _digest(self, payload):
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        if self._integrity_key is not None:
            return hmac.new(self._integrity_key, encoded, hashlib.sha256).hexdigest()
        return hashlib.sha256(encoded).hexdigest()

    def append(self, *, actor, action, resource, outcome):
        values = (actor, action, resource, outcome)
        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError("audit_fields_required")
        actor, action, resource, outcome = (value.strip() for value in values)
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute(
                    "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
                ).fetchone()
                previous = row[0] if row else "0" * 64
                timestamp = datetime.now(timezone.utc).isoformat()
                payload = {"timestamp": timestamp, "actor": actor, "action": action,
                           "resource": resource, "outcome": outcome,
                           "previous_hash": previous}
                digest = self._digest(payload)
                self.db.execute("""INSERT INTO audit_events
                    (timestamp,actor,action,resource,outcome,previous_hash,event_hash)
                    VALUES(?,?,?,?,?,?,?)""",
                    (timestamp, actor, action, resource, outcome, previous, digest))
                self.db.commit()
                return digest
            except Exception:
                self.db.rollback()
                raise

    def verify(self, *, expected_head_hash=None):
        """Verify the local chain and, optionally, an independently stored head hash.

        The expected hash must come from a trusted external checkpoint. Without
        that checkpoint, deleting a suffix (or the entire database) cannot be
        distinguished from a legitimately shorter history.
        """
        if expected_head_hash is not None and (
            not isinstance(expected_head_hash, str)
            or len(expected_head_hash) != 64
            or any(ch not in "0123456789abcdef" for ch in expected_head_hash)
        ):
            raise ValueError("invalid_expected_audit_head_hash")
        with self._lock:
            previous = "0" * 64
            rows = self.db.execute("""SELECT timestamp,actor,action,resource,outcome,
                previous_hash,event_hash FROM audit_events ORDER BY seq""").fetchall()
            for timestamp, actor, action, resource, outcome, stored_previous, stored_hash in rows:
                payload = {"timestamp": timestamp, "actor": actor, "action": action,
                           "resource": resource, "outcome": outcome,
                           "previous_hash": previous}
                digest = self._digest(payload)
                if stored_previous != previous or not hmac.compare_digest(stored_hash, digest):
                    return False
                previous = digest
            if expected_head_hash is not None and not hmac.compare_digest(
                previous, expected_head_hash
            ):
                return False
            return True

    def close(self):
        with self._lock:
            self.db.close()
