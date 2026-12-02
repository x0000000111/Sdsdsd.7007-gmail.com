# SAADA Internal Engine v1

## Purpose
A small in-process coordinator for trusted SAADA tasks. It provides handler
registration, bounded job submission, explicit job states, and an in-memory
audit trail.

## Safety model
- Read-only mode is the default.
- No shell execution, network access, cloud API calls, IAM changes, or billing
  operations are implemented.
- Only explicitly registered Python handlers can run.
- Jobs marked `write_required=True` are rejected unless the application
  deliberately constructs the engine with `allow_writes=True`.
- The job queue and audit log are in memory; they do not survive process restart.

## Minimal use
```python
from saada_engine_runtime_v1 import Engine

engine = Engine()
engine.register("health_check", lambda payload: {"ok": True})
job = engine.submit("health_check")
completed = engine.run(job.id)
print(engine.status())
```

## Deployment boundary
This package is a library, not an installed background service. A host process,
service manager, persistent queue, durable audit storage, authentication, and
operational monitoring must be designed and tested before unattended deployment.
