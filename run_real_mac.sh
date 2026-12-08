#!/usr/bin/env bash
# Real-data run: checks that the files you downloaded are in data/raw/, runs the tests (synthetic + real-data
# parsing), then the real-data validation into results_real/. First run with windows TBD in data/config.yml stops
# after writing the observed default-rate series and a suggestion for the windows.
set -euo pipefail
cd "$(dirname "$0")"

missing=0
check() { if ! ls $1 >/dev/null 2>&1; then echo "MISSING: $1  ($2)"; missing=1; fi; }
check "data/raw/freddie/sample_orig_*.txt" "Freddie Mac sample origination files, see data/README.md"
check "data/raw/freddie/sample_*_2007.txt" "Freddie Mac sample files must include the 2007 vintage"
check "data/raw/market/sp500.csv" "S&P 500 daily closes"
check "data/raw/market/wig20.csv" "WIG20 daily closes"
[ -f data/raw/macro/UNRATE.csv ] || echo "optional: data/raw/macro/UNRATE.csv (FRED unemployment rate) not found"
[ -f data/raw/alm/liq1.csv ] || echo "optional: data/raw/alm/liq1.csv (Pillar 3 LIQ1) not found: liquidity runs on the toy balance sheet"
if [ "$missing" = 1 ]; then echo "Put the files in place (data/README.md) and run again."; exit 1; fi

[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "== tests, including the real-data parsing tests =="
python -m pytest -q

echo "== real-data validation =="
python scripts/run_real.py "$@"
