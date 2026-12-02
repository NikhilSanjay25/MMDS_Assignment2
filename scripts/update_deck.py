"""Add the end-semester (Spark MLlib low-Elo chess bot) slides to the presentation and update the
abstract, introduction, dataset, results, challenges, conclusion and reference slides.

Usage: python scripts/update_deck.py [input.pptx] [output.pptx]
Run it once on the committed deck: it appends slides, so running it again on its own output duplicates them.
Numbers are read from results/*.csv|json so the slides always match the files.
"""
import copy
import json
import os
import sys

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "MMDS_Assignment2_Spark_Presentation.pptx")
DST = sys.argv[2] if len(sys.argv) > 2 else SRC
RES, FIG = os.path.join(ROOT, "results"), os.path.join(ROOT, "figures", "png")

prs = Presentation(SRC)
N_ORIG = len(prs.slides)
LAYOUT = prs.slide_layouts.get_by_name("Title and Content")
REF = prs.slides[10]                     # slide with title, text, code box and table: our style reference
FLOW = prs.slides[15]                    # slide with boxes and arrows
SLDNUM = next(sh for sh in REF.shapes if sh.name.startswith("Slide Number"))._element
TBLPR = next(sh for sh in REF.shapes if sh.shape_type == 19)._element.graphic.graphicData.tbl.tblPr
CONNECTOR = next(sh for sh in FLOW.shapes if sh.name == "Connector 9")._element
FONT, CODE_FONT = "Times New Roman", "Courier New"
BLACK = RGBColor(0, 0, 0)


def csv(name):
    return pd.read_csv(os.path.join(RES, name))


def js(name):
    return json.load(open(os.path.join(RES, name)))


# ---------------------------------------------------------------------------- helpers
def next_id(slide):
    return max(int(e.get("id")) for e in slide.shapes._spTree.iter() if e.tag.endswith("}cNvPr")) + 1


def new_slide(title):
    s = prs.slides.add_slide(LAYOUT)
    for ph in list(s.placeholders):
        if ph.placeholder_format.type != 1 and "Title" not in ph.name:   # keep only the title
            ph._element.getparent().remove(ph._element)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Emu(341197), Emu(348665), Emu(11436823), Emu(421441)
    t.text_frame.text = title
    p = t.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.runs[0].font.name = "Georgia"
    num = copy.deepcopy(SLDNUM)
    num.nvSpPr.cNvPr.set("id", str(next_id(s)))
    s.shapes._spTree.append(num)
    return s


def tb(s, l, t, w, h, paras, size=18, align=PP_ALIGN.LEFT, after=8, bold_lead=True):
    """Text box. A paragraph 'Lead. rest' gets its lead (up to the first '. ') in bold."""
    box = s.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(after)
        lead, rest = (None, para)
        if bold_lead and para.startswith("**"):
            lead, rest = para[2:].split("**", 1)
        for txt, bold in ((lead, True), (rest, False)):
            if txt:
                r = p.add_run()
                r.text = txt
                r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), bold, BLACK
    return box


def code(s, l, t, w, h, fname, lines, size=12):
    box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0x1E, 0x1E, 0x1E)
    box.line.color.rgb = RGBColor(0x59, 0x59, 0x59)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.12)
    tf.margin_top = tf.margin_bottom = Inches(0.06)
    for i, (txt, sz, col) in enumerate([(fname, 11, "9A9A9A")] + [(ln, size, "D4D4D4") for ln in lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = txt
        r.font.name, r.font.size, r.font.color.rgb = CODE_FONT, Pt(sz), RGBColor.from_string(col)
    return box


def table(s, l, t, col_w, rows, size=14, row_h=0.34, bold_first_col=False):
    gf = s.shapes.add_table(len(rows), len(col_w), Inches(l), Inches(t), Inches(sum(col_w)), Inches(row_h * len(rows)))
    tbl = gf._element.graphic.graphicData.tbl
    tbl.remove(tbl.tblPr)
    tbl.insert(0, copy.deepcopy(TBLPR))
    for j, w in enumerate(col_w):
        gf.table.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        gf.table.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = gf.table.cell(i, j)
            c.margin_left = c.margin_right = Emu(76200)
            c.margin_top = c.margin_bottom = Emu(45720)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = c.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = str(val)
            r.font.name, r.font.size, r.font.color.rgb = FONT, Pt(size), BLACK
            r.font.bold = i == 0 or (bold_first_col and j == 0)
    return gf


def node(s, l, t, w, h, title, lines):
    box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0xF2, 0xF2, 0xF2)
    box.line.color.rgb = RGBColor(0xB8, 0x11, 0x4F)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, (txt, sz, b) in enumerate([(title, 16, True)] + [(x, 13, False) for x in lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = txt
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(sz), b, BLACK
    return box


def arrow(s, l, t, w):
    el = copy.deepcopy(CONNECTOR)
    el.nvCxnSpPr.cNvPr.set("id", str(next_id(s)))
    s.shapes._spTree.append(el)
    sh = s.shapes[-1]
    sh.left, sh.top, sh.width = Inches(l), Inches(t), Inches(w)


def pic(s, name, l, t, w):
    return s.shapes.add_picture(os.path.join(FIG, name + ".png"), Inches(l), Inches(t), width=Inches(w))


def set_text(para, text, size=None):
    """Replace a paragraph's text, keeping the formatting of its first run."""
    runs = para.runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    if size:
        runs[0].font.size = Pt(size)


def add_para_like(tf, text, size=None):
    new = copy.deepcopy(tf.paragraphs[-1]._p)
    tf._txBody.append(new)
    p = tf.paragraphs[-1]
    set_text(p, text, size)
    return p


def add_para_lead(tf, lead, rest, size):
    """Copy the last paragraph (bold lead-in run + normal run) and fill both runs."""
    new = copy.deepcopy(tf.paragraphs[-1]._p)
    tf._txBody.append(new)
    p = tf.paragraphs[-1]
    p.runs[0].text, p.runs[1].text = lead, rest
    for r in p.runs:
        r.font.size = Pt(size)


def body_box(slide):
    return next(sh for sh in slide.shapes if sh.shape_type == 17)


# ---------------------------------------------------------------------------- data
cmp_ = csv("endsem_model_comparison.csv").set_index("model")
phase = csv("endsem_accuracy_by_phase.csv").set_index("phase")
tour = csv("endsem_tournament_table.csv")
tgames = csv("endsem_tournament_games.csv")
agree = csv("endsem_agreement.csv").set_index("player")
sc_cores = csv("endsem_scaling_cores.csv")
sc_rows = csv("endsem_scaling_rows.csv")
feat, tsum = js("endsem_features_summary.json"), js("endsem_tournament_summary.json")
tr = js("endsem_train_summary.json")


def pct(x):                      # round half up, e.g. 17.55 -> 17.6
    return f"{100 * x + 1e-9:.1f}%"


def r3(x):                       # round half up, as in the report tables
    return f"{x + 1e-9:.3f}"


# ---------------------------------------------------------------------------- new slides
new = []

# 1. problem and pipeline overview
s = new_slide("End-Semester Project: A Low-Elo Chess Bot")
tb(s, 0.8, 1.15, 11.7, 1.9, [
    "**Problem. **Given a chess position and the two players' ratings, predict the probability that White wins. "
    "Then use this learned evaluation with a shallow search to build a bot that plays like an amateur.",
    "**Why Spark. **Engines play far above humans, so a weaker, human-like bot is more useful for beginners. "
    f"Training needs millions of positions, replaying {feat['games_used']:,} games, and tuning and comparing five "
    "models, which is large-scale work."], size=18)
w, g, x0, y0 = 2.0, 0.42, 0.65, 3.35
boxes = [("6 months of games", ["Jan to Jun 2014", f"{feat['raw_games']:,} games"]),
         ("Spark replay", ["python-chess inside", "mapPartitions"]),
         ("Labelled positions", [f"{feat['positions']:,}", "768 + 11 features"]),
         ("MLlib pipeline", ["5 models, tuned by", "cross-validation"]),
         ("Alpha-beta bot", ["learned evaluator,", "depth 1 to 3"])]
for i, (ttl, ls) in enumerate(boxes):
    node(s, x0 + i * (w + g), y0, w, 1.55, ttl, ls)
    if i < len(boxes) - 1:
        arrow(s, x0 + i * (w + g) + w, y0 + 0.775, g)
tb(s, 0.8, 5.3, 11.7, 1.3, [
    "**Objectives. **Build the dataset with Spark, engineer features, tune and compare MLlib models, "
    "deploy the best one as a bot, evaluate the bot, and measure scalability."], size=17)
new.append(s)

# 2. literature survey
s = new_slide("Literature Survey")
table(s, 0.6, 1.2, [3.3, 4.3, 4.7], [
    ["Paper", "Method", "Finding"],
    ["Maia: McIlroy-Young et al., KDD 2020", "Deep networks predict the human move, one per rating band, trained on Lichess games",
     "Match human moves better than strong engines do (about half of the moves)"],
    ["Giraffe: Lai, arXiv 2015", "Neural-network evaluation trained by temporal-difference learning, plus search",
     "A learned evaluation reached roughly International Master strength (as reported)"],
    ["Samuel, IBM J. R&D, 1959", "Learned evaluation polynomial with minimax search for checkers",
     "A program can learn a useful evaluation and eventually beat its author"],
    ["Knuth and Moore, Artificial Intelligence, 1975", "Alpha-beta pruning of game trees",
     "Same result as minimax with far fewer positions examined"],
    ["MLlib: Meng et al., JMLR 2016", "Distributed ML library with a Pipelines API",
     "Scalable training and tuning of standard models"]], size=13, row_h=0.62)
tb(s, 0.8, 5.5, 11.7, 1.2, [
    "**Our choice. **The opposite end of the design space from Maia and Giraffe: simple models that MLlib "
    "trains at scale on a laptop, compared with each other and with baselines, plugged into a search cheap "
    "enough to run in plain Python."], size=17)
new.append(s)

# 3. data collection and preprocessing
s = new_slide("Data Collection and Preprocessing")
table(s, 0.6, 1.2, [4.6, 7.7], [
    ["Step", "Result"],
    ["Acquire six monthly dumps (Jan to Jun 2014)", f"{feat['raw_games']:,} games, 1.96 GB CSV, no duplicate ids"],
    ["Filter: ended normally, decisive result, both players rated 800 to 1500", f"{feat['games_used']:,} games"],
    ["Replay each game with python-chess (Spark mapPartitions), keep every 4th position from half-move 8",
     f"{feat['positions']:,} positions in {feat['seconds']:.0f} s on 24 cores"],
    ["Features", "768 piece-square flags + 11 numbers: ratings, difference, ply, material, side to move, check, castling"],
    ["Label", f"White won ({100 * feat['white_win_rate']:.2f}% of positions)"],
    ["Split by game (hash of game id)", f"train {tr['positions_train_total']:,}, test {tr['positions_test_total']:,} positions"]],
    size=14, row_h=0.56)
tb(s, 0.8, 5.6, 11.7, 1.3, [
    "Games lost on the clock are dropped because the position did not cause the result, and draws (3.2%) are "
    "dropped to keep a two-class label. Splitting by game, not by position, stops near-identical positions of one "
    "game from leaking into the test set."], size=17)
new.append(s)

# 3b. pipeline + tuning
s = new_slide("Spark ML Pipeline and Parameter Tuning")
code(s, 0.7, 1.15, 11.9, 1.85, "endsem_train.py", [
    "pipe = Pipeline(stages=[StandardScaler(inputCol=\"numeric\", outputCol=\"num_scaled\"),",
    "                        VectorAssembler(inputCols=[\"board\", \"num_scaled\"], outputCol=\"features\"),",
    "                        LogisticRegression(maxIter=100)])",
    "grid = ParamGridBuilder().addGrid(lr.regParam, [0, 1e-5, 1e-4, 1e-3]).addGrid(lr.elasticNetParam, [0, .5]).build()",
    "cv = CrossValidator(estimator=pipe, estimatorParamMaps=grid, evaluator=auc, numFolds=3).fit(cv_df)"], size=11)
table(s, 0.7, 3.15, [3.1, 4.9, 3.9], [
    ["Algorithm", "Grid searched", "Best"],
    ["Logistic regression", "regParam x elasticNet (8 settings)", "regParam 0.001, elasticNet 0.5"],
    ["Naive Bayes (Bernoulli)", "smoothing 0.1 to 2", "0.1"],
    ["Multilayer perceptron", "hidden layers [32], [64], [128, 32]", "one layer of 32"],
    ["Random forest", "20 or 40 trees, depth 6 or 10", "40 trees, depth 10"],
    ["Gradient-boosted trees", "depth 3 or 5, 20 iterations", "depth 5"]], size=13, row_h=0.36)
tb(s, 0.8, 5.45, 11.7, 1.3, [
    "Cross-validation used 100,000 to 150,000 rows. Final fits used 3.0M rows for logistic regression and Naive "
    "Bayes but 300,000 for the MLP and trees: an MLP fit on 1M rows ran out of the 6 GB Spark heap and "
    "crashed the JVM, so each heavy model now runs in its own process."], size=16)
new.append(s)

# 4. model comparison
s = new_slide("Model Comparison on Held-Out Games")
order = ["Baseline: always predict majority", "Baseline: rating difference only", "Baseline: material balance only",
         "Baseline: rating diff + material + side to move", "Logistic Regression", "Multilayer Perceptron",
         "Gradient-Boosted Trees", "Random Forest", "Naive Bayes (Bernoulli)"]
short = {"Baseline: always predict majority": "baseline: majority", "Baseline: rating difference only": "baseline: rating diff.",
         "Baseline: material balance only": "baseline: material only",
         "Baseline: rating diff + material + side to move": "baseline: 3 numbers"}
rows = [["Model", "Test AUC", "Accuracy"]]
for m in order:
    rows.append([short.get(m, m), r3(cmp_.loc[m, "test_auc"]), r3(cmp_.loc[m, "test_accuracy"])])
table(s, 0.6, 1.2, [3.0, 1.1, 1.2], rows, size=13, row_h=0.33)
pic(s, "endsem_models", 6.3, 1.2, 6.5)
lr250 = sc_rows.iloc[0].test_auc
tb(s, 0.8, 4.7, 11.8, 2.2, [
    "Logistic regression, the MLP and gradient-boosted trees all reach AUC 0.81 and about 72% accuracy. Three numbers "
    "(rating difference, material, side to move) already give 0.80, so the 768 piece-square features add only +0.01 AUC.",
    f"Naive Bayes is at chance (0.513): it sees only the board and ignores material and ratings. Trained on only "
    f"{int(sc_rows.iloc[0].train_rows):,} rows, logistic regression already reaches {lr250:.4f}, so at matched data "
    "size the non-linear models do not beat it."], size=16)
new.append(s)

# 5. phase accuracy and data size
s = new_slide("Where the Signal Is: Game Phase and Data Size")
pic(s, "endsem_phase", 0.6, 1.2, 4.9)
table(s, 6.0, 1.25, [2.6, 1.9, 1.9], [["Training rows", "Fit time (s)", "Test AUC"]] +
      [[f"{int(r.train_rows):,}", f"{r.lr_fit_seconds:.1f}", f"{r.test_auc:.4f}"] for r in sc_rows.itertuples()],
      size=14, row_h=0.4)
tb(s, 6.0, 3.4, 6.5, 0.6, ["Logistic regression, 24 cores"], size=13, bold_lead=False)
tb(s, 0.8, 4.3, 11.8, 2.5, [
    f"**Phase. **Accuracy rises from {100 * phase.loc['opening (ply 8-19)', 'accuracy']:.1f}% in the opening to "
    f"{100 * phase.loc['endgame (60+)', 'accuracy']:.1f}% in the endgame, because outcomes are decided later in the game.",
    "**Data size. **Eight times more rows cost only 2.2 times the training time, and AUC barely moves "
    f"({sc_rows.iloc[0].test_auc:.4f} to {sc_rows.iloc[-1].test_auc:.4f}). The limit is the features and the noisy "
    "labels (a 1200-rated player can throw away any position), not the amount of data."], size=17)
new.append(s)

# 6. model -> bot
s = new_slide("From Model to Bot: Learned Evaluation and Alpha-Beta Search")
tb(s, 0.8, 1.15, 11.7, 2.6, [
    "**Export. **Training happens in Spark and inference in NumPy: the logistic regression (779 weights) and the MLP "
    "are exported to JSON and reproduce Spark's predictions to 2e-16. A Spark call per position would be far too slow.",
    "**Search. **Negamax with alpha-beta pruning to depth 1 to 3 half-moves, captures first. A leaf is valued by "
    "P(side to move wins) from the learned model, with both ratings set to 1200.",
    "**Weak on purpose. **Depth is one dial; the other is a margin of 0.02: the bot picks at random among moves "
    "within 0.02 of the best. There is no quiescence search, so it has a horizon effect like a human."], size=16, after=6)
code(s, 0.7, 3.85, 11.9, 2.85, "endsem_bot.py (simplified)", [
    "def _negamax(self, board, depth, alpha, beta):",
    "    if depth == 0:",
    "        p = self.ev.p_white(board)                 # learned model, P(White wins)",
    "        return p if board.turn == chess.WHITE else 1.0 - p",
    "    for m in sorted(board.legal_moves, key=board.is_capture, reverse=True):",
    "        board.push(m)",
    "        v = -self._negamax(board, depth - 1, -beta, -alpha)",
    "        board.pop()",
    "        alpha = max(alpha, v)",
    "        if alpha >= beta:                          # alpha-beta cut-off",
    "            break",
    "    return alpha"], size=12)
new.append(s)

# 7. tournament
s = new_slide("Bot Evaluation: Round-Robin Tournament")
pic(s, "endsem_tournament", 0.6, 1.2, 5.3)
names = ["random", "material:1", "material:2", "ml:1", "ml:2", "ml:3"]
lab = {"random": "rand", "material:1": "m1", "material:2": "m2", "ml:1": "ml1", "ml:2": "ml2", "ml:3": "ml3"}
hh = [[""] + [lab[n] for n in names]]
for a in names:
    row = [lab[a]]
    for b in names:
        if a == b:
            row.append("-")
        else:
            x = tgames[(tgames.white == a) & (tgames.black == b)].score.sum() + (1 - tgames[(tgames.white == b) & (tgames.black == a)].score).sum()
            n = len(tgames[(tgames.white == a) & (tgames.black == b)]) + len(tgames[(tgames.white == b) & (tgames.black == a)])
            row.append(f"{100 * x / n:.0f}")
    hh.append(row)
table(s, 6.4, 1.25, [0.75] + [0.82] * 6, hh, size=12, row_h=0.36)
tb(s, 6.4, 3.85, 6.2, 0.5, ["Score (%) of the row player against the column player. m = material only, ml = learned evaluation."],
   size=11, bold_lead=False, after=0)
tb(s, 0.8, 4.45, 11.8, 2.4, [
    f"{tsum['games']} games, one Spark task per game: {tsum['wall_seconds']:.0f} s on 24 cores for {tsum['task_seconds_total']:,.0f} s of game time. "
    "Games start with four random half-moves; unfinished games after 160 half-moves are decided by material.",
    "**Depth dominates strength: **each extra half-move wins at least 95% of games. At equal depth the learned "
    "evaluation and plain material split the games (49% and 52% with 40 games each, standard error about 8 points).",
    f"{tsum['adjudicated_pct']:.0f}% of games hit the move limit, so the tournament mostly measures winning material, not mating."],
   size=15, after=6)
new.append(s)

# 8. agreement with human moves
s = new_slide("Bot Evaluation: Does It Choose the Human Move?")
pic(s, "endsem_agreement", 0.6, 1.2, 5.6)
pl = {"random": "random legal move", "material:1": "material, depth 1", "material:2": "material, depth 2",
      "ml:1": "learned, depth 1", "ml:2": "learned, depth 2"}
table(s, 6.6, 1.3, [2.7, 1.5, 1.5], [["Player", "Top-1", "Top-3"]] +
      [[pl[p], pct(agree.loc[p, 'top1_agreement']), pct(agree.loc[p, 'top3_agreement'])] for p in pl],
      size=13, row_h=0.38)
tb(s, 0.8, 4.4, 11.8, 2.5, [
    f"For {int(agree.positions.iloc[0]):,} held-out positions from games never used in training, we ask whether the bot "
    "picks the move the real 800 to 1500-rated player played (top-1) or has it among its three best (top-3).",
    f"At depth 2 the learned evaluation matches the human move {100 * agree.loc['ml:2', 'top1_agreement']:.1f}% of the time "
    f"(material only: {100 * agree.loc['material:2', 'top1_agreement']:.1f}%) and has it in its top three "
    f"{100 * agree.loc['ml:2', 'top3_agreement']:.1f}% ({100 * agree.loc['material:2', 'top3_agreement']:.1f}%); the 7-point top-3 gain "
    "is far outside the sampling error of about 1 point.",
    "So the learned model makes the bot more human-like rather than much stronger, which is the aim for a low-Elo bot. "
    "A deep network such as Maia matches about half of human moves."], size=15, after=6)
new.append(s)

# 9. scalability
s = new_slide("Scalability of the ML Pipeline")
pic(s, "endsem_scaling", 0.5, 1.15, 6.6)
table(s, 7.3, 1.25, [0.8, 1.45, 0.9, 1.35, 0.9], [["Cores", "Features (s)", "x", "Tournament (s)", "x"]] +
      [[int(r.cores), f"{r.features_seconds:.1f}", f"{r.features_speedup:.2f}", f"{r.tournament_seconds:.1f}", f"{r.tournament_speedup:.2f}"]
       for r in sc_cores.itertuples()], size=12, row_h=0.38)
fast = feat["positions"] / feat["seconds"]
small = sc_cores.iloc[-1].features_positions / sc_cores.iloc[-1].features_seconds
tb(s, 0.8, 4.35, 11.8, 2.55, [
    f"Both parallel jobs speed up {sc_cores.iloc[-1].tournament_speedup:.1f} to {sc_cores.iloc[-1].features_speedup:.1f} times on 24 logical cores. A fixed cost "
    "(Spark start-up, scanning the CSV, scheduling) and fewer physical than logical cores limit the gain; the full-size run "
    f"reached {fast:,.0f} positions per second against {small:,.0f} for the small job.",
    "Partitioning: games are repartitioned into 48 partitions before the replay, and the tournament uses four tasks per "
    "core, because game lengths vary a lot and one long game would otherwise leave cores idle.",
    "Memory, not time, limits local mode: an MLP fit on 1M rows exhausted the 6 GB heap. A cluster with more memory would lift this."],
   size=15, after=6)
new.append(s)

# 10. how to run
s = new_slide("Running the End-Semester Pipeline")
code(s, 0.7, 1.2, 11.9, 2.45, "Linux / WSL2 (see README)", [
    "bash scripts/setup_linux.sh && source ~/mmds/env.sh      # one-time: Java, Python, PySpark",
    "bash scripts/endsem_run.sh data         # download 6 months, merge into one 4.86M-game CSV",
    "bash scripts/endsem_run.sh features     # Spark: replay games into 7.65M labelled positions",
    "bash scripts/endsem_run.sh train        # MLlib: tune and compare 5 models, export the evaluator",
    "bash scripts/endsem_run.sh tournament agreement scaling figures",
    "",
    "python src/endsem_bot.py play --depth 2 --color white     # play against the bot"], size=13)
tb(s, 0.8, 4.0, 11.8, 2.2, [
    "Every result in these slides is read from the files in results/ (CSV and JSON), and each step logs to results/logs/.",
    "The Spark UI at http://localhost:4040 shows the jobs, stages and tasks while a step runs."], size=17)
new.append(s)

# move the new slides in front of "Results and Observations" (original slide 24)
lst = prs.slides._sldIdLst
ids = list(lst)
added = ids[N_ORIG:]
anchor = ids[23]
for el in added:
    lst.remove(el)
    anchor.addprevious(el)

# ---------------------------------------------------------------------------- update existing slides
S = {i + 1: sl for i, sl in enumerate(prs.slides)}          # position after reordering
orig = lambda n: prs.slides[n - 1] if n <= 23 else prs.slides[n - 1 + len(new)]   # original numbering

# title slide
for sh in orig(1).shapes:
    if sh.name == "Rectangle 9":
        ps = sh.text_frame.paragraphs
        set_text(ps[1], "Mining of Massive Datasets (23CSE355), Assignment 2 and End-Semester Project")
        set_text(ps[2], "Spark analysis of Lichess games and a Spark MLlib low-Elo chess bot")

# abstract
tf = body_box(orig(2)).text_frame
set_text(tf.paragraphs[0], "We built a scalable data processing pipeline in Apache Spark (PySpark 3.5.3) over 1,389,994 rated chess games "
         "from the Lichess open database (31 December 2013 to 28 February 2014; 93.3 million moves, 36,666 players), with RDDs, DataFrames, "
         "Spark SQL, DStreams, Structured Streaming and Kafka (including a live lichess.org feed), and a scaling test on a Spark Standalone cluster.", 17)
set_text(tf.paragraphs[1], "Results: white scores about 52.5%, the underdog win rate falls from 44% to 10% as the rating gap grows, and draws become "
         "more than twice as common between the 1000 and 2200 bands. The RDD job ran 3.7 times faster on eight executors than on one.", 17)
set_text(tf.paragraphs[2], f"End-semester project: the data grows to {feat['raw_games'] / 1e6:.2f} million games and {feat['positions'] / 1e6:.2f} million labelled "
         "positions. Five Spark MLlib models are tuned and compared with baselines. The best reach test AUC 0.81, but three numbers (rating "
         "difference, material, side to move) already reach 0.80.", 17)
add_para_like(tf, "The best evaluator drives an alpha-beta chess bot. Search depth dominates its strength; the learned evaluation is no "
              "stronger than counting material, but it picks the human move more often (32.0% against 29.7% top-1 at depth 2).", 17)

# introduction
tf = body_box(orig(3)).text_frame
set_text(tf.paragraphs[0], "Assignment 1 asked us to look at a large dataset through the course concepts: how it would be stored, whether MapReduce style "
         "processing would suit it, and how it behaves as a stream. In Assignment 2 we actually run that processing in Apache Spark.", 17)
set_text(tf.paragraphs[1], "Our data is the Lichess open database of rated chess games. One game is only a few hundred bytes, but there are "
         "1,389,994 of them in Jan and Feb 2014 (4.86 million for Jan to Jun), and the questions are counts, averages and group-bys: "
         "work that Spark splits across partitions.", 17)
set_text(tf.paragraphs[2], "We set up PySpark on Linux (WSL2), used RDDs, DataFrames and Spark SQL, chained them into one pipeline, streamed games "
         "through DStreams, Structured Streaming and Kafka, and measured scaling on a small cluster.", 17)
add_para_like(tf, "The end-semester project builds on this: a prediction problem, a literature survey, a 7.65M-position dataset, "
              "Spark MLlib model comparison, a chess bot on the best model, and scalability measurements.", 17)

# dataset table: add the six-month dataset
gf = next(sh for sh in orig(4).shapes if sh.shape_type == 19)
tbl = gf._element.graphic.graphicData.tbl
last = tbl.tr_lst[-1]
extra = [("End-semester data", f"Jan to Jun 2014: {feat['raw_games']:,} games (1.96 GB CSV); {feat['games_used']:,} low-rated, normally "
          f"finished games; {feat['positions']:,} labelled positions")]
for a, b in extra:
    row = copy.deepcopy(last)
    tbl.append(row)
    cells = tbl.tr_lst[-1].tc_lst
    for c, txt in zip(cells, (a, b)):
        c.txBody.p_lst[0].r_lst[0].t.text = txt
        for extra_r in c.txBody.p_lst[0].r_lst[1:]:
            extra_r.getparent().remove(extra_r)

# results
tf = body_box(orig(24)).text_frame
for p in tf.paragraphs:
    for r in p.runs:
        r.font.size = Pt(16)
    p.space_after = Pt(6)
add_para_like(tf, "MLlib: five models were tuned and compared. Logistic regression, the MLP and gradient-boosted trees reach AUC 0.81 "
              "(72% accuracy); three numbers already reach 0.80, and Naive Bayes is at chance. Size-matched, the linear model is not beaten.", 16)
add_para_like(tf, "Bot: search depth dominates strength; the learned evaluation is no stronger than material counting but matches the human "
              "move more often (32.0% against 29.7% top-1, 54.4% against 47.4% top-3).", 16)

# challenges
tf = body_box(orig(25)).text_frame
for p in tf.paragraphs:
    for r in p.runs:
        r.font.size = Pt(16)
    p.space_after = Pt(8)
add_para_lead(tf, "6. Memory limits in local mode. ", "An MLP fit on 1M rows exhausted the 6 GB heap and crashed the JVM, taking the other "
              "models with it. Each heavy model now runs in its own process on a 300,000-row sample.", 16)
add_para_lead(tf, "7. Python-side inference. ", "A Spark call per position is far too slow inside a search, so the trained models are exported "
              "to JSON and evaluated in NumPy, matching Spark to 2e-16.", 16)

# conclusion
tf = body_box(orig(26)).text_frame
ps = tf.paragraphs
set_text(ps[1], "We built and ran a full Spark pipeline over 1.39 million chess games: RDDs, DataFrames and SQL, a timed workflow, DStreams, "
         "Structured Streaming and Kafka (including a live feed), and a cluster scaling test. For the end-semester project we grew the data to "
         "4.86M games and 7.65M positions, tuned and compared five MLlib models, and built an alpha-beta bot on the best one. Material and ratings "
         "carry most of the signal (AUC 0.81 against 0.80 for three numbers); depth, not the evaluation, drives strength; but the learned "
         "evaluation does choose human moves more often.", 16)
set_text(ps[3], "Calibrate the bot against rated humans on Lichess to get a real Elo; add quiescence search and richer features.", 16)
set_text(ps[4], "Train the MLP and trees on the full 3M rows on a cluster with more memory; compare with a Maia-style deep network.", 16)
set_text(ps[5], "Run the cluster on several machines with the data on HDFS or S3, and add more months as Parquet partitioned by month.", 16)
for i in (0, 2):
    for r in ps[i].runs:
        r.font.size = Pt(19)

# references
tf = body_box(orig(27)).text_frame
for p in tf.paragraphs:
    for r in p.runs:
        r.font.size = Pt(13)
    p.space_after = Pt(4)
for t in ['[9] R. McIlroy-Young, S. Sen, J. Kleinberg and A. Anderson, "Aligning Superhuman AI with Human Behavior: Chess as a Model System," KDD, 2020.',
          '[10] M. Lai, "Giraffe: Using Deep Reinforcement Learning to Play Chess," arXiv:1509.01549, 2015.',
          '[11] A. L. Samuel, "Some Studies in Machine Learning Using the Game of Checkers," IBM J. Research and Development 3(3), 1959.',
          '[12] D. E. Knuth and R. W. Moore, "An Analysis of Alpha-Beta Pruning," Artificial Intelligence 6(4), 1975.',
          '[13] X. Meng et al., "MLlib: Machine Learning in Apache Spark," JMLR 17(34), 2016.',
          "[14] python-chess library. https://python-chess.readthedocs.io"]:
    add_para_like(tf, t, 13)

prs.save(DST)
print(f"saved {DST}: {len(prs.slides)} slides ({len(new)} new)")
