"""Merge the per-model result files written by separate endsem_train.py processes into one table."""
import glob
import os

import pandas as pd

from common import RESULTS

main = os.path.join(RESULTS, "endsem_model_comparison.csv")
parts = [pd.read_csv(main)]
for f in sorted(glob.glob(os.path.join(RESULTS, "endsem_model_comparison_*.csv"))):
    if "_scale" in os.path.basename(f) or "_all" in os.path.basename(f):
        continue
    parts.append(pd.read_csv(f))
df = pd.concat(parts, ignore_index=True)
df = df.drop_duplicates(subset="model", keep="last")
df.to_csv(main, index=False)
print(df[[c for c in ["model", "test_auc", "test_accuracy", "test_logloss", "fit_seconds", "note"] if c in df.columns]].to_string())
