#!/usr/bin/env bash
# Run a script from src/ inside the Linux/WSL environment:  scripts/py.sh endsem_train.py [args...]
source "${MMDS_HOME:-$HOME/mmds}/env.sh"
cd "$(dirname "$0")/../src"
exec python "$@"
