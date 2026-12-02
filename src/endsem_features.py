"""End-semester project, step 1: games -> labelled board positions (Spark, parallel replay).

Keeps low-rated games that ended normally (mate / resignation / draw agreement, no flag fall),
replays each game with python-chess inside mapPartitions, samples every STRIDE-th position after
the opening, and writes one row per position to Parquet:
    game_id, ply, label (1 = white won), is_test (hash of game id, so a game never straddles the
    train/test split), board (768-dim sparse), numeric (11-dim dense), move_uci + fen (test rows only).

Usage: python endsem_features.py [--max-elo 1500] [--start-ply 8] [--stride 4] [--limit-games N]
"""
import argparse
import json
import os
import time
import zlib

from pyspark.ml.linalg import Vectors, VectorUDT
from pyspark.sql import functions as F
from pyspark.sql import types as T

import chess_features as cf
from common import RESULTS, ROOT, get_spark

BASE = os.path.join(os.environ.get("MMDS_HOME", ROOT), "data")
SRC = os.environ.get("MMDS_DATA_LARGE", os.path.join(BASE, "lichess_games_large.csv"))
OUT = os.environ.get("MMDS_POSITIONS", os.path.join(BASE, "endsem_positions.parquet"))

ap = argparse.ArgumentParser()
ap.add_argument("--max-elo", type=int, default=1500)
ap.add_argument("--min-elo", type=int, default=800)
ap.add_argument("--start-ply", type=int, default=8)
ap.add_argument("--stride", type=int, default=4)
ap.add_argument("--limit-games", type=int, default=0, help="0 = all games (use a small number to test)")
ap.add_argument("--summary-out", default="", help="also write the summary JSON here")
ap.add_argument("--src", default=SRC)
ap.add_argument("--out", default=OUT)
args = ap.parse_args()

spark = get_spark("Endsem-Features", spark__sql__files__maxPartitionBytes=str(32 * 1024 * 1024))
spark.sparkContext.addPyFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chess_features.py"))
t0 = time.time()

raw = spark.read.csv(args.src, header=True, quote='"', escape='"')
n_raw = raw.count()
games = (raw.select("game_id", "result", "termination", "moves",
                    F.col("white_elo").cast("int").alias("white_elo"),
                    F.col("black_elo").cast("int").alias("black_elo"),
                    F.col("num_moves").cast("int").alias("num_moves"))
         .filter(F.col("termination") == "Normal")
         .filter(F.col("result").isin("1-0", "0-1"))
         .filter(F.col("white_elo").between(args.min_elo, args.max_elo)
                 & F.col("black_elo").between(args.min_elo, args.max_elo))
         .filter(F.col("num_moves") >= args.start_ply + args.stride)
         .dropDuplicates(["game_id"]))
if args.limit_games:
    games = games.limit(args.limit_games)
games = games.select("game_id", "result", "white_elo", "black_elo", "moves").repartition(48)
START, STRIDE = args.start_ply, args.stride


def expand(rows):
    for game_id, result, welo, belo, moves in rows:
        label = 1 if result == "1-0" else 0
        is_test = 1 if zlib.crc32(game_id.encode()) % 5 == 0 else 0
        for ply, board, nxt in cf.sample_positions(moves, START, STRIDE):
            idx = cf.board_indices(board)
            yield (game_id, ply, label, is_test,
                   Vectors.sparse(cf.N_BOARD, idx, [1.0] * len(idx)),
                   Vectors.dense(cf.numeric_features(board, welo, belo, ply)),
                   nxt if is_test else None, board.fen() if is_test else None)


schema = T.StructType([
    T.StructField("game_id", T.StringType()), T.StructField("ply", T.IntegerType()),
    T.StructField("label", T.IntegerType()), T.StructField("is_test", T.IntegerType()),
    T.StructField("board", VectorUDT()), T.StructField("numeric", VectorUDT()),
    T.StructField("move_uci", T.StringType()), T.StructField("fen", T.StringType())])
positions = spark.createDataFrame(games.rdd.mapPartitions(expand), schema)
positions.write.mode("overwrite").parquet(args.out)

out = spark.read.parquet(args.out)
stats = out.agg(F.count("*").alias("positions"), F.countDistinct("game_id").alias("games"),
                F.avg("label").alias("white_win_rate"), F.avg("is_test").alias("test_fraction")).collect()[0]
summary = {"source_csv": os.path.basename(args.src), "raw_games": n_raw,
           "filters": {"termination": "Normal", "result": "decisive", "elo_range": [args.min_elo, args.max_elo]},
           "start_ply": START, "stride": STRIDE, "partitions": out.rdd.getNumPartitions(),
           "games_used": stats["games"], "positions": stats["positions"],
           "white_win_rate": round(stats["white_win_rate"], 4),
           "test_fraction": round(stats["test_fraction"], 4),
           "seconds": round(time.time() - t0, 1), "master": spark.sparkContext.master,
           "default_parallelism": spark.sparkContext.defaultParallelism}
print(json.dumps(summary, indent=2))
if args.summary_out or not args.limit_games:
    with open(args.summary_out or os.path.join(RESULTS, "endsem_features_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
spark.stop()
