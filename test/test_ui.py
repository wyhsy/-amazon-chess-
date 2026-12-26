"""界面逻辑测试（无头模式，不弹真实窗口）。

通过 SDL dummy 驱动创建 GameUI，直接调用 click_cell() 模拟点击，
验证两段式状态机、合法性提示、重开和 pve 的 AI 走棋。

运行：python -m pytest -q（CI 已设置 SDL_VIDEODRIVER=dummy）
"""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from board import ARROW, BLACK, EMPTY, WHITE, empty_board, idx, initial_board
from rule import WHITE_WIN, piece_targets, shot_targets
from ui import GameUI


@pytest.fixture
def game():
    ui = GameUI(mode="pvp")
    yield ui
    pygame.quit()


def _first_move(ui: GameUI, src: tuple) -> tuple:
    """取 (src, dst, arrow) 中的后两段，保证是合法走法。"""
    dst = piece_targets(ui.board, *src)[0]
    moved = ui.board[:]
    moved[idx(*src)] = EMPTY
    moved[idx(*dst)] = ui.turn
    arrow = shot_targets(moved, *dst)[0]
    return dst, arrow


def test_initial_state(game):
    assert game.board == initial_board()
    assert game.turn == WHITE
    assert game.selected is None
    assert game.pending_move is None
    assert not game.game_over


def test_pvp_two_stage_move(game):
    """选中棋子 → 落点 → 箭位，三步完成一次落子。"""
    src = (0, 6)  # 白方棋子
    dst, arrow = _first_move(game, src)

    game.click_cell(*src)
    assert game.selected == src
    assert dst in game.piece_targets
    assert game.pending_move is None

    game.click_cell(*dst)
    assert game.pending_move == (src, dst)
    assert arrow in game.arrow_targets

    game.click_cell(*arrow)
    assert game.turn == BLACK, "落子后应轮到黑方"
    assert game.selected is None and game.pending_move is None
    assert game.board[idx(*src)] == EMPTY
    assert game.board[idx(*dst)] == WHITE
    assert game.board[idx(*arrow)] == ARROW
    assert game.board.count(ARROW) == 1


def test_clicking_opponent_piece_is_rejected(game):
    """轮到白方时点黑棋：不选中、不修改棋盘、给提示。"""
    before = game.board[:]
    game.click_cell(0, 3)  # 黑棋
    assert game.selected is None
    assert game.board == before
    assert game.message


def test_arrow_cannot_land_on_dst(game):
    """箭不能射到自己落点：状态保持在“等待射箭”。"""
    src = (0, 6)
    dst, _ = _first_move(game, src)
    game.click_cell(*src)
    game.click_cell(*dst)

    game.click_cell(*dst)  # 再次点落点
    assert game.pending_move == (src, dst)
    assert game.turn == WHITE
    assert game.board.count(ARROW) == 0
    assert game.message


def test_cancel_selection(game):
    game.click_cell(0, 6)
    assert game.selected is not None
    game.cancel_selection()
    assert game.selected is None

    dst, _ = _first_move(game, (0, 6))
    game.click_cell(0, 6)
    game.click_cell(*dst)
    assert game.pending_move is not None
    game.cancel_selection()
    assert game.pending_move is None, "第一次取消应退回“已选中”状态"
    assert game.selected is not None


def test_new_game_resets_everything(game):
    game.click_cell(0, 6)
    game.new_game()
    assert game.board == initial_board()
    assert game.turn == WHITE
    assert game.selected is None
    assert game.pending_move is None
    assert game.message == ""


def test_pve_ai_replies_after_human_move():
    """人机模式：人类走一步后，_ai_move 能让 AI 走一步并切回人类。"""
    ui = GameUI(mode="pve", human_color=WHITE, difficulty="easy")
    try:
        src = (0, 6)
        dst, arrow = _first_move(ui, src)
        ui.click_cell(*src)
        ui.click_cell(*dst)
        ui.click_cell(*arrow)
        assert ui.turn == BLACK

        ui._ai_move()
        assert ui.turn == WHITE, "AI 走完后应切回人类"
        assert ui.board.count(ARROW) == 2
    finally:
        pygame.quit()


def test_xy_to_cell_outside_board(game):
    assert game.xy_to_cell(0, 0) is None
    assert game.xy_to_cell(40, 40) == (0, 0)


def test_undo_restores_previous_position(game):
    """pvp 走一步后悔棋，棋盘和回合完全恢复。"""
    src = (0, 6)
    dst, arrow = _first_move(game, src)
    game.click_cell(*src)
    game.click_cell(*dst)
    game.click_cell(*arrow)
    assert game.board.count(ARROW) == 1

    game.undo()
    assert game.board == initial_board()
    assert game.turn == WHITE
    assert game.last_move is None
    assert game.history == []


def test_pve_undo_returns_to_human_turn():
    """pve 悔棋要撤到人类回合（人类一步 + AI 一步一起撤）。"""
    ui = GameUI(mode="pve", human_color=WHITE, difficulty="easy")
    try:
        src = (0, 6)
        dst, arrow = _first_move(ui, src)
        ui.click_cell(*src)
        ui.click_cell(*dst)
        ui.click_cell(*arrow)
        ui._ai_move()
        assert ui.board.count(ARROW) == 2

        ui.undo()
        assert ui.turn == WHITE, "悔棋后应回到人类回合"
        assert ui.board == initial_board()
        assert ui.board.count(ARROW) == 0
    finally:
        pygame.quit()


def _game_over_ui():
    """构造一个“白方再走一步就获胜”的局面：黑方棋子被围死在 (0,0)。"""
    ui = GameUI(mode="pvp")
    board = empty_board()
    board[idx(4, 4)] = WHITE
    board[idx(0, 0)] = BLACK
    for r in range(0, 2):
        for c in range(0, 2):
            if (r, c) != (0, 0):
                board[idx(r, c)] = ARROW
    ui.board = board
    dst, arrow = _first_move(ui, (4, 4))
    ui.click_cell(4, 4)
    ui.click_cell(*dst)
    ui.click_cell(*arrow)
    return ui


def test_game_over_dialog_cancel():
    """终局弹窗：取消只关掉弹窗，棋局保持已结束；弹窗打开时棋盘不响应点击。"""
    ui = _game_over_ui()
    try:
        assert ui.game_over and ui.show_result and ui.result == WHITE_WIN
        buttons = {action: rect for rect, action, _ in ui.dialog_buttons()}
        assert set(buttons) == {"cancel", "again"}
        ui._render()

        before = ui.board[:]
        x, y = ui.cell_to_xy(4, 5)
        ui.handle_click((x + 20, y + 20))
        assert ui.selected is None and ui.board == before, "弹窗打开时棋盘不应响应"

        ui.handle_click(buttons["cancel"].center)
        assert not ui.show_result and ui.game_over and ui.board == before
    finally:
        pygame.quit()


def test_game_over_dialog_again_restarts():
    """终局弹窗：再来一局真的会重开（棋盘、回合、历史全部复位）。"""
    ui = _game_over_ui()
    try:
        assert ui.game_over and ui.show_result
        again = next(rect for rect, action, _ in ui.dialog_buttons() if action == "again")
        ui.handle_click(again.center)
        assert not ui.show_result and not ui.game_over
        assert ui.board == initial_board() and ui.turn == WHITE and ui.history == []
    finally:
        pygame.quit()
