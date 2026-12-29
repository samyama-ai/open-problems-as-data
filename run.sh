#!/usr/bin/env bash
# Reproduce the numbers in the two open-problems-as-data papers (paper29, arXiv:2610.39641v1;
# paper28, ICDE 2027 DEFT vision) from the committed result files. No API keys, no engine,
# no network, standard-library Python 3.10+ only. See REPRODUCIBILITY.md for what this does
# and does not re-run.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
OUT=benchmarks/results/paper-numbers.json

echo "1/3  checking the committed result files against SHA256SUMS"
sha256sum -c --quiet SHA256SUMS

echo "2/3  recounting the hand check and regenerating the papers' numbers"
"$PY" scripts/paper_numbers.py

echo "3/3  comparing with the committed numbers"
git ls-files --error-unmatch "$OUT" > /dev/null
if git diff --quiet -- "$OUT"; then
    echo "OK: $OUT regenerates byte-for-byte."
else
    echo "MISMATCH: the regenerated numbers differ from the committed ones:" >&2
    git --no-pager diff -- "$OUT" >&2
    exit 1
fi
