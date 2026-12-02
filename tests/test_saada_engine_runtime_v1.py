import pytest

from saada_engine_runtime_v1 import Engine, JobState, PolicyError


def test_read_only_job_runs_and_is_audited():
    engine = Engine(handlers={"health_check": lambda payload: {"ok": True}})
    job = engine.submit("health_check")
    done = engine.run(job.id)
    assert done.state is JobState.SUCCEEDED
    assert done.result == {"ok": True}
    assert any(item["event"] == "job.succeeded" for item in engine.audit_log())


def test_unregistered_handler_is_rejected():
    engine = Engine()
    with pytest.raises(PolicyError):
        engine.submit("unknown")


def test_write_job_is_rejected_by_default():
    engine = Engine(handlers={"change": lambda payload: "changed"})
    with pytest.raises(PolicyError):
        engine.submit("change", write_required=True)


def test_failed_handler_is_recorded():
    def fail(_):
        raise ValueError("expected")
    engine = Engine(handlers={"bad": fail})
    job = engine.submit("bad")
    result = engine.run(job.id)
    assert result.state is JobState.FAILED
    assert "ValueError" in result.error


def test_job_capacity_is_bounded():
    engine = Engine(max_jobs=1, handlers={"noop": lambda payload: None})
    engine.submit("noop")
    with pytest.raises(PolicyError):
        engine.submit("noop")
