"""Pygame 界面：完整的亚马逊棋交互（人人 / 人机）。

依赖方向（见 docs/interface.md 第 6 节）：
    ui 可以 import board / rule / ai_search，**禁止 import ai_eval**。

交互流程（两段式）：
    1. 点击己方棋子 → 选中，标出所有合法落点；
    2. 点击合法落点 → 标出所有合法射箭位置；
    3. 点击合法箭位 → 落子（apply_move），切换回合；
    4. 右键 / ESC 取消当前选择；R 重新开局。

pve 模式：
    人类走完后，若轮到 AI，主循环会显示“AI 思考中…”并同步调用
    ai_search.search_by_difficulty()；AI 走完再切回人类。
"""

from __future__ import annotations

import threading
import time

import pygame

from board import ARROW, BLACK, BOARD_SIZE, EMPTY, WHITE, at, idx, initial_board
from rule import (
    BLACK_WIN,
    DRAW,
    WHITE_WIN,
    Move,
    apply_move,
    game_result,
    piece_targets,
    shot_targets,
)
import ai_search

CELL = 60
MARGIN = 40
STATUS_H = 40

# 配色
COLOR_BG = (30, 30, 34)
COLOR_LIGHT = (238, 238, 210)
COLOR_DARK = (118, 150, 86)
COLOR_BLACK_PIECE = (32, 32, 36)
COLOR_WHITE_PIECE = (250, 250, 250)
COLOR_ARROW = (200, 60, 60)
COLOR_SELECT = (255, 205, 0)
COLOR_GRID = (70, 70, 76)
COLOR_STATUS = (235, 235, 235)

# 半透明提示层
COLOR_MOVE_HINT = (70, 150, 255, 95)     # 可落点：蓝
COLOR_DST_HINT = (80, 210, 120, 110)     # 已选落点：绿
COLOR_ARROW_HINT = (255, 140, 60, 105)   # 可射箭位：橙
COLOR_LAST_MOVE = (60, 220, 120)         # 最后一步标记：绿

RESULT_TEXT = {
    WHITE_WIN: "白方获胜",
    BLACK_WIN: "黑方获胜",
    DRAW: "和棋",
}


class GameUI:
    """亚马逊棋界面。

    契约（docs/interface.md 第 5 节）：
        GameUI(mode="pve", human_color=WHITE, difficulty="normal")
        GameUI.run() 进入主循环，阻塞直到退出。
    """

    def __init__(self, mode: str = "pve", human_color: int = WHITE,
                 difficulty: str = "normal") -> None:
        self.mode = mode
        self.human_color = human_color
        self.difficulty = difficulty

        self.board = initial_board()
        self.turn = WHITE           # 白方先手（题目册：棋盘下方玩家先手）
        self.selected = None        # 当前选中的棋子坐标 (r, c)
        self.pending_move = None    # (src, dst)：已选落点、等待选箭位
        self.piece_targets = []     # 选中棋子的合法落点
        self.arrow_targets = []     # 已选落点后的合法箭位
        self.message = ""           # 状态栏提示
        self.game_over = False
        self.result = None          # None / DRAW / WHITE_WIN / BLACK_WIN
        self.ai_thinking = False
        self.running = True
        self.history = []           # 悔棋用：每步之前的 (board, turn, game_over, result, last_move)
        self.last_move = None       # 最后一步 Move，绘制绿色标记
        self.ai_thread = None       # 后台搜索线程
        self.ai_result = None       # 后台搜索结果
        self.ai_color = None        # 本次 AI 走棋方
        self.ai_started = 0.0
        self.ai_elapsed = 0.0

        pygame.init()
        size = BOARD_SIZE * CELL + MARGIN * 2
        self.screen = pygame.display.set_mode((size, size + STATUS_H))
        pygame.display.set_caption("亚马逊棋 — 肆如破竹")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("microsoftyahei,simhei,arial", 18)
        self.small_font = pygame.font.SysFont("microsoftyahei,simhei,arial", 14)

        # 预创建半透明提示层，避免每帧重复创建 Surface
        self._move_hint = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self._move_hint.fill(COLOR_MOVE_HINT)
        self._dst_hint = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self._dst_hint.fill(COLOR_DST_HINT)
        self._arrow_hint = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self._arrow_hint.fill(COLOR_ARROW_HINT)

    # ------------------------------------------------------------------ 坐标换算

    def cell_to_xy(self, r: int, c: int) -> tuple[int, int]:
        """棋盘坐标 -> 屏幕像素左上角。"""
        return MARGIN + c * CELL, MARGIN + r * CELL

    def xy_to_cell(self, x: int, y: int):
        """屏幕像素 -> 棋盘坐标；点在棋盘外返回 None。"""
        c = (x - MARGIN) // CELL
        r = (y - MARGIN) // CELL
        if 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            return int(r), int(c)
        return None

    # ------------------------------------------------------------------ 状态管理

    def new_game(self) -> None:
        """重新开局（棋盘、回合、选中状态全部重置）。"""
        self.board = initial_board()
        self.turn = WHITE
        self.selected = None
        self.pending_move = None
        self.piece_targets = []
        self.arrow_targets = []
        self.message = ""
        self.game_over = False
        self.result = None
        self.ai_thinking = False
        self.history = []
        self.last_move = None
        # 丢弃仍在跑的旧搜索（其结果会因 ai_thread 不匹配而被忽略）
        self.ai_thread = None
        self.ai_result = None
        self.ai_color = None
        self.ai_started = 0.0
        self.ai_elapsed = 0.0

    def _other(self, color: int) -> int:
        return BLACK if color == WHITE else WHITE

    def _is_human_turn(self) -> bool:
        if self.mode != "pve":
            return True
        return self.turn == self.human_color

    def _clear_selection(self) -> None:
        self.selected = None
        self.pending_move = None
        self.piece_targets = []
        self.arrow_targets = []

    def cancel_selection(self) -> None:
        """右键 / ESC：退回上一步。"""
        if self.pending_move is not None:
            self.pending_move = None
            self.arrow_targets = []
            self.message = "已取消射箭，请重新选择落点"
        elif self.selected is not None:
            self._clear_selection()
            self.message = ""
        else:
            self.message = ""

    def _select_piece(self, r: int, c: int) -> None:
        targets = piece_targets(self.board, r, c)
        if not targets:
            self._clear_selection()
            self.message = "这枚棋子无路可走"
            return
        self.selected = (r, c)
        self.piece_targets = targets
        self.pending_move = None
        self.arrow_targets = []
        self.message = "请选择落点"

    def _arrow_targets_for(self, src: tuple, dst: tuple) -> list:
        """在“移动之后”的棋盘上计算合法箭位（不修改真实棋盘）。"""
        moved = self.board[:]
        moved[idx(*src)] = EMPTY
        moved[idx(*dst)] = self.turn
        return shot_targets(moved, *dst)

    def _apply_move(self, move: Move, color: int) -> None:
        # 先保存走子前的状态，供悔棋恢复
        self.history.append(
            (self.board[:], self.turn, self.game_over, self.result, self.last_move)
        )
        self.board = apply_move(self.board, move, color)
        self.turn = self._other(color)
        self.last_move = move
        self._clear_selection()
        self.message = ""

        self.result = game_result(self.board)
        if self.result is not None:
            self.game_over = True
            self.message = f"{RESULT_TEXT[self.result]}，按 R 再来一局"

    def undo(self) -> None:
        """悔棋：pvp 撤一步；pve 一直撤到人类回合。"""
        if self.ai_thinking:
            self.message = "AI 思考中，稍后再悔棋"
            return
        if not self.history:
            self.message = "没有可悔的棋"
            return

        while self.history:
            board, turn, game_over, result, last_move = self.history.pop()
            self.board = board
            self.turn = turn
            self.game_over = game_over
            self.result = result
            self.last_move = last_move
            self._clear_selection()
            # pve：如果撤完轮到 AI，再撤一步，直到回到人类回合
            if self.mode != "pve" or self.turn == self.human_color:
                break
        self.message = "已悔棋"

    # ------------------------------------------------------------------ 点击处理

    def click_cell(self, r: int, c: int) -> None:
        """处理一次棋盘点击（纯逻辑，方便无头测试）。"""
        if self.game_over:
            self.message = "对局已结束，按 R 再来一局"
            return
        if self.ai_thinking or not self._is_human_turn():
            return

        color = self.turn
        value = at(self.board, r, c)

        # 第三段：等待射箭
        if self.pending_move is not None:
            src, dst = self.pending_move
            if (r, c) in self.arrow_targets:
                self._apply_move(Move(src, dst, (r, c)), color)
            elif (r, c) == dst:
                self.message = "请选择射箭位置（不能射在自己脚下）"
            else:
                self.message = "这里不能射箭，请选择高亮格"
            return

        # 第二段：已选中棋子，等待落点
        if self.selected is not None:
            if (r, c) == self.selected:
                self._clear_selection()
                self.message = ""
                return
            if (r, c) in self.piece_targets:
                self.pending_move = (self.selected, (r, c))
                self.arrow_targets = self._arrow_targets_for(self.selected, (r, c))
                self.message = "请选择射箭位置"
                return
            if value == color:
                self._select_piece(r, c)
                return
            self.message = "这里走不过去（路径被挡或不在同一直线上）"
            return

        # 第一段：选中己方棋子
        if value == color:
            self._select_piece(r, c)
        else:
            self.message = "请选择己方棋子"

    def handle_click(self, pos: tuple[int, int]) -> None:
        cell = self.xy_to_cell(*pos)
        if cell is not None:
            self.click_cell(*cell)

    # ------------------------------------------------------------------ AI

    def _start_ai_move(self) -> None:
        """启动后台搜索；主循环继续绘制，窗口不会卡死。"""
        if self.game_over or self.ai_thinking:
            return

        self.ai_thinking = True
        self.ai_result = None
        self.ai_color = self.turn
        self.ai_started = time.perf_counter()
        self.ai_elapsed = 0.0
        self.message = "AI 思考中…"

        board_snapshot = self.board[:]
        color = self.turn
        difficulty = self.difficulty

        def worker() -> None:
            try:
                result = ai_search.search_by_difficulty(
                    board_snapshot, color, difficulty
                )
            except Exception:
                result = None
            # 如果期间用户按 R 重开/悔棋，ai_thread 已变，丢弃旧结果
            if self.ai_thread is threading.current_thread():
                self.ai_result = result

        self.ai_thread = threading.Thread(target=worker, daemon=True)
        self.ai_thread.start()

    def _finish_ai_move(self) -> None:
        """后台搜索结束：应用结果或判定 AI 无棋可走。"""
        move = self.ai_result
        color = self.ai_color
        self.ai_thinking = False
        self.ai_thread = None
        self.ai_result = None
        self.ai_elapsed = 0.0

        if move is None:
            self.result = game_result(self.board)
            self.game_over = self.result is not None
            self.message = f"{RESULT_TEXT.get(self.result, 'AI 无棋可走')}，按 R 再来一局"
            return

        self._apply_move(move, color)

    def _ai_move(self) -> None:
        """同步搜索一步（测试/无 GUI 场景用）；GUI 主循环用后台线程。"""
        if self.game_over or self.ai_thinking:
            return
        color = self.turn
        self.ai_thinking = True
        self.message = "AI 思考中…"
        self._render()
        pygame.display.flip()

        try:
            move = ai_search.search_by_difficulty(self.board, color, self.difficulty)
        finally:
            self.ai_thinking = False

        if move is None:
            self.result = game_result(self.board)
            self.game_over = True
            self.message = f"{RESULT_TEXT.get(self.result, 'AI 无棋可走')}，按 R 再来一局"
            return

        self._apply_move(move, color)

    # ------------------------------------------------------------------ 绘制

    def draw_board(self) -> None:
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                x, y = self.cell_to_xy(r, c)
                color = COLOR_LIGHT if (r + c) % 2 == 0 else COLOR_DARK
                pygame.draw.rect(self.screen, color, (x, y, CELL, CELL))

        # 网格线
        end = MARGIN + BOARD_SIZE * CELL
        for i in range(BOARD_SIZE + 1):
            pos = MARGIN + i * CELL
            pygame.draw.line(self.screen, COLOR_GRID, (pos, MARGIN), (pos, end), 1)
            pygame.draw.line(self.screen, COLOR_GRID, (MARGIN, pos), (end, pos), 1)

    def draw_coords(self) -> None:
        """四周坐标标注（0~9）。"""
        for i in range(BOARD_SIZE):
            x, _ = self.cell_to_xy(0, i)
            label = self.small_font.render(str(i), True, COLOR_STATUS)
            self.screen.blit(label, (x + CELL // 2 - label.get_width() // 2, MARGIN - 20))

            y = MARGIN + i * CELL
            label = self.small_font.render(str(i), True, COLOR_STATUS)
            self.screen.blit(label, (10, y + CELL // 2 - label.get_height() // 2))

    def _blit_hint(self, cell: tuple, surface: pygame.Surface) -> None:
        x, y = self.cell_to_xy(*cell)
        self.screen.blit(surface, (x, y))

    def draw_highlights(self) -> None:
        if self.pending_move is not None:
            self._blit_hint(self.pending_move[1], self._dst_hint)
            for arrow in self.arrow_targets:
                self._blit_hint(arrow, self._arrow_hint)
        elif self.selected is not None:
            for target in self.piece_targets:
                self._blit_hint(target, self._move_hint)

    def draw_pieces(self) -> None:
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                value = at(self.board, r, c)
                if value == EMPTY:
                    continue
                x, y = self.cell_to_xy(r, c)
                center = (x + CELL // 2, y + CELL // 2)
                if value == ARROW:
                    pygame.draw.circle(self.screen, COLOR_ARROW, center, CELL // 5)
                else:
                    fill = COLOR_BLACK_PIECE if value == BLACK else COLOR_WHITE_PIECE
                    pygame.draw.circle(self.screen, fill, center, CELL // 2 - 8)
                    pygame.draw.circle(self.screen, COLOR_GRID, center, CELL // 2 - 8, 2)

    def draw_last_move(self) -> None:
        """用绿色边框标出最后一步的落点和箭位。"""
        if self.last_move is None:
            return
        for cell in (self.last_move.dst, self.last_move.arrow):
            x, y = self.cell_to_xy(*cell)
            pygame.draw.rect(
                self.screen, COLOR_LAST_MOVE, (x + 3, y + 3, CELL - 6, CELL - 6), 2
            )

    def draw_selection(self) -> None:
        if self.selected is not None:
            r, c = self.selected
            x, y = self.cell_to_xy(r, c)
            pygame.draw.rect(self.screen, COLOR_SELECT, (x, y, CELL, CELL), 4)

    def draw_status(self) -> None:
        if self.game_over:
            text = f"对局结束：{RESULT_TEXT.get(self.result, '')} | R 再来一局 | U 悔棋"
        elif self.ai_thinking:
            limit = ai_search.DIFFICULTY_SETTINGS.get(self.difficulty, {}).get("time_limit")
            if limit:
                text = f"AI 思考中… {self.ai_elapsed:.1f}s / {limit:.0f}s"
            else:
                text = f"AI 思考中… {self.ai_elapsed:.1f}s"
        else:
            side = "白方" if self.turn == WHITE else "黑方"
            text = f"{side}走棋 | {self.mode} | {self.difficulty} | U 悔棋"
            if self.message:
                text = f"{text} | {self.message}"

        if len(text) > 36:
            text = text[:35] + "…"
        surface = self.font.render(text, True, COLOR_STATUS)
        self.screen.blit(surface, (MARGIN, MARGIN + BOARD_SIZE * CELL + 10))

    def _render(self) -> None:
        self.screen.fill(COLOR_BG)
        self.draw_board()
        self.draw_coords()
        self.draw_highlights()
        self.draw_pieces()
        self.draw_last_move()
        self.draw_selection()
        self.draw_status()

    # ------------------------------------------------------------------ 主循环

    def run(self) -> None:
        """进入主循环，阻塞直到窗口关闭。"""
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        self.handle_click(event.pos)
                    elif event.button == 3:
                        self.cancel_selection()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.new_game()
                    elif event.key == pygame.K_u:
                        self.undo()
                    elif event.key == pygame.K_ESCAPE:
                        self.cancel_selection()

            # pve：轮到 AI 时启动后台搜索；主循环继续绘制/响应事件
            if (self.mode == "pve" and not self.game_over
                    and self.turn != self.human_color):
                if not self.ai_thinking and self.ai_thread is None:
                    self._start_ai_move()
                elif self.ai_thinking:
                    self.ai_elapsed = time.perf_counter() - self.ai_started
                    if (self.ai_result is not None
                            or (self.ai_thread is not None
                                and not self.ai_thread.is_alive())):
                        self._finish_ai_move()

            self._render()
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()


if __name__ == "__main__":
    # 方便单独调试界面：python ui.py
    GameUI(mode="pvp").run()
