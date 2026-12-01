#!/usr/bin/env bash
# One command: finds Python 3.10+, makes a venv, installs requirements, runs the tests,
# runs the validation and writes results/ (Excel workbook, REPORT.md, figures).
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONFAULTHANDLER=1

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10 or newer was not found. Install it (brew install python@3.12) and run this again." >&2
  exit 1
fi
echo "Using $($PY --version) from $(command -v $PY)"

[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "== tests (about 10 seconds) =="
python -m pytest -q

echo "== validation (a few seconds) =="
python scripts/run_validation.py
echo
echo "Done. Open results/validation_report.xlsx and results/REPORT.md (figures are in results/)."
