import curses
import random
import time
from collections import deque

# Map legend: '#'=wall ' '=dot 'o'=power pellet ' '=empty (no dot)
RAW_MAP = [
    "############################",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o####.#####.##.#####.####o#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.##### ## #####.######",
    "######.##### ## #####.######",
    "######.##          ##.######",
    "######.## ###--### ##.######",
    "######.## #      # ##.######",
    "      .   #      #   .      ",
    "######.## #      # ##.######",
    "######.## ######## ##.######",
    "######.##          ##.######",
    "######.## ######## ##.######",
    "######.## ######## ##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#o..##................##..o#",
    "###.##.##.########.##.##.###",
    "###.##.##.########.##.##.###",
    "#......##....##....##......#",
    "#.##########.##.##########.#",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
]

GHOST_COLORS = [3, 5, 1, 6]  # Blinky, Pinky, Inky, Clyde color pairs
GHOST_CHARS  = ['B', 'P', 'I', 'C']

UP    = (-1,  0)
DOWN  = ( 1,  0)
LEFT  = ( 0, -1)
RIGHT = ( 0,  1)
DIRS  = [UP, DOWN, LEFT, RIGHT]

SCATTER_TIME  = 7.0
CHASE_TIME    = 20.0
FRIGHTENED_TIME = 8.0


def _bfs_next(grid, start, goals, walls='#', blocked=None):
    blocked = blocked or set()
    sr, sc = start
    queue = deque([(sr, sc, None)])
    visited = {(sr, sc)}
    rows, cols = len(grid), len(grid[0])
    while queue:
        r, c, first = queue.popleft()
        if (r, c) in goals:
            return first
        for dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if (0 <= nr < rows and 0 <= nc < cols
                    and (nr, nc) not in visited
                    and grid[nr][nc] != walls
                    and (nr, nc) not in blocked):
                visited.add((nr, nc))
                queue.append((nr, nc, first if first else (dr, dc)))
    return None


class Ghost:
    def __init__(self, r, c, color, char, scatter_target):
        self.r = float(r)
        self.c = float(c)
        self.home = (r, c)
        self.color = color
        self.char  = char
        self.scatter_target = scatter_target
        self.dir = UP
        self.mode = 'scatter'
        self.frightened = False
        self.eaten = False
        self.move_timer = 0.0
        self.speed = 0.3

    def reset(self):
        self.r, self.c = self.home
        self.frightened = False
        self.eaten = False
        self.mode = 'scatter'
        self.move_timer = 0.0

    def cell(self):
        return (round(self.r), round(self.c))


class PacManGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.h, self.w = stdscr.getmaxyx()
        self._init_colors()
        self.reset()

    def _init_colors(self):
        curses.init_pair(1, curses.COLOR_YELLOW,  -1)  # Pac-Man
        curses.init_pair(2, curses.COLOR_WHITE,   -1)  # dots / walls
        curses.init_pair(3, curses.COLOR_RED,     -1)  # Blinky
        curses.init_pair(4, curses.COLOR_CYAN,    -1)  # score / Inky
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)  # Pinky
        curses.init_pair(6, curses.COLOR_BLUE,    -1)  # Clyde / frightened
        curses.init_pair(7, curses.COLOR_GREEN,   -1)  # pellet
        curses.init_pair(8, curses.COLOR_WHITE,   -1)  # ui

    def reset(self):
        self.grid = [list(row) for row in RAW_MAP]
        self.rows = len(self.grid)
        self.cols = len(self.grid[0])

        self.oy = max(1, (self.h - self.rows - 2) // 2)
        self.ox = max(1, (self.w - self.cols - 2) // 2)

        # Count total dots for win condition
        self.total_dots = sum(
            row.count('.') + row.count('o')
            for row in self.grid
        )
        self.dots_eaten = 0

        self.pac_r = 23.0
        self.pac_c = 14.0
        self.pac_dir = LEFT
        self.next_dir = LEFT
        self.lives = 3
        self.score = 0
        self.game_over = False
        self.won = False
        self.paused = False

        self.ghosts = [
            Ghost(14, 13, GHOST_COLORS[0], GHOST_CHARS[0], (0, self.cols - 1)),
            Ghost(14, 14, GHOST_COLORS[1], GHOST_CHARS[1], (0, 0)),
            Ghost(15, 13, GHOST_COLORS[2], GHOST_CHARS[2], (self.rows - 1, self.cols - 1)),
            Ghost(15, 14, GHOST_COLORS[3], GHOST_CHARS[3], (self.rows - 1, 0)),
        ]

        self.frightened_timer = 0.0
        self.mode_timer = 0.0
        self.global_mode = 'scatter'  # 'scatter' | 'chase'

        self.eat_queue = []  # flash messages

    def _wall(self, r, c):
        r, c = round(r), round(c)
        if not (0 <= r < self.rows and 0 <= c < self.cols):
            return True
        return self.grid[r][c] == '#'

    def _pac_move(self, dt):
        # Try next_dir first, then current dir
        speed = 5.0  # cells per second
        dist = speed * dt

        for d in (self.next_dir, self.pac_dir):
            nr = self.pac_r + d[0] * dist
            nc = self.pac_c + d[1] * dist
            if not self._wall(nr, nc):
                self.pac_r = nr % self.rows
                self.pac_c = nc % self.cols
                self.pac_dir = d
                break

        # Eat dot
        pr, pc = round(self.pac_r), round(self.pac_c)
        cell = self.grid[pr][pc]
        if cell == '.':
            self.grid[pr][pc] = ' '
            self.score += 10
            self.dots_eaten += 1
        elif cell == 'o':
            self.grid[pr][pc] = ' '
            self.score += 50
            self.dots_eaten += 1
            self.frightened_timer = FRIGHTENED_TIME
            for g in self.ghosts:
                g.frightened = True
                g.eaten = False

        if self.dots_eaten >= self.total_dots:
            self.won = True
            self.game_over = True

    def _ghost_move(self, g, dt, pac_pos):
        g.move_timer -= dt
        if g.move_timer > 0:
            return
        g.move_timer = g.speed

        gr, gc = g.cell()
        pac_r, pac_c = pac_pos

        if g.frightened:
            # Random valid move
            valid = [(gr + dr, gc + dc) for dr, dc in DIRS
                     if not self._wall(gr + dr, gc + dc)
                     and (gr + dr, gc + dc) != (gr - g.dir[0], gc - g.dir[1])]
            if not valid:
                valid = [(gr + dr, gc + dc) for dr, dc in DIRS
                         if not self._wall(gr + dr, gc + dc)]
            if valid:
                nr, nc = random.choice(valid)
                g.dir = (nr - gr, nc - gc)
                g.r, g.c = float(nr), float(nc)
        else:
            if self.global_mode == 'scatter':
                target = {g.scatter_target}
            else:
                target = {(pac_r, pac_c)}

            move = _bfs_next(self.grid, (gr, gc), target)
            if move:
                g.dir = move
                g.r += move[0]
                g.c += move[1]
                g.r %= self.rows
                g.c %= self.cols

    def _check_collisions(self):
        pr, pc = round(self.pac_r), round(self.pac_c)
        for g in self.ghosts:
            gr, gc = g.cell()
            if abs(pr - gr) <= 1 and abs(pc - gc) <= 1:
                if g.frightened:
                    g.frightened = False
                    g.eaten = True
                    g.reset()
                    self.score += 200
                else:
                    self.lives -= 1
                    if self.lives <= 0:
                        self.game_over = True
                    else:
                        self._respawn()
                    return

    def _respawn(self):
        self.pac_r = 23.0
        self.pac_c = 14.0
        self.pac_dir = LEFT
        self.next_dir = LEFT
        for g in self.ghosts:
            g.reset()

    def draw(self):
        s = self.stdscr
        s.erase()
        oy, ox = self.oy, self.ox

        # Draw grid
        for r, row in enumerate(self.grid):
            for c, ch in enumerate(row):
                sy, sx = oy + r, ox + c
                try:
                    if ch == '#':
                        s.addch(sy, sx, '#', curses.color_pair(2))
                    elif ch == '.':
                        s.addch(sy, sx, '.', curses.color_pair(2))
                    elif ch == 'o':
                        s.addch(sy, sx, 'O', curses.color_pair(7) | curses.A_BOLD)
                    else:
                        s.addch(sy, sx, ' ')
                except curses.error:
                    pass

        # Draw ghosts
        for g in self.ghosts:
            gr, gc = g.cell()
            ch = '~' if g.frightened else g.char
            cp = 6 if g.frightened else g.color
            try:
                s.addch(oy + gr, ox + gc, ch, curses.color_pair(cp) | curses.A_BOLD)
            except curses.error:
                pass

        # Draw Pac-Man
        pr, pc = round(self.pac_r), round(self.pac_c)
        pac_chars = {UP: 'v', DOWN: '^', LEFT: '>', RIGHT: '<'}
        pac_ch = pac_chars.get(self.pac_dir, 'C')
        try:
            s.addch(oy + pr, ox + pc, pac_ch, curses.color_pair(1) | curses.A_BOLD)
        except curses.error:
            pass

        # HUD
        lives_str = "Lives: " + "O " * self.lives
        hud = f" Score: {self.score}   {lives_str}"
        try:
            s.addstr(0, max(0, self.w // 2 - len(hud) // 2),
                     hud, curses.color_pair(4) | curses.A_BOLD)
        except curses.error:
            pass

        hint = " Arrows/WASD:Move  P:Pause  Q:Quit "
        try:
            s.addstr(self.h - 2, max(0, self.w // 2 - len(hint) // 2),
                     hint, curses.color_pair(8))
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
            if self.won:
                msg = " YOU WIN!   R: Restart   Q: Quit "
                cp = curses.color_pair(7) | curses.A_BOLD
            else:
                msg = " GAME OVER   R: Restart   Q: Quit "
                cp = curses.color_pair(3) | curses.A_BOLD
            try:
                s.addstr(self.h // 2, max(0, self.w // 2 - len(msg) // 2), msg, cp)
            except curses.error:
                pass

        s.refresh()

    def run(self):
        s = self.stdscr
        s.nodelay(True)
        s.keypad(True)

        last_t = time.time()
        DIR_MAP = {
            curses.KEY_UP:    UP,    ord('w'): UP,    ord('W'): UP,
            curses.KEY_DOWN:  DOWN,  ord('s'): DOWN,  ord('S'): DOWN,
            curses.KEY_LEFT:  LEFT,  ord('a'): LEFT,  ord('A'): LEFT,
            curses.KEY_RIGHT: RIGHT, ord('d'): RIGHT,  ord('D'): RIGHT,
        }

        while True:
            key = s.getch()

            if key in (ord('q'), ord('Q')):
                break
            if key in (ord('p'), ord('P')):
                self.paused = not self.paused
            if key in (ord('r'), ord('R')) and self.game_over:
                self.reset()
            if key in DIR_MAP:
                self.next_dir = DIR_MAP[key]

            now = time.time()
            dt = now - last_t
            last_t = now

            if not self.paused and not self.game_over:
                # Update mode timer
                self.mode_timer += dt
                if self.global_mode == 'scatter' and self.mode_timer >= SCATTER_TIME:
                    self.global_mode = 'chase'
                    self.mode_timer = 0.0
                elif self.global_mode == 'chase' and self.mode_timer >= CHASE_TIME:
                    self.global_mode = 'scatter'
                    self.mode_timer = 0.0

                if self.frightened_timer > 0:
                    self.frightened_timer -= dt
                    if self.frightened_timer <= 0:
                        for g in self.ghosts:
                            g.frightened = False

                pac_pos = (round(self.pac_r), round(self.pac_c))
                self._pac_move(dt)
                for g in self.ghosts:
                    self._ghost_move(g, dt, pac_pos)
                self._check_collisions()

            self.draw()
            time.sleep(0.033)  # ~30 fps
