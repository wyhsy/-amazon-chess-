"""搜索：Minimax + Alpha-Beta + 迭代加深 + 时限控制。

契约（docs/interface.md 第 5 节）：
    search(board, color, depth=2, time_limit=3.0) -> Move | None
    - 返回该方最佳走法；无棋可走时返回 None
    - 超时返回"当前已知最优"（不能卡住界面）

实现要点：
1. 走法用 piece_targets + shot_targets 分步生成，避免一次性构造数千个 Move；
2. negamax 形式 + Alpha-Beta 剪枝，do_move / undo_move 就地回溯（不复制棋盘）；
3. 叶子用估值函数（正数对当前走棋方有利）；
4. 迭代加深：depth = 1, 2, ... 逐层加深，超时返回上一层已经算完的最优；
5. 时间控制：每个节点检查一次 perf_counter，超时抛 _Timeout；
6. 根节点排序只算一次并在各层复用（M4 优化）：此前每加深一层都会把 2000+
   条根走法重新静态估值一遍，开局 depth=2 有一半时间浪费在重复排序上；
7. 内部节点走法排序 = 中心度 + 杀手走法 + 历史启发（M4 优化），
   只用前 inner_limit / candidate_limit 条候选；
8. 支持传入自定义权重（weights），供权重对比实验使用。

性能基线（本机 Python 3.11，标准开局，粗略值）：
    见 docs/experiments.md 的实测表。
"""

from __future__ import annotations

import heapq
import time

from board import BLACK, BOARD_SIZE, EMPTY, WHITE
from rule import (
    has_any_move, Move, do_move, undo_move, _RAYS as _RULE_RAYS,
)
from ai_eval import Evaluator, evaluate

#: 胜负分（远大于估值函数的量级）
MATE = 1_000_000
#: 搜索中的极值
INF = 10**9
#: 叶子节点的"轮到谁走"小奖励：抵消奇数深度搜索的奇偶偏差
TEMPO = 20

#: 难度档位 -> search 参数（ui.py 用 search_by_difficulty 即可，不必自己映射）
#: 2026-12-24 多开局复测（4 个随机 4 步开局 × 双色，每对 8 局）：
#:   easy(仅位置权值) vs normal：normal 8-0；hard(根400/内部200) vs normal：7-1；
#:   expert 的最终参数见下方（在 hard 基础上进一步加宽/加深）。
#: easy 用轻量评估（只保留位置权值表，其余特征权重为 0），给新手明显更弱的对手；
#: 实验发现“宽度”比“窄而深”更有效：depth3 160/96 对 hard 400/200 只有 1-1，
#: depth3 240/128 开局约 8.2s 且难以稳定压过更宽的 hard；因此 hard/expert 以加宽为主。
#: 耗时实测（本机）：hard 开局约 1.5s，expert 开局约 3.4s，均远低于各自的 5s/10s 上限。
DIFFICULTY_SETTINGS = {
    "easy": {
        "depth": 1,
        "time_limit": 1.0,
        "candidate_limit": 24,
        "weights": {
            "safety": 0.0,
            "mobility": 0.0,
            "territory": 0.0,
            "pressure": 0.0,
            "space": 0.0,
        },
    },
    "normal": {"depth": 2, "time_limit": 3.0, "candidate_limit": 48},
    "hard": {"depth": 2, "time_limit": 5.0, "candidate_limit": 400, "inner_limit": 200},
    # expert：先完成宽 depth2（1000/300），再用剩余时间对前 32 个根候选做 depth3 精修
    # （内部 200）。2026-12-26 专项复测：内部 64 太窄会漏对手关键应对（depth5 32/64
    # 对 hard 0-4）；内部提到 200 并配合“按 depth2 真实分数重排根候选”后，对 hard 7-1
    # （4 个随机 4 步开局 × 双色，8 局）；depth 上限保持 3，避免窄而深失控。
    "expert": {
        "depth": 3,
        "time_limit": 10.0,
        "candidate_limit": 1000,
        "inner_limit": 300,
        "deep_candidate_limit": 32,
        "deep_inner_limit": 200,
    },
}

#: 最近一次 search 的统计（调试 / 性能基线用，不属于接口契约）
last_stats: dict = {}


class _Timeout(Exception):
    """内部用：搜索超出 time_limit。"""


def _other(color: int) -> int:
    """对方颜色。"""
    return BLACK if color == WHITE else WHITE


def _build_center_table() -> list:
    """100 长度的中心度表：中心高、边角低（只用于走法排序，不是估值）。"""
    table = []
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            table.append(10 - int(abs(r - 4.5) + abs(c - 4.5)))
    return table


_CENTER = _build_center_table()
#: 100 格下标 -> 坐标；用于快速生成走法（避免反复 divmod/rc 函数调用）
_RC = tuple((i // BOARD_SIZE, i % BOARD_SIZE) for i in range(BOARD_SIZE * BOARD_SIZE))


def _move_order_score(move: Move) -> int:
    """纯几何启发式：落点权重高于箭位，越靠中心越优先。"""
    dst = move.dst
    arr = move.arrow
    return _CENTER[dst[0] * BOARD_SIZE + dst[1]] * 3 + _CENTER[arr[0] * BOARD_SIZE + arr[1]] * 2


def _iter_moves(board, color: int):
    """惰性生成该方的完整合法走法（移动 + 射箭）。

    与 rule.legal_moves 的结果一致，但直接用预计算射线生成、不经过
    piece_targets()/shot_targets() 的坐标元组往返；内部临时改棋盘算箭位，
    在 yield 之前一定恢复，调用方拿到的棋盘始终是原始局面。
    """
    rays = _RULE_RAYS
    rc = _RC
    for i, value in enumerate(board):
        if value != color:
            continue
        src = rc[i]
        for ray in rays[i]:
            for j in ray:
                if board[j] != EMPTY:
                    break
                board[i] = EMPTY
                board[j] = color
                arrows = []
                for ray2 in rays[j]:
                    for k in ray2:
                        if board[k] != EMPTY:
                            break
                        arrows.append(rc[k])
                board[i] = value
                board[j] = EMPTY
                dst = rc[j]
                for arr in arrows:
                    yield Move(src, dst, arr)


def _order_moves_by_eval(board, color: int, moves: list, deadline, state: dict,
                         eval_fn):
    """根节点排序：对每条走法做一次静态估值，按"对我方有利"降序。

    这是 depth=1 的主要成本（开局约 2176 次 evaluate），也是迭代加深的第一层；
    后续层直接复用这个顺序（M4 优化：以前每层都会重复调用本函数）。
    超时则提前结束，返回已经评估过的部分（至少保证有走法），并标记 state["truncated"]。
    """
    scored = []
    for i, move in enumerate(moves):
        if state["cancel"] is not None and state["cancel"].is_set():
            state["truncated"] = True
            break
        if deadline is not None and (i & 63) == 0 and time.perf_counter() >= deadline:
            state["truncated"] = True
            break
        old = do_move(board, move, color)
        try:
            score = eval_fn(board, color)
        finally:
            undo_move(board, move, color, old)
        scored.append((score, move))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


def _record_killer(ctx: dict, ply: int, move: Move) -> None:
    """记录一层内的两个杀手走法（产生 beta 截断的走法）。"""
    killers = ctx["killers"]
    while len(killers) <= ply:
        killers.append([])
    bucket = killers[ply]
    if move in bucket:
        return
    bucket.insert(0, move)
    del bucket[2:]


def _order_internal(moves: list, ply: int, ctx: dict, limit):
    """内部节点排序并裁剪：中心度 + 杀手走法 + 历史启发。

    返回按优先级降序的前 limit 条（limit 为 None 时返回完整排序）。
    """
    killers = ctx["killers"]
    killer_bucket = killers[ply] if ply < len(killers) else ()
    history = ctx["history"]
    center = _CENTER
    first_killer = killer_bucket[0] if killer_bucket else None
    second_killer = killer_bucket[1] if len(killer_bucket) > 1 else None

    def key(move: Move):
        dst = move.dst
        arr = move.arrow
        score = center[dst[0] * BOARD_SIZE + dst[1]] * 3 + center[arr[0] * BOARD_SIZE + arr[1]] * 2
        if move == first_killer:
            score += 1_000_000
        elif move == second_killer:
            score += 500_000
        score += history.get(move, 0)
        return score

    if limit is not None and len(moves) > limit:
        return heapq.nlargest(limit, moves, key=key)
    moves.sort(key=key, reverse=True)
    return moves


def _negamax(board, color: int, depth: int, alpha: int, beta: int,
             deadline, ply: int, counter: list,
             candidate_limit: int | None, inner_limit: int | None,
             eval_fn, ctx: dict) -> int:
    """negamax：返回当前走棋方 color 视角的分数。"""
    counter[0] += 1
    if deadline is not None and time.perf_counter() >= deadline:
        raise _Timeout

    if ctx["cancel"] is not None and ctx["cancel"].is_set():
        raise _Timeout
    # 题目册第 3 条：轮到走子的一方无棋可走才判负；对方此刻有没有棋不影响本节点。
    if not has_any_move(board, color):
        return -MATE + ply
    if depth <= 0:
        return eval_fn(board, color) + TEMPO

    # Per-search transposition table. Exact board keys avoid hash collisions
    # and keep simultaneous searches with different weights independent.
    key = (bytes(board), color)
    entry = ctx["tt"].get(key)
    if entry and entry[0] >= depth:
        _, value, bound, _ = entry
        if bound == "exact" or (bound == "lower" and value >= beta) or (
                bound == "upper" and value <= alpha):
            return value
    start_alpha = alpha
    moves = list(_iter_moves(board, color))
    if entry:
        moves.remove(entry[3])
    best_move = None
    limit = inner_limit if inner_limit else candidate_limit
    moves = _order_internal(moves, ply, ctx, limit)

    if entry:
        moves.insert(0, entry[3])
        if limit:
            moves = moves[:limit]
    best = -INF
    for move in moves:
        old = do_move(board, move, color)
        try:
            score = -_negamax(
                board, _other(color), depth - 1, -beta, -alpha,
                deadline, ply + 1, counter, candidate_limit, inner_limit,
                eval_fn, ctx,
            )
        finally:
            undo_move(board, move, color, old)
        if score > best:
            best = score
            best_move = move
        if best > alpha:
            alpha = best
        if alpha >= beta:
            # 这条走法让对手无法接受，记录下来供同类节点优先尝试
            _record_killer(ctx, ply, move)
            ctx["history"][move] = ctx["history"].get(move, 0) + depth * depth
            break
    if len(ctx["tt"]) < 200000:
        bound = "upper" if best <= start_alpha else "lower" if best >= beta else "exact"
        ctx["tt"][key] = (depth, best, bound, best_move)
    return best


def _search_root(board, color: int, depth: int, deadline, candidate_limit: int | None,
                 inner_limit: int | None, counter: list, scored: list,
                 eval_fn, ctx: dict):
    """搜索根节点，返回 (最优走法, 是否完整完成, 根走法分数列表)。

    scored 是已经排好序的 [(score, move), ...]（由 search 维护、各层复用）。
    depth<=1 时直接返回静态最优。
    返回的第三项 [(score, move), ...] 用于完成一层后按真实分数重排根候选，
    让更深一层优先搜索上一层真正靠前的走法。
    超时导致根循环提前结束时，第二个返回值为 False；search 只把完整
    完成的层记为已完成深度，避免 last_stats 把"部分搜索"误报成完整搜索。
    """
    if not scored:
        return None, False, []

    if depth <= 1:
        return scored[0][1], True, []

    if candidate_limit:
        scored = scored[:candidate_limit]

    best_move = scored[0][1]
    alpha = -INF
    results = []
    for _, move in scored:
        if deadline is not None and time.perf_counter() >= deadline:
            return best_move, False, results
        old = do_move(board, move, color)
        try:
            score = -_negamax(
                board, _other(color), depth - 1, -INF, -alpha,
                deadline, 1, counter, candidate_limit, inner_limit,
                eval_fn, ctx,
            )
        finally:
            undo_move(board, move, color, old)
        results.append((score, move))
        if score > alpha:
            alpha = score
            best_move = move
    return best_move, True, results


def search(board, color: int, depth: int = 2, time_limit: float | None = 3.0,
           candidate_limit: int | None = 32, inner_limit: int | None = None,
           weights: dict | None = None, cancel=None,
           deep_candidate_limit: int | None = None,
           deep_inner_limit: int | None = None):
    """返回该方最佳走法；无棋可走返回 None。

    参数：
        board           当前棋盘（不会修改它）
        color           该谁走（board.BLACK / board.WHITE）
        depth           最大搜索深度（迭代加深的层数）
        time_limit      思考时间上限（秒），None 表示不限时
        candidate_limit 根节点最多展开的候选走法数；默认 32
        inner_limit     内部节点最多展开的候选走法数；None 表示沿用 candidate_limit
        weights         可选：覆盖估值权重（与 Evaluator 的参数一致），
                        用于权重对比实验；None 时使用默认权重
        deep_candidate_limit  d>=3 时根节点候选上限（None 沿用 candidate_limit）；
                              用于“宽 depth2 + 窄 depth3 精修”的 expert 档
        deep_inner_limit      d>=3 时内部节点候选上限（None 沿用 inner_limit）

    超时保证：即使 time_limit 很小，也返回一条合法走法（不会返回 None、
    不会崩溃）；只有真正无路可走时才返回 None。
    """
    started = time.perf_counter()
    deadline = None if time_limit is None else started + max(0.0, float(time_limit))

    eval_fn = Evaluator(weights).evaluate if weights else evaluate

    moves = list(_iter_moves(board, color))
    if not moves:
        last_stats.clear()
        last_stats.update({
            "depth": 0,
            "nodes": 0,
            "elapsed": time.perf_counter() - started,
            "candidate_limit": candidate_limit,
            "inner_limit": inner_limit,
        })
        return None

    # 根节点静态排序只做一次，迭代加深各层共用（depth=1 的结果也来自这里）。
    state = {"truncated": False, "cancel": cancel}
    scored = _order_moves_by_eval(board, color, moves, deadline, state, eval_fn)
    if not scored:
        # 时间已经用完：退回任意一条合法走法（绝不返回 None / 非法走法）
        last_stats.clear()
        last_stats.update({
            "depth": 0,
            "nodes": 0,
            "elapsed": time.perf_counter() - started,
            "candidate_limit": candidate_limit,
            "inner_limit": inner_limit,
        })
        return moves[0]

    best = scored[0][1]
    completed_depth = 1 if not state["truncated"] else 0
    counter = [0]
    max_depth = max(1, int(depth))
    ctx = {"killers": [], "history": {}, "tt": {}, "cancel": cancel}

    for d in range(1, max_depth + 1):
        if d == 1:
            candidate, finished, root_results = scored[0][1], not state["truncated"], []
        else:
            root_limit = candidate_limit
            node_inner = inner_limit
            if d >= 3:
                if deep_candidate_limit:
                    root_limit = deep_candidate_limit
                if deep_inner_limit:
                    node_inner = deep_inner_limit
            try:
                candidate, finished, root_results = _search_root(
                    board, color, d, deadline, root_limit, node_inner,
                    counter, scored, eval_fn, ctx,
                )
            except _Timeout:
                break
        if candidate is not None:
            # 第 1 层只要拿到走法就一定有保底；更深层只接受完整完成的结果，
            # 避免把"只搜了一半"的候选当成更强的一层。
            if finished or d == 1:
                best = candidate
            if finished:
                completed_depth = d
                if root_results:
                    # 用本层真实分数重排根候选：下一层（尤其深度精修）
                    # 直接取上一层真正靠前的走法，而不是静态估值前 N。
                    root_results.sort(key=lambda item: item[0], reverse=True)
                    searched = {item[1] for item in root_results}
                    rest = [item for item in scored if item[1] not in searched]
                    scored = root_results + rest
                elif d > 1:
                    # 兜底：把本层最优走法挪到根排序最前
                    for i, item in enumerate(scored):
                        if item[1] == candidate:
                            if i:
                                scored.insert(0, scored.pop(i))
                            break
        if deadline is not None and time.perf_counter() >= deadline:
            break

    last_stats.clear()
    last_stats.update({
        "depth": completed_depth,
        "nodes": counter[0],
        "elapsed": time.perf_counter() - started,
        "candidate_limit": candidate_limit,
        "inner_limit": inner_limit,
    })
    return best


def search_by_difficulty(board, color: int, difficulty: str = "normal", cancel=None):
    """按难度档位调用 search；ui.py 直接调这个函数即可。"""
    settings = DIFFICULTY_SETTINGS.get(difficulty, DIFFICULTY_SETTINGS["normal"])
    return search(board, color, cancel=cancel, **settings)
