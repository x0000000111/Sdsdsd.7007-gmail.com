"""Bounded, analysis-only multi-engine orchestration with explicit independence metadata."""
from dataclasses import dataclass
from typing import Protocol


class EngineError(RuntimeError):
    """Safe orchestration failure."""


class NoEngineAvailable(EngineError):
    """No engine supports the requested capability."""


@dataclass(frozen=True)
class EngineRequest:
    request_id: str
    objective: str
    input_text: str
    capability: str
    context: tuple[str, ...] = ()
    max_output_chars: int = 8000
    timeout_seconds: float = 20.0

    def __post_init__(self):
        for name in ("request_id", "objective", "input_text", "capability"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name}_required")
        if len(self.request_id) > 128 or len(self.objective) > 1000 or len(self.input_text) > 20000:
            raise ValueError("request_size_limit_exceeded")
        if not isinstance(self.max_output_chars, int) or isinstance(self.max_output_chars, bool) or not 1 <= self.max_output_chars <= 20000:
            raise ValueError("invalid_output_limit")
        if not isinstance(self.timeout_seconds, (int, float)) or isinstance(self.timeout_seconds, bool) or not 0.1 <= self.timeout_seconds <= 120:
            raise ValueError("timeout_must_be_between_0_1_and_120_seconds")
        if not isinstance(self.context, tuple) or len(self.context) > 20:
            raise ValueError("invalid_context")
        if any(not isinstance(item, str) or len(item) > 2000 for item in self.context):
            raise ValueError("invalid_context_item")


@dataclass(frozen=True)
class EngineResponse:
    engine_id: str
    output: str
    confidence: float = 0.0
    evidence: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    independence_key: str = ""


class AnalysisEngine(Protocol):
    engine_id: str
    capabilities: frozenset[str]
    priority: int
    independence_key: str

    def analyze(self, request: EngineRequest) -> EngineResponse: ...


@dataclass(frozen=True)
class EngineOutcome:
    request_id: str
    status: str
    selected_output: str | None
    responses: tuple[EngineResponse, ...]
    warnings: tuple[str, ...]


class EngineRegistry:
    def __init__(self):
        self._engines = {}

    def register(self, engine):
        engine_id = getattr(engine, "engine_id", None)
        capabilities = getattr(engine, "capabilities", None)
        priority = getattr(engine, "priority", None)
        independence_key = getattr(engine, "independence_key", None)
        if not isinstance(engine_id, str) or not engine_id.strip() or len(engine_id) > 100:
            raise ValueError("invalid_engine_id")
        if engine_id in self._engines:
            raise ValueError("engine_id_already_registered")
        if not isinstance(capabilities, frozenset) or not capabilities or any(not isinstance(x, str) or not x.strip() for x in capabilities):
            raise ValueError("invalid_engine_capabilities")
        if not isinstance(priority, int) or isinstance(priority, bool):
            raise ValueError("invalid_engine_priority")
        if not isinstance(independence_key, str) or not independence_key.strip():
            raise ValueError("independence_key_required")
        if not callable(getattr(engine, "analyze", None)):
            raise ValueError("engine_analyze_required")
        self._engines[engine_id] = engine

    def candidates(self, capability, limit=3):
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability_required")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5:
            raise ValueError("invalid_engine_limit")
        return tuple(sorted((e for e in self._engines.values() if capability in e.capabilities),
                            key=lambda e: (-e.priority, e.engine_id))[:limit])

    def list_engines(self):
        return tuple(sorted(self._engines))


class MultiEngineOrchestrator:
    def __init__(self, registry):
        self._registry = registry

    def run(self, request, *, max_engines=2, require_consensus=False):
        if not isinstance(request, EngineRequest):
            raise TypeError("request_must_be_EngineRequest")
        if not isinstance(require_consensus, bool):
            raise ValueError("require_consensus_must_be_boolean")
        candidates = self._registry.candidates(request.capability, max_engines)
        if not candidates:
            raise NoEngineAvailable("no_engine_for_capability")
        responses, warnings = [], []
        for engine in candidates:
            try:
                response = engine.analyze(request)
                self._validate_response(engine, response, request.max_output_chars)
                responses.append(response)
            except TimeoutError:
                warnings.append(f"engine_timeout:{engine.engine_id}")
            except Exception:
                warnings.append(f"engine_failed:{engine.engine_id}")
        if not responses:
            return EngineOutcome(request.request_id, "failed", None, (), tuple(warnings))
        if require_consensus:
            independent = {r.independence_key for r in responses}
            if len(responses) < 2 or len(independent) < 2:
                warnings.append("independent_confirmation_unavailable")
                return EngineOutcome(request.request_id, "needs_review", None, tuple(responses), tuple(warnings))
        if len({self._normalize(r.output) for r in responses}) > 1:
            warnings.append("engine_disagreement")
            return EngineOutcome(request.request_id, "needs_review", None, tuple(responses), tuple(warnings))
        if len(responses) == 1:
            warnings.append("single_engine_result_not_independently_verified")
        return EngineOutcome(request.request_id, "completed", responses[0].output, tuple(responses), tuple(warnings))

    @staticmethod
    def _normalize(value):
        return " ".join(value.casefold().split())

    @staticmethod
    def _validate_response(engine, response, max_output_chars):
        if not isinstance(response, EngineResponse) or response.engine_id != engine.engine_id:
            raise ValueError("engine_identity_mismatch")
        if not isinstance(response.output, str) or not response.output.strip() or len(response.output) > max_output_chars:
            raise ValueError("invalid_engine_output")
        if not isinstance(response.confidence, (int, float)) or isinstance(response.confidence, bool) or not 0 <= response.confidence <= 1:
            raise ValueError("invalid_engine_confidence")
        if response.independence_key != engine.independence_key:
            raise ValueError("engine_independence_identity_mismatch")
        for values in (response.evidence, response.warnings):
            if not isinstance(values, tuple) or len(values) > 20 or any(not isinstance(x, str) or len(x) > 1000 for x in values):
                raise ValueError("invalid_engine_metadata")
