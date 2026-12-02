"""A low-Elo chess bot: Spark-MLlib-trained evaluation + shallow alpha-beta (negamax) search.

The evaluation is a model trained on ~1000-1500 rated Lichess games (see endsem_train.py) that
returns P(white wins) for a position.  The search looks `depth` plies ahead and plays the move whose
resulting position the evaluation likes best.  Weakness is controlled by depth and by `margin`: the
bot picks at random among moves whose value is within `margin` of the best.

    python endsem_bot.py play --depth 2 --color white         # play against it in the terminal
    python endsem_bot.py demo --depth 2                       # watch it play itself
"""
import argparse
import json
import math
import os
import random

import chess
import numpy as np

import chess_features as cf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = os.path.join(ROOT, "models", "eval_lr.json")


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z)) if z > -700 else 0.0


class LearnedEval:
    """P(white wins) from a model exported by endsem_train.py (logistic regression or MLP)."""

    def __init__(self, path=DEFAULT_MODEL, elo=1200):
        spec = json.load(open(path))
        self.kind, self.elo = spec["type"], elo
        self.mean = np.array(spec["mean"])
        self.inv_std = np.array(spec["inv_std"])
        if self.kind == "logistic":
            self.wb = np.array(spec["board_weights"])
            self.wn = np.array(spec["numeric_weights"])
            self.b = spec["intercept"]
        else:
            self.mats = [(np.array(m["W"]), np.array(m["b"])) for m in spec["weights"]]
            self.W1T = self.mats[0][0].T.copy()            # (779, hidden): rows are input features

    def p_white(self, board):
        idx = cf.board_indices(board)
        xn = (np.array(cf.numeric_features(board, self.elo, self.elo, board.ply())) - self.mean) * self.inv_std
        if self.kind == "logistic":
            return _sigmoid(self.b + self.wb[idx].sum() + self.wn @ xn)
        h = self.W1T[idx].sum(axis=0) + self.W1T[cf.N_BOARD:].T @ xn + self.mats[0][1]
        for W, b in self.mats[1:]:
            h = W @ (1.0 / (1.0 + np.exp(-h))) + b
        e = np.exp(h - h.max())
        return float((e / e.sum())[1])


class MaterialEval:
    """Reference evaluation: only counts material (no learning)."""

    def p_white(self, board):
        return _sigmoid(cf.material_diff(board) / 4.0)


INF = 10.0                                  # outside every score the search can return


def mated_score(depth):
    """Score of a position whose side to move is checkmated, with `depth` half-moves still to search.

    It lies outside the [0, 1] range of the evaluation, so a mate is never mistaken for a merely good
    position (or lost inside the random `margin`), and a quicker mate scores better than a slower one.
    """
    return -1.0 - 0.1 * depth


class Bot:
    def __init__(self, evaluator, depth=2, margin=0.0, seed=None):
        self.ev, self.depth, self.margin = evaluator, depth, margin
        self.rng = random.Random(seed)
        self.nodes = 0

    # Value of `board` for the side to move: P(side to move wins) in [0, 1], or a mate score.
    # What is good for one side is bad for the other, so a child's value v is worth 1 - v to its parent.
    def _negamax(self, board, depth, alpha, beta):
        self.nodes += 1
        if not any(board.legal_moves):
            return mated_score(depth) if board.is_check() else 0.5      # checkmate / stalemate
        if board.is_insufficient_material():
            return 0.5
        if depth == 0:
            p = self.ev.p_white(board)
            return p if board.turn == chess.WHITE else 1.0 - p
        moves = list(board.legal_moves)
        moves.sort(key=board.is_capture, reverse=True)
        best = -INF
        for m in moves:
            board.push(m)
            v = 1.0 - self._negamax(board, depth - 1, 1.0 - beta, 1.0 - alpha)
            board.pop()
            if v > best:
                best = v
                if best > alpha:
                    alpha = best
                    if alpha >= beta:
                        break
        return best

    def scored_moves(self, board, exact=False):
        """[(value, move)] for the root; with exact=False moves far below the best are only bounded."""
        moves = list(board.legal_moves)
        moves.sort(key=board.is_capture, reverse=True)
        out, best = [], -INF
        for m in moves:
            alpha = -INF if exact or best == -INF else best - self.margin - 1e-9
            board.push(m)
            v = 1.0 - self._negamax(board, self.depth - 1, 1.0 - INF, 1.0 - alpha)
            board.pop()
            out.append((v, m))
            best = max(best, v)
        return out

    def choose(self, board):
        scored = self.scored_moves(board)
        best = max(v for v, _ in scored)
        cands = [m for v, m in scored if v >= best - self.margin - 1e-12]
        return self.rng.choice(cands)

    def top_k(self, board, k=3):
        scored = sorted(self.scored_moves(board, exact=True), key=lambda t: -t[0])
        return [m for _, m in scored[:k]]


class RandomBot:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.nodes = 0

    def choose(self, board):
        return self.rng.choice(list(board.legal_moves))


_EVALS = {}


def make_player(spec, model_path=DEFAULT_MODEL, seed=None, margin=0.02, elo=1200):
    """'random' | 'material:D' | 'ml:D'  ->  player object with .choose(board)."""
    if spec == "random":
        return RandomBot(seed)
    kind, depth = spec.split(":")
    key = (kind, model_path, elo)
    if key not in _EVALS:                      # load each model once per process
        _EVALS[key] = MaterialEval() if kind == "material" else LearnedEval(model_path, elo)
    return Bot(_EVALS[key], int(depth), margin, seed)


def _show(board):
    print(board)   # ASCII: upper case = white, lower case = black


def play(args):
    bot = make_player(f"ml:{args.depth}", args.model, args.seed, args.margin, args.elo)
    board, human = chess.Board(), chess.WHITE if args.color == "white" else chess.BLACK
    while not board.is_game_over():
        _show(board)
        if board.turn == human:
            txt = input("your move (SAN like Nf3, or UCI like g1f3, 'quit'): ").strip()
            if txt == "quit":
                return
            try:
                board.push(board.parse_san(txt) if not (len(txt) in (4, 5) and txt[0] in "abcdefgh" and txt[1].isdigit())
                           else chess.Move.from_uci(txt))
            except ValueError:
                print("illegal move, try again")
        else:
            m = bot.choose(board)
            print(f"bot plays {board.san(m)}  ({bot.nodes} nodes searched so far)")
            board.push(m)
    _show(board)
    print("game over:", board.result(), board.outcome().termination.name if board.outcome() else "")


def demo(args):
    w = make_player(f"ml:{args.depth}", args.model, args.seed, args.margin, args.elo)
    b = make_player(f"ml:{args.depth}", args.model, args.seed + 1 if args.seed is not None else None, args.margin, args.elo)
    board = chess.Board()
    while not board.is_game_over() and board.ply() < 200:
        board.push((w if board.turn == chess.WHITE else b).choose(board))
    _show(board)
    print("result:", board.result(claim_draw=True), "after", board.ply(), "plies")
    print("moves:", chess.Board().variation_san(board.move_stack))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["play", "demo"])
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--margin", type=float, default=0.02, help="pick randomly among moves within this value of the best")
    ap.add_argument("--elo", type=int, default=1200, help="rating fed to the evaluation for both sides")
    ap.add_argument("--color", default="white", help="your colour in 'play'")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    play(a) if a.mode == "play" else demo(a)
