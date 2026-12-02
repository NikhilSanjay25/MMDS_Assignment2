#!/usr/bin/env bash
# End-semester project (Spark MLlib low-Elo chess bot) on Linux / WSL2.  Logs go to results/logs/.
# Usage: scripts/endsem_run.sh [step ...]    steps: data features train tournament agreement scaling figures
# With no arguments every step runs in order (about 2 hours the first time, most of it training).
set -euo pipefail
source "${MMDS_HOME:-$HOME/mmds}/env.sh"
export MMDS_DRIVER_MEMORY="${MMDS_DRIVER_MEMORY:-6g}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOGS="$REPO/results/logs"; mkdir -p "$LOGS" "$REPO/models"
cd "$REPO/src"
STEPS=("$@"); [ ${#STEPS[@]} -eq 0 ] && STEPS=(data features train tournament agreement scaling figures)

run() { local name=$1; shift; echo "=== $name: $*"; "$@" 2>&1 | tee "$LOGS/$name.log"; }

for s in "${STEPS[@]}"; do
  case "$s" in
    data)       bash "$REPO/scripts/fetch_more_months.sh" ;;                       # 6 months -> ~4.9M games
    features)   run endsem_features python endsem_features.py ;;
    train)      # each heavy model in its own process: an out-of-memory crash cannot take the others down
                run endsem_train_lr python endsem_train.py --models lr,nb --lr-rows 3000000 --cv-rows 150000
                run endsem_train_mlp python endsem_train.py --models mlp --no-baselines --tag _mlp --lr-rows 400000 --mlp-rows 300000 --cv-rows 100000
                run endsem_train_rf python endsem_train.py --models rf --no-baselines --tag _rf --lr-rows 400000 --tree-rows 300000 --cv-rows 100000
                run endsem_train_gbt python endsem_train.py --models gbt --no-baselines --tag _gbt --lr-rows 400000 --tree-rows 300000 --cv-rows 100000
                run endsem_merge python endsem_merge_results.py ;;
    tournament) run endsem_tournament python endsem_tournament.py tournament --games 20 \
                    --players random,material:1,material:2,ml:1,ml:2,ml:3 ;;
    agreement)  run endsem_agreement python endsem_tournament.py agreement --n-positions 3000 \
                    --players random,material:1,material:2,ml:1,ml:2 ;;
    scaling)    run endsem_scaling python endsem_scaling.py --src "$MMDS_DATA" ;;   # 1.39M-game CSV keeps the repeated scans short
    figures)    run figures python make_figures.py ;;
    *) echo "unknown step $s" >&2; exit 2 ;;
  esac
done
echo "all requested steps finished"
