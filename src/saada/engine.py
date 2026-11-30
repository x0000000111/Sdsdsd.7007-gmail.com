"""Provider-neutral, analysis-only multi-engine orchestration for SAADA.

This module routes bounded analysis requests to explicitly registered engines.
It does not execute tools, mutate external systems, or configure model providers.
"""

from dataclasses import dataclass
from typing import Protocol


class EngineError(RuntimeError):
    """Base exception for safe engine orchestration failures."""


class NoEngineAvailable(EngineError):
    """No registered engine can satisfy the requested capability."""


@dataclass(frozen=True)
class EngineRequest:
    request_id: str
    objective: str
    input_text: str
    capability: str
    context: tuple[str, ...] = ()
    max_output_chars: int = 8000

    def __post_init__(self) -> None:
        for name in ("request_id", "objective", "input_text", "capability"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if len(self.request_id) > 128 or len(self.objective) > 1000:
            raise ValueError("request metadata exceeds its size limit")
        if len(self.input_text) > 20000:
            raise ValueError("input_text exceeds 20000 characters")
        if not isinstance(self.max_output_chars, int) or isinstance(self.max_output_chars, bool):
            raise ValueError("max_output_chars must be an integer")
        if not 1 <= self.max_output_chars <= 20000:
            raise ValueError("max_output_chars must be between 1 and 20000")
        if not isinstance(self.context, tuple) or len(self.context) > 20:
            raise ValueError("context must be a tuple of at most 20 items")
        if any(not isinstance(item, str) or len(item) > 2000 for item in self.context):
            raise ValueError("context items must be strings of at most 2000 characters")


@dataclass(frozen=True)
class EngineResponse:
    engine_id: str
    output: str
    confidence: float = 0.0
    evidence: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


class AnalysisEngine(Protocol):
    """A pure analysis adapter; implementations must not perform side effects."""

    engine_id: str
    capabilities: frozenset[str]
    priority: int

    def analyze(self, request: EngineRequest) -> EngineResponse:
        """Return an analysis result without executing external actions."""


@dataclass(frozen=True)
class EngineOutcome:
    request_id: str
    status: str
    selected_output: str | None
    responses: tuple[EngineResponse, ...]
    warnings: tuple[str, ...]


class EngineRegistry:
    """Explicit registry with deterministic ordering and duplicate rejection."""

    def __init__(self) -> None:
        self._engines: dict[str, AnalysisEngine] = {}

    def register(self, engine: AnalysisEngine) -> None:
        engine_id = getattr(engine, "engine_id", None)
        capabilities = getattr(engine, "capabilities", None)
        priority = getattr(engine, "priority", None)
        if not isinstance(engine_id, str) or not engine_id.strip() or len(engine_id) > 100:
            raise ValueError("engine_id must be a non-empty string of at most 100 characters")
        if engine_id in self._engines:
            raise ValueError("engine_id is already registered")
        if not isinstance(capabilities, frozenset) or not capabilities:
            raise ValueError("capabilities must be a non-empty frozenset")
        if any(not isinstance(item, str) or not item.strip() for item in capabilities):
            raise ValueError("capabilities must contain non-empty strings")
        if not isinstance(priority, int) or isinstance(priority, bool):
            raise ValueError("priority must be an integer")
        if not callable(getattr(engine, "analyze", None)):
            raise ValueError("engine must implement analyze")
        self._engines[engine_id] = engine

    def candidates(self, capability: str, limit: int = 3) -> tuple[AnalysisEngine, ...]:
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability must be a non-empty string")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5:
            raise ValueError("limit must be between 1 and 5")
        matches = (engine for engine in self._engines.values()
                   if capability in engine.capabilities)
        return tuple(sorted(matches, key=lambda item: (-item.priority, item.engine_id))[:limit])

    def list_engines(self) -> tuple[str, ...]:
        return tuple(sorted(self._engines))


class MultiEngineOrchestrator:
    """Run a small, bounded set of specialists and surface disagreement."""

    def __init__(self, registry: EngineRegistry) -> None:
        self._registry = registry

    def run(
        self,
        request: EngineRequest,
        *,
        max_engines: int = 2,
        require_consensus: bool = False,
    ) -> EngineOutcome:
        if not isinstance(request, EngineRequest):
            raise TypeError("request must be an EngineRequest")
        if not isinstance(require_consensus, bool):
            raise ValueError("require_consensus must be a boolean")
        candidates = self._registry.candidates(request.capability, max_engines)
        if not candidates:
            raise NoEngineAvailable("no_engine_for_capability")

        responses: list[EngineResponse] = []
        warnings: list[str] = []
        for engine in candidates:
            try:
                response = engine.analyze(request)
                self._validate_response(engine, response, request.max_output_chars)
                responses.append(response)
            except Exception:
                # Do not leak provider exceptions, credentials, or request payloads.
                warnings.append(f"engine_failed:{engine.engine_id}")

        if not responses:
            return EngineOutcome(request.request_id, "failed", None, (), tuple(warnings))

        distinct = {self._normalize(item.output) for item in responses}
        if len(distinct) > 1:
            warnings.append("engine_disagreement")
            return EngineOutcome(
                request.request_id, "needs_review", None, tuple(responses), tuple(warnings)
            )
        if require_consensus and len(responses) < 2:
            warnings.append("independent_confirmation_unavailable")
            return EngineOutcome(
                request.request_id, "needs_review", None, tuple(responses), tuple(warnings)
            )

        if len(responses) == 1:
            warnings.append("single_engine_result_not_independently_verified")
        selected = responses[0].output
        return EngineOutcome(
            request.request_id, "completed", selected, tuple(responses), tuple(warnings)
        )

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(value.casefold().split())

    @staticmethod
    def _validate_response(
        engine: AnalysisEngine, response: EngineResponse, max_output_chars: int
    ) -> None:
        if not isinstance(response, EngineResponse):
            raise ValueError("invalid_engine_response")
        if response.engine_id != engine.engine_id:
            raise ValueError("engine_identity_mismatch")
        if not isinstance(response.output, str) or not response.output.strip():
            raise ValueError("empty_engine_output")
        if len(response.output) > max_output_chars:
            raise ValueError("engine_output_too_large")
        if (not isinstance(response.confidence, (int, float))
                or isinstance(response.confidence, bool)
                or not 0.0 <= response.confidence <= 1.0):
            raise ValueError("invalid_confidence")
        for collection in (response.evidence, response.warnings):
            if not isinstance(collection, tuple) or len(collection) > 20:
                raise ValueError("invalid_response_metadata")
            if any(not isinstance(item, str) or len(item) > 1000 for item in collection):
                raise ValueError("invalid_response_metadata")
