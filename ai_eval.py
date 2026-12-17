"""局面估值（M2 阶段骨架）。

契约（docs/interface.md 第 4 节）：
    evaluate(board, color) -> int   # 正数表示对 color 有利，负数不利
    Evaluator(weights=None).evaluate(board, color) -> int

硬约束（测试里会检查）：
    1. **零和一致性**：evaluate(board, WHITE) == -evaluate(board, BLACK)
       —— 本文件用"永远以白方视角算一次，再按 color 取正负"来保证，天然成立。
    2. **纯函数**：不允许修改传入的 board。
    3. 不允许 import pygame / ui。

已完成：机动性（可走格数差）+ 领地（8 邻域空格差）+ 位置权值表 + 可调权重框架。
后续可继续增加：连通性、空间分割、箭头对己方活动力的影响（M4 调优）。
"""

from __future__ import annotations

from board import BLACK, BOARD_SIZE, CELL_COUNT, EMPTY, WHITE, idx, in_bounds
from rule import piece_targets

#: 8 邻接方向（用于空格连通块）
_NEIGHBORS = (
    (1, 0), (-1, 0), (0, 1), (0, -1),
    (1, 1), (1, -1), (-1, 1), (-1, -1),
)


def _build_neighbor_indices() -> tuple:
    """预计算每格的 8 个邻居索引（性能优化）。"""
    result = []
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            result.append(tuple(
                idx(r + dr, c + dc)
                for dr, dc in _NEIGHBORS
                if in_bounds(r + dr, c + dc)
            ))
    return tuple(result)


_NEIGHBOR_INDICES = _build_neighbor_indices()

#: 位置权值表（100 格）：中心高、边角低。
#: 中心 4 格 +8，边上约 0，四角 -8；用于 _position_score。
POSITION_TABLE = tuple(
    10 - int(round(2 * (abs(r - 4.5) + abs(c - 4.5))))
    for r in range(BOARD_SIZE)
    for c in range(BOARD_SIZE)
)

# 各项特征的权重（可以调；改动后记得跑 test/test_eval.py）
DEFAULT_WEIGHTS = {
    "mobility": 2.5,    # 机动性：双方可走格数之差（亚马逊棋最核心的优势）
    "territory": 0.5,   # 领地：8 方向紧邻空格数之差
    "position": 0.5,    # 位置：中心/边角权值表（后期中心会被箭头占据，权重不宜高）
    "pressure": 3.0,    # 压迫：对手可走格数很低时额外加分（鼓励围死对手）
    "space": 2.0,       # 空间：棋子所在空区域的连通块大小（长期活动空间）
    "safety": 12.0,     # 安全：mobility<=4 的棋子逐级惩罚（避免被逐步压缩/围死）
}


def _mobility_stats(board) -> tuple:
    """一次遍历算出 (白 mobility, 黑 mobility, 白危险棋子数, 黑危险棋子数)。

    危险棋子 = 可走格数 <= 1（0 或 1），接近被围死。
    """
    white = 0
    black = 0
    white_vuln = 0
    black_vuln = 0
    for i, value in enumerate(board):
        if value != WHITE and value != BLACK:
            continue
        n = len(piece_targets(board, i // BOARD_SIZE, i % BOARD_SIZE))
        if value == WHITE:
            white += n
            white_vuln += max(0, 5 - n)
        else:
            black += n
            black_vuln += max(0, 5 - n)
    return white, black, white_vuln, black_vuln


def _position_score(board, color: int) -> int:
    """位置分：该方所有棋子所在格的位置权值之和。

    中心格 +8、边约 0、角 -8（见 POSITION_TABLE）。
    这是纯函数：只读 board，不修改它。
    """
    total = 0
    for i, value in enumerate(board):
        if value == color:
            total += POSITION_TABLE[i]
    return total


def _pressure(mobility: int) -> int:
    """机动性压迫分：可走格数越低，分越高（双方对称，保证零和）。

    阈值 20 是经验值：开局 mobility 约 80~100，后期会降到 20 以下；
    用 20 而不是 12，让 AI 在空间开始紧张时就警觉，而不是等到快被围死。
    """
    return max(0, 20 - mobility)


def _territory_pair(board) -> tuple:
    """一次遍历算出 (黑方领地, 白方领地)，等价 rule.territory。"""
    black = 0
    white = 0
    for i, value in enumerate(board):
        if value != BLACK and value != WHITE:
            continue
        for k in _NEIGHBOR_INDICES[i]:
            if board[k] == EMPTY:
                if value == BLACK:
                    black += 1
                else:
                    white += 1
    return black, white


def _position_pair(board) -> tuple:
    """一次遍历算出 (白方位置分, 黑方位置分)。"""
    white = 0
    black = 0
    for i, value in enumerate(board):
        if value == WHITE:
            white += POSITION_TABLE[i]
        elif value == BLACK:
            black += POSITION_TABLE[i]
    return white, black


def _space_pair(board) -> tuple:
    """一次 BFS 同时算出 (白方空间, 黑方空间)。

    先把所有空格按 8 邻接分成连通块，再对每枚棋子取它 8 邻域中最大的块。
    使用预计算邻接表，避免重复 in_bounds / idx。
    """
    size_of = [0] * CELL_COUNT
    seen = [False] * CELL_COUNT

    for start in range(CELL_COUNT):
        if board[start] != EMPTY or seen[start]:
            continue
        stack = [start]
        seen[start] = True
        cells = []
        while stack:
            j = stack.pop()
            cells.append(j)
            for k in _NEIGHBOR_INDICES[j]:
                if board[k] == EMPTY and not seen[k]:
                    seen[k] = True
                    stack.append(k)
        size = len(cells)
        for j in cells:
            size_of[j] = size

    white_total = 0
    black_total = 0
    for i, value in enumerate(board):
        if value != WHITE and value != BLACK:
            continue
        best = 0
        for k in _NEIGHBOR_INDICES[i]:
            if size_of[k] > best:
                best = size_of[k]
        if value == WHITE:
            white_total += best
        else:
            black_total += best
    return white_total, black_total


def _white_perspective(board, weights: dict) -> float:
    """永远以白方视角计算一次得分（这样零和一致性自动成立）。"""
    black_territory, white_territory = _territory_pair(board)
    white_mobility, black_mobility, white_vuln, black_vuln = _mobility_stats(board)
    white_space, black_space = _space_pair(board)
    white_pos, black_pos = _position_pair(board)

    score = 0.0
    score += weights["mobility"] * (white_mobility - black_mobility)
    score += weights["territory"] * (white_territory - black_territory)
    score += weights["position"] * (white_pos - black_pos)
    score += weights["pressure"] * (
        _pressure(black_mobility) - _pressure(white_mobility)
    )
    score += weights["space"] * (white_space - black_space)
    score += weights["safety"] * (black_vuln - white_vuln)
    return score


def evaluate(board, color: int) -> int:
    """返回局面分数：正数对 color 有利。"""
    score = int(round(_white_perspective(board, DEFAULT_WEIGHTS)))
    return score if color == WHITE else -score


class Evaluator:
    """可配置权重的估值器（AI 调参时用）。"""

    def __init__(self, weights: dict | None = None) -> None:
        self.weights = dict(DEFAULT_WEIGHTS)
        if weights:
            self.weights.update(weights)

    def evaluate(self, board, color: int) -> int:
        score = int(round(_white_perspective(board, self.weights)))
        return score if color == WHITE else -score
