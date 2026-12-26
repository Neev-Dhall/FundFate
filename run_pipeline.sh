#!/bin/sh
# Rebuild every number in the app from the raw SEC files (about 25 minutes on 8 cores).
set -e
cd "$(dirname "$0")"
for step in extract panel features; do python -m fund_fate.$step; done
python -m fund_fate.evaluate dev
python -m fund_fate.evaluate holdout
# Rerun with two small look-ahead faults removed, reported beside the frozen result.
python -m fund_fate.features corrected
python -m fund_fate.evaluate holdout corrected
python -m fund_fate.export
