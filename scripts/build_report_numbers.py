"""Write report/numbers.tex: every number and result table that report.tex quotes from the end-semester runs.

Run it after any re-run of the jobs, then compile report/report.tex.  No number has to be typed by hand.
"""
import json
import os

import endsem_results as R

out = []


def macro(name, value):
    out.append(f"\\newcommand{{\\{name}}}{{{value}}}")


def tabular(name, spec, head, body, mid_after=()):
    lines = [f"\\newcommand{{\\{name}}}{{%", f"\\begin{{tabular}}{{@{{}}{spec}@{{}}}}\\toprule", " & ".join(head) + r"\\\midrule"]
    for i, r in enumerate(body):
        lines.append(" & ".join(str(x) for x in r) + r"\\" + (r"\midrule" if i in mid_after else ""))
    lines[-1] += r"\bottomrule"
    out.append("\n".join(lines + [r"\end{tabular}}"]))


def tp(x, d=1):
    return R.pct(x, d).replace("%", r"\%")


def k(n):
    return f"{n / 1e6:.1f}M"


def secs(x, d=1):
    return R.rnd(x, d)


m, f, t = R.models, R.feat, R.tsum
# ---- data ----------------------------------------------------------------------------------------------------
macro("rawGames", f"{f['raw_games']:,}")
macro("usedGames", f"{f['games_used']:,}")
macro("positions", f"{f['positions']:,}")
macro("posPerGame", f"{f['positions'] / f['games_used']:.1f}")
macro("featSeconds", f"{f['seconds']:.0f}")
macro("whiteRate", tp(f["white_win_rate"], 2))
macro("trainPos", f"{R.train['positions_train_total']:,}")
macro("testPos", f"{R.train['positions_test_total']:,}")
macro("testEval", f"{R.train['test_rows_evaluated']:,}")
macro("posRate", f"{round(f['positions'] / f['seconds'], -3):,.0f}")
macro("posRateSmall", f"{round(R.cores.features_positions.iloc[-1] / R.cores.features_seconds.iloc[-1], -3):,.0f}")
# ---- Assignment 2 style timings (24-core machine) ---------------------------------------------------------------
st = R.part_d["stage_seconds"]
macro("rddSeconds", secs(R.part_b["elapsed_seconds"]))
macro("dfSeconds", secs(R.part_c["query_seconds"]))
macro("stageParse", secs(st["2_rdd_processing"]))
macro("stageConvert", secs(st["3a_rdd_to_dataframe"] + st["3b_dataframe_materialise"]))
macro("stageAnalytics", secs(st["4_analytics"]))
macro("dstreamWall", secs(R.dstream["wall_seconds"]))
macro("sstreamWall", secs(R.sstream["wall_seconds"]))
# ---- tuning ------------------------------------------------------------------------------------------------------
bp = {x: json.loads(m.loc[x, "best_params"]) for x in R.ML_MODELS}


def num(x):
    if not x:
        return "0"
    e = {1e-3: "$10^{-3}$", 1e-4: "$10^{-4}$", 1e-5: "$10^{-5}$"}
    return e.get(x, f"{x:g}")


hid = "[" + ", ".join(str(x) for x in bp[R.MLP]["layers"][1:-1]) + "]"
tabular("TuneTable", "p{1.45cm}p{3.6cm}p{2.35cm}", ["Model", "Grid (3-fold CV)", "Chosen"], [
    ["LR", r"regParam $\{0,10^{-5},10^{-4},10^{-3}\}$ $\times$ elasticNet $\{0,0.5\}$",
     f"{num(bp[R.LR]['regParam'])}, {bp[R.LR]['elasticNetParam']:g}"],
    ["MLP", r"hidden $\{[32],[64],[128,32]\}$", hid],
    ["GBT", r"depth $\{3,5\}$, 20 iterations", f"depth {bp[R.GBT]['maxDepth']}"],
    ["RF", r"trees $\{20,40\}$ $\times$ depth $\{6,10\}$", f"{bp[R.RF]['numTrees']} trees, depth {bp[R.RF]['maxDepth']}"],
    ["NB", r"smoothing $\{0.1,0.5,1,2\}$", f"{bp[R.NB]['smoothing']:g}" + ("" if R.METRICS_NEW else r"$^{\ast}$")]])
# ---- model comparison ----------------------------------------------------------------------------------------------
NAMES = {"Baseline: always predict majority": "Majority class", "Baseline: rating difference only": "Rating difference",
         "Baseline: material balance only": "Material balance", R.BASE3: "Rating + material + side",
         R.LR: "Logistic regression", R.MLP: "Multilayer perceptron", R.GBT: "Gradient-boosted trees",
         R.RF: "Random forest", R.NB: "Naive Bayes (Bernoulli)"}
best_auc, best_acc = m.loc[R.ML_MODELS, "test_auc"].max(), m.loc[R.ML_MODELS, "test_accuracy"].max()
body = []
for x in R.MODEL_ORDER:
    r = m.loc[x]
    auc = R.rnd(r.test_auc, 3) if (x != R.NB or R.METRICS_NEW) else r"---$^{\ast}$"
    acc = R.rnd(r.test_accuracy, 3)
    if r.test_auc == best_auc:
        auc = rf"\textbf{{{auc}}}"
    if r.test_accuracy == best_acc:
        acc = rf"\textbf{{{acc}}}"
    row = [NAMES[x], "---" if x == R.MODEL_ORDER[0] else k(r.train_rows), auc, acc]
    if R.METRICS_NEW:
        row += ["---" if r.isna()[c] else R.rnd(r[c], 3) for c in ("test_precision", "test_recall", "test_f1")]
    row += [R.rnd(r.test_logloss, 3), "---" if r.isna()["fit_seconds"] else f"{r.fit_seconds:.0f}"]
    body.append(row)
head = ["Model", "Train rows", "AUC", "Accuracy"] + (["Precision", "Recall", "F1"] if R.METRICS_NEW else []) + ["Log-loss", "Fit (s)"]
tabular("ModelTable", "l" + "r" * (len(head) - 1), head, body, mid_after=(3,))
d_auc = m.loc[R.LR, "test_auc"] - m.loc[R.BASE3, "test_auc"]
d_acc = m.loc[R.LR, "test_accuracy"] - m.loc[R.BASE3, "test_accuracy"]
for n, x in (("LR", R.LR), ("MLP", R.MLP), ("GBT", R.GBT), ("RF", R.RF), ("Base", R.BASE3)):
    macro("auc" + n, R.rnd(m.loc[x, "test_auc"], 3))
    macro("acc" + n, tp(m.loc[x, "test_accuracy"]))
macro("aucGain", R.rnd(d_auc, 3))
macro("accGain", R.rnd(100 * d_acc, 1))
macro("majAcc", tp(m.loc[R.MODEL_ORDER[0], "test_accuracy"]))
macro("tuneLR", f"{m.loc[R.LR, 'tune_seconds']:.0f}")
macro("fitLR", f"{m.loc[R.LR, 'fit_seconds']:.0f}")
nb = m.loc[R.NB]
if R.METRICS_NEW:
    macro("NBtext", rf"reaches AUC {R.rnd(nb.test_auc, 3)} and {tp(nb.test_accuracy)} accuracy, the weakest of the five MLlib models. "
          r"It sees only the board and treats the 768 piece-square flags as independent given the result, so it cannot use "
          r"the ratings and counts correlated evidence several times, and its probabilities are poorly calibrated (log-loss "
          rf"{R.rnd(nb.test_logloss, 3)}). Its AUC must be computed from the normalised class probability: "
          r"Spark's \texttt{rawPrediction} for Naive Bayes is an unnormalised log joint likelihood and does not rank positions")
    macro("NBnote", "")
else:
    macro("NBtext", rf"reaches {tp(nb.test_accuracy)} accuracy, the weakest of the five MLlib models. It sees only the board and treats "
          r"the 768 piece-square flags as independent given the result, so it cannot use the ratings and counts correlated evidence several times. "
          r"We do not report its AUC: our run ranked positions by Spark's \texttt{rawPrediction}, which for Naive Bayes is an "
          r"unnormalised log joint likelihood and not a valid ranking score")
    macro("NBnote", r"\\[2pt]{\footnotesize $^{\ast}$Not a valid score in this run; see the text.}")
if R.METRICS_NEW:
    b = m.loc[R.LR]
    tot = b.tp + b.fp + b.tn + b.fn
    cm = [[r"White won", f"{int(b.tp):,} ({tp(b.tp / tot)})", f"{int(b.fn):,} ({tp(b.fn / tot)})"],
          [r"Black won", f"{int(b.fp):,} ({tp(b.fp / tot)})", f"{int(b.tn):,} ({tp(b.tn / tot)})"]]
    tabular("CMtab", "lrr", ["Actual", "Predicted White", "Predicted Black"], cm)
    macro("ConfusionFloat", r"\begin{table}[t]\centering\footnotesize\caption{Confusion matrix of logistic regression on the test positions}"
          r"\label{tab:cm}\CMtab\end{table}")
    macro("ConfusionText", r" The confusion matrix of the chosen evaluator (Table~\ref{tab:cm}) shows "
          rf"precision {R.rnd(b.test_precision, 3)} and recall {R.rnd(b.test_recall, 3)} for White wins (F1 {R.rnd(b.test_f1, 3)}), "
          r"against a base rate of \whiteRate.")
else:
    macro("ConfusionFloat", "")
    macro("ConfusionText", "")
for n, key in (("Opening", "opening (ply 8-19)"), ("Middle", "middlegame (20-39)"), ("Late", "late middlegame (40-59)"), ("End", "endgame (60+)")):
    macro("acc" + n, tp(R.phase[key]))
# ---- scaling -------------------------------------------------------------------------------------------------------
c = R.cores
tabular("CoreTable", "rrrrr", ["Cores", "Features (s)", "Speed-up", "Tournament (s)", "Speed-up"],
        [[int(r.cores), secs(r.features_seconds), f"{r.features_speedup:.2f}", secs(r.tournament_seconds), f"{r.tournament_speedup:.2f}"]
         for r in c.itertuples()])
macro("spMin", R.rnd(min(c.tournament_speedup.iloc[-1], c.features_speedup.iloc[-1]), 1))
macro("spMax", R.rnd(max(c.tournament_speedup.iloc[-1], c.features_speedup.iloc[-1]), 1))
four = c[c.cores == 4].iloc[0]
macro("spFour", f"{min(four.tournament_speedup, four.features_speedup):.1f}--{max(four.tournament_speedup, four.features_speedup):.1f}")
macro("maxCores", int(c.cores.iloc[-1]))
r = R.rows
tabular("RowTable", "rrr", ["Training rows", "Fit time (s)", "Test AUC"],
        [[f"{int(x.train_rows):,}", secs(x.lr_fit_seconds), f"{x.test_auc:.4f}"] for x in r.itertuples()])
macro("rowsFactor", f"{r.lr_fit_seconds.iloc[-1] / r.lr_fit_seconds.iloc[0]:.1f}")
macro("aucSmall", f"{r.test_auc.iloc[0]:.4f}")
macro("aucLarge", f"{r.test_auc.iloc[-1]:.4f}")
cl = R.cluster
pv = {(x.job, x.executors): x for x in cl.itertuples()}
tabular("ClusterTable", "rrrrrr", ["Exec.", "Cores", "RDD (s)", "Speed-up", "DF (s)", "Speed-up"],
        [[n, 2 * n, secs(pv["rdd", n].seconds), f"{pv['rdd', n].speedup:.2f}", secs(pv["df", n].seconds), f"{pv['df', n].speedup:.2f}"]
         for n in (1, 2, 4, 8)])
# ---- bot -----------------------------------------------------------------------------------------------------------
tab = R.table.loc[R.PLAYERS].sort_values("score_pct", ascending=False)
hh = []
for a in tab.index:
    row = [R.LONG[a] + f" ({R.SHORT[a]})", f"{tab.loc[a, 'score_pct']:.1f}", f"{tab.loc[a, 'elo_vs_random']:+.0f}"]
    row += ["---" if a == b else f"{100 * R.head2head(a, b)[0] + 1e-9:.0f}" for b in R.PLAYERS]
    hh.append(row)
tabular("TournamentTable", "lrr@{\\hskip 1.5em}rrrrrr", ["Player", r"Score (\%)", "Elo"] + [R.SHORT[p] for p in R.PLAYERS], hh)
macro("tGames", t["games"])
macro("tPairGames", R.N_PAIR)
macro("tWall", f"{t['wall_seconds']:.0f}")
macro("tTask", f"{t['task_seconds_total']:,.0f}")
macro("tParallel", f"{t['task_seconds_total'] / t['wall_seconds']:.0f}")
macro("tAdj", f"{t['adjudicated_pct']:.0f}\\%")
macro("tAdjMeaning", ", so the tournament mostly measures the ability to win material" if t["adjudicated_pct"] >= 50 else
      ", so for those games it measures the ability to win material, not to give mate")
macro("pairSE", f"{100 * R.SE_PAIR:.0f}")
macro("mlOne", tp(R.ml1_m1, 0))
macro("mlTwo", tp(R.ml2_m2, 0))
macro("depthTwo", tp(R.ml2_ml1, 0))
macro("depthThree", tp(R.ml3_ml2, 0))
macro("mateVerdict", R.verdict())
tabular("AgreeTable", "lrr", ["Player", "Top-1", "Top-3"],
        [[R.LONG[p] if p != "random" else "random legal move", tp(R.agree.loc[p, "top1_agreement"]), tp(R.agree.loc[p, "top3_agreement"])]
         for p in R.agree.index])
macro("agreeN", f"{R.N_AGREE:,}")
for n, p in (("Mat", "material:2"), ("Learn", "ml:2")):
    macro("topOne" + n, tp(R.agree.loc[p, "top1_agreement"]))
    macro("topThree" + n, tp(R.agree.loc[p, "top3_agreement"]))
macro("topThreeGain", R.rnd(100 * R.top3_gain, 1))
old = [x for x, new in (("tournament", R.TOURNAMENT_NEW), ("move-agreement", R.AGREEMENT_NEW)) if not new]
macro("SearchNote", "" if not old else
      r"\textbf{Caveat.} The " + " and ".join(old) + r" results below were produced before we corrected an error in the search: "
      r"at depth 2 it undervalued giving checkmate and at depth 3 it overlooked the opponent's mate threats. The code is fixed and covered "
      r"by tests, but these numbers still describe the earlier version. The error probably raised the share of unfinished games.")
macro("timeStamp", "final" if R.ALL_NEW else "before re-run")

with open(os.path.join(R.ROOT, "report", "numbers.tex"), "w") as fh:
    fh.write("% generated by scripts/build_report_numbers.py from results/ -- do not edit by hand\n" + "\n".join(out) + "\n")
print("report/numbers.tex written;", "all results are from the fixed code" if R.ALL_NEW else "some results still pre-date the fixes")
