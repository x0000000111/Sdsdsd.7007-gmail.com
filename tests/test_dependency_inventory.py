"""Tests for the offline requirements inventory parser."""
import unittest

from saada.dependency_inventory import audit_requirements_text


class DependencyInventoryTests(unittest.TestCase):
    def test_exact_pins_are_inventory_only(self):
        result = audit_requirements_text("requests==2.32.3\nmy_pkg[extra]==1.2.0 ; python_version >= '3.10'\n")
        self.assertTrue(result["clean"])
        self.assertEqual(result["package_count"], 2)
        self.assertFalse(result["network_access"])
        self.assertFalse(result["security_scan_performed"])

    def test_unpinned_or_range_requirement_is_rejected(self):
        result = audit_requirements_text("requests>=2.0\nflask\n")
        self.assertEqual(len(result["findings"]), 2)

    def test_vcs_and_url_requirements_are_rejected(self):
        result = audit_requirements_text("git+https://example.invalid/repo.git\nfoo @ https://example.invalid/foo.whl\n")
        self.assertEqual(len(result["findings"]), 2)
        self.assertTrue(all(item["code"] == "UNSUPPORTED_OR_REMOTE_REQUIREMENT" for item in result["findings"]))

    def test_options_and_nested_includes_are_rejected(self):
        result = audit_requirements_text("-r base.txt\n-e .\n--index-url https://pypi.org/simple\n")
        self.assertEqual(len(result["findings"]), 3)

    def test_duplicate_normalized_names_are_rejected(self):
        result = audit_requirements_text("my_pkg==1.0\nmy-pkg==1.1\n")
        self.assertEqual(result["findings"][0]["code"], "DUPLICATE_PACKAGE")

    def test_comments_and_blank_lines_are_ignored(self):
        result = audit_requirements_text("# comment\n\nfoo==1.0 # pinned\n")
        self.assertTrue(result["clean"])
        self.assertEqual(result["package_count"], 1)

    def test_non_text_input_fails_closed(self):
        result = audit_requirements_text(None)
        self.assertFalse(result["valid_input"])
        self.assertEqual(result["findings"][0]["code"], "MALFORMED_CONTENT")


if __name__ == "__main__":
    unittest.main()
