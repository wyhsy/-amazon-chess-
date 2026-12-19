"""AI 对比实验工具（M4）：耗时表 + 权重/深度自对弈强度表。

用法：
    python tools/benchmark.py timing          # 不同深度/宽度开局与中局耗时
    python tools/benchmark.py weights         # 不同权重自对弈（固定 depth=2, 候选 16）
    python tools/benchmark.py depths          # 不同深度自对弈（固定候选 16）
    python tools/benchmark.py all

输出为 Markdown 表格，可直接粘贴到 docs/experiments.md。
所有对局都使用确定性配置（不限时），固定开局与先后手、颜色互换各一局；
达到 max_plies 仍未终局时按默认估值函数裁定（结果会标注“裁定”）。
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_eval import DEFAULT_WEIGHTS, Evaluator  # noqa: E402
from ai_search import last_stats, search  # noqa: E402
from board import BLACK, WHITE, initial_board  # noqa: E402
from rule import (  # noqa: E402
    BLACK_WIN, DRAW, WHITE_WIN, apply_move, game_result, is_legal, legal_moves,
)

#: 耗时实验用的配置（名称 -> search 参数）
TIMING_CONFIGS = [
    ("depth=1, 根24", {"depth": 1, "candidate_limit": 24}),
    ("depth=2, 根48", {"depth": 2, "candidate_limit": 48}),
    ("depth=2, 根160 / 内部96", {"depth": 2, "candidate_limit": 160, "inner_limit": 96}),
    ("depth=3, 根16 / 内部16", {"depth": 3, "candidate_limit": 16, "inner_limit": 16}),
    ("depth=3, 根32 / 内部16", {"depth": 3, "candidate_limit": 32, "inner_limit": 16}),
    ("depth=3, 根32 / 内部32", {"depth": 3, "candidate_limit": 32, "inner_limit": 32}),
]

#: 权重实验的 4 组候选权重（都只覆盖 DEFAULT_WEIGHTS 的部分键）
WEIGHT_SETS = {
    "默认（5 特征）": {},
    "无空间/压迫": {"space": 0.0, "pressure": 0.0},
    "空间+压迫加重": {"space": 3.0, "pressure": 4.5},
    "机动性加重": {"mobility": 4.0},
}

#: 深度实验的 3 组配置（权重固定默认，候选宽度固定 16）
DEPTH_CONFIGS = {
    "深度1（候选16）": {"depth": 1, "candidate_limit": 16},
    "深度2（候选16）": {"depth": 2, "candidate_limit": 16},
    "深度3（候选16）": {"depth": 3, "candidate_limit": 16},
}


def _sample_positions(max_plies: int = 36):
    """固定种子随机走子，取开局 + 3 个中局局面（脚本可复现）。"""
    positions = [("开局", initial_board())]
    rng = random.Random(2026)
    board = initial_board()
    ply = 0
    for target in (12, 24, 36):
        while ply < target:
            color = WHITE if ply % 2 == 0 else BLACK
            moves = legal_moves(board, color)
            if not moves:
                break
            board = apply_move(board, rng.choice(moves), color)
            ply += 1
        positions.append((f"随机中局{ply}步", board))
    return positions


def run_timing(time_limit: float = 15.0) -> None:
    """输出：不同深度/候选宽度在开局与随机中局的耗时。"""
    positions = _sample_positions()
    print("### 耗时对比（time_limit=%.0f s，本机实测）\n" % time_limit)
    print("| 配置 | 完成深度 | 节点数 | 开局耗时(s) | 中局平均(s) | 平均(s) |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, cfg in TIMING_CONFIGS:
        times = []
        depths = []
        nodes = []
        for label, board in positions:
            started = time.perf_counter()
            move = search(board, WHITE, time_limit=time_limit, **cfg)
            elapsed = time.perf_counter() - started
            assert move is not None and is_legal(board, move, WHITE), (name, label)
            times.append(elapsed)
            depths.append(last_stats.get("depth", 0))
            nodes.append(last_stats.get("nodes", 0))
        mid = statistics.mean(times[1:]) if len(times) > 1 else 0.0
        print(
            "| %s | %d | %d | %.2f | %.2f | %.2f |"
            % (
                name,
                min(depths),
                int(statistics.mean(nodes)),
                times[0],
                mid,
                statistics.mean(times),
            )
        )
    print()


def _play_game(white_cfg: dict, black_cfg: dict, max_plies: int) -> dict:
    """一局自对弈；white_cfg / black_cfg 为传给 search 的参数。"""
    board = initial_board()
    for ply in range(max_plies):
        result = game_result(board)
        if result is not None:
            if result == WHITE_WIN:
                return {"winner": "W", "plies": ply, "reason": "终局"}
            if result == BLACK_WIN:
                return {"winner": "B", "plies": ply, "reason": "终局"}
            return {"winner": "D", "plies": ply, "reason": "终局"}
        color = WHITE if ply % 2 == 0 else BLACK
        cfg = white_cfg if color == WHITE else black_cfg
        move = search(board, color, time_limit=None, **cfg)
        if move is None:
            # 理论上 game_result 已经判过了，这里只做兜底
            other = BLACK if color == WHITE else WHITE
            return {
                "winner": "B" if other == BLACK else "W",
                "plies": ply,
                "reason": "无路可走",
            }
        assert is_legal(board, move, color), "benchmark: search 返回了非法走法"
        board = apply_move(board, move, color)
    # 到达上限：按默认估值裁定（白方视角）
    score = Evaluator(DEFAULT_WEIGHTS).evaluate(board, WHITE)
    if score > 0:
        winner = "W"
    elif score < 0:
        winner = "B"
    else:
        winner = "D"
    return {"winner": winner, "plies": max_plies, "reason": "估值裁定(默认)"}


def _round_robin(name: str, configs: dict, max_plies: int) -> None:
    """双色互换的循环赛，输出积分表与对局明细。"""
    names = list(configs)
    stats = {n: {"W": 0, "D": 0, "L": 0, "plies": []} for n in names}
    details = []
    print("### %s（自对弈，最多 %d 步）\n" % (name, max_plies))
    print("| 配置 | 胜 | 和 | 负 | 得分 | 平均步数 |")
    print("| --- | --- | --- | --- | --- | --- |")
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            pair_games = [
                (a, b, "A白/B黑"),
                (b, a, "A黑/B白"),
            ]
            for white_name, black_name, tag in pair_games:
                game = _play_game(configs[white_name], configs[black_name], max_plies)
                winner = game["winner"]
                if winner == "W":
                    white_res, black_res = "W", "L"
                elif winner == "B":
                    white_res, black_res = "L", "W"
                else:
                    white_res, black_res = "D", "D"
                stats[white_name][white_res] += 1
                stats[black_name][black_res] += 1
                stats[white_name]["plies"].append(game["plies"])
                stats[black_name]["plies"].append(game["plies"])
                details.append(
                    "%s vs %s（%s）：%s，%d 步，%s"
                    % (white_name, black_name, tag, winner, game["plies"], game["reason"])
                )
    for n in names:
        s = stats[n]
        points = s["W"] + 0.5 * s["D"]
        avg_plies = statistics.mean(s["plies"]) if s["plies"] else 0.0
        print(
            "| %s | %d | %d | %d | %.1f | %.1f |"
            % (n, s["W"], s["D"], s["L"], points, avg_plies)
        )
    print()
    print("对局明细：\n")
    for line in details:
        print("- " + line)
    print()


def run_weights(max_plies: int = 50) -> None:
    """权重对比：固定 depth=2、候选 16，双色互换。"""
    base = {"depth": 2, "candidate_limit": 16}
    configs = {}
    for name, overrides in WEIGHT_SETS.items():
        cfg = dict(base)
        if overrides:
            cfg["weights"] = overrides
        configs[name] = cfg
    _round_robin("权重对比", configs, max_plies)


def run_weight_timing(time_limit: float = 15.0) -> None:
    """权重耗时对比：固定 depth=2 / 候选 16，在开局与随机中局计时。"""
    positions = _sample_positions()
    print("### 权重耗时对比（depth=2, 候选16, time_limit=%.0f s）\n" % time_limit)
    print("| 权重 | 完成深度 | 节点数 | 开局耗时(s) | 中局平均(s) | 平均(s) |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, overrides in WEIGHT_SETS.items():
        cfg = {"depth": 2, "candidate_limit": 16}
        if overrides:
            cfg["weights"] = overrides
        times = []
        depths = []
        nodes = []
        for label, board in positions:
            started = time.perf_counter()
            move = search(board, WHITE, time_limit=time_limit, **cfg)
            elapsed = time.perf_counter() - started
            assert move is not None and is_legal(board, move, WHITE), (name, label)
            times.append(elapsed)
            depths.append(last_stats.get("depth", 0))
            nodes.append(last_stats.get("nodes", 0))
        mid = statistics.mean(times[1:]) if len(times) > 1 else 0.0
        print(
            "| %s | %d | %d | %.2f | %.2f | %.2f |"
            % (
                name,
                min(depths),
                int(statistics.mean(nodes)),
                times[0],
                mid,
                statistics.mean(times),
            )
        )
    print()


def run_depths(max_plies: int = 50) -> None:
    """深度对比：固定候选 16、默认权重，双色互换。"""
    _round_robin("深度对比", DEPTH_CONFIGS, max_plies)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="亚马逊棋 AI 对比实验")
    parser.add_argument("mode", choices=["timing", "weight-timing", "weights", "depths", "all"])
    parser.add_argument("--max-plies", type=int, default=50)
    parser.add_argument("--time-limit", type=float, default=15.0)
    args = parser.parse_args(argv)

    if args.mode in ("timing", "all"):
        run_timing(args.time_limit)
    if args.mode in ("weight-timing", "all"):
        run_weight_timing(args.time_limit)
    if args.mode in ("weights", "all"):
        run_weights(args.max_plies)
    if args.mode in ("depths", "all"):
        run_depths(args.max_plies)


if __name__ == "__main__":
    main()
