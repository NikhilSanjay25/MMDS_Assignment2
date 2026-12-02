#!/usr/bin/env bash
# End-semester project: download extra Lichess months and merge all of them into one larger CSV.
# Usage: scripts/fetch_more_months.sh [MONTHS...]     (default: 01 02 03 04 05 06 of 2014)
# Output: $MMDS_HOME/data/lichess_games_large.csv  (merged, de-duplicated on game id)
set -euo pipefail
source "${MMDS_HOME:-$HOME/mmds}/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
MONTHS=("$@"); [ ${#MONTHS[@]} -eq 0 ] && MONTHS=(01 02 03 04 05 06)
mkdir -p "$REPO/data/raw"
FILES=()
for m in "${MONTHS[@]}"; do
  f="$REPO/data/raw/lichess_db_standard_rated_2014-$m.pgn.zst"
  if [ ! -s "$f" ]; then
    echo "downloading 2014-$m"
    curl -sSfL -o "$f.part" "https://database.lichess.org/standard/lichess_db_standard_rated_2014-$m.pgn.zst"
    mv "$f.part" "$f"
  fi
  FILES+=("$f")
done
OUT="$MMDS_HOME/data/lichess_games_large.csv"
if [ ! -s "$OUT" ]; then
  python "$REPO/src/parse_pgn.py" "${FILES[@]}" "$OUT"
fi
ls -la "$OUT"
