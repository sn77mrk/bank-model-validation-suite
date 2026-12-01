#!/usr/bin/env bash
# Run this yourself AFTER run_all_mac.sh worked and you have read the code.
# It makes the first commit and creates the public repository sn77mrk/bank-model-validation-suite with the gh CLI.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v gh >/dev/null 2>&1; then
  echo "gh (GitHub CLI) is not installed: brew install gh && gh auth login" >&2
  exit 1
fi
gh auth status >/dev/null 2>&1 || { echo "Run: gh auth login" >&2; exit 1; }

[ -d .git ] || git init -q -b main
mkdir -p .github/workflows && cp ci/ci.yml .github/workflows/ci.yml
git add .
git -c user.name="Sofiia Bondar" -c user.email="sophiya.bondar@gmail.com" commit -q -m "Bank model validation suite on synthetic data: IFRS 9 ECL, VaR backtests, liquidity coverage

Synthetic lease book with a planted credit cycle. Independent validation of the PD term structure (calibration with
a correlation-aware test, discrimination, stability), staging, LGD against completed workouts, ECL sensitivity,
three VaR models (Kupiec, Christoffersen, Basel traffic light) and an LCR / repricing-gap check, with a findings
log and an Excel workbook with traffic lights."
gh repo create sn77mrk/bank-model-validation-suite --public --source=. --push \
  --description "Validation of bank risk models on synthetic data: IFRS 9 ECL (PD, staging, LGD), VaR backtests, LCR; Excel report and findings log"
echo "Published: https://github.com/sn77mrk/bank-model-validation-suite"
