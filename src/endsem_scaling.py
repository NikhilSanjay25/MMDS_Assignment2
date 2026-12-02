"""End-semester project: scalability experiments (execution time vs cores and vs data size).

Runs the real jobs as child processes under local[N] and records wall-clock times:
  * feature extraction (replay of a fixed set of games)        vs. cores
  * bot tournament (a fixed set of games)                      vs. cores
  * Logistic-Regression training                               vs. number of training rows (all cores)

Usage: python endsem_scaling.py [--cores 1 2 4 8 24] [--rows 250000 500000 1000000 2000000] [--skip rows]
"""
import argparse
import json
import os
import subprocess
import sys
import time

import pandas as pd

from common import RESULTS, ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--cores", type=int, nargs="+", default=[1, 2, 4, 8, 24])
ap.add_argument("--rows", type=int, nargs="+", default=[250_000, 500_000, 1_000_000, 2_000_000])
ap.add_argument("--feature-games", type=int, default=30000)
ap.add_argument("--src", default=None)
ap.add_argument("--skip", nargs="*", default=[])
args = ap.parse_args()
TMP = os.path.join(os.environ.get("MMDS_HOME", ROOT), "data", "scaling_tmp.parquet")


def run(cmd, cores=None):
    env = dict(os.environ)
    if cores:
        env["SPARK_MASTER"] = f"local[{cores}]"
    t = time.time()
    p = subprocess.run([sys.executable] + cmd, cwd=HERE, env=env, capture_output=True, text=True)
    if p.returncode:
        print(p.stdout[-1500:], p.stderr[-1500:])
        raise SystemExit(f"failed: {cmd}")
    return time.time() - t


rows = []
if "cores" not in args.skip:
    for n in args.cores:
        f_cmd = ["endsem_features.py", "--limit-games", str(args.feature_games), "--out", TMP,
                 "--summary-out", os.path.join(RESULTS, "_scale_feat.json")]
        if args.src:
            f_cmd += ["--src", args.src]
        run(f_cmd, n)
        f_sec = json.load(open(os.path.join(RESULTS, "_scale_feat.json")))
        run(["endsem_tournament.py", "tournament", "--players", "material:1,ml:1,ml:2", "--games", "8", "--tag", "_scale"], n)
        t_sec = json.load(open(os.path.join(RESULTS, "endsem_tournament_summary_scale.json")))
        rows.append({"cores": n, "features_seconds": f_sec["seconds"], "features_positions": f_sec["positions"],
                     "tournament_seconds": t_sec["wall_seconds"], "tournament_games": t_sec["games"]})
        print(rows[-1], flush=True)
    df = pd.DataFrame(rows)
    for col in ("features_seconds", "tournament_seconds"):
        df[col.replace("seconds", "speedup")] = (df[col].iloc[0] / df[col]).round(2)
    df.to_csv(os.path.join(RESULTS, "endsem_scaling_cores.csv"), index=False)
    print(df.to_string(index=False))

if "rows" not in args.skip:
    out = []
    for r in args.rows:
        run(["endsem_train.py", "--models", "lr", "--lr-rows", str(r), "--cv-rows", "40000", "--folds", "2",
             "--tag", "_scale"])
        res = pd.read_csv(os.path.join(RESULTS, "endsem_model_comparison_scale.csv"))
        lr = res[res.model == "Logistic Regression"].iloc[0]
        out.append({"train_rows": int(lr.train_rows), "lr_fit_seconds": lr.fit_seconds, "test_auc": lr.test_auc})
        print(out[-1], flush=True)
    pd.DataFrame(out).to_csv(os.path.join(RESULTS, "endsem_scaling_rows.csv"), index=False)
