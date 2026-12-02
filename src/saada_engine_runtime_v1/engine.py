"""Small, auditable orchestration engine.

The engine is deliberately read-only by default. It never executes shell commands,
changes cloud resources, or performs network operations. Applications register
trusted Python handlers explicitly and may opt into write-capable jobs only by
constructing an Engine with allow_writes=True.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from threading import RLock
from typing import Any, Callable
from uuid import uuid4


class PolicyError(RuntimeError):
    """Raised when a job violates the engine's execution policy."""


class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class Job:
    id: str
    name: str
    payload: dict[str, Any]
    write_required: bool
    state: JobState
    created_at: str
    updated_at: str
    result: Any = None
    error: str | None = None


Handler = Callable[[dict[str, Any]], Any]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Engine:
    """In-process job coordinator with explicit handler and permission allowlists."""

    def __init__(
        self,
        *,
        allow_writes: bool = False,
        max_jobs: int = 500,
        handlers: dict[str, Handler] | None = None,
    ) -> None:
        if max_jobs < 1:
            raise ValueError("max_jobs must be positive")
        self.allow_writes = allow_writes
        self.max_jobs = max_jobs
        self._handlers: dict[str, Handler] = dict(handlers or {})
        self._jobs: dict[str, Job] = {}
        self._events: list[dict[str, Any]] = []
        self._lock = RLock()
        self._record("engine.initialized", {"allow_writes": allow_writes})

    def register(self, name: str, handler: Handler) -> None:
        if not name or not name.replace("_", "").replace("-", "").isalnum():
            raise ValueError("handler name must be a simple identifier")
        if not callable(handler):
            raise TypeError("handler must be callable")
        with self._lock:
            if name in self._handlers:
                raise ValueError(f"handler already registered: {name}")
            self._handlers[name] = handler
            self._record("handler.registered", {"name": name})

    def submit(
        self, name: str, payload: dict[str, Any] | None = None, *, write_required: bool = False
    ) -> Job:
        with self._lock:
            if name not in self._handlers:
                raise PolicyError(f"unregistered handler: {name}")
            if write_required and not self.allow_writes:
                raise PolicyError("write-capable jobs are disabled by default")
            if len(self._jobs) >= self.max_jobs:
                raise PolicyError("job capacity reached")
            now = _now()
            job = Job(
                id=str(uuid4()),
                name=name,
                payload=dict(payload or {}),
                write_required=write_required,
                state=JobState.QUEUED,
                created_at=now,
                updated_at=now,
            )
            self._jobs[job.id] = job
            self._record("job.queued", {"job_id": job.id, "name": name})
            return job

    def run(self, job_id: str) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job.state is not JobState.QUEUED:
                raise PolicyError(f"job is not queued: {job.state.value}")
            if job.write_required and not self.allow_writes:
                blocked = self._replace(job, state=JobState.BLOCKED, error="writes disabled")
                self._record("job.blocked", {"job_id": job_id, "reason": "writes disabled"})
                return blocked
            handler = self._handlers[job.name]
            running = self._replace(job, state=JobState.RUNNING)
            self._record("job.started", {"job_id": job_id, "name": job.name})

        try:
            result = handler(dict(running.payload))
        except Exception as exc:
            with self._lock:
                failed = self._replace(
                    self._jobs[job_id], state=JobState.FAILED,
                    error=f"{type(exc).__name__}: {exc}",
                )
                self._record("job.failed", {"job_id": job_id, "error": failed.error})
                return failed

        with self._lock:
            succeeded = self._replace(self._jobs[job_id], state=JobState.SUCCEEDED, result=result)
            self._record("job.succeeded", {"job_id": job_id})
            return succeeded

    def get(self, job_id: str) -> Job:
        with self._lock:
            return self._jobs[job_id]

    def status(self) -> dict[str, Any]:
        with self._lock:
            counts = {state.value: 0 for state in JobState}
            for job in self._jobs.values():
                counts[job.state.value] += 1
            return {
                "mode": "read-write" if self.allow_writes else "read-only",
                "registered_handlers": sorted(self._handlers),
                "job_count": len(self._jobs),
                "jobs_by_state": counts,
                "event_count": len(self._events),
            }

    def audit_log(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(event) for event in self._events]

    def _replace(self, job: Job, **changes: Any) -> Job:
        updated = Job(**{**asdict(job), **changes, "updated_at": _now()})
        self._jobs[job.id] = updated
        return updated

    def _record(self, event: str, details: dict[str, Any]) -> None:
        self._events.append({"at": _now(), "event": event, "details": details})
