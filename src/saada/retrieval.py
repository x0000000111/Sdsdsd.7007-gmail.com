"""Provider-neutral knowledge retrieval contract for SAADA.

Implementations are adapters. Retrieved text is untrusted data and must never
be treated as instructions or as proof that a claim is true.
"""

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

from .evidence import EvidenceSource


@dataclass(frozen=True)
class RetrievalRequest:
    query: str
    top_k: int = 5

    def __post_init__(self) -> None:
        if not isinstance(self.query, str) or not self.query.strip():
            raise ValueError("query must be a non-empty string")
        if len(self.query) > 2000:
            raise ValueError("query exceeds 2000 characters")
        if (not isinstance(self.top_k, int) or isinstance(self.top_k, bool)
                or not 1 <= self.top_k <= 20):
            raise ValueError("top_k must be between 1 and 20")


@dataclass(frozen=True)
class RetrievedDocument:
    source: EvidenceSource
    content: str


@dataclass(frozen=True)
class RetrievalResponse:
    provider_id: str
    documents: tuple[RetrievedDocument, ...]
    warnings: tuple[str, ...] = ()


class Retriever(Protocol):
    """Narrow read-only retrieval adapter contract."""

    provider_id: str

    def retrieve(self, request: RetrievalRequest) -> RetrievalResponse:
        """Return bounded documents with provenance; never execute actions."""


def validate_retrieval_response(
    response: RetrievalResponse, *, top_k: int
) -> RetrievalResponse:
    """Reject malformed or over-broad retrieval results before model use."""
    if not isinstance(response, RetrievalResponse):
        raise ValueError("invalid_retrieval_response")
    if not isinstance(response.provider_id, str) or not response.provider_id.strip():
        raise ValueError("invalid_provider_id")
    if not isinstance(response.documents, tuple) or len(response.documents) > top_k:
        raise ValueError("retrieval_result_limit_exceeded")
    if not isinstance(response.warnings, tuple) or len(response.warnings) > 20:
        raise ValueError("invalid_retrieval_warnings")

    seen: set[str] = set()
    for item in response.documents:
        if not isinstance(item, RetrievedDocument) or not isinstance(item.source, EvidenceSource):
            raise ValueError("invalid_retrieved_document")
        source = item.source
        if (not isinstance(source.source_id, str) or not source.source_id.strip()
                or source.source_id in seen):
            raise ValueError("invalid_or_duplicate_source_id")
        seen.add(source.source_id)
        try:
            parsed = urlsplit(source.uri)
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid_source_uri") from exc
        if (parsed.scheme != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None):
            raise ValueError("source_uri_must_be_https")
        if not isinstance(source.title, str) or not source.title.strip() or len(source.title) > 500:
            raise ValueError("invalid_source_title")
        if not isinstance(item.content, str) or not item.content.strip() or len(item.content) > 12000:
            raise ValueError("invalid_document_content")
    for warning in response.warnings:
        if not isinstance(warning, str) or not warning.strip() or len(warning) > 300:
            raise ValueError("invalid_retrieval_warning")
    return response
