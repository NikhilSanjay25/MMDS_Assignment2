"""Search tests: python test_endsem_bot.py  (needs only python-chess, numpy and models/eval_lr.json)."""
import chess

import endsem_bot as eb

MATE_IN_1 = [("back rank, White", "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "a1a8"),
             ("back rank, Black", "r5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1", "a8a1"),
             ("queen and king", "7k/8/6K1/8/8/8/8/1Q6 w - - 0 1", "b1b8")]
# White to move must stop ...Ra1 mate
THREAT = "r5k1/5ppp/8/8/8/8/3P1PPP/3R2K1 w - - 0 1"


def brute(board, ev, depth):
    """Plain minimax on P(white wins) / mate scores, the reference for the alpha-beta search."""
    if not any(board.legal_moves):
        return eb.mated_score(depth) if board.is_check() else 0.5
    if board.is_insufficient_material():
        return 0.5
    if depth == 0:
        p = ev.p_white(board)
        return p if board.turn == chess.WHITE else 1 - p
    best = -eb.INF
    for m in list(board.legal_moves):
        board.push(m)
        best = max(best, 1 - brute(board, ev, depth - 1))
        board.pop()
    return best


for kind in ("ml", "material"):
    for depth in (1, 2, 3):
        for name, fen, best in MATE_IN_1:
            for seed in range(5):
                got = eb.make_player(f"{kind}:{depth}", seed=seed).choose(chess.Board(fen))
                after = chess.Board(fen)
                after.push(got)
                assert after.is_checkmate(), (kind, depth, name, got)
    for depth in (2, 3):                      # must see the opponent's mate in one
        for seed in range(5):
            b = chess.Board(THREAT)
            b.push(eb.make_player(f"{kind}:{depth}", seed=seed).choose(b))
            for r in list(b.legal_moves):
                b.push(r)
                assert not b.is_checkmate(), (kind, depth, "walked into mate")
                b.pop()
    ev = eb.make_player(f"{kind}:1").ev       # alpha-beta must equal plain minimax
    for fen in ("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "8/5k2/8/3R4/8/2K5/8/8 b - - 0 1",
                "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"):
        for depth in (1, 2):
            b = chess.Board(fen)
            top = max(v for v, _ in eb.make_player(f"{kind}:{depth}", margin=0.0).scored_moves(b, exact=True))
            assert abs(top - brute(b, ev, depth)) < 1e-12, (kind, fen, depth)
            bot = eb.Bot(ev, depth, margin=0.02, seed=1)
            cut = {m for v, m in bot.scored_moves(b) if v >= top - 0.02 - 1e-12}
            full = {m for v, m in bot.scored_moves(b, exact=True) if v >= top - 0.02 - 1e-12}
            assert cut == full, (kind, fen, depth, "pruning changed the candidate moves")
print("all search tests passed")
