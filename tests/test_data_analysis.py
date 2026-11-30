"""Tests for the safe read-only data analysis utilities."""
import csv
import zipfile
import tempfile
import unittest
from pathlib import Path

from saada.data_analysis import AnalysisError, analyze_file, main


class DataAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_csv_profile_and_duplicate_headers(self):
        path = self.root / "sample.csv"
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", "name", "name"])
            writer.writerow(["1", "A", ""])
            writer.writerow(["", "", ""])
        result = analyze_file(path)
        self.assertEqual(result["format"], "csv")
        self.assertEqual(result["data_rows"], 2)
        self.assertEqual(result["duplicate_headers"], ["name"])
        self.assertEqual(result["blank_rows"], 1)

    def test_xlsx_profile_counts_formulas_without_evaluating(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl is optional")
        path = self.root / "sample.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["id", "amount", "total"])
        sheet.append([1, 4, "=B2*2"])
        workbook.save(path)
        result = analyze_file(path)
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["workbook_read_mode"], "normal_metadata_scan")
        self.assertFalse(result["formula_evaluation"])
        self.assertEqual(result["sheet_count"], 1)
        self.assertEqual(result["formula_cells"], 1)
        self.assertIn("formulas_not_evaluated", result["sheets"][0]["warnings"])


    def test_output_cannot_overwrite_input(self):
        path = self.root / "source.csv"
        original = "id,value\n1,secret\n"
        path.write_text(original, encoding="utf-8")
        with self.assertRaises(SystemExit):
            main([str(path), "--output", str(path)])
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_output_cannot_overwrite_hard_link_alias(self):
        path = self.root / "source.csv"
        alias = self.root / "hardlink.csv"
        original = "id,value\\n1,secret\\n"
        path.write_text(original, encoding="utf-8")
        alias.hardlink_to(path)
        with self.assertRaises(SystemExit):
            main([str(path), "--output", str(alias)])
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertEqual(alias.read_text(encoding="utf-8"), original)

    def test_output_cannot_overwrite_symlink_alias(self):
        path = self.root / "source.csv"
        alias = self.root / "symlink.csv"
        original = "id,value\\n1,secret\\n"
        path.write_text(original, encoding="utf-8")
        try:
            alias.symlink_to(path)
        except OSError:
            self.skipTest("symlinks are unavailable on this platform")
        with self.assertRaises(SystemExit):
            main([str(path), "--output", str(alias)])
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_rejects_platform_specific_unsafe_zip_paths(self):
        for index, unsafe_name in enumerate(("C:/outside.xml", "xl\\\\outside.xml")):
            path = self.root / f"unsafe-{index}.xlsx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
                archive.writestr("xl/workbook.xml", "<workbook/>")
                archive.writestr(unsafe_name, "payload")
            with self.assertRaises(AnalysisError):
                analyze_file(path)

    def test_rejects_suspicious_zip_expansion(self):
        path = self.root / "suspicious.xlsx"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "A" * (2 * 1024 * 1024))
            archive.writestr("xl/workbook.xml", "<workbook/>")
        with self.assertRaises(AnalysisError):
            analyze_file(path)

    def test_rejects_malformed_excel_container(self):
        path = self.root / "malformed.xlsx"
        path.write_bytes(b"not a zip archive")
        with self.assertRaises(AnalysisError):
            analyze_file(path)

    def test_rejects_unsupported_extension(self):
        path = self.root / "bad.txt"
        path.write_text("not a workbook", encoding="utf-8")
        with self.assertRaises(AnalysisError):
            analyze_file(path)

    def test_rejects_missing_file(self):
        with self.assertRaises(AnalysisError):
            analyze_file(self.root / "missing.csv")


if __name__ == "__main__":
    unittest.main()
