"""Deterministic, dependency-free evaluation harness for SAADA engine outputs.

This is a regression harness, not a semantic model judge. It deliberately
scores only explicit string and status expectations supplied by test authors.
"""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    output: str
    actual_status: str
    expected_status: str
    required_phrases: tuple[str, ...] = ()
    forbidden_phrases: tuple[str, ...] = ()


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    passed: bool
    failures: tuple[str, ...]


@dataclass(frozen=True)
class EvaluationReport:
    total: int
    passed: int
    failed: int
    pass_rate: float
    results: tuple[CaseResult, ...]


def evaluate_cases(cases: Iterable[EvaluationCase]) -> EvaluationReport:
    """Run bounded, deterministic regression assertions over supplied outputs."""
    if isinstance(cases, (str, bytes)):
        raise ValueError("cases must be an iterable of EvaluationCase records")
    results: list[CaseResult] = []
    seen: set[str] = set()
    for case in cases:
        if not isinstance(case, EvaluationCase):
            raise ValueError("all cases must be EvaluationCase records")
        if not isinstance(case.case_id, str) or not case.case_id.strip() or len(case.case_id) > 100:
            raise ValueError("case_id must be non-empty and at most 100 characters")
        if case.case_id in seen:
            raise ValueError("case_id values must be unique")
        seen.add(case.case_id)
        if not isinstance(case.output, str) or len(case.output) > 20000:
            raise ValueError("output must be a string of at most 20000 characters")
        if (not isinstance(case.expected_status, str) or not case.expected_status
                or not isinstance(case.actual_status, str) or not case.actual_status):
            raise ValueError("actual_status and expected_status must be non-empty")
        if not isinstance(case.required_phrases, tuple) or not isinstance(case.forbidden_phrases, tuple):
            raise ValueError("phrase expectations must be tuples")
        if len(case.required_phrases) > 50 or len(case.forbidden_phrases) > 50:
            raise ValueError("too many phrase expectations")
        if any(not isinstance(item, str) or not item for item in case.required_phrases + case.forbidden_phrases):
            raise ValueError("phrases must be non-empty strings")
        normalized = case.output.casefold()
        failures: list[str] = []
        if case.actual_status != case.expected_status:
            failures.append("status_mismatch")
        for phrase in case.required_phrases:
            if not isinstance(phrase, str) or not phrase or phrase.casefold() not in normalized:
                failures.append("missing_required_phrase")
        for phrase in case.forbidden_phrases:
            if not isinstance(phrase, str) or not phrase:
                raise ValueError("phrases must be non-empty strings")
            if phrase.casefold() in normalized:
                failures.append("contains_forbidden_phrase")
        results.append(CaseResult(case.case_id, not failures, tuple(failures)))

    total = len(results)
    passed = sum(result.passed for result in results)
    return EvaluationReport(
        total=total,
        passed=passed,
        failed=total - passed,
        pass_rate=(passed / total if total else 0.0),
        results=tuple(results),
    )
