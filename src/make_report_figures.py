"""Column-width figures (3.5 in, readable at print size) for the IEEE report, from results/*.csv -> figures/ieee_*.pdf."""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import endsem_results as R

FIG = os.path.join(R.ROOT, "figures")
plt.rcParams.update({"font.size": 7.5, "axes.titlesize": 7.5, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
                     "legend.frameon": False, "legend.fontsize": 6.5, "lines.markersize": 3.5, "pdf.fonttype": 42})
BLUE, ORANGE, GREY = "#2a6fb0", "#e08a1e", "#9a9a9a"


def save(fig, name):
    fig.tight_layout(pad=0.4)
    fig.savefig(os.path.join(FIG, f"ieee_{name}.pdf"))
    plt.close(fig)


# data exploration: upsets and game length / draws by rating
up, band = R.csv("c_sql_upsets"), R.csv("c_sql_rating_band")
band = band[band.games > 1000]
fig, ax = plt.subplots(1, 2, figsize=(3.5, 1.5))
ax[0].bar([g.split("-")[0] for g in up.gap], 100 * up.underdog_win_rate, color=ORANGE)
ax[0].set(xlabel="rating gap (from)", ylabel="underdog wins (%)")
ax[1].plot(band.elo_band, 100 * band.draw_rate, marker="o", color=BLUE)
ax[1].set(xlabel="mean rating (200-point bands)", ylabel="draws (%)", ylim=(0, None))
save(fig, "eda")

# model comparison (a Naive Bayes AUC from before the fix is not a valid ranking score, so it is left out)
m = R.models.loc[[x for x in R.MODEL_ORDER if R.METRICS_NEW or x != R.NB]].sort_values("test_auc")
lab = {R.BASE3: "baseline: 3 numbers", "Baseline: always predict majority": "baseline: majority class",
       "Baseline: rating difference only": "baseline: rating difference", "Baseline: material balance only": "baseline: material balance"}
fig, ax = plt.subplots(figsize=(3.5, 1.75))
ax.barh([lab.get(i, i) for i in m.index], m.test_auc, color=[GREY if i.startswith("Base") else BLUE for i in m.index])
for i, v in enumerate(m.test_auc):
    ax.text(v + 0.005, i, R.rnd(v, 3), va="center", fontsize=6.5)
ax.set(xlim=(0.45, 0.88), xlabel="test AUC (held-out games)")
save(fig, "models")

# accuracy by phase, training time by rows
fig, ax = plt.subplots(1, 2, figsize=(3.5, 1.55))
ph = [100 * R.phase[k] for k in ("opening (ply 8-19)", "middlegame (20-39)", "late middlegame (40-59)", "endgame (60+)")]
ax[0].bar(["8-19", "20-39", "40-59", "60+"], ph, color=BLUE)
ax[0].set(ylim=(50, 100), xlabel="half-move", ylabel="accuracy (%)")
ax[1].plot(R.rows.train_rows / 1e6, R.rows.lr_fit_seconds, marker="o", color=BLUE)
ax[1].set(xlabel="training rows (millions)", ylabel="LR fit time (s)", ylim=(0, None))
save(fig, "phase_rows")

# bot: tournament Elo and human-move agreement
t = R.table.loc[R.PLAYERS].sort_values("elo_vs_random")
fig, ax = plt.subplots(1, 2, figsize=(3.5, 1.65), gridspec_kw={"width_ratios": [1, 1.15]})
ax[0].barh([R.SHORT[p] for p in t.index], t.elo_vs_random, color=[BLUE if p.startswith("ml") else GREY for p in t.index])
for i, v in enumerate(t.elo_vs_random):
    ax[0].text(v + 15, i, f"{v:+.0f}", va="center", fontsize=6)
ax[0].set(xlabel="Elo vs random mover", xlim=(0, 1.3 * t.elo_vs_random.max()))
g = R.agree
x = np.arange(len(g))
ax[1].bar(x - 0.2, 100 * g.top1_agreement, 0.4, label="top-1", color=BLUE)
ax[1].bar(x + 0.2, 100 * g.top3_agreement, 0.4, label="top-3", color=ORANGE)
ax[1].set_xticks(x, [R.SHORT[p] for p in g.index])
ax[1].set(ylabel="human move matched (%)", ylim=(0, 72))
ax[1].legend(ncol=2, loc="upper left")
save(fig, "bot")

# scaling: cluster executors (left), local cores for the ML pipeline (right)
c, k = R.cluster, R.cores
fig, ax = plt.subplots(1, 2, figsize=(3.5, 1.8))
for job, col, l in (("rdd", ORANGE, "RDD job"), ("df", BLUE, "DataFrame job")):
    d = c[c.job == job]
    ax[0].plot(d.executors, d.speedup, marker="o", color=col, label=l)
ax[0].plot([1, 8], [1, 8], ls="--", color=GREY, lw=0.8, label="ideal")
for col, colr, l in (("features_speedup", BLUE, "feature extraction"), ("tournament_speedup", ORANGE, "tournament")):
    ax[1].plot(k.cores, k[col], marker="o", color=colr, label=l)
ax[1].plot([1, 8], [1, 8], ls="--", color=GREY, lw=0.8, label="ideal")
for a, xs, xl in ((ax[0], [1, 2, 4, 8], "executors (2 cores each)"), (ax[1], list(k.cores), "cores, local[N]")):
    a.set_xscale("log", base=2)
    a.set_xticks(xs, xs)
    a.minorticks_off()
    a.set(xlabel=xl, ylabel="speed-up", ylim=(0.5, 12))
    a.legend(loc="upper left", fontsize=5.8)
save(fig, "scaling")

# Kafka replay: processing time per micro-batch, and event-time windows
import pandas as pd
p = R.csv("e_kafka_replay_progress")
p = p[p["query"] == "per_batch"]
w = R.csv("e_kafka_replay_windows")
w["window_start"] = pd.to_datetime(w.window_start)
w = w.groupby("window_start").games.sum()
fig, ax = plt.subplots(1, 2, figsize=(3.5, 1.55), gridspec_kw={"width_ratios": [1, 1.25]})
ax[0].bar(range(1, len(p) + 1), p.batch_ms / 1000, color=BLUE)
ax[0].axhline(3, ls="--", color=GREY, lw=0.8)
ax[0].text(len(p), 2.95, "3 s trigger", ha="right", va="top", fontsize=6)
ax[0].set(xlabel="micro-batch", ylabel="processing time (s)")
ax[1].plot((w.index - w.index[0].normalize()).total_seconds() / 86400, w.values, lw=0.8, color=ORANGE)
ax[1].set(xlabel="event time (days from 31 Dec 2013)", ylabel="games per hour")
save(fig, "kafka")
print("report figures written")
