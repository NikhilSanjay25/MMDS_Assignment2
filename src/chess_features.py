"""Board -> feature vector, shared by the Spark training job and the bot.

One position becomes
  * `board`   : 768 binary piece-square features (6 piece types x 2 colours x 64 squares), and
  * `numeric` : 11 numbers (ratings, ply, material balance, side to move, check, castling rights).
Keeping this in one module guarantees that training and the bot see identical features.
"""
import chess

PIECE_VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
N_BOARD = 768
NUMERIC_NAMES = ["white_elo", "black_elo", "elo_diff", "ply", "material_diff", "stm",
                 "in_check", "castle_wk", "castle_wq", "castle_bk", "castle_bq"]
N_NUMERIC = len(NUMERIC_NAMES)


def board_indices(board):
    """Indices (sorted) of the active piece-square features; white pieces 0-383, black 384-767."""
    idx = []
    for sq, piece in board.piece_map().items():
        idx.append((0 if piece.color == chess.WHITE else 6 * 64) + (piece.piece_type - 1) * 64 + sq)
    idx.sort()
    return idx


def material_diff(board):
    """White material minus black material, in pawns."""
    total = 0
    for piece in board.piece_map().values():
        v = PIECE_VALUE[piece.piece_type]
        total += v if piece.color == chess.WHITE else -v
    return total


def numeric_features(board, white_elo, black_elo, ply):
    return [float(white_elo), float(black_elo), float(white_elo - black_elo), float(ply),
            float(material_diff(board)), 1.0 if board.turn == chess.WHITE else 0.0,
            1.0 if board.is_check() else 0.0,
            1.0 if board.has_kingside_castling_rights(chess.WHITE) else 0.0,
            1.0 if board.has_queenside_castling_rights(chess.WHITE) else 0.0,
            1.0 if board.has_kingside_castling_rights(chess.BLACK) else 0.0,
            1.0 if board.has_queenside_castling_rights(chess.BLACK) else 0.0]


def sample_positions(moves_san, start_ply, stride):
    """Replay a game and yield (ply, board, next_move_uci) for every `stride`-th position.

    The board yielded is the position *before* the move `next_move_uci` was played.  The same
    board object is reused, so callers must extract what they need before advancing the generator.
    Replay stops quietly at the first token that is not a legal move.
    """
    board = chess.Board()
    toks = moves_san.split()
    for ply, tok in enumerate(toks):
        try:
            move = board.parse_san(tok)
        except ValueError:
            return
        if ply >= start_ply and (ply - start_ply) % stride == 0:
            yield ply, board, move.uci()
        board.push(move)
