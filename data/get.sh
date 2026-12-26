#!/bin/sh
# Download every SEC Mutual Fund Prospectus Risk/Return Summary data set that exists.
cd "$(dirname "$0")/raw"
B="https://www.sec.gov/files/dera/data/mutual-fund-prospectus-risk/return-summary-data-sets"
for f in $(cat ../cand.txt); do
  [ -s "$f" ] && continue
  curl -sL -m 900 -A "Mozilla/5.0 research neevdhall@gmail.com" -o "$f" "$B/$f"
  unzip -tq "$f" >/dev/null 2>&1 || rm -f "$f"
  sleep 0.3
done
echo DONE
