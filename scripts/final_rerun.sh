#!/usr/bin/env bash
# Re-run what the two fixes of 2 December change (Naive Bayes AUC, mate-aware search), then rebuild figures,
# report numbers and slides.  Needs the positions Parquet from the earlier run; nothing is downloaded or replayed.
#   bash scripts/final_rerun.sh                    # everything, about 30 minutes
#   SKIP_SCALING=1 bash scripts/final_rerun.sh     # without the scaling experiment, about 15-20 minutes
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
source "${MMDS_HOME:-$HOME/mmds}/env.sh"
POS="${MMDS_POSITIONS:-$MMDS_HOME/data/endsem_positions.parquet}"
if [ ! -d "$POS" ]; then
  echo "positions not found at $POS" >&2
  echo "run 'bash scripts/endsem_run.sh data features' first (downloads six months, then about 4 minutes of Spark)" >&2
  exit 1
fi
PY="$(command -v python)"
python -c "import pptx" 2>/dev/null || "$MMDS_HOME/bin/uv" pip install --python "$PY" python-pptx || python -m pip install python-pptx

echo "=== 1. search tests"; (cd "$REPO/src" && python test_endsem_bot.py)
echo "=== 2. Spark jobs"
STEPS=(train tournament agreement)
[ -n "${SKIP_SCALING:-}" ] || STEPS+=(scaling)
bash "$REPO/scripts/endsem_run.sh" "${STEPS[@]}"
bash "$REPO/scripts/refresh_docs.sh"
echo; echo "DONE. Now:  git add -A && git commit -m 'Re-run end-semester jobs' && git push"
