"""Safe, read-only profiling for CSV and Excel workbooks.

This module never evaluates formulas, executes macros, follows external links,
or modifies the input file. It reports structural metadata and data-quality
signals only; it does not infer that a workbook is correct or authoritative.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_SCANNED_CELLS = 500_000
MAX_ZIP_ENTRIES = 10_000
MAX_UNCOMPRESSED_BYTES = 250 * 1024 * 1024
MAX_ZIP_ENTRY_BYTES = 100 * 1024 * 1024
MAX_COMPRESSION_RATIO = 1_000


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
        "source_unchanged": True,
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


def _check_excel_archive(path: Path) -> None:
    """Reject malformed or suspiciously expansive OOXML ZIP containers."""
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_ENTRIES:
                raise AnalysisError("Workbook contains too many ZIP entries.")
            total_uncompressed = 0
            names = set()
            for entry in entries:
                member = PurePosixPath(entry.filename)
                drive_qualified = bool(member.parts and len(member.parts[0]) >= 2 and member.parts[0][1] == ":")
                if (
                    member.is_absolute()
                    or ".." in member.parts
                    or "\\" in entry.filename
                    or drive_qualified
                ):
                    raise AnalysisError("Workbook contains an unsafe ZIP member path.")
                if entry.flag_bits & 0x1:
                    raise AnalysisError("Encrypted workbook ZIP entries are not supported.")
                if entry.file_size > MAX_ZIP_ENTRY_BYTES:
                    raise AnalysisError("Workbook contains an oversized ZIP entry.")
                total_uncompressed += entry.file_size
                if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                    raise AnalysisError("Workbook expands beyond the safe archive-size limit.")
                if entry.file_size / max(entry.compress_size, 1) > MAX_COMPRESSION_RATIO:
                    raise AnalysisError("Workbook contains a suspicious compression ratio.")
                if entry.filename in names:
                    raise AnalysisError("Workbook contains duplicate ZIP member names.")
                names.add(entry.filename)
            if not {"[Content_Types].xml", "xl/workbook.xml"}.issubset(names):
                raise AnalysisError("File is not a valid OOXML workbook container.")
    except AnalysisError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise AnalysisError("Workbook ZIP container is malformed or unreadable.") from exc


def analyze_workbook(path: str | Path) -> dict[str, Any]:
    file_path = _check_file(path)
    _check_excel_archive(file_path)
    try:
        import defusedxml  # noqa: F401 - enables hardened XML parsing in openpyxl
        import openpyxl
    except ImportError as exc:
        raise AnalysisError("Excel analysis requires openpyxl and defusedxml.") from exc

    keep_vba = False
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
        "source_unchanged": True,
        "workbook_read_mode": "normal_metadata_scan",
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



def _paths_alias(source: Path, destination: Path) -> bool:
    """Detect identical paths, symlinks and existing hard-link aliases."""
    if source.resolve() == destination.resolve():
        return True
    try:
        return destination.exists() and os.path.samefile(source, destination)
    except OSError:
        return False


def _write_report_safely(source: Path, destination: Path, rendered: str) -> None:
    if _paths_alias(source, destination):
        raise AnalysisError("Output path must be different from the input file.")
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=destination.parent, prefix=f".{destination.name}.",
            suffix=".tmp", delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(rendered + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, destination)
    except OSError as exc:
        raise AnalysisError("Could not write the JSON report safely.") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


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
        try:
            _write_report_safely(Path(args.file), Path(args.output), rendered)
        except AnalysisError as exc:
            parser.error(str(exc))
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
