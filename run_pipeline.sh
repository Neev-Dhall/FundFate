#!/bin/sh
# Rebuild every number in the app from the raw SEC files (about 10 minutes).
set -e
cd "$(dirname "$0")"
for step in extract panel features; do python -m fund_fate.$step; done
python -m fund_fate.evaluate dev
python -m fund_fate.evaluate holdout
python -m fund_fate.export
