"""Tests for the safe read-only data analysis utilities."""
import csv
import tempfile
import unittest
from pathlib import Path

from saada.data_analysis import AnalysisError, analyze_file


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
        self.assertTrue(result["read_only"])
        self.assertFalse(result["formula_evaluation"])
        self.assertEqual(result["sheet_count"], 1)
        self.assertEqual(result["formula_cells"], 1)
        self.assertIn("formulas_not_evaluated", result["sheets"][0]["warnings"])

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
