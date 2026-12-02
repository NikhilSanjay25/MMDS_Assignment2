#!/usr/bin/env bash
# results/ -> figures, report/numbers.tex, the slides, and report/report.pdf (if LaTeX is installed).
# Needs pandas, matplotlib and python-pptx.  PYTHON=... selects the interpreter.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
if [ -z "${PYTHON:-}" ]; then PYTHON=python; command -v python >/dev/null || PYTHON=python3; fi
cd "$REPO"
"$PYTHON" src/make_figures.py
"$PYTHON" src/make_report_figures.py
"$PYTHON" scripts/build_report_numbers.py
"$PYTHON" scripts/build_endsem_deck.py
if command -v pdflatex >/dev/null; then
  (cd report && for i in 1 2 3; do pdflatex -interaction=nonstopmode -halt-on-error report.tex >/dev/null; done)
  echo "report/report.pdf written"
else
  echo "no pdflatex here: compile report/report.tex on another machine or upload report/ and figures/ to Overleaf"
fi
echo "--- check of the fixed sentences ---"
"$PYTHON" scripts/endsem_results.py
