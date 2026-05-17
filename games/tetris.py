import curses
import random
import time

BW, BH = 10, 20  # board width / height

# Each piece: list of rotation states, each a list of (row, col) offsets
PIECES = {
    'I': [[(0,0),(0,1),(0,2),(0,3)],
          [(0,0),(1,0),(2,0),(3,0)]],
    'O': [[(0,0),(0,1),(1,0),(1,1)]],
    'T': [[(0,1),(1,0),(1,1),(1,2)],
          [(0,0),(1,0),(1,1),(2,0)],
          [(0,0),(0,1),(0,2),(1,1)],
          [(0,1),(1,1),(1,0),(2,1)]],
    'S': [[(0,1),(0,2),(1,0),(1,1)],
          [(0,0),(1,0),(1,1),(2,1)]],
    'Z': [[(0,0),(0,1),(1,1),(1,2)],
          [(0,1),(1,0),(1,1),(2,0)]],
    'J': [[(0,0),(1,0),(1,1),(1,2)],
          [(0,0),(0,1),(1,0),(2,0)],
          [(0,0),(0,1),(0,2),(1,2)],
          [(0,1),(1,1),(2,0),(2,1)]],
    'L': [[(0,2),(1,0),(1,1),(1,2)],
          [(0,0),(1,0),(2,0),(2,1)],
          [(0,0),(0,1),(0,2),(1,0)],
          [(0,0),(0,1),(1,1),(2,1)]],
}

# Color pair indices per piece (1-7)
PIECE_COLOR = {'I': 1, 'O': 2, 'T': 3, 'S': 4, 'Z': 5, 'J': 6, 'L': 7}
SCORE_TABLE = [0, 100, 300, 500, 800]  # 0-4 lines cleared


class TetrisGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.h, self.w = stdscr.getmaxyx()
        # Board rendered at 2 chars per cell wide
        self.bx = max(1, self.w // 2 - BW - 2)
        self.by = max(1, (self.h - BH - 2) // 2)
        self._init_colors()
        self.reset()

    def _init_colors(self):
        curses.init_pair(1, curses.COLOR_CYAN,    -1)  # I
        curses.init_pair(2, curses.COLOR_YELLOW,  -1)  # O
        curses.init_pair(3, curses.COLOR_MAGENTA, -1)  # T
        curses.init_pair(4, curses.COLOR_GREEN,   -1)  # S
        curses.init_pair(5, curses.COLOR_RED,     -1)  # Z
        curses.init_pair(6, curses.COLOR_BLUE,    -1)  # J
        curses.init_pair(7, curses.COLOR_WHITE,   -1)  # L
        curses.init_pair(8, curses.COLOR_WHITE,   -1)  # UI chrome

    def reset(self):
        self.board = [[0] * BW for _ in range(BH)]
        self.score = 0
        self.level = 1
        self.lines = 0
        self.game_over = False
        self.paused = False
        self.bag = []
        self._next_piece()           # sets self.next_piece = first piece
        self.piece = self.next_piece # promote to current
        self._next_piece()           # sets self.next_piece = preview
        self.piece_x = BW // 2 - 2
        self.piece_y = 0
        self.rot = 0

    def _next_piece(self):
        if not self.bag:
            self.bag = list(PIECES.keys())
            random.shuffle(self.bag)
        t = self.bag.pop()
        self.next_piece = t

    def _cells(self, t, rot, py, px):
        shapes = PIECES[t]
        return [(py + dr, px + dc) for dr, dc in shapes[rot % len(shapes)]]

    def _valid(self, t, rot, py, px):
        for r, c in self._cells(t, rot, py, px):
            if c < 0 or c >= BW or r >= BH:
                return False
            if r >= 0 and self.board[r][c]:
                return False
        return True

    def _lock(self):
        color = PIECE_COLOR[self.piece]
        for r, c in self._cells(self.piece, self.rot, self.piece_y, self.piece_x):
            if r >= 0:
                self.board[r][c] = color

        # clear full lines
        full = [i for i, row in enumerate(self.board) if all(row)]
        for i in full:
            del self.board[i]
            self.board.insert(0, [0] * BW)

        n = len(full)
        self.lines += n
        self.score += SCORE_TABLE[n] * self.level
        self.level = self.lines // 10 + 1

        self.piece = self.next_piece
        self._next_piece()
        self.piece_x = BW // 2 - 2
        self.piece_y = 0
        self.rot = 0
        if not self._valid(self.piece, self.rot, self.piece_y, self.piece_x):
            self.game_over = True

    def _ghost_y(self):
        gy = self.piece_y
        while self._valid(self.piece, self.rot, gy + 1, self.piece_x):
            gy += 1
        return gy

    def _draw_cell(self, screen_r, screen_c, color_pair, char='[]'):
        try:
            self.stdscr.addstr(screen_r, screen_c, char, curses.color_pair(color_pair) | curses.A_BOLD)
        except curses.error:
            pass

    def draw(self):
        s = self.stdscr
        s.erase()
        bx, by = self.bx, self.by
        cw = curses.color_pair(8)

        # Border
        for y in range(BH + 2):
            try:
                s.addch(by + y, bx,          '|', cw)
                s.addch(by + y, bx + BW*2+1, '|', cw)
            except curses.error:
                pass
        for x in range(BW * 2 + 2):
            try:
                s.addch(by,        bx + x, '-', cw)
                s.addch(by + BH+1, bx + x, '-', cw)
            except curses.error:
                pass

        # Board cells
        for r in range(BH):
            for c in range(BW):
                sx = bx + 1 + c * 2
                sy = by + 1 + r
                if self.board[r][c]:
                    self._draw_cell(sy, sx, self.board[r][c])
                else:
                    try:
                        s.addstr(sy, sx, '  ')
                    except curses.error:
                        pass

        # Ghost piece
        if not self.game_over:
            gy = self._ghost_y()
            col = PIECE_COLOR[self.piece]
            for r, c in self._cells(self.piece, self.rot, gy, self.piece_x):
                if 0 <= r < BH:
                    try:
                        s.addstr(by+1+r, bx+1+c*2, '::',
                                 curses.color_pair(col))
                    except curses.error:
                        pass

            # Active piece
            for r, c in self._cells(self.piece, self.rot, self.piece_y, self.piece_x):
                if 0 <= r < BH:
                    self._draw_cell(by+1+r, bx+1+c*2, col)

        # Info panel
        ix = bx + BW * 2 + 4
        info = [
            ("TETRIS", 8, curses.A_BOLD),
            ("", 8, 0),
            (f"Score  {self.score:>7}", 2, 0),
            (f"Level  {self.level:>7}", 4, 0),
            (f"Lines  {self.lines:>7}", 4, 0),
        ]
        for i, (text, cp, attr) in enumerate(info):
            try:
                s.addstr(by + i, ix, text, curses.color_pair(cp) | attr)
            except curses.error:
                pass

        # Next piece preview
        try:
            s.addstr(by + 6, ix, "NEXT", curses.color_pair(8) | curses.A_BOLD)
        except curses.error:
            pass
        np_shapes = PIECES[self.next_piece]
        np_color = PIECE_COLOR[self.next_piece]
        for dr, dc in np_shapes[0]:
            try:
                s.addstr(by + 8 + dr, ix + dc * 2, '[]',
                         curses.color_pair(np_color) | curses.A_BOLD)
            except curses.error:
                pass

        controls = [
            (by + 14, "←→  Move"),
            (by + 15, "↑   Rotate"),
            (by + 16, "↓   Soft drop"),
            (by + 17, "Spc Hard drop"),
            (by + 18, "P   Pause"),
            (by + 19, "Q   Quit"),
        ]
        for row, text in controls:
            try:
                s.addstr(row, ix, text, curses.color_pair(5))
            except curses.error:
                pass

        if self.paused:
            msg = "  PAUSED — P to continue  "
            try:
                s.addstr(self.h // 2, self.w // 2 - len(msg) // 2, msg,
                         curses.color_pair(4) | curses.A_BOLD)
            except curses.error:
                pass

        if self.game_over:
            lines = [
                ("GAME OVER", curses.color_pair(5) | curses.A_BOLD),
                (f"Score: {self.score}", curses.color_pair(2)),
                ("R: Restart    Q: Main Menu", curses.color_pair(4)),
            ]
            gy2 = by + BH // 2
            for i, (msg, attr) in enumerate(lines):
                try:
                    s.addstr(gy2 + i, bx + BW - len(msg)//2, msg, attr)
                except curses.error:
                    pass

        s.refresh()

    def run(self):
        s = self.stdscr
        s.nodelay(True)
        s.keypad(True)

        drop_interval = 0.5
        last_drop = time.time()
        soft = False

        while True:
            key = s.getch()

            if key in (ord('q'), ord('Q')):
                break
            elif key in (ord('p'), ord('P')):
                self.paused = not self.paused
            elif self.game_over:
                if key in (ord('r'), ord('R')):
                    self.reset()
            elif not self.paused:
                if key == curses.KEY_LEFT:
                    if self._valid(self.piece, self.rot, self.piece_y, self.piece_x - 1):
                        self.piece_x -= 1
                elif key == curses.KEY_RIGHT:
                    if self._valid(self.piece, self.rot, self.piece_y, self.piece_x + 1):
                        self.piece_x += 1
                elif key == curses.KEY_UP:
                    nr = (self.rot + 1) % len(PIECES[self.piece])
                    if self._valid(self.piece, nr, self.piece_y, self.piece_x):
                        self.rot = nr
                    # wall kick attempt
                    elif self._valid(self.piece, nr, self.piece_y, self.piece_x + 1):
                        self.piece_x += 1
                        self.rot = nr
                    elif self._valid(self.piece, nr, self.piece_y, self.piece_x - 1):
                        self.piece_x -= 1
                        self.rot = nr
                elif key == curses.KEY_DOWN:
                    soft = True
                elif key == ord(' '):
                    while self._valid(self.piece, self.rot, self.piece_y + 1, self.piece_x):
                        self.piece_y += 1
                        self.score += 2
                    self._lock()

            now = time.time()
            interval = max(0.05, drop_interval / self.level)
            if soft:
                interval = 0.05
                soft = False

            if not self.paused and not self.game_over and now - last_drop >= interval:
                if self._valid(self.piece, self.rot, self.piece_y + 1, self.piece_x):
                    self.piece_y += 1
                else:
                    self._lock()
                last_drop = now

            self.draw()
            time.sleep(0.02)
