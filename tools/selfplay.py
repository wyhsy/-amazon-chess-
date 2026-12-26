"""自对弈 / 基线评测工具。

用法：
    python tools/selfplay.py --white normal --black attacker --max-steps 80
    python tools/selfplay.py --white expert --black hard --max-steps 120

支持的角色：
    easy / normal / hard / expert   现有 AI 难度
    attacker                        攻击型基线：优先压缩对手 mobility
    random                          随机合法走法

输出每步的评估、箭头数、耗时，以及最终结果。
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from board import BLACK, WHITE, initial_board  # noqa: E402
from rule import apply_move, game_result, legal_moves, piece_targets  # noqa: E402
from ai_eval import evaluate  # noqa: E402
from ai_search import DIFFICULTY_SETTINGS, search_by_difficulty  # noqa: E402

RESULT_TEXT = {1: "白胜", -1: "黑胜", None: "未结束"}


def _other(color: int) -> int:
    return BLACK if color == WHITE else WHITE


def _mobility(board, color: int) -> int:
    total = 0
    for i, value in enumerate(board):
        if value == color:
            total += len(piece_targets(board, i // 10, i % 10))
    return total


def attacker_move(board, color: int):
    """攻击型基线：让我方 mobility 高、对手 mobility 低。"""
    best = None
    best_score = None
    opp = _other(color)
    for move in legal_moves(board, color):
        after = apply_move(board, move, color)
        score = _mobility(after, color) - 2 * _mobility(after, opp)
        if best_score is None or score > best_score:
            best_score = score
            best = move
    return best


def random_move(board, color: int, rng: random.Random):
    moves = legal_moves(board, color)
    return rng.choice(moves) if moves else None


def choose(board, color: int, kind: str, rng: random.Random):
    if kind in DIFFICULTY_SETTINGS:
        return search_by_difficulty(board, color, kind)
    if kind == "attacker":
        return attacker_move(board, color)
    if kind == "random":
        return random_move(board, color, rng)
    raise ValueError(f"未知角色：{kind}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--white", default="normal")
    parser.add_argument("--black", default="attacker")
    parser.add_argument("--max-steps", type=int, default=120)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    board = initial_board()
    color = WHITE
    steps = 0
    started = time.perf_counter()

    print(f"white={args.white} black={args.black} max_steps={args.max_steps}")
    while steps < args.max_steps and game_result(board, color) is None:
        kind = args.white if color == WHITE else args.black
        t0 = time.perf_counter()
        move = choose(board, color, kind, rng)
        dt = time.perf_counter() - t0
        if move is None:
            break
        board = apply_move(board, move, color)
        steps += 1
        if args.verbose or steps % 5 == 0:
            side = "W" if color == WHITE else "B"
            print(
                f"{steps:3d} {side} {kind:<8} {move} "
                f"eval={evaluate(board, WHITE):+5d} arrows={board.count(3)} "
                f"{dt:.2f}s"
            )
        color = _other(color)

    result = game_result(board, color)
    print(
        f"result={RESULT_TEXT.get(result, result)} steps={steps} "
        f"eval={evaluate(board, WHITE):+d} elapsed={time.perf_counter()-started:.1f}s"
    )


if __name__ == "__main__":
    main()
