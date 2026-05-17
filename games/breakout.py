import curses
import time
import math

# Brick layout: rows x cols, colors per row
BRICK_ROWS  = 6
BRICK_COLS  = 14
BRICK_W     = 4   # chars wide per brick
BRICK_H     = 1   # chars tall per brick
BRICK_VALS  = [8, 8, 6, 6, 4, 4]   # score per row (top→bottom)
BRICK_COLORS = [3, 5, 4, 7, 2, 6]  # color pairs per row


class BreakoutGame:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.h, self.w = stdscr.getmaxyx()
        self._init_colors()
        self.reset()

    def _init_colors(self):
        curses.init_pair(1, curses.COLOR_WHITE,   -1)  # paddle
        curses.init_pair(2, curses.COLOR_CYAN,    -1)  # ball / row color
        curses.init_pair(3, curses.COLOR_RED,     -1)  # row 1
        curses.init_pair(4, curses.COLOR_YELLOW,  -1)  # row 3 / score
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)  # row 2
        curses.init_pair(6, curses.COLOR_BLUE,    -1)  # row 6
        curses.init_pair(7, curses.COLOR_GREEN,   -1)  # row 4
        curses.init_pair(8, curses.COLOR_WHITE,   -1)  # ui

    def reset(self):
        # Play field dimensions (in character cells)
        self.fw = BRICK_COLS * BRICK_W + 2   # field width including borders
        self.fh = self.h - 4                  # field height
        self.fx = max(0, (self.w - self.fw) // 2)  # field left x
        self.fy = 2                           # field top y

        # Paddle
        self.pad_w = 7
        self.pad_x = float((self.fw - self.pad_w) // 2)
        self.pad_y = self.fh - 2  # row inside field

        # Ball (float position inside field, 0-indexed, origin at field interior)
        self.ball_x = float((self.fw - 2) // 2)
        self.ball_y = float(self.pad_y - 1)
        angle = math.radians(-60)
        speed = 18.0  # cells per second
        self.ball_vx = speed * math.cos(angle)
        self.ball_vy = speed * math.sin(angle)

        # Bricks: list of [row, col, alive, color_pair, score]
        self.bricks = []
        for br in range(BRICK_ROWS):
            for bc in range(BRICK_COLS):
                self.bricks.append([br, bc, True, BRICK_COLORS[br], BRICK_VALS[br]])

        self.lives = 3
        self.score = 0
        self.game_over = False
        self.won = False
        self.paused = False
        self.launched = False
        self.level = 1

    def _brick_rect(self, br, bc):
        # Returns (top_y, left_x, h, w) inside field interior coords
        top  = 2 + br * BRICK_H
        left = bc * BRICK_W
        return top, left, BRICK_H, BRICK_W

    def _update(self, dt):
        if not self.launched:
            # Ball sticks to paddle before launch
            self.ball_x = self.pad_x + self.pad_w / 2.0
            self.ball_y = float(self.pad_y - 1)
            return

        fw_inner = self.fw - 2  # inner field width (0 to fw_inner-1)

        nx = self.ball_x + self.ball_vx * dt
        ny = self.ball_y + self.ball_vy * dt

        # Left / right walls
        if nx < 0:
            nx = -nx
            self.ball_vx = abs(self.ball_vx)
        if nx >= fw_inner:
            nx = 2 * fw_inner - nx - 0.001
            self.ball_vx = -abs(self.ball_vx)

        # Top wall
        if ny < 0:
            ny = -ny
            self.ball_vy = abs(self.ball_vy)

        # Bottom — lose life
        if ny >= self.fh - 1:
            self.lives -= 1
            if self.lives <= 0:
                self.game_over = True
            else:
                self.launched = False
                self.ball_x = self.pad_x + self.pad_w / 2.0
                self.ball_y = float(self.pad_y - 1)
                angle = math.radians(-60)
                speed = 18.0 + self.level * 2
                self.ball_vx = speed * math.cos(angle)
                self.ball_vy = speed * math.sin(angle)
            return

        # Paddle collision
        pad_top = float(self.pad_y)
        pad_left = self.pad_x
        pad_right = self.pad_x + self.pad_w - 1
        if (pad_top - 0.5 <= ny <= pad_top + 0.5
                and pad_left - 0.5 <= nx <= pad_right + 0.5):
            # Reflect with angle based on hit position
            rel = (nx - pad_left) / self.pad_w - 0.5   # -0.5 to 0.5
            angle = math.radians(-75 + rel * 120)
            speed = math.hypot(self.ball_vx, self.ball_vy)
            self.ball_vx = speed * math.cos(angle)
            self.ball_vy = -abs(speed * math.sin(angle))
            ny = pad_top - 0.5

        # Brick collisions
        bx_i = round(nx)
        by_i = round(ny)
        hit = False
        for brick in self.bricks:
            if not brick[2]:
                continue
            br, bc = brick[0], brick[1]
            top, left, bh, bw = self._brick_rect(br, bc)
            # Expand by 0.5 for collision tolerance
            if (top - 0.5 <= by_i <= top + bh - 0.5 and
                    left - 0.5 <= bx_i <= left + bw - 0.5):
                brick[2] = False
                self.score += brick[4]
                # Determine bounce axis
                # vertical or horizontal hit?
                prev_by = self.ball_y
                if not (top - 0.5 <= prev_by <= top + bh - 0.5):
                    self.ball_vy = -self.ball_vy
                else:
                    self.ball_vx = -self.ball_vx
                hit = True
                break

        self.ball_x = nx
        self.ball_y = ny

        # Win check
        if all(not b[2] for b in self.bricks):
            self.won = True
            self.game_over = True

    def draw(self):
        s = self.stdscr
        s.erase()
        fx, fy, fw, fh = self.fx, self.fy, self.fw, self.fh
        cw = curses.color_pair(8)

        # Border
        for y in range(fh + 1):
            try:
                s.addch(fy + y, fx,        '|', cw)
                s.addch(fy + y, fx + fw - 1, '|', cw)
            except curses.error:
                pass
        for x in range(fw):
            try:
                s.addch(fy - 1, fx + x, '-', cw)
            except curses.error:
                pass

        # Bricks
        for brick in self.bricks:
            if not brick[2]:
                continue
            br, bc, _, cp, _ = brick
            top, left, bh, bw = self._brick_rect(br, bc)
            label = '[' + '=' * (BRICK_W - 2) + ']'
            sy = fy + top
            sx = fx + 1 + left
            try:
                s.addstr(sy, sx, label, curses.color_pair(cp) | curses.A_BOLD)
            except curses.error:
                pass

        # Paddle
        pad_sx = fx + 1 + round(self.pad_x)
        pad_sy = fy + self.pad_y
        paddle_str = '=' * self.pad_w
        try:
            s.addstr(pad_sy, pad_sx, paddle_str, curses.color_pair(1) | curses.A_BOLD)
        except curses.error:
            pass

        # Ball
        ball_sx = fx + 1 + round(self.ball_x)
        ball_sy = fy + round(self.ball_y)
        try:
            s.addch(ball_sy, ball_sx, 'O', curses.color_pair(2) | curses.A_BOLD)
        except curses.error:
            pass

        # HUD
        lives_str = "O " * self.lives
        hud = f" Score: {self.score}   Lives: {lives_str}"
        try:
            s.addstr(0, max(0, self.w // 2 - len(hud) // 2),
                     hud, curses.color_pair(4) | curses.A_BOLD)
        except curses.error:
            pass

        if not self.launched and not self.game_over:
            msg = " Press SPACE to launch! "
            try:
                s.addstr(self.h // 2 + 2, self.w // 2 - len(msg) // 2,
                         msg, curses.color_pair(4))
            except curses.error:
                pass

        hint = " ←→/AD: Move paddle   Space: Launch   P: Pause   Q: Quit "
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

        pad_speed = 40.0  # cells per second — matches ball speed
        last_t = time.time()

        while True:
            key = s.getch()

            if key in (ord('q'), ord('Q')):
                break
            if key in (ord('p'), ord('P')):
                self.paused = not self.paused
            if key in (ord('r'), ord('R')) and self.game_over:
                self.reset()

            if not self.paused and not self.game_over:
                now = time.time()
                dt = now - last_t
                last_t = now

                fw_inner = self.fw - 2
                if key in (curses.KEY_LEFT, ord('a'), ord('A')):
                    self.pad_x = max(0, self.pad_x - pad_speed * dt)
                elif key in (curses.KEY_RIGHT, ord('d'), ord('D')):
                    self.pad_x = min(fw_inner - self.pad_w, self.pad_x + pad_speed * dt)
                elif key == ord(' ') and not self.launched:
                    self.launched = True

                self._update(dt)
            else:
                last_t = time.time()

            self.draw()
            time.sleep(0.016)  # ~60 fps
