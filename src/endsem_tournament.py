"""End-semester project, step 3: evaluate the bot with Spark (many independent games / positions in parallel).

  tournament : round-robin of random / material-only / learned-eval bots at several depths.
               One game = one Spark task, so wall time falls as executors are added.
  agreement  : how often does the bot choose the move a real 1000-1500 player chose
               in held-out test positions (top-1 and top-3), versus a random legal move.

Usage:
  python endsem_tournament.py tournament --games 10 [--players random,material:1,ml:1,ml:2,ml:3] [--master local[8]]
  python endsem_tournament.py agreement --positions PATH --n-positions 3000
"""
import argparse
import itertools
import json
import os
import time

import numpy as np
import pandas as pd

from common import RESULTS, ROOT, get_spark

BASE = os.path.join(os.environ.get("MMDS_HOME", ROOT), "data")
ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["tournament", "agreement"])
ap.add_argument("--players", default="random,material:1,material:2,ml:1,ml:2,ml:3")
ap.add_argument("--games", type=int, default=10, help="games per colour per pairing")
ap.add_argument("--max-plies", type=int, default=160)
ap.add_argument("--model", default=os.path.join(ROOT, "models", "eval_lr.json"))
ap.add_argument("--margin", type=float, default=0.02)
ap.add_argument("--elo", type=int, default=1200)
ap.add_argument("--master", default=None)
ap.add_argument("--positions", default=os.environ.get("MMDS_POSITIONS", os.path.join(BASE, "endsem_positions.parquet")))
ap.add_argument("--n-positions", type=int, default=3000)
ap.add_argument("--tag", default="")
args = ap.parse_args()
PLAYERS = args.players.split(",")

spark = get_spark("Endsem-" + args.mode, master=args.master)
sc = spark.sparkContext
here = os.path.dirname(os.path.abspath(__file__))
for f in ("chess_features.py", "endsem_bot.py"):
    sc.addPyFile(os.path.join(here, f))
cores = sc.defaultParallelism
MODEL, MARGIN, ELO, MAXP = args.model, args.margin, args.elo, args.max_plies


def play_partition(jobs):
    import random

    import chess

    import chess_features as cf
    import endsem_bot as eb
    for jid, ws, bs, seed in jobs:
        rng = random.Random(seed)
        w = eb.make_player(ws, MODEL, seed * 2 + 1, MARGIN, ELO)
        b = eb.make_player(bs, MODEL, seed * 2 + 2, MARGIN, ELO)
        board = chess.Board()
        for _ in range(4):                       # four random plies so repeated pairings differ
            board.push(rng.choice(list(board.legal_moves)))
        t = time.time()
        while not board.is_game_over(claim_draw=True) and board.ply() < MAXP:
            board.push((w if board.turn == chess.WHITE else b).choose(board))
        res = board.result(claim_draw=True)
        adjudicated = res == "*"
        if adjudicated:                          # ply limit: decide on material, else draw
            md = cf.material_diff(board)
            res = "1-0" if md >= 3 else "0-1" if md <= -3 else "1/2-1/2"
        yield (ws, bs, {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[res], board.ply(), int(adjudicated),
               round(time.time() - t, 2))


def fit_elo(pairs, names, anchor="random", iters=2000):
    """Approximate maximum-likelihood Elo ratings from fractional results (anchor fixed at 0).

    A small pull towards 0 keeps ratings finite for a player that never loses.
    """
    idx = {n: i for i, n in enumerate(names)}
    r, n = np.zeros(len(names)), np.zeros(len(names))
    for _, row in pairs.iterrows():
        n[idx[row.white]] += 1
        n[idx[row.black]] += 1
    for _ in range(iters):
        g = np.zeros_like(r)
        for _, row in pairs.iterrows():
            i, j = idx[row.white], idx[row.black]
            e = 1.0 / (1.0 + 10 ** ((r[j] - r[i]) / 400.0))
            g[i] += row.score - e
            g[j] -= row.score - e
        r += 150.0 * g / np.maximum(n, 1) - 0.02 * r
        r -= r[idx[anchor]]
    return dict(zip(names, r))


t0 = time.time()
if args.mode == "tournament":
    jobs, jid = [], 0
    for a, b in itertools.permutations(PLAYERS, 2):          # both colours
        for g in range(args.games):
            jobs.append((jid, a, b, 1000 + jid))
            jid += 1
    res = sc.parallelize(jobs, max(cores * 4, 1)).mapPartitions(play_partition).collect()
    wall = round(time.time() - t0, 1)
    df = pd.DataFrame(res, columns=["white", "black", "score", "plies", "adjudicated", "seconds"])
    df.to_csv(os.path.join(RESULTS, f"endsem_tournament_games{args.tag}.csv"), index=False)
    rows = []
    for p in PLAYERS:
        as_w, as_b = df[df.white == p], df[df.black == p]
        pts = as_w.score.sum() + (1 - as_b.score).sum()
        n = len(as_w) + len(as_b)
        rows.append({"player": p, "games": n, "points": pts, "score_pct": round(100 * pts / n, 1)})
    table = pd.DataFrame(rows)
    elo = fit_elo(df, PLAYERS, anchor="random" if "random" in PLAYERS else PLAYERS[0])
    table["elo_vs_random"] = table.player.map(lambda p: round(elo[p]))
    table = table.sort_values("score_pct", ascending=False)
    table.to_csv(os.path.join(RESULTS, f"endsem_tournament_table{args.tag}.csv"), index=False)
    print(table.to_string(index=False))
    summary = {"mode": "tournament", "players": PLAYERS, "games": len(df), "wall_seconds": wall,
               "task_seconds_total": round(df.seconds.sum(), 1), "adjudicated_pct": round(100 * df.adjudicated.mean(), 1),
               "avg_plies": round(df.plies.mean(), 1), "master": sc.master, "cores": cores,
               "model": os.path.basename(MODEL), "margin": MARGIN, "search": "mate-aware"}
else:
    from pyspark.sql import functions as F
    pos = (spark.read.parquet(args.positions).filter("is_test = 1 and fen is not null")
           .select("fen", "move_uci", "ply"))
    total = pos.count()
    rows = pos.sample(False, min(1.0, 3.0 * args.n_positions / total), 5).limit(args.n_positions).collect()
    data = [(r.fen, r.move_uci) for r in rows]

    def agree_partition(items):
        import chess

        import endsem_bot as eb
        players = {s: eb.make_player(s, MODEL, 1, 0.0, ELO) for s in PLAYERS if s != "random"}
        for fen, human in items:
            board = chess.Board(fen)
            n = board.legal_moves.count()
            out = {"random": (1.0 / n, min(3, n) / n)}                 # exact expectation for a random mover
            for s, p in players.items():
                t = time.time()
                top = [m.uci() for m in p.top_k(board, 3)]
                out[s] = (float(top[0] == human), float(human in top), time.time() - t)
            yield out

    res = sc.parallelize(data, max(cores * 4, 1)).mapPartitions(agree_partition).collect()
    wall = round(time.time() - t0, 1)
    out_rows = []
    for s in PLAYERS:
        v = np.array([r[s] for r in res])
        out_rows.append({"player": s, "positions": len(res), "top1_agreement": round(v[:, 0].mean(), 4),
                         "top3_agreement": round(v[:, 1].mean(), 4),
                         "sec_per_position": round(v[:, 2].mean(), 3) if v.shape[1] > 2 else None})
    table = pd.DataFrame(out_rows)
    table.to_csv(os.path.join(RESULTS, f"endsem_agreement{args.tag}.csv"), index=False)
    print(table.to_string(index=False))
    summary = {"mode": "agreement", "positions": len(res), "wall_seconds": wall, "master": sc.master, "cores": cores,
               "model": os.path.basename(MODEL), "search": "mate-aware"}
print(json.dumps(summary, indent=2))
json.dump(summary, open(os.path.join(RESULTS, f"endsem_{args.mode}_summary{args.tag}.json"), "w"), indent=2)
spark.stop()
