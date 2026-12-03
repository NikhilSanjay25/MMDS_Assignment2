# MMDS Assignment 2 - Scalable analytics with Spark on Lichess games

Dataset: Lichess Open Database, Jan + Feb 2014 (1,389,994 rated games), https://database.lichess.org

Everything runs on **Linux or WSL2** (Windows itself is not needed: Spark Structured Streaming's
checkpoints need Hadoop native libraries that Windows lacks). No sudo is required.

## Setup (once)

```bash
bash scripts/setup_linux.sh     # downloads JDK 17, Kafka 3.9, uv, Spark-Kafka jars and the two
                                # Lichess dumps into vendor/ and data/raw/, builds a Python 3.11 venv
                                # with PySpark 3.5.3 and the game CSV, all under ~/mmds
source ~/mmds/env.sh
```

`src/parse_pgn.py` turns the PGN dumps into one CSV (merged, de-duplicated on game id):
`python src/parse_pgn.py data/raw/*2014-01.pgn.zst data/raw/*2014-02.pgn.zst data/lichess_games.csv`
(setup does this automatically when the CSV is missing).

## Run

```bash
bash scripts/run_all.sh                 # every part, logs in results/logs/ (~25 min)
bash scripts/run_all.sh b c d           # or individual steps
```

| Step | Script | What it does |
|---|---|---|
| `b` | `part_b_rdd.py` | Part B, RDDs: map / filter / flatMap / reduceByKey |
| `c` | `part_c_dataframe.py` | Part C, DataFrames + Spark SQL |
| `d` | `part_d_pipeline.py` | Part D, timed Input -> RDD -> DataFrame -> Output workflow |
| `dstream` | `part_e_streaming.py` | Part E, classic Spark Streaming (DStream) over a socket feed |
| `ss` | `part_e_structured_streaming.py` | Part E, Structured Streaming over the same socket feed |
| `kafka-replay` | `stream_producer.py replay` + `part_e_kafka_streaming.py` | Kafka topic with 200k replayed games; event-time windows, watermark, sampling, Bloom filter |
| `kafka-live` | `stream_producer.py live` + `part_e_kafka_streaming.py` | Kafka topic fed by games finishing **live on lichess.org** (public API) |
| `cluster` | `part_f_cluster_benchmark.py` | Spark Standalone cluster (master + 8 workers), scaling 1 -> 8 executors |
| `figures` | `make_figures.py` | `figures/*.pdf` for the report |

Helpers: `scripts/kafka.sh start|stop` (single-node KRaft broker on `localhost:9092`),
`scripts/cluster.sh start N|stop` (master UI on http://localhost:8080).
`LIVE_SECONDS=300 bash scripts/run_all.sh kafka-live` shortens the live run.

Report: `report/report.tex` (compile with `pdflatex report.tex`; figures are read from `../figures`).

`tools/winutils_shim.cs` is only for running Parts B-D natively on Windows
(build with `csc.exe -out:hadoop/bin/winutils.exe tools/winutils_shim.cs`).

## End-semester project: a low-Elo chess bot with Spark MLlib

Extends the same data into a machine-learning project.
It uses six months of Lichess games (4.86M games), replays the low-rated ones into 7.65M labelled
positions with Spark, tunes and compares five MLlib models, and drives an alpha-beta chess bot
with the best exported evaluator.

```bash
bash scripts/endsem_run.sh                          # every step (~2 h), logs in results/logs/
bash scripts/endsem_run.sh train tournament         # or individual steps
python src/endsem_bot.py play --depth 2 --color white     # play against the bot (after `source ~/mmds/env.sh`)
python src/endsem_web.py                                  # or play in the browser at http://localhost:8000
                                                          # (?moves=e2e4,e7e5&select=g1 opens a position; figures/web_ui.png,
                                                          #  used by the slides and the report, is a headless-Chrome screenshot of one)
```

| Step | Script | What it does |
|---|---|---|
| `data` | `scripts/fetch_more_months.sh` | downloads Jan-Jun 2014 and merges them into `~/mmds/data/lichess_games_large.csv` |
| `features` | `src/endsem_features.py` | games -> 7.65M labelled positions (python-chess in `mapPartitions`), Parquet |
| `train` | `src/endsem_train.py` | Spark ML pipeline, `CrossValidator`, LR / NB / MLP / RF / GBT vs baselines; exports `models/eval_*.json` |
| `tournament` | `src/endsem_tournament.py tournament` | round-robin of random / material / learned-eval bots, one Spark task per game |
| `agreement` | `src/endsem_tournament.py agreement` | how often the bot picks the move a real 800-1500 player chose |
| `scaling` | `src/endsem_scaling.py` | feature extraction and tournament time vs cores; LR training time vs rows |
| `figures` | `src/make_figures.py` | figures for the report and slides |

`src/chess_features.py` (board -> features) is shared by training and the bot, so they cannot disagree.
`scripts/py.sh script.py` runs any script of `src/` inside the Linux environment. WSL2 needs about 7 GB of
RAM for the 6 GB Spark heap (`MMDS_DRIVER_MEMORY`); each heavy model trains in its own process so an
out-of-memory failure cannot take the others down.

### Report and slides

```bash
bash scripts/final_rerun.sh      # re-run training, tournament, agreement and scaling, then rebuild report and slides
bash scripts/refresh_docs.sh     # only rebuild figures, report/numbers.tex, the slides and report/report.pdf from results/
```

* `report/report.tex` is the IEEE two-column report. Its results come from `report/numbers.tex`, which
  `scripts/build_report_numbers.py` writes from `results/`, so nothing is typed by hand.
* `MMDS_EndSem_Team4_Presentation.pptx` is built by `scripts/build_endsem_deck.py` from `results/` and the Assignment 2
  slides (1 to 23) of `MMDS_Assignment2_Spark_Presentation.pptx`. Edits made by hand in PowerPoint are lost when it is rebuilt.
* `scripts/endsem_results.py` checks that the fixed sentences in both still agree with the numbers.
* `src/test_endsem_bot.py` tests the search (mate in one, mate threats, alpha-beta against plain minimax).

`scripts/update_deck.py` made the earlier combined deck and is no longer needed.
