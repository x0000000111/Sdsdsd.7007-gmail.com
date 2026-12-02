#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
BUILD_DIR="${BUILD_DIR:-$ROOT/dist}"

"$PYTHON" -m pip install --upgrade build twine
rm -rf "$BUILD_DIR"
"$PYTHON" -m build --outdir "$BUILD_DIR"
"$PYTHON" -m twine check "$BUILD_DIR"/*
"$PYTHON" -m venv "$ROOT/.venv-build-smoke"
"$ROOT/.venv-build-smoke/bin/python" -m pip install --no-deps "$BUILD_DIR"/*.whl
"$ROOT/.venv-build-smoke/bin/python" -c "import saada; import saada.api; import saada.backup; import saada.health; print('SAADA wheel import OK')"

printf 'Build complete. Distributions are in %s\n' "$BUILD_DIR"
