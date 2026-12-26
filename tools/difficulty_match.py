"""多开局难度对弈评测：验证 easy < normal < hard < expert 的实际强度。

用法：
    python tools/difficulty_match.py --pair normal hard --openings 4
    python tools/difficulty_match.py --pair hard expert --openings 4

每个随机开局（默认 4 步随机合法走子）都双色互换各下一局；默认 4 个开局 =
8 局。AI 配置直接读取 `ai_search.DIFFICULTY_SETTINGS`，不修改源码。
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_search import DIFFICULTY_SETTINGS, search  # noqa: E402
from board import BLACK, WHITE, initial_board  # noqa: E402
from rule import WHITE_WIN, apply_move, game_result, legal_moves  # noqa: E402


def make_opening(seed: int, plies: int = 4) -> list:
    """固定种子随机走 plies 步，得到可复现的开局局面（下一步轮到白方）。"""
    rng = random.Random(seed)
    board = initial_board()
    color = WHITE
    for _ in range(plies):
        moves = legal_moves(board, color)
        if not moves:
            break
        board = apply_move(board, rng.choice(moves), color)
        color = BLACK if color == WHITE else WHITE
    return board


def play(white_level: str, black_level: str, board: list, max_plies: int) -> str:
    """返回 'W' / 'B' / 'U'（超过 max_plies 未结束；题目册无和棋条款）。"""
    board = list(board)
    for ply in range(max_plies):
        color = WHITE if ply % 2 == 0 else BLACK
        result = game_result(board, color)
        if result is not None:
            return "W" if result == WHITE_WIN else "B"
        level = white_level if color == WHITE else black_level
        move = search(board, color, **DIFFICULTY_SETTINGS[level])
        if move is None:
            return "B" if color == WHITE else "W"
        board = apply_move(board, move, color)
    return "U"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pair", nargs=2, metavar=("A", "B"), required=True)
    parser.add_argument("--openings", type=int, default=4)
    parser.add_argument("--max-plies", type=int, default=120)
    args = parser.parse_args()

    a, b = args.pair
    for level in (a, b):
        if level not in DIFFICULTY_SETTINGS:
            raise SystemExit("未知难度：%s（可选：%s）" % (level, ", ".join(DIFFICULTY_SETTINGS)))
    if a == b:
        raise SystemExit("A 和 B 不能相同")

    wins = {a: 0, b: 0, "U": 0}
    rows = []
    started = time.perf_counter()
    for seed in range(1, args.openings + 1):
        board = make_opening(seed)
        for white_level, black_level in ((a, b), (b, a)):
            winner = play(white_level, black_level, board, args.max_plies)
            if winner == "W":
                wins[white_level] += 1
                winner_name = white_level
            elif winner == "B":
                wins[black_level] += 1
                winner_name = black_level
            else:
                wins["U"] += 1
                winner_name = "未结束"
            rows.append((seed, white_level, black_level, winner_name))

    print("pair=%s vs %s  openings=%d  max_plies=%d  elapsed=%.1fs"
          % (a, b, args.openings, args.max_plies, time.perf_counter() - started))
    for seed, w, bl, winner in rows:
        print("  opening%d  白=%-8s 黑=%-8s  胜者=%s" % (seed, w, bl, winner))
    print("总战绩：%s 胜 %d，%s 胜 %d，未结束 %d"
          % (a, wins[a], b, wins[b], wins["U"]))


if __name__ == "__main__":
    main()
