"""Integration checks for the merged desktop game."""
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from board import BLACK, WHITE, ARROW, initial_board
from rule import legal_moves
from ui import GameUI, LEVELS


@pytest.fixture
def game():
    ui = GameUI(mode="pvp")
    yield ui
    ui.stop_search.set()
    pygame.quit()


def play(game, move):
    for cell in (move.src, move.dst, move.arrow):
        x, y = game.cell_to_xy(*cell)
        game.handle_click((x + 20, y + 20))


def press(game, name, option=None):
    button = next(rect for rect, group, value, _ in game.controls()
                  if (group, value) == (name, option))
    game.handle_click(button.center)


def test_complete_game(game):
    rng = random.Random(42)
    for step in range(92):
        play(game, rng.choice(legal_moves(game.board, game.turn)))
        assert game.board.count(ARROW) == step + 1
        if game.game_over:
            break
    assert game.game_over
    assert game.show_result, "终局后应弹出结算弹窗"
    game._render()
    again = next(rect for rect, action, _ in game.dialog_buttons() if action == "again")
    game.handle_click(again.center)
    assert game.board == initial_board()
    assert not game.game_over and not game.show_result


@pytest.mark.parametrize("level", LEVELS)
def test_panel_and_background_search(game, level):
    press(game, 0, "pve")
    press(game, 1, BLACK)
    press(game, 2, level)
    press(game, "start")
    assert (game.mode, game.human_color, game.difficulty) == ("pve", BLACK, level)
    game._start_ai_move()
    game._render()
    assert game.ai_result.result(timeout=15) in legal_moves(game.board, WHITE)
    game._finish_ai_move()
    assert game.turn == BLACK and game.board.count(ARROW) == 1


@pytest.mark.parametrize("action", ["undo", "restart"])
def test_cancel_search(game, action):
    press(game, 0, "pve")
    press(game, 2, "expert")
    press(game, "start")
    play(game, legal_moves(game.board, WHITE)[0])
    game._start_ai_move()
    old = game.ai_thread
    if action == "undo":
        press(game, "undo")
    else:
        game.new_game()
    old.join(timeout=2)
    assert not old.is_alive()
    assert not game.ai_thinking and game.board == initial_board()

