"""Tests for evidence reference integrity and citation coverage."""

import unittest

from saada.evidence import EvidenceSource, GroundedClaim, validate_evidence


class EvidenceTests(unittest.TestCase):
    def test_valid_https_references_cover_claims(self):
        result = validate_evidence(
            (EvidenceSource("src-1", "https://example.org/report", "Report"),),
            (GroundedClaim("claim-1", "A factual statement", ("src-1",)),),
        )
        self.assertEqual(result.status, "references_valid")
        self.assertEqual(result.reason_codes, ())

    def test_uncited_claim_needs_sources(self):
        result = validate_evidence(
            (), (GroundedClaim("claim-1", "Unsupported fact", ()),)
        )
        self.assertEqual(result.status, "needs_sources")
        self.assertIn("claim_without_sources", result.reason_codes)

    def test_unknown_source_is_rejected(self):
        result = validate_evidence(
            (), (GroundedClaim("claim-1", "Fact", ("missing",)),)
        )
        self.assertIn("claim_references_unknown_source", result.reason_codes)

    def test_http_and_credential_urls_are_rejected(self):
        for uri in ("http://example.org/a", "https://user:pass@example.org/a"):
            with self.subTest(uri=uri):
                result = validate_evidence(
                    (EvidenceSource("s", uri, "Title"),),
                    (GroundedClaim("c", "Fact", ("s",)),),
                )
                self.assertEqual(result.status, "needs_sources")

    def test_duplicate_source_and_claim_ids_are_rejected(self):
        source = EvidenceSource("s", "https://example.org", "Title")
        claim = GroundedClaim("c", "Fact", ("s",))
        result = validate_evidence((source, source), (claim, claim))
        self.assertIn("invalid_or_duplicate_source_id", result.reason_codes)
        self.assertIn("invalid_or_duplicate_claim_id", result.reason_codes)

    def test_empty_claim_set_is_not_a_grounded_success(self):
        result = validate_evidence((), ())
        self.assertEqual(result.status, "needs_sources")
        self.assertIn("no_claims_supplied", result.reason_codes)


if __name__ == "__main__":
    unittest.main()
