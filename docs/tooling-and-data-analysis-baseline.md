# Tooling and Data Analysis Capability Baseline

**Date:** 2026-11-30  
**Scope:** Current ChatGPT-connected tools and SAADA repository tooling.  
**Status:** Inspection and engineering recommendations; no global account permission changes.

## 1. Inspection result

The current session exposes 320 callable tool actions across built-in capabilities and connected integrations. This is an action inventory, not 320 independently installed applications. Available categories include file and library operations, GitHub repository/workflow actions, Dropbox, Gmail, Firecrawl research, Notion, automation, plugin management, settings, and Python-based analysis.

The Python analysis runtime was smoke-tested successfully:
- Python 3.13.5
- pandas, openpyxl, NumPy, Matplotlib, SciPy, scikit-learn, ReportLab, and python-pptx are importable.
- A small XLSX create-save-reopen round-trip passed.
- python-docx was not importable in the inspected runtime.
- These results establish runtime availability for this session only; they do not modify ChatGPT account entitlements or guarantee future availability.

## 2. Data analysis tool: safer operating model

The repository now includes `src/saada/data_analysis.py`, a read-only structural profiler for CSV, XLSX, and XLSM:
- checks file existence, format, file size, scan limits, and OOXML ZIP expansion limits;
- profiles dimensions, non-empty cells, blank rows, duplicate headers, hidden sheets, formulas, merged ranges, Excel tables, and data validations;
- never evaluates formulas or executes macros;
- does not alter the source file; report output is written atomically and cannot alias the input;
- uses defusedxml where supported by openpyxl and emits JSON suitable for audit and downstream validation;
- has unit tests for CSV, workbook profiling, formulas, and invalid inputs.

It is intentionally a structural profiler, not a semantic correctness checker, malware scanner, financial auditor, or compliance certification. Formula cells are counted, not recalculated. For large or sensitive workbooks, use approved local execution and preserve data classification controls.

## 3. Tool-use controls

Use the narrowest tool that matches the task:
- Files tools for Project and Library documents.
- Dropbox connector for Dropbox-native search, retrieval, sharing, and file operations.
- GitHub connector for repository, review, and CI workflows.
- Firecrawl or web search for public external research.
- Python for local data analysis, transformations, and generated artifacts.
- Automations only for explicitly requested scheduled or conditional work.

Before any write, send, delete, publish, permission change, cloud action, or external side effect, verify the target and required authorization. Never infer broad consent to change every connected app permission. Keep sensitive integrations at least-privilege and ask before high-impact actions.

## 4. Recommended permission posture

Recommended default for connected integrations: read actions may proceed where the user has connected and authorized the app; write actions should require confirmation. High-impact actions (send, delete, publish, change access, merge, deploy, billing, IAM, secrets) require explicit target-specific authorization and independent checks.

This document does not change global or per-app permission settings.

## 5. Validation and limitations

The local runtime smoke test passed. A dedicated GitHub Actions workflow now installs the optional Excel dependency and runs the profiler-specific test suite. The general repository workflow also runs the broader SAADA suite. The dedicated workflow result must pass before merge; do not treat the general workflow's optional-dependency skip as full Excel coverage.

No claim is made that all 320 actions were individually invoked or function-tested. A tool inventory is not equivalent to a complete integration health check. Each connector needs a scoped contract test using a harmless read operation, followed by a separate write-path test in a sandbox where available.

## 6. Next engineering stages

1. Add the profiler to the normal CI test matrix and pin supported dependency versions.
2. Add CSV encoding and malformed-file fixtures, large-file boundary tests, and XLSM non-execution tests.
3. Add optional semantic validators driven by explicit schemas rather than generic assumptions.
4. Add report versioning, input hashes, and machine-readable provenance without recording raw sensitive cell values.
5. Add permission and connector health dashboards that report last verified date and exact tested actions.
6. Add safe preview and explicit confirmation before any workbook modification or external write.
