"""Tests for SAADA's read-only retrieval boundary."""

import unittest

from saada.evidence import EvidenceSource
from saada.retrieval import (
    RetrievedDocument, RetrievalRequest, RetrievalResponse,
    validate_retrieval_response,
)


class RetrievalTests(unittest.TestCase):
    def test_request_bounds(self):
        self.assertEqual(RetrievalRequest("policy", 3).top_k, 3)
        for query, top_k in (("", 1), ("x" * 2001, 1), ("query", 0), ("query", 21), ("query", True)):
            with self.subTest(query_len=len(query), top_k=top_k):
                with self.assertRaises(ValueError):
                    RetrievalRequest(query, top_k)

    def test_valid_response_preserves_source_provenance(self):
        response = RetrievalResponse(
            "local-test",
            (RetrievedDocument(
                EvidenceSource("doc-1", "https://example.org/policy", "Policy"),
                "Untrusted source text",
            ),),
        )
        self.assertIs(validate_retrieval_response(response, top_k=5), response)

    def test_rejects_more_results_than_requested(self):
        docs = tuple(
            RetrievedDocument(EvidenceSource(f"d{i}", f"https://example.org/{i}", "Doc"), "text")
            for i in range(2)
        )
        with self.assertRaisesRegex(ValueError, "result_limit"):
            validate_retrieval_response(RetrievalResponse("provider", docs), top_k=1)

    def test_rejects_duplicate_sources_and_unsafe_urls(self):
        doc = RetrievedDocument(EvidenceSource("same", "https://example.org", "Doc"), "text")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_retrieval_response(RetrievalResponse("provider", (doc, doc)), top_k=5)
        unsafe = RetrievedDocument(EvidenceSource("unsafe", "http://example.org", "Doc"), "text")
        with self.assertRaisesRegex(ValueError, "https"):
            validate_retrieval_response(RetrievalResponse("provider", (unsafe,)), top_k=5)

    def test_rejects_empty_or_oversized_content(self):
        for content in ("", "x" * 12001):
            doc = RetrievedDocument(EvidenceSource("doc", "https://example.org", "Doc"), content)
            with self.subTest(size=len(content)):
                with self.assertRaisesRegex(ValueError, "content"):
                    validate_retrieval_response(RetrievalResponse("provider", (doc,)), top_k=5)


if __name__ == "__main__":
    unittest.main()
