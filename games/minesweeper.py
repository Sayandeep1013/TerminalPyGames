import curses
import random
import time
from collections import deque

HIDDEN   = 0
REVEALED = 1
FLAGGED  = 2

# Difficulties: (rows, cols, mines)
DIFFICULTIES = {
    'E': (9,  9,  10, "Easy    9x9  10 mines"),
    'M': (16, 16, 40, "Medium 16x16  40 mines"),
    'H': (16, 30, 99, "Hard   16x30  99 mines"),
}

NUM_COLORS = [0, 4, 6, 3, 2, 5, 1, 7, 8]  # color pairs for counts 0-8


class MinesweeperGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.h, self.w = stdscr.getmaxyx()
        self._init_colors()
        self._choose_difficulty()

    def _init_colors(self):
        curses.init_pair(1, curses.COLOR_CYAN,    -1)
        curses.init_pair(2, curses.COLOR_WHITE,   -1)
        curses.init_pair(3, curses.COLOR_RED,     -1)
        curses.init_pair(4, curses.COLOR_YELLOW,  -1)
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)
        curses.init_pair(6, curses.COLOR_BLUE,    -1)
        curses.init_pair(7, curses.COLOR_GREEN,   -1)
        curses.init_pair(8, curses.COLOR_WHITE,   -1)

    def _choose_difficulty(self):
        s = self.stdscr
        s.nodelay(False)
        s.keypad(True)
        sel = 0
        keys = ['E', 'M', 'H']
        while True:
            s.erase()
            try:
                s.addstr(self.h // 2 - 3, self.w // 2 - 15,
                         "MINESWEEPER — Choose Difficulty",
                         curses.color_pair(4) | curses.A_BOLD)
                for i, k in enumerate(keys):
                    _, _, _, desc = DIFFICULTIES[k]
                    attr = curses.A_BOLD | curses.A_REVERSE if i == sel else 0
                    s.addstr(self.h // 2 - 1 + i, self.w // 2 - 15,
                             f"  {'>' if i==sel else ' '}  {desc}  ",
                             curses.color_pair(2) | attr)
                s.addstr(self.h // 2 + 3, self.w // 2 - 15,
                         "↑↓ Navigate   Enter Select   Q Back",
                         curses.color_pair(5))
            except curses.error:
                pass
            s.refresh()
            key = s.getch()
            if key == curses.KEY_UP:
                sel = (sel - 1) % 3
            elif key == curses.KEY_DOWN:
                sel = (sel + 1) % 3
            elif key in (curses.KEY_ENTER, ord('\n'), ord('\r'), ord(' ')):
                r, c, m, _ = DIFFICULTIES[keys[sel]]
                self.reset(r, c, m)
                return
            elif key in (ord('q'), ord('Q')):
                self.quit = True
                return

    def reset(self, rows, cols, num_mines):
        self.rows = rows
        self.cols = cols
        self.num_mines = num_mines
        self.board = [[0] * cols for _ in range(rows)]
        self.state = [[HIDDEN] * cols for _ in range(rows)]
        self.flags = 0
        self.mines_placed = False
        self.game_over = False
        self.won = False
        self.start_time = None
        self.end_time = None
        self.cursor = (rows // 2, cols // 2)
        self.quit = False

        self.oy = max(1, (self.h - rows - 3) // 2)
        self.ox = max(1, (self.w - cols * 2 - 2) // 2)

    def _place_mines(self, safe_r, safe_c):
        safe = {(safe_r + dr, safe_c + dc)
                for dr in range(-1, 2) for dc in range(-1, 2)}
        pool = [(r, c) for r in range(self.rows) for c in range(self.cols)
                if (r, c) not in safe]
        for r, c in random.sample(pool, min(self.num_mines, len(pool))):
            self.board[r][c] = -1
        for r in range(self.rows):
            for c in range(self.cols):
                if self.board[r][c] == -1:
                    continue
                self.board[r][c] = sum(
                    1 for dr in range(-1, 2) for dc in range(-1, 2)
                    if 0 <= r+dr < self.rows and 0 <= c+dc < self.cols
                    and self.board[r+dr][c+dc] == -1
                )
        self.mines_placed = True
        self.start_time = time.time()

    def _reveal(self, r, c):
        queue = deque([(r, c)])
        while queue:
            r, c = queue.popleft()
            if not (0 <= r < self.rows and 0 <= c < self.cols):
                continue
            if self.state[r][c] != HIDDEN:
                continue
            self.state[r][c] = REVEALED
            if self.board[r][c] == -1:
                self.game_over = True
                self.end_time = time.time()
                for mr in range(self.rows):
                    for mc in range(self.cols):
                        if self.board[mr][mc] == -1:
                            self.state[mr][mc] = REVEALED
                return
            if self.board[r][c] == 0:
                for dr in range(-1, 2):
                    for dc in range(-1, 2):
                        queue.append((r + dr, c + dc))

    def _check_win(self):
        for r in range(self.rows):
            for c in range(self.cols):
                if self.board[r][c] != -1 and self.state[r][c] == HIDDEN:
                    return
        self.won = True
        self.game_over = True
        self.end_time = time.time()

    def draw(self):
        s = self.stdscr
        s.erase()
        oy, ox = self.oy, self.ox
        cr, cc = self.cursor

        for r in range(self.rows):
            for c in range(self.cols):
                sy = oy + r + 1
                sx = ox + c * 2 + 1
                st = self.state[r][c]
                v  = self.board[r][c]
                is_cur = (r == cr and c == cc)
                rev = curses.A_REVERSE if is_cur else 0

                if st == HIDDEN:
                    try:
                        s.addstr(sy, sx, '##', curses.color_pair(8) | rev)
                    except curses.error:
                        pass
                elif st == FLAGGED:
                    try:
                        s.addstr(sy, sx, '!F', curses.color_pair(3) | curses.A_BOLD | rev)
                    except curses.error:
                        pass
                elif v == -1:
                    attr = curses.color_pair(3) | curses.A_BOLD
                    try:
                        s.addstr(sy, sx, '**', attr)
                    except curses.error:
                        pass
                elif v == 0:
                    try:
                        s.addstr(sy, sx, '  ', rev)
                    except curses.error:
                        pass
                else:
                    cp = NUM_COLORS[v] if v <= 8 else 8
                    try:
                        s.addstr(sy, sx, f' {v}', curses.color_pair(cp) | curses.A_BOLD | rev)
                    except curses.error:
                        pass

        # Border
        for y in range(self.rows + 2):
            try:
                s.addch(oy + y, ox, '|', curses.color_pair(8))
                s.addch(oy + y, ox + self.cols * 2 + 1, '|', curses.color_pair(8))
            except curses.error:
                pass
        for x in range(self.cols * 2 + 2):
            try:
                s.addch(oy, ox + x, '-', curses.color_pair(8))
                s.addch(oy + self.rows + 1, ox + x, '-', curses.color_pair(8))
            except curses.error:
                pass

        # Status
        elapsed = int((self.end_time or time.time()) - self.start_time) if self.start_time else 0
        remaining = self.num_mines - self.flags
        status = f" Mines: {remaining}  Time: {elapsed}s "
        try:
            s.addstr(0, max(0, self.w // 2 - len(status) // 2),
                     status, curses.color_pair(4) | curses.A_BOLD)
        except curses.error:
            pass

        hint = " Arrows:Move  Enter/Space:Reveal  F:Flag  R:Restart  Q:Quit "
        try:
            s.addstr(self.h - 2, max(0, self.w // 2 - len(hint) // 2),
                     hint, curses.color_pair(5))
        except curses.error:
            pass

        if self.game_over:
            if self.won:
                msg = f" YOU WIN!  Time: {elapsed}s   R: Restart   Q: Quit "
                cp = curses.color_pair(7) | curses.A_BOLD
            else:
                msg = " BOOM! GAME OVER   R: Restart   Q: Quit "
                cp = curses.color_pair(3) | curses.A_BOLD
            try:
                s.addstr(self.h // 2, max(0, self.w // 2 - len(msg) // 2), msg, cp)
            except curses.error:
                pass

        s.refresh()

    def run(self):
        if getattr(self, 'quit', False):
            return
        s = self.stdscr
        s.nodelay(False)
        s.keypad(True)

        while True:
            self.draw()
            key = s.getch()

            if key in (ord('q'), ord('Q')):
                break
            if key in (ord('r'), ord('R')):
                self._choose_difficulty()
                if getattr(self, 'quit', False):
                    break
                continue

            if self.game_over:
                continue

            r, c = self.cursor
            if key == curses.KEY_UP    and r > 0:              self.cursor = (r-1, c)
            elif key == curses.KEY_DOWN  and r < self.rows - 1: self.cursor = (r+1, c)
            elif key == curses.KEY_LEFT  and c > 0:             self.cursor = (r, c-1)
            elif key == curses.KEY_RIGHT and c < self.cols - 1: self.cursor = (r, c+1)
            elif key in (ord(' '), ord('\n'), curses.KEY_ENTER, 10):
                if self.state[r][c] == HIDDEN:
                    if not self.mines_placed:
                        self._place_mines(r, c)
                    self._reveal(r, c)
                    if not self.game_over:
                        self._check_win()
            elif key in (ord('f'), ord('F')):
                if self.state[r][c] == HIDDEN:
                    self.state[r][c] = FLAGGED
                    self.flags += 1
                elif self.state[r][c] == FLAGGED:
                    self.state[r][c] = HIDDEN
                    self.flags -= 1
