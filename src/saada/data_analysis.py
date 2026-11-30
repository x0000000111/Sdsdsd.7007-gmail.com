"""Safe, read-only profiling for CSV and Excel workbooks.

This module never evaluates formulas, executes macros, follows external links,
or modifies the input file. It reports structural metadata and data-quality
signals only; it does not infer that a workbook is correct or authoritative.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_SCANNED_CELLS = 500_000


class AnalysisError(ValueError):
    """Raised when an input cannot be safely analyzed."""


def _check_file(path: str | Path) -> Path:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise AnalysisError("Input file does not exist or is not a regular file.")
    if file_path.stat().st_size > MAX_FILE_BYTES:
        raise AnalysisError(f"Input exceeds the {MAX_FILE_BYTES}-byte analysis limit.")
    if file_path.suffix.lower() not in {".csv", ".xlsx", ".xlsm"}:
        raise AnalysisError("Supported formats are CSV, XLSX, and XLSM.")
    return file_path


def analyze_csv(path: str | Path) -> dict[str, Any]:
    file_path = _check_file(path)
    rows = 0
    width = 0
    nonempty_cells = 0
    blank_rows = 0
    header: list[str] = []
    duplicate_headers: list[str] = []
    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            for index, row in enumerate(reader):
                if index == 0:
                    header = [str(value).strip() for value in row]
                    seen: set[str] = set()
                    duplicate_headers = sorted({v for v in header if v and (v in seen or seen.add(v))})
                rows += 1
                width = max(width, len(row))
                if not any(str(value).strip() for value in row):
                    blank_rows += 1
                nonempty_cells += sum(1 for value in row if str(value).strip())
                if nonempty_cells > MAX_SCANNED_CELLS:
                    raise AnalysisError("CSV exceeds the safe cell-scan limit.")
    except UnicodeDecodeError as exc:
        raise AnalysisError("CSV must be UTF-8 or UTF-8 with BOM.") from exc
    except csv.Error as exc:
        raise AnalysisError("CSV parsing failed.") from exc

    data_rows = max(0, rows - 1)
    return {
        "file": file_path.name,
        "format": "csv",
        "read_only": True,
        "rows_including_header": rows,
        "data_rows": data_rows,
        "columns": width,
        "nonempty_cells": nonempty_cells,
        "blank_rows": blank_rows,
        "header_present": bool(header),
        "duplicate_headers": duplicate_headers,
        "warnings": (["empty_file"] if rows == 0 else [])
                    + (["duplicate_headers"] if duplicate_headers else [])
                    + (["blank_rows"] if blank_rows else []),
    }


def analyze_workbook(path: str | Path) -> dict[str, Any]:
    file_path = _check_file(path)
    try:
        import openpyxl
    except ImportError as exc:
        raise AnalysisError("Excel analysis requires the optional openpyxl package.") from exc

    keep_vba = file_path.suffix.lower() == ".xlsm"
    try:
        workbook = openpyxl.load_workbook(
            file_path, read_only=False, data_only=False, keep_vba=keep_vba,
            keep_links=False,
        )
    except Exception as exc:
        raise AnalysisError("Workbook could not be opened safely.") from exc

    sheets: list[dict[str, Any]] = []
    total_cells = 0
    total_formulas = 0
    try:
        for sheet in workbook.worksheets:
            max_rows = sheet.max_row or 0
            max_columns = sheet.max_column or 0
            estimated_cells = max_rows * max_columns
            if total_cells + estimated_cells > MAX_SCANNED_CELLS:
                raise AnalysisError("Workbook exceeds the safe cell-scan limit.")

            populated = 0
            formulas = 0
            blank_rows = 0
            duplicate_headers: list[str] = []
            for row_index, row in enumerate(
                sheet.iter_rows(min_row=1, max_row=max_rows, max_col=max_columns), start=1
            ):
                values = [cell.value for cell in row]
                if any(value is not None and str(value).strip() for value in values):
                    populated += sum(
                        1 for value in values if value is not None and str(value).strip()
                    )
                else:
                    blank_rows += 1
                formulas += sum(
                    1 for value in values
                    if isinstance(value, str) and value.startswith("=")
                )
                if row_index == 1:
                    headers = [str(value).strip() if value is not None else "" for value in values]
                    seen: set[str] = set()
                    duplicate_headers = sorted({
                        value for value in headers
                        if value and (value in seen or seen.add(value))
                    })

            total_cells += estimated_cells
            total_formulas += formulas
            warnings = []
            if populated == 0:
                warnings.append("empty_sheet")
            if duplicate_headers:
                warnings.append("duplicate_headers")
            if formulas:
                warnings.append("formulas_not_evaluated")
            if blank_rows:
                warnings.append("blank_rows")
            if sheet.sheet_state != "visible":
                warnings.append("non_visible_sheet")

            sheets.append({
                "name": sheet.title,
                "state": sheet.sheet_state,
                "max_row": max_rows,
                "max_column": max_columns,
                "populated_cells": populated,
                "blank_rows": blank_rows,
                "formula_cells": formulas,
                "merged_ranges": len(sheet.merged_cells.ranges),
                "tables": len(sheet.tables),
                "data_validations": len(sheet.data_validations.dataValidation),
                "duplicate_headers": duplicate_headers,
                "warnings": warnings,
            })
    finally:
        workbook.close()

    return {
        "file": file_path.name,
        "format": file_path.suffix.lower().lstrip("."),
        "read_only": True,
        "macro_execution": False,
        "formula_evaluation": False,
        "sheet_count": len(sheets),
        "estimated_cells_scanned": total_cells,
        "formula_cells": total_formulas,
        "sheets": sheets,
        "warnings": sorted({warning for sheet in sheets for warning in sheet["warnings"]}),
        "limitations": [
            "Structural profiling is not a correctness, security, or compliance certification.",
            "Formula values are not recalculated or evaluated.",
            "Cell contents are not uploaded, transmitted, or semantically interpreted by this module.",
        ],
    }


def analyze_file(path: str | Path) -> dict[str, Any]:
    file_path = _check_file(path)
    if file_path.suffix.lower() == ".csv":
        return analyze_csv(file_path)
    return analyze_workbook(file_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only CSV/XLSX/XLSM structural profiler")
    parser.add_argument("file", help="Path to a CSV, XLSX, or XLSM file")
    parser.add_argument("--output", help="Optional JSON report path")
    args = parser.parse_args(argv)
    try:
        report = analyze_file(args.file)
    except AnalysisError as exc:
        parser.error(str(exc))
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
