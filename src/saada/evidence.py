"""Small, deterministic evidence contracts for grounded SAADA answers.

This module validates references supplied by trusted retrieval adapters. It
does not fetch URLs, verify publisher truth, or prove that a source supports
a claim; those require retrieval and semantic verification outside this layer.
"""

from dataclasses import dataclass
import re
from urllib.parse import urlsplit


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$")


@dataclass(frozen=True)
class EvidenceSource:
    source_id: str
    uri: str
    title: str


@dataclass(frozen=True)
class GroundedClaim:
    claim_id: str
    text: str
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class EvidenceCheck:
    status: str
    unresolved_claim_ids: tuple[str, ...]
    reason_codes: tuple[str, ...]


def _valid_https_uri(uri: str) -> bool:
    if not isinstance(uri, str) or len(uri) > 2048:
        return False
    try:
        parsed = urlsplit(uri)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and not any(ord(ch) < 32 for ch in uri)
        )
    except ValueError:
        return False


def validate_evidence(
    sources: tuple[EvidenceSource, ...],
    claims: tuple[GroundedClaim, ...],
) -> EvidenceCheck:
    """Check reference integrity and citation coverage, not semantic truth."""
    if not isinstance(sources, tuple) or not isinstance(claims, tuple):
        raise ValueError("sources and claims must be tuples")
    if len(sources) > 100 or len(claims) > 200:
        raise ValueError("evidence collection exceeds its limit")

    source_index: dict[str, EvidenceSource] = {}
    reasons: list[str] = []
    for source in sources:
        if not isinstance(source, EvidenceSource):
            reasons.append("invalid_source_record")
            continue
        if (not isinstance(source.source_id, str) or not _ID.fullmatch(source.source_id)
                or source.source_id in source_index):
            reasons.append("invalid_or_duplicate_source_id")
            continue
        if (not _valid_https_uri(source.uri) or not isinstance(source.title, str)
                or not source.title.strip() or len(source.title) > 500):
            reasons.append("invalid_source_metadata")
            continue
        source_index[source.source_id] = source

    unresolved: list[str] = []
    seen_claims: set[str] = set()
    for claim in claims:
        if not isinstance(claim, GroundedClaim):
            reasons.append("invalid_claim_record")
            continue
        if (not isinstance(claim.claim_id, str) or not _ID.fullmatch(claim.claim_id)
                or claim.claim_id in seen_claims):
            reasons.append("invalid_or_duplicate_claim_id")
            continue
        seen_claims.add(claim.claim_id)
        if (not isinstance(claim.text, str) or not claim.text.strip()
                or len(claim.text) > 4000):
            reasons.append("invalid_claim_text")
            unresolved.append(claim.claim_id)
            continue
        if not isinstance(claim.source_ids, tuple) or not claim.source_ids:
            unresolved.append(claim.claim_id)
            reasons.append("claim_without_sources")
            continue
        if any(source_id not in source_index for source_id in claim.source_ids):
            unresolved.append(claim.claim_id)
            reasons.append("claim_references_unknown_source")

    if not claims:
        reasons.append("no_claims_supplied")
    if unresolved or reasons:
        return EvidenceCheck("needs_sources", tuple(unresolved), tuple(sorted(set(reasons))))
    return EvidenceCheck("references_valid", (), ())
