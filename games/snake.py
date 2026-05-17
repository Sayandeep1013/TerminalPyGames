import curses
import random
import time
from collections import deque


class SnakeGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.h, self.w = stdscr.getmaxyx()
        self.gh = self.h - 5        # game grid height
        self.gw = (self.w - 4) // 2 * 2  # even width for chars
        self.oy, self.ox = 2, 2     # grid offset
        self._init_colors()
        self.reset()

    def _init_colors(self):
        curses.init_pair(1, curses.COLOR_GREEN,   -1)  # snake body
        curses.init_pair(2, curses.COLOR_WHITE,   -1)  # border / ui
        curses.init_pair(3, curses.COLOR_RED,     -1)  # food
        curses.init_pair(4, curses.COLOR_YELLOW,  -1)  # score
        curses.init_pair(5, curses.COLOR_CYAN,    -1)  # hints
        curses.init_pair(6, curses.COLOR_MAGENTA, -1)  # head

    def reset(self):
        my, mx = self.gh // 2, self.gw // 2
        self.snake = deque([(my, mx), (my, mx - 1), (my, mx - 2)])
        self.direction = (0, 1)
        self.next_dir = (0, 1)
        self.score = 0
        self.game_over = False
        self.paused = False
        self._place_food()

    def _place_food(self):
        occupied = set(self.snake)
        while True:
            pos = (random.randint(1, self.gh - 2), random.randint(1, self.gw - 2))
            if pos not in occupied:
                self.food = pos
                return

    def _draw_border(self):
        s = self.stdscr
        oy, ox, gh, gw = self.oy, self.ox, self.gh, self.gw
        c = curses.color_pair(2)
        for y in range(gh):
            try:
                s.addch(oy + y, ox,        '|', c)
                s.addch(oy + y, ox + gw + 1, '|', c)
            except curses.error:
                pass
        for x in range(gw + 2):
            try:
                s.addch(oy - 1,  ox + x, '-', c)
                s.addch(oy + gh, ox + x, '-', c)
            except curses.error:
                pass
        for corner_y, corner_x, ch in [
            (oy - 1, ox, '+'), (oy - 1, ox + gw + 1, '+'),
            (oy + gh, ox, '+'), (oy + gh, ox + gw + 1, '+'),
        ]:
            try:
                s.addch(corner_y, corner_x, ch, c)
            except curses.error:
                pass

    def draw(self):
        s = self.stdscr
        s.erase()
        self._draw_border()

        # food
        fy, fx = self.food
        try:
            s.addch(self.oy + fy, self.ox + 1 + fx, '@', curses.color_pair(3) | curses.A_BOLD)
        except curses.error:
            pass

        # snake
        for i, (sy, sx) in enumerate(self.snake):
            ch = 'O' if i == 0 else 'o'
            cp = curses.color_pair(6) if i == 0 else curses.color_pair(1)
            try:
                s.addch(self.oy + sy, self.ox + 1 + sx, ch, cp | curses.A_BOLD)
            except curses.error:
                pass

        # header
        title = " SNAKE "
        score_str = f" Score: {self.score} "
        try:
            s.addstr(0, 2, title, curses.color_pair(4) | curses.A_BOLD)
            s.addstr(0, self.w // 2 - len(score_str) // 2, score_str, curses.color_pair(4))
        except curses.error:
            pass

        hint = " WASD/Arrows:Move  P:Pause  Q:Quit "
        try:
            s.addstr(self.h - 2, max(0, self.w // 2 - len(hint) // 2), hint, curses.color_pair(5))
        except curses.error:
            pass

        if self.paused:
            msg = "  PAUSED — press P to continue  "
            try:
                s.addstr(self.h // 2, self.w // 2 - len(msg) // 2, msg,
                         curses.color_pair(4) | curses.A_BOLD)
            except curses.error:
                pass

        if self.game_over:
            self._draw_game_over()

        s.refresh()

    def _draw_game_over(self):
        s = self.stdscr
        lines = [
            ("GAME OVER", curses.color_pair(3) | curses.A_BOLD),
            (f"Score: {self.score}", curses.color_pair(4)),
            ("R: Restart    Q: Main Menu", curses.color_pair(5)),
        ]
        cy = self.h // 2 - 1
        for i, (msg, attr) in enumerate(lines):
            try:
                s.addstr(cy + i, self.w // 2 - len(msg) // 2, msg, attr)
            except curses.error:
                pass

    def _handle_key(self, key):
        DIR = {
            curses.KEY_UP:    (-1,  0), ord('w'): (-1,  0), ord('W'): (-1,  0),
            curses.KEY_DOWN:  ( 1,  0), ord('s'): ( 1,  0), ord('S'): ( 1,  0),
            curses.KEY_LEFT:  ( 0, -1), ord('a'): ( 0, -1), ord('A'): ( 0, -1),
            curses.KEY_RIGHT: ( 0,  1), ord('d'): ( 0,  1), ord('D'): ( 0,  1),
        }
        if key in (ord('q'), ord('Q')):
            return False
        if key in (ord('p'), ord('P')):
            self.paused = not self.paused
            return True
        if key in (ord('r'), ord('R')) and self.game_over:
            self.reset()
            return True
        if key in DIR:
            nd = DIR[key]
            # prevent 180-degree reversal
            if nd[0] + self.direction[0] != 0 or nd[1] + self.direction[1] != 0:
                self.next_dir = nd
        return True

    def _update(self):
        self.direction = self.next_dir
        hy, hx = self.snake[0]
        ny, nx = hy + self.direction[0], hx + self.direction[1]

        if ny <= 0 or ny >= self.gh - 1 or nx <= 0 or nx >= self.gw - 1:
            self.game_over = True
            return
        if (ny, nx) in set(self.snake):
            self.game_over = True
            return

        self.snake.appendleft((ny, nx))
        if (ny, nx) == self.food:
            self.score += 10
            self._place_food()
        else:
            self.snake.pop()

    def run(self):
        s = self.stdscr
        s.nodelay(True)
        s.keypad(True)

        frame_time = 0.02
        step_interval = 0.15
        last_step = time.time()

        while True:
            key = s.getch()
            if not self._handle_key(key):
                break

            now = time.time()
            if not self.paused and not self.game_over:
                if now - last_step >= step_interval:
                    self._update()
                    last_step = now
                    step_interval = max(0.06, 0.15 - self.score * 0.0008)

            self.draw()
            time.sleep(frame_time)
