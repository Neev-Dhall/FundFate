#!/bin/sh
# Download the two public SEC sources. Be polite: one request at a time, with a pause.
set -e
cd "$(dirname "$0")"
UA="${SEC_USER_AGENT:?Set SEC_USER_AGENT to your name and email, as the SEC asks}"
mkdir -p raw/series
B="https://www.sec.gov/files/dera/data/mutual-fund-prospectus-risk/return-summary-data-sets"
for f in $(cat cand.txt); do
  [ -s "raw/$f" ] || curl -sfL -m 900 -A "$UA" -o "raw/$f" "$B/$f"
  sleep 0.5
done
for h in $(cat series_urls.txt); do
  y=$(echo "$h" | grep -oE '20[0-9]{2}' | tail -1)
  [ -z "$y" ] && continue
  [ -s "raw/series/$y.csv" ] || curl -sfL -m 300 -A "$UA" -o "raw/series/$y.csv" "https://www.sec.gov$h"
  sleep 0.5
done
(cd raw && sha256sum -c ../SHA256SUMS)
