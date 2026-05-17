# -*- coding: utf-8 -*-
import sys
import curses

from games.snake import SnakeGame
from games.tetris import TetrisGame
from games.minesweeper import MinesweeperGame
from games.pacman import PacManGame
from games.breakout import BreakoutGame

GAMES = [
    ("Snake",       "Classic snake -- eat, grow, don't bite yourself", SnakeGame),
    ("Tetris",      "Stack falling pieces, clear lines",               TetrisGame),
    ("Minesweeper", "Find all mines without triggering one",           MinesweeperGame),
    ("Pac-Man",     "Eat dots, dodge ghosts, chomp power pellets",     PacManGame),
    ("Breakout",    "Bounce the ball, smash all bricks",               BreakoutGame),
    ("Quit",        "Exit the collection",                             None),
]

LOGO = [
    r" _____ _____ ____  __  __ ___ _   _    _    _     ",
    r"|_   _| ____|  _ \|  \/  |_ _| \ | |  / \  | |   ",
    r"  | | |  _| | |_) | |\/| || ||  \| | / _ \ | |   ",
    r"  | | | |___|  _ <| |  | || || |\  |/ ___ \| |___",
    r"  |_| |_____|_| \_\_|  |_|___|_| \_/_/   \_\_____|",
    r"",
    r" ____  __   _  ____    _    __  __ _____ ____  ",
    r"|  _ \ \ \ / |/ ___|  / \  |  \/  | ____/ ___| ",
    r"| |_) | \ V /| |  _  / _ \ | |\/| |  _| \___ \ ",
    r"|  __/   | | | |_| |/ ___ \| |  | | |___ ___) |",
    r"|_|      |_|  \____/_/   \_\_|  |_|_____|____/ ",
]


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_GREEN,   -1)  # selected item
    curses.init_pair(2, curses.COLOR_WHITE,   -1)  # normal item
    curses.init_pair(3, curses.COLOR_CYAN,    -1)  # logo
    curses.init_pair(4, curses.COLOR_YELLOW,  -1)  # description
    curses.init_pair(5, curses.COLOR_MAGENTA, -1)  # hint
    curses.init_pair(6, curses.COLOR_RED,     -1)  # quit


def draw_menu(stdscr, selected):
    stdscr.erase()
    h, w = stdscr.getmaxyx()

    logo_h = len(LOGO)
    total_h = logo_h + 2 + len(GAMES) * 2 + 3
    start_y = max(0, (h - total_h) // 2)

    for i, line in enumerate(LOGO):
        x = max(0, (w - len(line)) // 2)
        try:
            stdscr.addstr(start_y + i, x, line, curses.color_pair(3) | curses.A_BOLD)
        except curses.error:
            pass

    menu_y = start_y + logo_h + 2

    for i, (name, desc, _) in enumerate(GAMES):
        y = menu_y + i * 2
        label = "  {}  {}".format('>' if i == selected else ' ', name)
        color = 6 if name == "Quit" else (1 if i == selected else 2)
        attr = curses.A_BOLD if i == selected else 0

        x = max(0, w // 2 - 22)
        try:
            stdscr.addstr(y, x, label, curses.color_pair(color) | attr)
            if i == selected:
                stdscr.addstr(y, x + len(label) + 2, desc, curses.color_pair(4))
        except curses.error:
            pass

    hint = " Up/Down: Navigate   Enter: Select   Q: Quit "
    try:
        stdscr.addstr(h - 2, max(0, (w - len(hint)) // 2), hint, curses.color_pair(5))
    except curses.error:
        pass

    stdscr.refresh()


def main(stdscr):
    curses.curs_set(0)
    stdscr.keypad(True)
    init_colors()

    selected = 0

    while True:
        draw_menu(stdscr, selected)
        key = stdscr.getch()

        if key == curses.KEY_UP:
            selected = (selected - 1) % len(GAMES)
        elif key == curses.KEY_DOWN:
            selected = (selected + 1) % len(GAMES)
        elif key in (curses.KEY_ENTER, ord('\n'), ord('\r'), ord(' ')):
            name, _, GameClass = GAMES[selected]
            if GameClass is None:
                break
            try:
                game = GameClass(stdscr)
                game.run()
            except Exception:
                pass
            curses.curs_set(0)
            stdscr.keypad(True)
            init_colors()
        elif key in (ord('q'), ord('Q')):
            break


if __name__ == "__main__":
    curses.wrapper(main)
