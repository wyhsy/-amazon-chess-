"""局面估值。

契约（docs/interface.md 第 4 节）：
    evaluate(board, color) -> int   # 正数表示对 color 有利，负数不利
    Evaluator(weights=None).evaluate(board, color) -> int

硬约束（测试里会检查）：
    1. **零和一致性**：evaluate(board, WHITE) == -evaluate(board, BLACK)
       —— 本文件用"永远以白方视角算一次，再按 color 取正负"来保证，天然成立。
    2. **纯函数**：不允许修改传入的 board。
    3. 不允许 import pygame / ui。

特征：机动性、领地、位置权值表、压迫、空间连通性。
性能优化（M4）：
    - 预计算每格的 8 条射线与 8 个邻格，避免估值热路径里反复调用
      in_bounds / at / idx / divmod；
    - 空间连通块 BFS 直接使用邻接表，O(空位数) 而不是每格再算边界；
    - 结果与原实现逐项一致（已用随机局面做等价性回归）。
"""

from __future__ import annotations

from board import BLACK, BOARD_SIZE, CELL_COUNT, EMPTY, WHITE

#: 8 邻接方向（用于空格连通块与领地）
_DIRECTIONS = (
    (1, 0), (-1, 0), (0, 1), (0, -1),
    (1, 1), (1, -1), (-1, 1), (-1, -1),
)


def _build_rays() -> tuple:
    """预计算每格的 8 条射线（每条射线是到边界为止的格子下标元组）。"""
    rays = []
    for i in range(CELL_COUNT):
        r, c = divmod(i, BOARD_SIZE)
        cell_rays = []
        for dr, dc in _DIRECTIONS:
            ray = []
            nr, nc = r + dr, c + dc
            while 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE:
                ray.append(nr * BOARD_SIZE + nc)
                nr += dr
                nc += dc
            cell_rays.append(tuple(ray))
        rays.append(tuple(cell_rays))
    return tuple(rays)


#: _RAYS[i][d] = 从格子 i 沿方向 d 的一串下标（不含 i）
_RAYS = _build_rays()
#: _ADJ[i] = 格子 i 在棋盘内的 8 邻格下标
_ADJ = tuple(
    tuple(ray[0] for ray in cell_rays if ray)
    for cell_rays in _RAYS
)

#: 位置权值表（100 格）：中心高、边角低。
#: 中心 4 格 +8，边上约 0，四角 -8；用于 _position_score。
POSITION_TABLE = tuple(
    10 - int(round(2 * (abs(r - 4.5) + abs(c - 4.5))))
    for r in range(BOARD_SIZE)
    for c in range(BOARD_SIZE)
)

# 各项特征的权重（可以调；改动后记得跑 test/test_eval.py）
DEFAULT_WEIGHTS = {
    "safety": 12.0,
    "mobility": 2.5,    # 机动性：双方可走格数之差（亚马逊棋最核心的优势）
    "territory": 0.5,   # 领地：8 方向紧邻空格数之差
    "position": 0.5,    # 位置：位置权值表（后期中心会被箭头占据，权重不宜高）
    "pressure": 3.0,    # 压迫：对手可走格数很低时额外加分（鼓励围死对手）
    "space": 2.0,       # 空间：棋子所在空区域的连通块大小（长期活动空间）
}


def _mobility_pair(board) -> tuple:
    """一次遍历同时算出 (白方 mobility, 黑方 mobility)。

    用预计算射线直接扫棋盘：每个方向走到第一个非空格就停，
    与 rule.piece_targets 的结果完全一致，但少了函数调用和边界判断。
    """
    danger = 0
    white = 0
    black = 0
    for i, value in enumerate(board):
        if value != WHITE and value != BLACK:
            continue
        n = 0
        for ray in _RAYS[i]:
            for j in ray:
                if board[j] != EMPTY:
                    break
                n += 1
        if value == WHITE:
            danger -= max(0, 5-n)
            white += n
        else:
            danger += max(0, 5-n)
            black += n
    return white, black, danger


def _territory_pair(board) -> tuple:
    """一次遍历同时算出 (黑方领地, 白方领地)，与 rule.territory 等价。"""
    black = 0
    white = 0
    for i, value in enumerate(board):
        if value != WHITE and value != BLACK:
            continue
        n = 0
        for j in _ADJ[i]:
            if board[j] == EMPTY:
                n += 1
        if value == BLACK:
            black += n
        else:
            white += n
    return black, white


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


def _space_pair(board) -> tuple:
    """一次 BFS 同时算出 (白方空间, 黑方空间)。

    先把所有空格按 8 邻接分成连通块，再对每枚棋子取它 8 邻域中最大的块。
    这样能区分“棋子被箭头分割到小角落”和“棋子身处大片空区域”，
    比一步 mobility 更能反映长期活动力。纯函数。
    """
    size_of = [0] * CELL_COUNT
    seen = bytearray(CELL_COUNT)
    adj = _ADJ
    empty = EMPTY

    for start in range(CELL_COUNT):
        if board[start] != empty or seen[start]:
            continue
        stack = [start]
        seen[start] = 1
        cells = []
        while stack:
            j = stack.pop()
            cells.append(j)
            for k in adj[j]:
                if board[k] == empty and not seen[k]:
                    seen[k] = 1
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
        for j in _ADJ[i]:
            if size_of[j] > best:
                best = size_of[j]
        if value == WHITE:
            white_total += best
        else:
            black_total += best
    return white_total, black_total


def _white_perspective(board, weights: dict) -> float:
    """永远以白方视角计算一次得分（这样零和一致性自动成立）。"""
    # 注：rule.territory 返回 (黑领地, 白领地)，这里用等价的 _territory_pair
    black_territory, white_territory = _territory_pair(board)
    white_mobility, black_mobility, danger = _mobility_pair(board)
    white_space, black_space = _space_pair(board)

    score = weights["safety"] * danger
    score += weights["mobility"] * (white_mobility - black_mobility)
    score += weights["territory"] * (white_territory - black_territory)
    score += weights["position"] * (
        _position_score(board, WHITE) - _position_score(board, BLACK)
    )
    score += weights["pressure"] * (
        _pressure(black_mobility) - _pressure(white_mobility)
    )
    score += weights["space"] * (white_space - black_space)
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
