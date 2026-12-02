"""Load everything the report and the slides quote from results/, in one place.

METRICS_NEW / TOURNAMENT_NEW / AGREEMENT_NEW say whether a result file was produced after the two fixes of
2 December (Naive Bayes AUC from probabilities, mate-aware search).  Until the jobs are re-run, the report
and the slides leave out or flag the numbers those fixes change.
"""
import json
import math
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")


def csv(name):
    return pd.read_csv(os.path.join(RES, name + ".csv"))


def js(name):
    with open(os.path.join(RES, name + ".json")) as f:
        return json.load(f)


models = csv("endsem_model_comparison").set_index("model")
phase = csv("endsem_accuracy_by_phase").set_index("phase").accuracy
table = csv("endsem_tournament_table").set_index("player")
games = csv("endsem_tournament_games")
agree = csv("endsem_agreement").set_index("player")
cores = csv("endsem_scaling_cores")
rows = csv("endsem_scaling_rows")
feat, tsum, asum, train = (js("endsem_features_summary"), js("endsem_tournament_summary"),
                           js("endsem_agreement_summary"), js("endsem_train_summary"))
part_b, part_c, part_d = js("part_b_rdd"), js("part_c_log"), js("part_d_pipeline")
dstream, sstream = js("part_e_summary"), js("part_e_ss_summary")
kafka, live = js("part_e_kafka_replay_summary"), js("part_e_kafka_live_summary")
cluster = csv("f_cluster_benchmark")

NB, LR, MLP = "Naive Bayes (Bernoulli)", "Logistic Regression", "Multilayer Perceptron"
GBT, RF = "Gradient-Boosted Trees", "Random Forest"
BASE3 = "Baseline: rating diff + material + side to move"
ML_MODELS = [LR, MLP, GBT, RF, NB]
MODEL_ORDER = ["Baseline: always predict majority", "Baseline: rating difference only",
               "Baseline: material balance only", BASE3] + ML_MODELS
PLAYERS = ["random", "material:1", "material:2", "ml:1", "ml:2", "ml:3"]
SHORT = {"random": "rand", "material:1": "m1", "material:2": "m2", "ml:1": "ml1", "ml:2": "ml2", "ml:3": "ml3"}
LONG = {"random": "random mover", "material:1": "material only, depth 1", "material:2": "material only, depth 2",
        "ml:1": "learned eval, depth 1", "ml:2": "learned eval, depth 2", "ml:3": "learned eval, depth 3"}

METRICS_NEW = "test_f1" in models.columns and not models.loc[ML_MODELS, "test_f1"].isna().any()
TOURNAMENT_NEW = tsum.get("search") == "mate-aware"
AGREEMENT_NEW = asum.get("search") == "mate-aware"
ALL_NEW = METRICS_NEW and TOURNAMENT_NEW and AGREEMENT_NEW


def rnd(x, d):
    """Round half up (0.8005 -> 0.801), as a reader would."""
    return f"{x + 1e-9:.{d}f}"


def pct(x, d=1):
    return rnd(100 * x, d) + "%"


def head2head(a, b):
    """Score of a against b in [0, 1] over both colours, and the number of games."""
    w, k = games[(games.white == a) & (games.black == b)], games[(games.white == b) & (games.black == a)]
    n = len(w) + len(k)
    return (w.score.sum() + (1 - k.score).sum()) / n, n


ml1_m1, N_PAIR = head2head("ml:1", "material:1")
ml2_m2, _ = head2head("ml:2", "material:2")
ml2_ml1, _ = head2head("ml:2", "ml:1")
ml3_ml2, _ = head2head("ml:3", "ml:2")
m2_m1, _ = head2head("material:2", "material:1")
SE_PAIR = 0.5 / math.sqrt(N_PAIR)


def verdict():
    """What the equal-depth games say about the learned evaluation, at about two standard errors."""
    d = [ml1_m1 - 0.5, ml2_m2 - 0.5]
    if all(x > 2 * SE_PAIR for x in d):
        return "stronger than counting material at equal depth"
    if all(x < -2 * SE_PAIR for x in d):
        return "weaker than counting material at equal depth"
    if all(abs(x) <= 2 * SE_PAIR for x in d):
        return "not measurably stronger than counting material at equal depth"
    i = 0 if abs(d[0]) > abs(d[1]) else 1
    return (f"{'stronger' if d[i] > 0 else 'weaker'} than counting material at depth {i + 1} but not measurably "
            f"different at depth {2 - i}")


top1_gain = agree.loc["ml:2", "top1_agreement"] - agree.loc["material:2", "top1_agreement"]
top3_gain = agree.loc["ml:2", "top3_agreement"] - agree.loc["material:2", "top3_agreement"]
N_AGREE = int(agree.positions.iloc[0])
SE_AGREE = math.sqrt(0.25 / N_AGREE)

# Every fixed sentence in the report / slides that a re-run could contradict, with a check on the new numbers.
CLAIMS = [
    ("LR, MLP and GBT all reach AUC of about 0.81", all(0.80 <= models.loc[m, "test_auc"] <= 0.82 for m in (LR, MLP, GBT))),
    ("the full LR gains only about 0.01 AUC over the three-number baseline",
     0.005 <= models.loc[LR, "test_auc"] - models.loc[BASE3, "test_auc"] <= 0.02),
    ("random forest is the weaker tree model", models.loc[RF, "test_auc"] < models.loc[GBT, "test_auc"]),
    ("Naive Bayes is the weakest MLlib model (accuracy)", models.loc[NB, "test_accuracy"] == models.loc[ML_MODELS, "test_accuracy"].min()),
    ("accuracy grows with the game phase", phase["opening (ply 8-19)"] < phase["middlegame (20-39)"]
     < phase["late middlegame (40-59)"] < phase["endgame (60+)"]),
    ("each extra half-move of search wins at least 85% of the points", min(ml2_ml1, ml3_ml2, m2_m1) >= 0.85),
    ("the learned evaluation picks the human move more often at depth 2", top1_gain > 0 and top3_gain > 2 * SE_AGREE),
    ("the speed-up flattens after eight cores", cores.features_speedup.iloc[-1] < 1.5 * cores.features_speedup.iloc[-2]),
    ("more rows barely change the AUC", abs(rows.test_auc.iloc[-1] - rows.test_auc.iloc[0]) < 0.003),
]

if __name__ == "__main__":
    print("models re-run:    ", METRICS_NEW)
    print("tournament re-run:", TOURNAMENT_NEW)
    print("agreement re-run: ", AGREEMENT_NEW)
    bad = [c for c, ok in CLAIMS if not ok]
    for c in bad:
        print("!! CHECK THIS SENTENCE, the new numbers do not support it:", c)
    print("all fixed sentences are supported by the numbers" if not bad else f"{len(bad)} sentence(s) need editing")
