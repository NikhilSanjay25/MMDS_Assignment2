"""End-semester project, step 2: learn a position evaluator with Spark MLlib and compare algorithms.

Task: from a board position (plus the two ratings) predict P(white wins the game).
Spark ML Pipeline:  StandardScaler(numeric) -> VectorAssembler(board + scaled numeric) -> classifier.
Models: Logistic Regression, Random Forest, Gradient-Boosted Trees, Multilayer Perceptron, Naive Bayes
(each tuned with CrossValidator over a parameter grid) against three simple baselines.
Train/test split is by *game* (is_test column), so no game appears on both sides.

The two exportable models (logistic regression, MLP) are written to models/*.json so the bot can run
them in plain NumPy: a Spark job is far too slow to call thousands of times per move.

Usage: python endsem_train.py [--positions PATH] [--cv-rows 200000] [--tree-rows 600000] ...
"""
import argparse
import json
import os
import time

import numpy as np
import pandas as pd
from pyspark import StorageLevel
from pyspark.ml import Pipeline
from pyspark.ml.classification import (GBTClassifier, LogisticRegression, MultilayerPerceptronClassifier,
                                        NaiveBayes, RandomForestClassifier)
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import StandardScaler, VectorAssembler, VectorSlicer
from pyspark.ml.functions import vector_to_array
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from pyspark.sql import functions as F

import chess_features as cf
from common import RESULTS, ROOT, get_spark

BASE = os.path.join(os.environ.get("MMDS_HOME", ROOT), "data")
MODELS = os.path.join(ROOT, "models")
os.makedirs(MODELS, exist_ok=True)

ap = argparse.ArgumentParser()
ap.add_argument("--positions", default=os.environ.get("MMDS_POSITIONS", os.path.join(BASE, "endsem_positions.parquet")))
ap.add_argument("--lr-rows", type=int, default=4_000_000, help="max training rows for LR / Naive Bayes")
ap.add_argument("--mlp-rows", type=int, default=1_000_000)
ap.add_argument("--tree-rows", type=int, default=600_000, help="max training rows for RF / GBT")
ap.add_argument("--cv-rows", type=int, default=200_000, help="rows used inside cross-validation")
ap.add_argument("--folds", type=int, default=3)
ap.add_argument("--test-rows", type=int, default=1_000_000)
ap.add_argument("--models", default="lr,nb,mlp,rf,gbt")
ap.add_argument("--tag", default="", help="suffix for the result files (one tag per model process)")
ap.add_argument("--no-baselines", action="store_true")
args = ap.parse_args()
WANT = set(args.models.split(","))

spark = get_spark("Endsem-Train")
t_start = time.time()
data = (spark.read.parquet(args.positions)
        .withColumn("label", F.col("label").cast("double")))
train_all = data.filter("is_test = 0")
test_all = data.filter("is_test = 1").select("game_id", "ply", "label", "board", "numeric")


def cap(df, n, seed=7):
    total = df.count()
    return df if total <= n else df.sample(False, n / total, seed)


n_train_all, n_test_all = train_all.count(), test_all.count()
test = cap(test_all, args.test_rows).persist(StorageLevel.MEMORY_AND_DISK)
n_test = test.count()
print(f"positions: train {n_train_all:,}  test {n_test_all:,} (evaluating on {n_test:,})", flush=True)
train_lr = cap(train_all, args.lr_rows).select("label", "board", "numeric").persist(StorageLevel.MEMORY_AND_DISK)
n_lr = train_lr.count()
print(f"LR/NB training rows {n_lr:,}", flush=True)
train_mlp = cap(train_lr, args.mlp_rows, 11)
train_tree = cap(train_lr, args.tree_rows, 13)
cv_df = cap(train_lr, args.cv_rows, 17).persist(StorageLevel.MEMORY_AND_DISK)
cv_df.count()

# Rank by the class-1 probability, not by rawPrediction: Spark's NaiveBayes puts the *unnormalised* log joint
# likelihood in rawPrediction, so rawPrediction[1] alone does not order positions by P(white wins).
# For the other models both give the same AUC.
auc_eval = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="probability", metricName="areaUnderROC")


def evaluate(model, df):
    pred = model.transform(df)
    p1 = F.greatest(F.least(vector_to_array("probability")[1], F.lit(1 - 1e-12)), F.lit(1e-12))
    y, yhat = F.col("label"), F.col("prediction")

    def count(cond):
        return F.sum(F.when(cond, 1).otherwise(0))

    m = pred.agg(F.avg((yhat == y).cast("double")).alias("acc"),
                 F.avg(-(y * F.log(p1) + (1 - y) * F.log(1 - p1))).alias("logloss"),
                 count((y == 1) & (yhat == 1)).alias("tp"), count((y == 0) & (yhat == 1)).alias("fp"),
                 count((y == 0) & (yhat == 0)).alias("tn"), count((y == 1) & (yhat == 0)).alias("fn")).collect()[0]
    precision = m["tp"] / max(m["tp"] + m["fp"], 1)          # positive class: White won
    recall = m["tp"] / max(m["tp"] + m["fn"], 1)
    return {"test_auc": round(auc_eval.evaluate(pred), 4), "test_accuracy": round(m["acc"], 4),
            "test_logloss": round(m["logloss"], 4), "test_precision": round(precision, 4),
            "test_recall": round(recall, 4), "test_f1": round(2 * precision * recall / max(precision + recall, 1e-12), 4),
            "tp": m["tp"], "fp": m["fp"], "tn": m["tn"], "fn": m["fn"]}


rows = []


def record(name, features, model, fit_s, tune_s=None, cv_auc=None, params=None, n_rows=None):
    r = {"model": name, "features": features, "train_rows": n_rows, "cv_auc": cv_auc,
         "best_params": json.dumps(params) if params else "", "tune_seconds": tune_s,
         "fit_seconds": round(fit_s, 1)}
    r.update(evaluate(model, test))
    rows.append(r)
    print(r, flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(RESULTS, f"endsem_model_comparison{args.tag}.csv"), index=False)


# --- baselines -----------------------------------------------------------------------------------
base_rate = train_lr.agg(F.avg("label")).collect()[0][0]
maj = 1.0 if base_rate >= 0.5 else 0.0
if not args.no_baselines:
    rows.append({"model": "Baseline: always predict majority", "features": "none", "train_rows": n_lr,
                 "test_auc": 0.5, "test_accuracy": round(test.filter(F.col("label") == maj).count() / n_test, 4),
                 "test_logloss": round(float(-(base_rate * np.log(base_rate) + (1 - base_rate) * np.log(1 - base_rate))), 4)})
    for name, idx in (("Baseline: rating difference only", [2]), ("Baseline: material balance only", [4]),
                      ("Baseline: rating diff + material + side to move", [2, 4, 5])):
        pipe = Pipeline(stages=[VectorSlicer(inputCol="numeric", outputCol="features", indices=idx),
                                LogisticRegression(maxIter=50)])
        t = time.time()
        model = pipe.fit(train_lr)
        record(name, "numeric subset", model, time.time() - t, n_rows=n_lr)

# --- pipeline pieces ------------------------------------------------------------------------------
scaler = StandardScaler(inputCol="numeric", outputCol="num_scaled", withMean=True, withStd=True)
assembler = VectorAssembler(inputCols=["board", "num_scaled"], outputCol="features")


def tune_and_fit(name, clf, grid, tune_df, fit_df, features="board + numeric", stages=None):
    """CrossValidator over `grid`, then refit the best parameters on the (larger) `fit_df`.

    A failure (e.g. out of memory) is reported and skipped so the other models still run."""
    try:
        return _tune_and_fit(name, clf, grid, tune_df, fit_df, features, stages)
    except Exception as e:                                   # noqa: BLE001
        print(f"!! {name} failed: {str(e)[:300]}", flush=True)
        rows.append({"model": name, "features": features, "note": "failed: " + str(e)[:120]})
        return None


def _tune_and_fit(name, clf, grid, tune_df, fit_df, features, stages):
    pipe = Pipeline(stages=(stages or [scaler, assembler]) + [clf])
    t = time.time()
    cvm = CrossValidator(estimator=pipe, estimatorParamMaps=grid, evaluator=auc_eval,
                         numFolds=args.folds, seed=42, parallelism=1).fit(tune_df)
    tune_s = round(time.time() - t, 1)
    best = int(np.argmax(cvm.avgMetrics))
    params = {p.name: (list(v) if isinstance(v, (list, tuple)) else v) for p, v in grid[best].items()}
    print(f"{name}: CV AUCs {[round(a, 4) for a in cvm.avgMetrics]} -> best {params}", flush=True)
    t = time.time()
    model = pipe.copy(grid[best]).fit(fit_df)
    record(name, features, model, time.time() - t, tune_s, round(cvm.avgMetrics[best], 4), params, fit_df.count())
    return model


exports = {}
if "lr" in WANT:
    lr = LogisticRegression(maxIter=100)
    grid = (ParamGridBuilder().addGrid(lr.regParam, [0.0, 1e-5, 1e-4, 1e-3])
            .addGrid(lr.elasticNetParam, [0.0, 0.5]).build())
    exports["lr"] = tune_and_fit("Logistic Regression", lr, grid, cv_df, train_lr)
if "nb" in WANT:
    nb = NaiveBayes(featuresCol="board", modelType="bernoulli")
    grid = ParamGridBuilder().addGrid(nb.smoothing, [0.1, 0.5, 1.0, 2.0]).build()
    tune_and_fit("Naive Bayes (Bernoulli)", nb, grid, cv_df, train_lr, features="board only", stages=[])
if "mlp" in WANT:
    nin = cf.N_BOARD + cf.N_NUMERIC
    mlp = MultilayerPerceptronClassifier(maxIter=40, blockSize=128, seed=42)
    grid = ParamGridBuilder().addGrid(mlp.layers, [[nin, 32, 2], [nin, 64, 2], [nin, 128, 32, 2]]).build()
    exports["mlp"] = tune_and_fit("Multilayer Perceptron", mlp, grid, cv_df, train_mlp)
if "rf" in WANT:
    rf = RandomForestClassifier(seed=42, maxBins=32)
    grid = ParamGridBuilder().addGrid(rf.numTrees, [20, 40]).addGrid(rf.maxDepth, [6, 10]).build()
    tune_and_fit("Random Forest", rf, grid, cv_df, train_tree)
if "gbt" in WANT:
    gbt = GBTClassifier(maxIter=20, stepSize=0.2, seed=42)
    grid = ParamGridBuilder().addGrid(gbt.maxDepth, [3, 5]).build()
    tune_and_fit("Gradient-Boosted Trees", gbt, grid, cv_df, train_tree)

res = pd.DataFrame(rows)
res.to_csv(os.path.join(RESULTS, f"endsem_model_comparison{args.tag}.csv"), index=False)
print(res[["model", "test_auc", "test_accuracy", "test_logloss", "fit_seconds"]].to_string(), flush=True)


# --- export for the bot ----------------------------------------------------------------------------
def scaler_of(model):
    sc = model.stages[0]
    std = sc.std.toArray()
    # Spark's StandardScaler maps a constant column (std = 0) to 0, so use a zero scale there
    return {"mean": sc.mean.toArray().tolist(), "inv_std": np.where(std > 0, 1.0 / np.where(std > 0, std, 1.0), 0.0).tolist()}


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


check = test.limit(300).collect()


def to_x(row):
    x = np.zeros(cf.N_BOARD)
    x[row["board"].indices] = 1.0
    return x, np.array(row["numeric"].toArray())


if "lr" in exports:
    m = exports["lr"]
    coef, b = m.stages[-1].coefficients.toArray(), float(m.stages[-1].intercept)
    sc = scaler_of(m)
    spec = {"type": "logistic", "board_weights": coef[:cf.N_BOARD].tolist(), "numeric_weights": coef[cf.N_BOARD:].tolist(),
            "intercept": b, "numeric_names": cf.NUMERIC_NAMES, **sc}
    pred = m.transform(spark.createDataFrame(check, test.schema)).select(vector_to_array("probability")[1]).toPandas().iloc[:, 0].values
    mine = []
    for r in check:
        xb, xn = to_x(r)
        z = b + coef[:cf.N_BOARD] @ xb + coef[cf.N_BOARD:] @ ((xn - np.array(sc["mean"])) * np.array(sc["inv_std"]))
        mine.append(sigmoid(z))
    err = float(np.max(np.abs(np.array(mine) - pred)))
    spec["max_abs_error_vs_spark"] = err
    print(f"LR export check: max |numpy - spark| = {err:.2e}")
    if err < 1e-6:
        json.dump(spec, open(os.path.join(MODELS, "eval_lr.json"), "w"))

if "mlp" in exports:
    m = exports["mlp"]
    layers = list(m.stages[-1].getLayers())
    w, off, mats = m.stages[-1].weights.toArray(), 0, []
    for nin_, nout in zip(layers[:-1], layers[1:]):
        W = w[off:off + nout * nin_].reshape((nout, nin_), order="F")   # Spark stores W (out x in) column-major
        off += nout * nin_
        bias = w[off:off + nout]
        off += nout
        mats.append((W, bias))
    sc = scaler_of(m)

    def mlp_forward(xb, xn):
        h = np.concatenate([xb, (xn - np.array(sc["mean"])) * np.array(sc["inv_std"])])
        for i, (W, bias) in enumerate(mats):
            h = W @ h + bias
            if i < len(mats) - 1:
                h = sigmoid(h)
        e = np.exp(h - h.max())
        return (e / e.sum())[1]

    pred = m.transform(spark.createDataFrame(check, test.schema)).select(vector_to_array("probability")[1]).toPandas().iloc[:, 0].values
    mine = np.array([mlp_forward(*to_x(r)) for r in check])
    err = float(np.max(np.abs(mine - pred)))
    print(f"MLP export check: max |numpy - spark| = {err:.2e}")
    if err < 1e-6:
        spec = {"type": "mlp", "layers": layers, "weights": [{"W": W.tolist(), "b": bias.tolist()} for W, bias in mats],
                "numeric_names": cf.NUMERIC_NAMES, "max_abs_error_vs_spark": err, **sc}
        json.dump(spec, open(os.path.join(MODELS, "eval_mlp.json"), "w"))

# --- how accuracy depends on game phase (best exported model) ---------------------------------------
if "lr" in exports:
    pred = exports["lr"].transform(test)
    phase = (pred.withColumn("phase", F.when(F.col("ply") < 20, "opening (ply 8-19)")
                             .when(F.col("ply") < 40, "middlegame (20-39)")
                             .when(F.col("ply") < 60, "late middlegame (40-59)").otherwise("endgame (60+)"))
             .groupBy("phase").agg(F.count("*").alias("positions"),
                                   F.round(F.avg((F.col("prediction") == F.col("label")).cast("double")), 4).alias("accuracy"))
             .toPandas().sort_values("phase"))
    phase.to_csv(os.path.join(RESULTS, f"endsem_accuracy_by_phase{args.tag}.csv"), index=False)
    print(phase.to_string())

summary = {"positions_train_total": n_train_all, "positions_test_total": n_test_all, "test_rows_evaluated": n_test,
           "train_rows_lr_nb": n_lr, "white_win_rate_train": round(base_rate, 4), "cv_rows": args.cv_rows, "cv_folds": args.folds,
           "seconds_total": round(time.time() - t_start, 1), "master": spark.sparkContext.master,
           "default_parallelism": spark.sparkContext.defaultParallelism}
json.dump(summary, open(os.path.join(RESULTS, f"endsem_train_summary{args.tag}.json"), "w"), indent=2)
print(json.dumps(summary, indent=2))
spark.stop()
