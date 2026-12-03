"""Build the end-semester presentation (about 39 slides, in the order of the earlier combined deck) from results/ and the slides of the Assignment 2 deck.

    python scripts/build_endsem_deck.py            -> MMDS_EndSem_Team4_Presentation.pptx

The Assignment 2 deck is only read (template and the Assignment 2 slides 1 to 23), so the script
can be run again after every re-run of the jobs.  Needs python-pptx and figures/png (python src/make_figures.py).
"""
import copy
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

import endsem_results as R
from endsem_results import pct, rnd

ROOT = R.ROOT
FIG = os.path.join(ROOT, "figures", "png")
prs = Presentation(os.path.join(ROOT, "MMDS_Assignment2_Spark_Presentation.pptx"))
DST = os.path.join(ROOT, "MMDS_EndSem_Team4_Presentation.pptx")
OLD = {i + 1: el for i, el in enumerate(prs.slides._sldIdLst)}        # slide number in the Assignment 2 deck -> id element
SLIDE = {i + 1: s for i, s in enumerate(prs.slides)}
LAYOUT = prs.slide_layouts.get_by_name("Title and Content")
SLDNUM = copy.deepcopy(next(sh for sh in SLIDE[11].shapes if sh.name.startswith("Slide Number"))._element)
TBLPR = copy.deepcopy(next(sh for sh in SLIDE[11].shapes if sh.shape_type == 19)._element.graphic.graphicData.tbl.tblPr)
CONNECTOR = copy.deepcopy(next(sh for sh in SLIDE[16].shapes if sh.name == "Connector 9")._element)
FONT, CODE_FONT = "Times New Roman", "Courier New"
BLACK = RGBColor(0, 0, 0)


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



order = []                                    # slide id elements in their final order


def add(title, notes):
    s = new_slide(title)
    s.notes_slide.notes_text_frame.text = notes
    order.append(prs.slides._sldIdLst[-1])
    return s


def keep(n, notes=None):
    if notes:
        SLIDE[n].notes_slide.notes_text_frame.text = notes
    order.append(OLD[n])
    return SLIDE[n]


def box(slide, name):
    return next(sh for sh in slide.shapes if sh.name == name).text_frame.paragraphs


def retext(para, old, new):
    """Replace `old` by `new` inside a paragraph; fails loudly if the slide no longer contains it."""
    assert old in para.text, (old, para.text)
    set_text(para, para.text.replace(old, new))


m, f = R.models, R.feat
# ---- 1 title --------------------------------------------------------------------------------------------------
s = keep(1, "Good morning. We are Team 4: Siddhartha, Nikhil and Andrew. Our end-semester project uses Apache Spark and MLlib on millions of "
            "chess games from Lichess to learn how amateurs win, and turns the model into a chess bot that plays like an amateur. "
            "In Assignment 2 we showed the Spark basics on the same source. Today we show what we built on top of it.")
ps = next(sh for sh in s.shapes if sh.name == "Rectangle 9").text_frame.paragraphs
set_text(ps[0], "Learning to Play Like an Amateur: Large-Scale Chess Analytics and a Low-Elo Bot with Spark MLlib")
set_text(ps[1], "Mining of Massive Datasets (23CSE355), End-Semester Project")
set_text(ps[2], "4.86 million games, 7.65 million positions, 5 MLlib models, live Kafka stream")
for sh in s.shapes:
    if sh.has_text_frame:
        for p in sh.text_frame.paragraphs:
            if "[Team No]" in p.text:
                set_text(p, "Team No: 4")
            elif "[Advisor Name]" in p.text:
                set_text(p, "Project Advisor: Dr. Niharika Panda")
tbl = next(sh for sh in s.shapes if sh.shape_type == 19).table
for i, (reg, name) in enumerate([("BL.EN.U4CSE23246", "Ravva Siddhartha"), ("BL.EN.U4CSE23239", "Nikhil Sanjay"),
                                 ("BL.EN.U4CSE23269", "Andrew Tom Mathew")], 1):
    set_text(tbl.cell(i, 1).text_frame.paragraphs[0], reg)
    set_text(tbl.cell(i, 2).text_frame.paragraphs[0], name)

# ---- abstract
s = keep(2, "Here is the whole project in one slide. First part: 1.39 million real chess games processed with every part of Spark, from RDDs to a live Kafka stream, and a scaling test on a small "
            "cluster. Second part, the new one: machine learning. We replay amateur games into 7.65 million positions, train five MLlib models and put the best linear one into a chess bot.")
ps = box(s, "TextBox 4")
set_text(ps[2], f"End-semester project: the data grows to {f['raw_games'] / 1e6:.2f} million games and {f['positions'] / 1e6:.2f} million labelled positions. Five Spark MLlib models are tuned and "
         f"compared with baselines. The best reach test AUC {rnd(m.loc[R.LR, 'test_auc'], 2)}, but three numbers (rating difference, material, side to move) already reach {rnd(m.loc[R.BASE3, 'test_auc'], 2)}.")
set_text(ps[3], f"The logistic regression drives an alpha-beta chess bot that can be played in a browser. Search depth dominates its strength; the learned evaluation is {R.verdict()}, but it picks the human move more often "
         f"({pct(R.agree.loc['ml:2', 'top1_agreement'])} against {pct(R.agree.loc['material:2', 'top1_agreement'])} top-1 at depth 2).")

# ---- FROM ---------------------------------------------------------------------------------------------
s = add("Introduction: From Assignment 2 to the End-Semester Project",
        "This is what was listed as future scope in Assignment 2 and what we did about it. Structured Streaming could not run on Windows then, now it runs on "
        "Linux and matches the DStream results in every batch. We went from local mode to a Standalone cluster, but it is eight workers on one "
        "laptop, not several machines, and we say that openly. And we moved from descriptive analytics to machine learning.")
table(s, 0.6, 1.25, [3.7, 4.0, 4.6], [
    ["Topic", "Shown in Assignment 2", "New in this project"],
    ["Data", "1.39M games (2 months)", f"{f['raw_games'] / 1e6:.2f}M games (6 months), {f['positions'] / 1e6:.2f}M positions"],
    ["Structured Streaming", "Written, could not run on Windows", "Runs on Linux, same numbers as DStreams in all 20 batches"],
    ["Stream source", "Local socket", "Kafka with back-pressure, event time and watermark; live lichess.org feed"],
    ["Stream mining", "Counts and windows", "Reservoir sample and Bloom filter inside the stream"],
    ["Cluster", "local[*] only", "Standalone cluster: 1 master + 8 workers (one host)"],
    ["Machine learning", "None (future scope)", "5 tuned MLlib models, 4 baselines, a deployed chess bot"]], size=15, row_h=0.56, bold_first_col=True)
tb(s, 0.8, 5.6, 11.8, 1.1, [
    "**Carried over. **RDD, DataFrame and SQL analytics from Assignment 2 guided the modelling: the rating gap predicts upsets "
    "(44% at under 100 points, 10% above 400) and 57% of bullet games end on the clock."], size=17)

# ---- Assignment 2 part: kept slides, with the timings of the last run ------------------------------------------------------
keep(4, "Here is the dataset in one table. The raw files are PGN, which is a multi-line text format, so we first converted them to a CSV with one row per game and 16 columns. The analytics part uses two months, "
        "1,389,994 games from 36,666 players. The machine learning part uses six months, 4.86 million games, shown in the last row.")
# ---- ARCH ---------------------------------------------------------------------------------------------------------
s = keep(5, "The driver holds the SparkSession, turns our code into a DAG, cuts it into stages at shuffles and sends one task per partition to the executors. "
            "The cluster manager only allocates resources. Transformations are lazy, actions start a job. Machine learning ran in local mode, where the driver and executors are threads of one "
            "JVM. For the scaling test we used a Standalone master with eight worker JVMs. MLlib uses the same model: each iteration computes gradients per partition and aggregates them.")
set_text(next(sh for sh in s.shapes if sh.name == "Rectangle 9").text_frame.paragraphs[0], "Storage: CSV and Parquet (local disk here; HDFS or S3 on a cluster)")
set_text(next(sh for sh in s.shapes if sh.name == "TextBox 20").text_frame.paragraphs[0],
         "Machine learning ran in local mode: driver and executors are threads of one JVM. For the scaling test we started a Standalone cluster, "
         "a master and eight worker JVMs, and ran the same code on it.")

s = keep(6, "On the left is our setup: PySpark 3.5.3 with Java 17 and Kafka on Ubuntu under WSL2, with 6 GB for the driver. We used two laptops: the Kafka and cluster experiments ran on one with 20 logical cores, "
            "everything else on one with 24. We never compare times between them. On the right is how a Spark application runs: transformations are lazy, an action starts a job, the job is cut into stages at shuffles, "
            "and each stage runs one task per partition.")
ps = box(s, "TextBox 4")
retext(ps[2], "local[*] on 20 logical cores", "local[*] on 24 logical cores (Kafka and cluster: 20)")
for n in range(7, 15):
    keep(n)
keep(15, "This is the trend analysis. The daily count is fairly flat, between about 19 and 26 thousand games a day, with a slow rise into February. The hourly chart is much more interesting. Activity is highest around "
         "6 pm UTC and lowest around 4 am. A platform could use this to plan server capacity.")
st = R.part_d["stage_seconds"]
t_count, t_parse, t_conv, t_mat, t_an = (st[x] for x in ("1_input_count", "2_rdd_processing", "3a_rdd_to_dataframe", "3b_dataframe_materialise", "4_analytics"))
s = keep(16, f"This is the workflow: input, RDD processing, DataFrame processing and the analytical output. The slow steps are the ones that touch Python objects: parsing takes {t_parse:.1f} seconds and turning the RDD into a cached "
             f"DataFrame another {t_conv + t_mat:.1f} seconds. Once the data is a cached DataFrame, the final aggregation over 1.39 million rows takes only {t_an:.1f} seconds, because it runs in the JVM with Catalyst.")
set_text(box(s, "TextBox 4")[0], "part_d_pipeline.py chains the two APIs: input, RDD, DataFrame, output. We timed every stage on the same laptop.")
retext(box(s, "Rectangle 5")[3], "4.8 s", f"{t_count:.1f} s")
retext(box(s, "Rectangle 6")[3], "6.4 s", f"{t_parse:.1f} s")
retext(box(s, "Rectangle 7")[3], "4.5 s + 7.2 s", f"{t_conv:.1f} s + {t_mat:.1f} s")
retext(box(s, "Rectangle 8")[3], "3.4 s", f"{t_an:.1f} s")
keep(17)
# Slide 18 of the Assignment 2 deck (raw DStream console log) is left out: slide 19 shows the same batches as a table, and
# leaving it out keeps the deck at 39 slides now that the precision / recall slide is included.
keep(19)
# ---- STREAM (kept slides) -------------------------------------------------------------------------------------------------------------------
keep(20, "A socket loses data if Spark is not listening, so we put Kafka in the middle. The producer pushes 200,000 games much faster than Spark is allowed to read, and Kafka holds the backlog. Spark takes at most 10,000 records per batch. On the right, "
         "Spark counts games per hour of the games' own time, not arrival time, and the two-hour watermark lets it forget old windows.")
keep(21, "Two ideas from the streams chapter of the course. The reservoir sample keeps a random 1 percent with fixed memory and estimates the termination mix to within a point. The Bloom filter answers whether a player was seen before. "
         "It can give false positives but never false negatives. At this load it made no error.")
keep(22, "This is a real stream. The producer asks Lichess which games are on its TV channels and sends each game to Kafka when it ends. Spark runs exactly the same job as for the replay, with one-minute windows. TV shows strong players and fast games, so the numbers "
         "do not represent all of Lichess. The point is that the pipeline handles live data.")
# ---- 18 cluster ------------------------------------------------------------------------------------------------------------------------------------------
keep(23, "One master and eight worker processes, each its own JVM with two cores. The RDD job does Python work per row and scales well. The DataFrame job is already fast on one executor because it runs in the JVM with Catalyst, so beyond four executors the fixed costs "
         "dominate: Amdahl's law. All workers are on one laptop, so we cannot measure the network.")

# ---- PROBLEM --------------------------------------------------------------------------------------------------
s = add("End-Semester Project: Problem, Motivation and Objectives",
        "The problem: given a chess position and the two ratings, what is the probability that White wins? If we can predict that, we can use it to "
        "choose moves. Normal engines are far too strong for beginners, so we learn from amateurs. The data does not contain positions, only moves, "
        "so we must replay hundreds of thousands of games. That is why this needs Spark. The boxes show the pipeline from left to right.")
tb(s, 0.8, 1.1, 11.8, 1.9, [
    "**Problem. **Given a chess position and the two players' ratings, predict the probability that White wins. Then use this learned "
    "evaluation with a shallow search to build a bot that plays like an amateur.",
    f"**Motivation. **Engines are far stronger than people, so they are poor practice partners for beginners. Learning from amateurs means "
    f"replaying {f['games_used']:,} games into millions of positions and tuning several models: a big-data task."], size=18)
w, g, x0, y0 = 2.0, 0.42, 0.65, 3.2
boxes = [("Lichess dumps", ["Jan to Jun 2014", f"{f['raw_games']:,} games"]), ("Spark replay", ["python-chess inside", "mapPartitions"]),
         ("Positions", [f"{f['positions']:,}", "768 + 11 features"]), ("Spark MLlib", ["5 models, tuned by", "cross-validation"]),
         ("Chess bot", ["learned evaluation,", "alpha-beta search"])]
for i, (ttl, ls) in enumerate(boxes):
    node(s, x0 + i * (w + g), y0, w, 1.4, ttl, ls)
    if i < len(boxes) - 1:
        arrow(s, x0 + i * (w + g) + w, y0 + 0.7, g)
tb(s, 0.8, 4.9, 11.8, 1.9, [
    "**Objectives. **(1) Build a large labelled dataset with Spark. (2) Engineer features and an ML pipeline. (3) Tune and compare MLlib models "
    "against baselines. (4) Deploy the best one in a bot. (5) Evaluate the bot by tournament and by agreement with human moves. "
    "(6) Process the data as a stream, including a live source. (7) Measure scalability."], size=17)

# ---- LIT -------------------------------------------------------------------------------------------------
s = add("Literature Survey",
        "Maia is the closest work: one deep network per rating band that predicts the human move, with about 46 to 52 percent accuracy. Giraffe learned "
        "its evaluation mostly from self-play. Samuel did this for checkers in 1959. Knuth and Moore explain alpha-beta pruning, which our bot uses. "
        "The gap we take: simple models that MLlib trains at scale on a laptop, compared honestly with baselines.")
table(s, 0.6, 1.2, [3.3, 4.4, 4.6], [
    ["Paper", "Method", "Finding"],
    ["Maia: McIlroy-Young et al., KDD 2020", "Deep networks predict the human move, one per rating band, trained on Lichess games",
     "Match about 46 to 52% of human moves, more than engines built for strength"],
    ["Giraffe: Lai, arXiv 2015", "Neural evaluation trained by temporal-difference learning, mostly self-play",
     "A learned evaluation reached about International Master level"],
    ["Samuel, IBM J. R&D, 1959", "Learned evaluation polynomial with minimax search for checkers", "A program can learn a useful evaluation from experience"],
    ["Knuth and Moore, Artificial Intelligence, 1975", "Alpha-beta pruning of game trees", "Same result as minimax with far fewer positions examined"],
    ["MLlib: Meng et al., JMLR 2016", "Distributed ML library with a Pipelines API", "Scalable training and tuning of standard models"]], size=14, row_h=0.62)
tb(s, 0.8, 5.5, 11.8, 1.2, [
    "**Gap. **Maia and Giraffe need deep networks and heavy compute. We test how far simple, scalable MLlib models go on a laptop, "
    "and which part of the system the result really depends on."], size=17)

# ---- DATA -----------------------------------------------------------------------------------------------------------
s = add("Data Collection and Preprocessing",
        "We downloaded six monthly dumps. PGN is multi-line, so we parse it into one CSV row per game. The filters keep normally finished, decisive games between "
        "players rated 800 to 1500. Missing ratings fail the filter and are dropped. Then Spark replays each game in mapPartitions and keeps every fourth "
        "position. Very important: we split by game, not by position. Positions of one game are almost identical and share the label, so a "
        "position split would leak.")
table(s, 0.6, 1.2, [4.9, 7.4], [
    ["Step", "Result"],
    ["Acquire six monthly dumps (Jan to Jun 2014), parse PGN to CSV", f"{f['raw_games']:,} games, 1.96 GB, no duplicate ids"],
    ["Clean: cast types, drop missing ratings, bad results, duplicates", "0.33% of rows removed in the two-month table"],
    ["Filter: ended normally, decisive, both players rated 800 to 1500, at least 12 half-moves", f"{f['games_used']:,} games"],
    ["Replay with python-chess in mapPartitions, keep every 4th position", f"{f['positions']:,} positions in {f['seconds']:.0f} s on 24 cores, stored as Parquet"],
    ["Label", f"1 if White won ({100 * f['white_win_rate']:.2f}% of positions, nearly balanced)"],
    ["Split by game (hash of the game id)", f"train {R.train['positions_train_total']:,}, test {R.train['positions_test_total']:,} positions"]],
    size=15, row_h=0.56)
tb(s, 0.8, 5.55, 11.8, 1.3, [
    "Games lost on the clock are dropped because the position did not cause the result, and draws (3.2%) to keep a two-class label. "
    "Splitting by game stops near-identical positions of one game from leaking into the test set."], size=17)

# ---- 6 features ----------------------------------------------------------------------------------------------------------
s = add("Feature Engineering in Spark",
        "Each position becomes 779 features. 768 are binary: is this piece on this square. At most 32 of them are non-zero, so we store a sparse vector. Eleven are numbers: "
        "ratings, material, move number, side to move, check and castling rights. mapPartitions is the right choice because every game is independent, so there is "
        "no shuffle during the replay. The same Python module is used by the bot, so training and playing always see the same features.")
table(s, 0.6, 1.2, [1.7, 0.95, 3.6], [
    ["Group", "Count", "Content"], ["Board", "768", "6 pieces x 2 colours x 64 squares, binary, sparse"],
    ["Ratings", "3", "White, Black, difference"], ["Material", "1", "White minus Black, in pawns"], ["Time", "1", "Half-move number"],
    ["State", "2", "Side to move, in check"], ["Castling", "4", "King and queen side per colour"]], size=14, row_h=0.46)
code(s, 7.1, 1.2, 5.6, 2.95, "endsem_features.py (simplified)", [
    "def expand(rows):     # one partition of games",
    "    for gid, result, welo, belo, moves in rows:",
    "        for ply, board, nxt in \\",
    "                sample_positions(moves, 8, 4):",
    "            yield (gid, ply, label, is_test,",
    "                   Vectors.sparse(768, idx, ones),",
    "                   Vectors.dense(numeric), ...)",
    "",
    "positions = spark.createDataFrame(",
    "    games.repartition(48)",
    "         .rdd.mapPartitions(expand), schema)"], size=12)
tb(s, 0.8, 4.95, 11.8, 1.9, [
    "**Why mapPartitions. **Games are independent, so the replay needs no shuffle, and each Python worker handles a whole partition.",
    "**Why 48 partitions. **Games differ a lot in length. Two partitions per core keep one slow partition from leaving cores idle.",
    "**One module for both. **Training and the bot import the same feature code, so they cannot disagree."], size=17, after=6)

# ---- PIPE ---------------------------------------------------------------------------------------------------------------
s = add("Spark ML Pipeline and Parameter Tuning",
        "Every model is a Spark ML Pipeline: scale the numbers, assemble the vector, fit the classifier. The scaler sits inside the pipeline, so in cross-validation it never sees the "
        "validation fold. CrossValidator tries every grid point with three folds and area under the ROC curve. Why fewer rows for the MLP and the trees? A fit on one million rows ran out of "
        "the 6 gigabyte heap and crashed the JVM. The next slides show that this does not change the conclusion.")
code(s, 0.7, 1.15, 11.9, 1.6, "endsem_train.py", [
    "pipe = Pipeline(stages=[StandardScaler(inputCol=\"numeric\", outputCol=\"num_scaled\", withMean=True),",
    "                        VectorAssembler(inputCols=[\"board\", \"num_scaled\"], outputCol=\"features\"),",
    "                        LogisticRegression(maxIter=100)])",
    "grid = ParamGridBuilder().addGrid(lr.regParam, [0.0, 1e-5, 1e-4, 1e-3]).addGrid(lr.elasticNetParam, [0.0, 0.5]).build()",
    "cv = CrossValidator(estimator=pipe, estimatorParamMaps=grid, evaluator=auc_eval, numFolds=3).fit(cv_df)"], size=11)
import json
bp = {x: json.loads(m.loc[x, "best_params"]) for x in R.ML_MODELS}


def n_rows(x):
    return f"{m.loc[x, 'train_rows'] / 1e6:.1f}M"


table(s, 0.7, 3.1, [3.0, 4.3, 3.2, 1.4], [
    ["Algorithm", "Grid searched", "Best", "Final rows"],
    ["Logistic regression", "regParam x elasticNet (8 settings)", f"{bp[R.LR]['regParam']:g}, {bp[R.LR]['elasticNetParam']:g}", n_rows(R.LR)],
    ["Multilayer perceptron", "hidden layers [32], [64], [128, 32]", str(bp[R.MLP]["layers"][1:-1]), n_rows(R.MLP)],
    ["Gradient-boosted trees", "depth 3 or 5, 20 iterations", f"depth {bp[R.GBT]['maxDepth']}", n_rows(R.GBT)],
    ["Random forest", "20 or 40 trees, depth 6 or 10", f"{bp[R.RF]['numTrees']} trees, depth {bp[R.RF]['maxDepth']}", n_rows(R.RF)],
    ["Naive Bayes (Bernoulli)", "smoothing 0.1, 0.5, 1, 2", f"{bp[R.NB]['smoothing']:g}", n_rows(R.NB)]], size=14, row_h=0.37)
tb(s, 0.8, 5.5, 11.8, 1.3, [
    "Cross-validation used 100,000 to 150,000 rows per model, then the best setting was refitted. An MLP fit on 1M rows ran out of the 6 GB "
    "heap and crashed the JVM, so each heavy model now runs in its own process on 0.3M rows."], size=17)

# ---- 9 comparison ------------------------------------------------------------------------------------------------------------------
nb_txt = (f"**Naive Bayes **is weakest ({'AUC ' + rnd(m.loc[R.NB, 'test_auc'], 3) + ', ' if R.METRICS_NEW else ''}"
          f"{pct(m.loc[R.NB, 'test_accuracy'])} accuracy): it sees only the board and treats every piece-square as independent.")
s = add("Model Comparison on Held-Out Games",
        "All models are scored on the same one million positions from games they never saw. The grey bars are baselines, the blue ones MLlib models. Logistic regression, the neural network and the boosted trees are tied at "
        "about 0.81. The most important bar is the baseline with three numbers, at 0.80: who has more material and who is better rated explains most of it. Naive Bayes is the weakest because it assumes "
        "independent features. " + ("Its AUC must be computed from the probability, because Spark's raw prediction for Naive Bayes is not normalised." if R.METRICS_NEW else
        "We do not show an AUC for it: our run used Spark's raw prediction, which is not normalised for Naive Bayes, so that AUC is not valid. Accuracy and log-loss are not affected."))
short = {"Baseline: always predict majority": "baseline: majority", "Baseline: rating difference only": "baseline: rating diff.",
         "Baseline: material balance only": "baseline: material", R.BASE3: "baseline: 3 numbers"}
data = [["Model", "AUC", "Accuracy", "Log-loss"]]
for x in R.MODEL_ORDER:
    data.append([short.get(x, x), rnd(m.loc[x, "test_auc"], 3) if x != R.NB or R.METRICS_NEW else "n/a",
                 rnd(m.loc[x, "test_accuracy"], 3), rnd(m.loc[x, "test_logloss"], 3)])
table(s, 0.6, 1.15, [2.75, 0.85, 1.1, 1.1], data, size=13, row_h=0.34)
pic(s, "endsem_models", 6.6, 1.15, 6.3)
tb(s, 0.8, 4.75, 11.8, 2.1, [
    f"**The best models agree. **Logistic regression, the MLP and gradient-boosted trees all reach AUC 0.81 and about 72% accuracy "
    f"(majority class: {pct(m.loc[R.MODEL_ORDER[0], 'test_accuracy'])}).",
    f"**Three numbers do most of the work. **Rating difference, material and side to move already give {rnd(m.loc[R.BASE3, 'test_auc'], 3)}; "
    f"the full feature set adds only {rnd(m.loc[R.LR, 'test_auc'] - m.loc[R.BASE3, 'test_auc'], 3)}.", nb_txt], size=16, after=5)

# ---- 10 precision / recall / confusion (only with the new metrics) ------------------------------------------------------------------
if R.METRICS_NEW:
    b = m.loc[R.LR]
    tot = b.tp + b.fp + b.tn + b.fn
    s = add("Precision, Recall, F1 and Confusion Matrix",
            "A White win is the positive class. The classes are almost balanced, so accuracy is meaningful, but this table shows the errors by type. The confusion matrix is for logistic "
            f"regression, the model inside the bot: {pct(b.tp / tot)} true positives and {pct(b.tn / tot)} true negatives.")
    table(s, 0.7, 1.3, [3.3, 1.5, 1.5, 1.5], [["Model", "Precision", "Recall", "F1"]] +
          [[x, rnd(m.loc[x, "test_precision"], 3), rnd(m.loc[x, "test_recall"], 3), rnd(m.loc[x, "test_f1"], 3)] for x in R.ML_MODELS], size=15, row_h=0.45)
    table(s, 0.7, 4.5, [3.3, 3.2, 3.2], [["Logistic regression", "Predicted White", "Predicted Black"],
          ["White won", f"{int(b.tp):,} ({pct(b.tp / tot)})", f"{int(b.fn):,} ({pct(b.fn / tot)})"],
          ["Black won", f"{int(b.fp):,} ({pct(b.fp / tot)})", f"{int(b.tn):,} ({pct(b.tn / tot)})"]], size=15, row_h=0.45, bold_first_col=True)
    tb(s, 0.8, 6.05, 11.8, 0.8, [f"Positive class: White won. {int(tot):,} test positions from games never used in training."], size=16)

# ---- 11 phase + size -------------------------------------------------------------------------------------------------------------------
rw, ph = R.rows, R.phase
s = add("Where the Signal Is: Game Phase and Data Size",
        "Left: accuracy grows from the opening to the endgame, because early positions are balanced and amateurs still make big mistakes later. Right: with 250 thousand rows logistic regression is already at its "
        "final AUC. This answers the fairness question: at the same data size as the neural network and the trees, the linear model is just as good. The limit is the features and the noisy labels, not the amount of data.")
pic(s, "endsem_phase", 0.6, 1.2, 5.0)
table(s, 6.4, 1.35, [2.4, 1.8, 1.8], [["Training rows", "Fit time (s)", "Test AUC"]] +
      [[f"{int(r.train_rows):,}", f"{r.lr_fit_seconds:.1f}", f"{r.test_auc:.4f}"] for r in rw.itertuples()], size=15, row_h=0.42)
tb(s, 6.4, 3.6, 6.2, 0.5, ["Logistic regression, 24 cores"], size=14, bold_lead=False)
tb(s, 0.8, 4.55, 11.8, 2.3, [
    f"**Phase. **Accuracy rises from {pct(ph['opening (ply 8-19)'])} in the opening to {pct(ph['endgame (60+)'])} in the endgame: outcomes are decided later in the game.",
    f"**Data size. **Eight times more rows cost only {rw.lr_fit_seconds.iloc[-1] / rw.lr_fit_seconds.iloc[0]:.1f} times the training time, and the AUC barely moves "
    f"({rw.test_auc.iloc[0]:.4f} to {rw.test_auc.iloc[-1]:.4f}).",
    f"**Fair comparison. **With 250,000 rows logistic regression is level with the MLP ({rnd(m.loc[R.MLP, 'test_auc'], 3)}) and GBT ({rnd(m.loc[R.GBT, 'test_auc'], 3)}), which had 300,000."], size=17, after=6)

# ---- 12 bot -------------------------------------------------------------------------------------------------------------------------------
s = add("From Model to Bot: Alpha-Beta Search and a Web Interface",
        "A Spark job for every position would be far too slow inside a search, so we train in Spark and export the weights to JSON. NumPy reproduces Spark's probabilities to 2 times 10 to the minus 16. The bot looks one "
        "to three half-moves ahead. If a position is worth v to the opponent it is worth 1 minus v to us. Checkmate gets a score outside 0 to 1, so it always wins over a good position. "
        "On the right is the web interface we built to play it: click a piece, the green dots are its legal moves, the yellow squares are the bot's last move and the bar on the left is the model's "
        "probability that White wins. Live demo: python src/endsem_web.py, then open localhost:8000.")
tb(s, 0.6, 1.0, 6.6, 3.9, [
    "**Export. **Training happens in Spark, inference in NumPy: the logistic regression weights are exported to JSON and reproduce Spark's predictions to 2e-16.",
    "**Search. **Negamax with alpha-beta pruning, 1 to 3 half-moves deep, captures first. A leaf is worth P(side to move wins), with both ratings set to 1200.",
    "**Weak on purpose. **Depth is one dial; the other is a margin: the bot picks at random among moves within 0.02 of the best.",
    "**Play it. **src/endsem_web.py serves a board in the browser. Each move is one JSON request; the server replays the game and the bot answers "
    "in well under a second at depth 2. No Spark is needed to play."], size=15, after=6)
s.shapes.add_picture(os.path.join(ROOT, "figures", "web_ui.png"), Inches(7.45), Inches(1.0), width=Inches(5.3))
tb(s, 7.45, 4.38, 5.3, 0.45, ["Web interface: legal moves as dots, the bot's last move in yellow, the model's P(White wins) as the bar on the left."],
   size=11, bold_lead=False, after=0)
code(s, 0.6, 4.98, 12.15, 1.92, "endsem_bot.py (simplified)", [
    "def _negamax(self, board, depth, alpha, beta):",
    "    if not any(board.legal_moves):                  # checkmate: outside [0, 1], quicker mates score better",
    "        return -1.0 - 0.1 * depth if board.is_check() else 0.5",
    "    if depth == 0:                                  # leaf: learned model, P(side to move wins)",
    "        p = self.ev.p_white(board); return p if board.turn == chess.WHITE else 1.0 - p",
    "    for move in sorted(board.legal_moves, key=board.is_capture, reverse=True):",
    "        board.push(move); v = 1.0 - self._negamax(board, depth - 1, 1.0 - beta, 1.0 - alpha); board.pop()",
    "        alpha = max(alpha, v)",
    "        if alpha >= beta: break                     # alpha-beta cut-off",
    "    return alpha"], size=10)

# ---- 13 tournament ---------------------------------------------------------------------------------------------------------------------------
t = R.tsum
s = add("Bot Evaluation: Round-Robin Tournament",
        f"Spark plays the tournament, one game per task. {t['games']} games took {t['wall_seconds']:.0f} seconds of wall time. The table shows the score of the row player against the column player. One more half-move of "
        f"search beats a better evaluation every time. At equal depth, the learned evaluation is {R.verdict()}. With 40 games per pair the standard error is about 8 points, so small differences mean nothing. "
        + ("" if R.TOURNAMENT_NEW else "Say openly: these games were played before we corrected how the search scores checkmate. The fix is in the code and tested; the table still shows the earlier version."))
pic(s, "endsem_tournament", 0.6, 1.2, 5.3)
hh = [[""] + [R.SHORT[n] for n in R.PLAYERS]]
for a in R.PLAYERS:
    hh.append([R.SHORT[a]] + ["-" if a == b else f"{100 * R.head2head(a, b)[0] + 1e-9:.0f}" for b in R.PLAYERS])
table(s, 6.4, 1.25, [0.8] + [0.85] * 6, hh, size=14, row_h=0.38)
tb(s, 6.4, 4.0, 6.3, 0.5, ["Score (%) of the row player against the column player. m = material only, ml = learned evaluation, digit = depth."],
   size=12, bold_lead=False, after=0)
lines = [
    f"**Setup. **{t['games']} games, one Spark task each: {t['wall_seconds']:.0f} s on 24 cores for {t['task_seconds_total']:,.0f} s of game time. Games start with four random "
    f"half-moves; after 160 half-moves material decides ({t['adjudicated_pct']:.0f}% of games).",
    f"**Depth dominates. **Depth 2 scores {pct(R.ml2_ml1, 0)} against depth 1, and depth 3 scores {pct(R.ml3_ml2, 0)} against depth 2.",
    f"**Evaluation. **Learned against material at equal depth: {pct(R.ml1_m1, 0)} and {pct(R.ml2_m2, 0)} (standard error about {100 * R.SE_PAIR:.0f} points), so it is {R.verdict()}."]
if not R.TOURNAMENT_NEW:
    lines.append("**Note. **Played before we corrected how the search scores checkmate; the fix is in the code and tested.")
tb(s, 0.8, 4.65, 11.9, 2.3, lines, size=15, after=4)

# ---- 14 agreement ---------------------------------------------------------------------------------------------------------------------------------
a = R.agree
s = add("Bot Evaluation: Does It Choose the Human Move?",
        "Strength is not our goal, being human-like is. For three thousand positions from unseen games we check whether the bot plays what the real amateur played. At depth two the learned evaluation matches more often than material "
        "counting, and the gain in the top three is far larger than the sampling error. Maia gets about 46 to 52 percent, but it is a deep network trained only for this task.")
pic(s, "endsem_agreement", 0.6, 1.2, 5.6)
table(s, 6.8, 1.35, [3.0, 1.4, 1.4], [["Player", "Top-1", "Top-3"]] +
      [["random legal move" if p == "random" else R.LONG[p], pct(a.loc[p, "top1_agreement"]), pct(a.loc[p, "top3_agreement"])] for p in a.index], size=15, row_h=0.42)
lines = [
    f"**Test. **{R.N_AGREE:,} held-out positions: does the bot pick the move the real 800 to 1500-rated player chose (top-1), or have it among its three best (top-3)?",
    f"**Result. **At depth 2 the learned evaluation reaches {pct(a.loc['ml:2', 'top1_agreement'])} top-1 and {pct(a.loc['ml:2', 'top3_agreement'])} top-3, material only "
    f"{pct(a.loc['material:2', 'top1_agreement'])} and {pct(a.loc['material:2', 'top3_agreement'])}. The sampling error is about 1 point.",
    "**Meaning. **The learned model makes the bot more human-like, which is the aim for a low-Elo bot."]
if not R.AGREEMENT_NEW:
    lines.append("**Note. **Measured before the checkmate correction in the search.")
tb(s, 0.8, 4.6, 11.8, 2.3, lines, size=16, after=5)

# ---- MLSCALE ------------------------------------------------------------------------------------------------------------------------------------------
c = R.cores
_fast, _small = f["positions"] / f["seconds"], c.features_positions.iloc[-1] / c.features_seconds.iloc[-1]
s = add("Scalability of the ML Pipeline",
        "Here we vary the number of cores for feature extraction and for the tournament. Speed-up is good up to four cores and flattens after eight. Some cost is fixed: starting Spark and the Python workers, scanning the CSV. And logical cores are not full cores. A bigger job hides the "
        f"fixed cost: the full run handled about {_fast / 1000:.0f} thousand positions per second against {_small / 1000:.0f} thousand for the small one. The real limit in local mode was memory.")
pic(s, "endsem_scaling", 0.5, 1.15, 6.5)
table(s, 7.25, 1.25, [0.8, 1.45, 0.95, 1.5, 0.95], [["Cores", "Features (s)", "x", "Tourn. (s)", "x"]] +
      [[int(r.cores), f"{r.features_seconds:.1f}", f"{r.features_speedup:.2f}", f"{r.tournament_seconds:.1f}", f"{r.tournament_speedup:.2f}"] for r in c.itertuples()], size=14, row_h=0.4)
fast, small = f["positions"] / f["seconds"], c.features_positions.iloc[-1] / c.features_seconds.iloc[-1]
lo, hi = sorted([c.tournament_speedup.iloc[-1], c.features_speedup.iloc[-1]])
tb(s, 0.8, 4.35, 11.8, 2.5, [
    f"**Speed-up. **{lo:.1f} to {hi:.1f} times on {int(c.cores.iloc[-1])} logical cores. Fixed costs (Spark start-up, scanning the CSV, scheduling) limit it, as Amdahl's law predicts. "
    f"The full job hides them better: {fast:,.0f} positions per second against {small:,.0f}.",
    "**Partitioning. **48 partitions for the replay and four tasks per core for the tournament, so one long game does not leave cores idle.",
    "**Memory, not time, limits local mode. **An MLP fit on 1M rows exhausted the 6 GB heap. Executors on several machines would ease this."], size=16, after=6)

# ---- results overview
s = keep(35, "To sum up. The first rows are the analytics: white has a small edge, the clock decides bullet, and upsets follow the Elo model. Then the Spark lessons: Python code per row is the expensive part, all streaming engines give the same answer, "
             "and the Python-heavy job scales on the cluster. The last two rows are the machine learning: simple numbers carry most of the signal, and the learned evaluation makes the bot more human-like.")
ps = box(s, "TextBox 4")
set_text(ps[5], f"Python is the cost: parsing ({t_parse:.1f} s) and the RDD to DataFrame conversion ({t_conv + t_mat:.1f} s) take longer than the whole DataFrame analysis ({t_an:.1f} s).")
set_text(ps[7], f"MLlib: logistic regression, the MLP and gradient-boosted trees reach AUC 0.81 (72% accuracy); three numbers already reach {rnd(m.loc[R.BASE3, 'test_auc'], 2)}. "
         "At the same data size the linear model is not beaten. Naive Bayes is the weakest.")
set_text(ps[8], f"Bot: search depth dominates strength; the learned evaluation is {R.verdict()}, but matches the human move more often "
         f"({pct(a.loc['ml:2', 'top1_agreement'])} against {pct(a.loc['material:2', 'top1_agreement'])} top-1, {pct(a.loc['ml:2', 'top3_agreement'])} against {pct(a.loc['material:2', 'top3_agreement'])} top-3).")

# ---- CHAL ----------------------------------------------------------------------------------------------------------------------------------------------
s = add("Challenges and What We Learned",
        "These are the problems that taught us most. The two last ones are about checking results: a number that looks odd usually has a reason. Naive Bayes had 63 percent accuracy with an AUC of 0.51, which cannot both describe the same ranking. "
        f"And most tournament games ended at the move limit, which led us to the checkmate error in the search. After the fix only {t['adjudicated_pct']:.0f} percent of games reach the limit.")
table(s, 0.6, 1.2, [3.5, 8.8], [
    ["Challenge", "What we did"],
    ["PGN has no one-line records", "Wrote a streaming parser that turns compressed dumps into one CSV row per game"],
    ["Structured Streaming on Windows", "Needs Hadoop native libraries; moved the project to Linux (WSL2), where it runs unchanged"],
    ["Out of memory while training", "MLP on 1M rows crashed the JVM; each heavy model now runs in its own process on 0.3M rows"],
    ["Spark is too slow inside a search", "Export the trained model to JSON, evaluate in NumPy, check that it equals Spark to 2e-16"],
    ["Leakage between train and test", "Split by a hash of the game id, never by position"],
    ["Naive Bayes AUC contradicted its accuracy", "Spark's rawPrediction is not normalised for Naive Bayes; the evaluator now uses the probability"],
    ["Bot missed checkmates", "The search scored mates on the wrong scale at some depths; corrected and covered by tests"]], size=15, row_h=0.62, bold_first_col=True)

# ---- 21 conclusion --------------------------------------------------------------------------------------------------------------------------------------------------
s = add("Conclusion and Future Scope",
        "To conclude: Spark handled everything from raw files to a deployed model and a live stream. The honest result is that material and ratings carry most of the signal, a linear model is enough, search depth decides strength, and the learned "
        "evaluation makes the bot more human-like. The next steps are a real multi-machine cluster, richer features and playing against rated humans.")
tb(s, 0.8, 1.15, 11.8, 5.7, [
    "**Conclusion**",
    f"Spark turned {f['raw_games'] / 1e6:.2f}M games into {f['positions'] / 1e6:.2f}M labelled positions, tuned and compared five MLlib models, and evaluated a chess bot in parallel.",
    f"Material and ratings carry most of the signal: AUC {rnd(m.loc[R.LR, 'test_auc'], 2)} for the full model against {rnd(m.loc[R.BASE3, 'test_auc'], 2)} for three numbers. A linear model is as good as the non-linear ones.",
    f"Search depth decides strength. The learned evaluation makes the bot more human-like ({pct(a.loc['ml:2', 'top1_agreement'])} against {pct(a.loc['material:2', 'top1_agreement'])} top-1), "
    "and a web interface lets anyone play it.",
    "Three streaming engines gave identical results, and the same job processed games live from lichess.org.",
    "**Future scope**",
    "Run the cluster on several machines with the data on HDFS or S3, and train the MLP and the trees on all rows there.",
    "Score the live Kafka stream with the trained model.",
    "Add richer features (mobility, king safety, pawn structure) and a quiescence search; calibrate the bot against rated humans on Lichess."], size=17, after=8)

# ---- 22 references ----------------------------------------------------------------------------------------------------------------------------------------------------
s = add("References", "These are the papers and tools we used.")
tb(s, 0.8, 1.15, 11.8, 5.8, [
    "[1] Lichess.org Open Database, https://database.lichess.org (CC0); Lichess API, https://lichess.org/api",
    "[2] R. McIlroy-Young, S. Sen, J. Kleinberg, A. Anderson, \"Aligning Superhuman AI with Human Behavior: Chess as a Model System,\" KDD, 2020.",
    "[3] M. Lai, \"Giraffe: Using Deep Reinforcement Learning to Play Chess,\" arXiv:1509.01549, 2015.",
    "[4] A. L. Samuel, \"Some Studies in Machine Learning Using the Game of Checkers,\" IBM J. Res. Dev., 3(3), 1959.",
    "[5] D. E. Knuth, R. W. Moore, \"An Analysis of Alpha-Beta Pruning,\" Artificial Intelligence, 6(4), 1975.",
    "[6] X. Meng et al., \"MLlib: Machine Learning in Apache Spark,\" JMLR, 17(34), 2016.",
    "[7] M. Zaharia et al., \"Resilient Distributed Datasets,\" NSDI, 2012.",
    "[8] M. Armbrust et al., \"Spark SQL: Relational Data Processing in Spark,\" SIGMOD, 2015.",
    "[9] M. Armbrust et al., \"Structured Streaming: A Declarative API for Real-Time Applications in Apache Spark,\" SIGMOD, 2018.",
    "[10] M. Zaharia et al., \"Discretized Streams: Fault-Tolerant Streaming Computation at Scale,\" SOSP, 2013.",
    "[11] J. Kreps, N. Narkhede, J. Rao, \"Kafka: A Distributed Messaging System for Log Processing,\" NetDB, 2011.",
    "[12] J. Leskovec, A. Rajaraman, J. D. Ullman, Mining of Massive Datasets, 3rd ed., Cambridge University Press, 2020.",
    "[13] python-chess, https://python-chess.readthedocs.io; Apache Spark 3.5 documentation, https://spark.apache.org/docs/3.5.3/"], size=15, after=5)
keep(39, "Thank you for listening. We are happy to take questions, and we can show the code, the Spark UI, the result files or a game against the bot in the browser.")

# ---- keep only the chosen slides, in order ----------------------------------------------------------------------------------------------------------------------------------
lst = prs.slides._sldIdLst
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
for el in list(lst):
    lst.remove(el)
    if el not in order:
        prs.part.drop_rel(el.get(R_ID))
for el in order:
    lst.append(el)
prs.core_properties.title = "Learning to Play Like an Amateur: Spark MLlib End-Semester Project, Team 4"
prs.save(DST)
print(f"saved {os.path.basename(DST)}: {len(prs.slides)} slides;", "all results are from the fixed code" if R.ALL_NEW else "some results still pre-date the fixes")
