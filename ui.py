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

from concurrent.futures import Future
import threading
import time

import pygame

from board import ARROW, BLACK, BOARD_SIZE, EMPTY, WHITE, at, idx, initial_board
from rule import (
    BLACK_WIN,
    WHITE_WIN,
    Move,
    apply_move,
    game_result,
    piece_targets,
    shot_targets,
)
import ai_search

CELL = 56
MARGIN = 40
BG = "#112c2b"
PANEL = "#193735"
GOLD = "#efc078"
LAST_MOVE_FILL = "#8fc7e8"      # 上一步足迹：浅蓝底 + 深蓝边框，明显但不和金色选中态混淆
LAST_MOVE_LINE = "#1d5f80"
INK = "#f7f3e5"
MUTED = "#adc7bf"
LEVELS = {"easy": "简单", "normal": "普通", "hard": "困难", "expert": "专家"}
DIALOG_RECT = pygame.Rect(285, 215, 380, 210)


def load_font(size, bold=False):
    from pathlib import Path
    import os
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for path in (win / ("msyhbd.ttc" if bold else "msyh.ttc"), win / "simhei.ttf",
                 Path("/System/Library/Fonts/PingFang.ttc"),
                 Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")):
        if path.exists():
            return pygame.font.Font(str(path), size)
    return pygame.font.Font(None, size)


def cell_name(cell):
    """(r, c) -> 棋盘上的坐标名，如 (0, 6) -> 'G10'。"""
    r, c = cell
    return f"{chr(65 + c)}{10 - r}"


RESULT_TEXT = {
    WHITE_WIN: "白方获胜",
    BLACK_WIN: "黑方获胜",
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
        self.show_result = False   # 结算弹窗是否显示
        self.result = None          # None / WHITE_WIN / BLACK_WIN
        self.ai_thinking = False
        self.running = True
        self.history = []           # 悔棋用：每步之前的 (board, turn, game_over, result, last_move)
        self.last_move = None       # 最后一步 Move，用淡绿细边框标记
        self.ai_thread = None       # 后台搜索线程
        self.ai_result = None       # 后台搜索结果
        self.ai_color = None        # 本次 AI 走棋方
        self.ai_started = 0.0
        self.ai_elapsed = 0.0

        pygame.init()
        self.screen = pygame.display.set_mode((950, 640))
        pygame.display.set_caption("亚马逊棋  |  Amazons")
        self.clock = pygame.time.Clock()
        self.fonts = {k: load_font(k, k >= 20) for k in (13, 15, 17, 20, 28)}
        self.options = [mode, human_color, difficulty]
        self.stop_search = threading.Event()
        self.confirm = False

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
        self.stop_search.set()
        self.confirm = False
        self.show_result = False
        self.mode, self.human_color, self.difficulty = self.options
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
        self.confirm = False
        if self.show_result:
            self.show_result = False
            return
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

        self.result = game_result(self.board, self.turn)
        if self.result is not None:
            self.game_over = True
            self.show_result = True
            self.message = f"{RESULT_TEXT[self.result]}，按 R 再来一局"

    def undo(self) -> None:
        """悔棋：pvp 撤一步；pve 一直撤到人类回合。"""
        if not self.history or (self.mode == "pve" and
                                not any(h[1] == self.human_color for h in self.history)):
            self.message = "没有可悔的棋"
            return

        self.stop_search.set()
        self.ai_thread = None
        self.ai_thinking = False
        self.ai_result = None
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
        self.show_result = False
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
        if self.show_result:
            for rect, action, _ in self.dialog_buttons():
                if rect.collidepoint(pos):
                    if action == "again":
                        self.new_game()
                    else:
                        self.show_result = False
                    return
            return
        for rect, group, value, label in self.controls():
            if rect.collidepoint(pos):
                if group == "undo":
                    self.confirm = False
                    self.undo()
                elif group == "start":
                    if self.history and not self.confirm:
                        self.confirm = True
                    else:
                        self.new_game()
                elif group == 0 or self.options[0] == "pve":
                    self.confirm = False
                    self.options[group] = value
                return
        self.confirm = False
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
        self.stop_search = token = threading.Event()
        self.ai_result = future = Future()

        def worker() -> None:
            try:
                result = ai_search.search_by_difficulty(
                    board_snapshot, color, difficulty, cancel=token
                )
            except Exception as exc:
                future.set_exception(exc)
            else:
                future.set_result(result)

        self.ai_thread = threading.Thread(target=worker, daemon=True)
        self.ai_thread.start()

    def _finish_ai_move(self) -> None:
        """后台搜索结束：应用结果或判定 AI 无棋可走。"""
        failed = self.ai_result.exception() is not None
        if failed:
            from rule import legal_moves
            move = next(iter(legal_moves(self.board, self.ai_color)), None)
        else:
            move = self.ai_result.result()
        color = self.ai_color
        self.ai_thinking = False
        self.ai_thread = None
        self.ai_result = None
        self.ai_elapsed = 0.0

        if move is None:
            self.result = game_result(self.board, self.turn)
            self.game_over = self.result is not None
            self.show_result = self.game_over
            self.message = f"{RESULT_TEXT.get(self.result, 'AI 无棋可走')}，按 R 再来一局"
            return

        self._apply_move(move, color)
        if failed and not self.game_over:
            self.message = "搜索异常，已使用备用合法走法"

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
            self.result = game_result(self.board, self.turn)
            self.game_over = True
            self.show_result = True
            self.message = f"{RESULT_TEXT.get(self.result, 'AI 无棋可走')}，按 R 再来一局"
            return

        self._apply_move(move, color)

    # ------------------------------------------------------------------ 绘制

    def controls(self):
        rows = [
            (242, (("pve", "人机对战"), ("pvp", "双人对战"))),
            (319, ((WHITE, "执白 · 先手"), (BLACK, "执黑 · 后手"))),
            (396, tuple(LEVELS.items())),
        ]
        for group, (y, items) in enumerate(rows):
            step = 268 // len(items)
            for i, (value, label) in enumerate(items):
                yield pygame.Rect(664 + step*i, y, step-6, 38), group, value, label
        yield pygame.Rect(664, 468, 262, 46), "start", None, "确认重新开局" if self.confirm else "开始新对局"
        yield pygame.Rect(664, 524, 262, 40), "undo", None, "悔棋    U"

    def dialog_buttons(self):
        """结算弹窗按钮：(rect, action, label)。"""
        x = DIALOG_RECT.x + 30
        y = DIALOG_RECT.bottom - 70
        return [
            (pygame.Rect(x, y, 150, 46), "cancel", "取消"),
            (pygame.Rect(x + 170, y, 150, 46), "again", "再来一局"),
        ]

    def draw_result_dialog(self):
        """对局结束后的结算弹窗：显示胜负 + 取消 / 再来一局。"""
        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 130))
        self.screen.blit(shade, (0, 0))
        draw = pygame.draw
        draw.rect(self.screen, PANEL, DIALOG_RECT, border_radius=14)
        draw.rect(self.screen, GOLD, DIALOG_RECT, 2, border_radius=14)
        self.text("对局结束", DIALOG_RECT.centerx, DIALOG_RECT.y + 32, 15, MUTED, True)
        self.text(RESULT_TEXT[self.result], DIALOG_RECT.centerx, DIALOG_RECT.y + 84, 28, GOLD, True)
        mouse = pygame.mouse.get_pos()
        for rect, action, label in self.dialog_buttons():
            if action == "again":
                fill = "#fae1ad" if rect.collidepoint(mouse) else GOLD
                color = BG
            else:
                fill = "#40655f" if rect.collidepoint(mouse) else "#294b48"
                color = INK
            draw.rect(self.screen, fill, rect, border_radius=8)
            self.text(label, rect.centerx, rect.centery, 17, color, True)

    def text(self, msg, x, y, size=15, color=INK, center=False):
        surf = self.fonts[size].render(msg, True, color)
        if surf.get_width() > 264:
            surf = pygame.transform.smoothscale(surf, (264, int(264*surf.get_height()/surf.get_width())))
        rect = surf.get_rect()
        if center:
            rect.center = x, y
        else:
            rect.midleft = x, y
        self.screen.blit(surf, rect)

    def draw_board(self):
        draw = pygame.draw
        draw.rect(self.screen, "#76938a", (35,35,570,570), 1, 6)
        for i in range(10):
            z = MARGIN + i*CELL + CELL//2
            for edge in (19,621):
                self.text(chr(65+i), z, edge, 13, MUTED, True)
                self.text(str(10-i), edge, z, 13, MUTED, True)
        hover = self.xy_to_cell(*pygame.mouse.get_pos())
        for i, value in enumerate(self.board):
            cell = r,c = divmod(i, 10)
            x,y = self.cell_to_xy(r,c)
            box = pygame.Rect(x,y,CELL,CELL)
            pos = u,v = box.center
            tile = "#ede5ce" if (r+c)%2 == 0 else "#83a99b"
            if self.pending_move and cell == self.pending_move[1]:
                value = self.turn
            if self.pending_move and cell == self.pending_move[0]:
                value = EMPTY
            # 金色只给当前操作的那一格：选子时亮棋子格，选完落点后只亮落点
            if cell == (self.pending_move[1] if self.pending_move else self.selected):
                tile = GOLD
            elif self.last_move and cell in (self.last_move.src, self.last_move.dst, self.last_move.arrow):
                tile = LAST_MOVE_FILL
            draw.rect(self.screen, tile, box)
            if self.pending_move and cell == self.pending_move[0]:
                draw.circle(self.screen, GOLD, pos, 5)
            if value == ARROW:
                draw.circle(self.screen, "#9d4936", pos, 14)
                for sign in (-1,1):
                    draw.line(self.screen, INK, (u-5,v-5*sign),(u+5,v+5*sign),3)
            elif value != EMPTY:
                light = value == WHITE
                draw.circle(self.screen, "#526d63", (u,v+2), 22)
                draw.circle(self.screen, "#263d39", pos, 22)
                draw.circle(self.screen, "#fffdf4" if light else "#142d2c",pos,20)
                mark = "#41665d" if light else GOLD
                draw.circle(self.screen, mark, pos, 17, 1)
                draw.polygon(self.screen, mark, [(u+a,v+b) for a,b in
                    [(-10,-6),(-5,-1),(0,-9),(5,-1),(10,-6),(7,5),(-7,5)]])
                draw.line(self.screen, mark,(u-7,v+8),(u+7,v+8),2)
            elif cell in (self.arrow_targets if self.pending_move else self.piece_targets):
                draw.circle(self.screen, "#b04827" if self.pending_move else "#216383", pos, 8, 3 if self.pending_move else 0)
            if self.last_move and cell in (self.last_move.src, self.last_move.dst, self.last_move.arrow):
                draw.rect(self.screen, LAST_MOVE_LINE, box, 2, border_radius=6)
            if cell == hover and self._is_human_turn():
                draw.rect(self.screen, "#35665c", box, 2)

    def draw_status(self):
        draw = pygame.draw
        draw.rect(self.screen, PANEL, (640,0,310,640))
        self.text("亚马逊棋",664,40,28)
        self.text("AMAZONS",849,45,15,GOLD)
        draw.line(self.screen, "#395956", (664,75),(926,75))
        side = "白方" if self.turn == WHITE else "黑方"
        title = RESULT_TEXT[self.result] if self.game_over else side + "回合"
        self.text(title,664,104,20,GOLD)
        self.text(f"第 {len(self.history)+1} 手",848,104,15,MUTED)
        info = "双人对战" if self.mode == "pvp" else "人机 · "+LEVELS[self.difficulty]+(" · 你执白" if self.human_color == WHITE else " · 你执黑")
        self.text(info,664,135,15,MUTED)
        tip = self.message or "选择一枚"+side+"棋子"
        if self.ai_thinking:
            tip = f"AI 思考中   {self.ai_elapsed:.1f} 秒"
        self.text(tip,664,167,17)
        if self.last_move:
            lm = self.last_move
            mover = "白" if self.turn == BLACK else "黑"
            self.text(f"上一步 {mover} {cell_name(lm.src)}→{cell_name(lm.dst)} 箭{cell_name(lm.arrow)}", 664, 186, 13, LAST_MOVE_FILL)
        draw.line(self.screen, "#395956", (664,203),(926,203))
        for label,y in (("对战模式",221),("选择执子",298),("AI 难度",375)):
            self.text(label,664,y,15,MUTED)
        for rect,group,value,label in self.controls():
            disabled = group in (1,2) and self.options[0]=="pvp"
            active = isinstance(group,int) and self.options[group] == value and not disabled
            fill = GOLD if group=="start" else "#b2ded0" if active else "#294b48"
            if not disabled and rect.collidepoint(pygame.mouse.get_pos()):
                fill = "#fae1ad" if active or group=="start" else "#40655f"
            draw.rect(self.screen,fill,rect,border_radius=7)
            color = BG if active or group=="start" else "#79938b" if disabled else INK
            self.text(label,*rect.center,17 if group=="start" else 15,color,True)
        if self.options != [self.mode,self.human_color,self.difficulty]:
            self.text("设置将在新对局生效",795,451,13,GOLD,True)
        self.text("选棋 → 移动 → 射箭",795,591,15,INK,True)
        self.text("右键 / Esc 取消     ·     R 重新开局",795,616,13,MUTED,True)

    def _render(self):
        self.screen.fill(BG)
        self.draw_board()
        self.draw_status()
        if self.show_result:
            self.draw_result_dialog()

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
                    if self.ai_result.done():
                        self._finish_ai_move()

            self._render()
            pygame.display.flip()
            self.clock.tick(60)

        self.stop_search.set()
        pygame.quit()


if __name__ == "__main__":
    # 方便单独调试界面：python ui.py
    GameUI(mode="pvp").run()
