"""NEON STACK: original falling-block arcade. Keyboard or FPGA serial controller."""
import argparse
import random
import sys
import pygame

W, H = 960, 720
COLS, ROWS, CELL = 10, 20, 28
OX, OY = 340, 76
BG = (10, 13, 29)
COLORS = [(0, 0, 0), (55, 223, 243), (249, 204, 76), (185, 105, 255),
          (91, 232, 145), (250, 100, 135), (75, 139, 255), (255, 153, 78)]
SHAPES = [
    [(0, 1), (1, 1), (2, 1), (3, 1)],
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
]

class Game:
    def __init__(self):
        self.best = 0
        self.run_id = 0
        self.restart()

    def restart(self):
        self.run_id += 1  # FPGA stopwatch restart epoch
        self.board = [[0] * COLS for _ in range(ROWS)]
        self.score = self.lines = 0
        self.level = 1
        self.over = self.paused = False
        self.hold = None
        self.hold_used = False
        self.bag = []
        self.next_id = self.draw_id()
        self.spawn()
        self.fall_ms = 0

    def draw_id(self):
        if not self.bag:
            self.bag = list(range(7))
            random.shuffle(self.bag)
        return self.bag.pop()

    def spawn(self, kind=None):
        self.kind = self.next_id if kind is None else kind
        if kind is None:
            self.next_id = self.draw_id()
        self.cells = SHAPES[self.kind][:]
        self.x, self.y = 3, -1
        if not self.valid(self.cells, self.x, self.y):
            self.over = True

    def valid(self, cells, x, y):
        for dx, dy in cells:
            cx, cy = x + dx, y + dy
            if cx < 0 or cx >= COLS or cy >= ROWS:
                return False
            if cy >= 0 and self.board[cy][cx]:
                return False
        return True

    def move(self, dx, dy):
        if self.over or self.paused:
            return False
        if self.valid(self.cells, self.x + dx, self.y + dy):
            self.x += dx
            self.y += dy
            return True
        if dy > 0:
            self.lock()
        return False

    def rotate(self):
        if self.over or self.paused or self.kind == 1:
            return
        rotated = [(2 - y, x) for x, y in self.cells]
        for offset in (0, -1, 1, -2, 2):
            if self.valid(rotated, self.x + offset, self.y):
                self.cells = rotated
                self.x += offset
                return

    def lock(self):
        for dx, dy in self.cells:
            x, y = self.x + dx, self.y + dy
            if y < 0:
                self.over = True
                return
            self.board[y][x] = self.kind + 1
        remaining = [row for row in self.board if not all(row)]
        cleared = ROWS - len(remaining)
        self.board = [[0] * COLS for _ in range(cleared)] + remaining
        if cleared:
            self.lines += cleared
            self.score += [0, 100, 300, 500, 800][cleared] * self.level
            self.level = 1 + self.lines // 10
            self.best = max(self.best, self.score)
        self.hold_used = False
        self.spawn()

    def hard_drop(self):
        if self.over or self.paused:
            return
        distance = 0
        while self.valid(self.cells, self.x, self.y + 1):
            self.y += 1
            distance += 1
        self.score += distance * 2
        self.best = max(self.best, self.score)
        self.lock()

    def swap_hold(self):
        if self.over or self.paused or self.hold_used:
            return
        old = self.hold
        self.hold = self.kind
        self.spawn(old)
        self.hold_used = True

    def action(self, a):
        if a == 'restart':
            self.restart()
        elif a == 'pause':
            if not self.over:
                self.paused = not self.paused
        elif a == 'left':
            self.move(-1, 0)
        elif a == 'right':
            self.move(1, 0)
        elif a == 'down':
            if self.move(0, 1):
                self.score += 1
        elif a == 'rotate':
            self.rotate()
        elif a == 'drop':
            self.hard_drop()
        elif a == 'hold':
            self.swap_hold()

    def tick(self, dt):
        if self.paused or self.over:
            return
        self.fall_ms += dt
        interval = max(75, int(780 * (0.83 ** (self.level - 1))))
        if self.fall_ms >= interval:
            self.fall_ms %= interval
            self.move(0, 1)


def label(surface, font, s, pos, color=(230, 236, 255)):
    surface.blit(font.render(str(s), True, color), pos)


def block(surface, x, y, color, size=CELL, ghost=False):
    r = pygame.Rect(x + 1, y + 1, size - 2, size - 2)
    if ghost:
        pygame.draw.rect(surface, color, r, 2, border_radius=4)
    else:
        pygame.draw.rect(surface, tuple(max(0, c // 3) for c in color), r.move(0, 3), border_radius=5)
        pygame.draw.rect(surface, color, r.inflate(-3, -5), border_radius=4)
        shine = tuple(min(255, int(c * 0.55 + 100)) for c in color)
        pygame.draw.line(surface, shine, (x + 6, y + 5), (x + size - 8, y + 5), 2)


def preview(surface, game, kind, x, y):
    if kind is None:
        return
    for dx, dy in SHAPES[kind]:
        block(surface, x + dx * 23, y + dy * 23, COLORS[kind + 1], 23)


def render(screen, game, fonts, elapsed):
    big, mid, small = fonts
    screen.fill(BG)
    for i in range(38):
        px = (i * 173 + 37) % W
        py = (i * 131 + int(elapsed * (i % 3 + 1) * 0.008)) % H
        pygame.draw.circle(screen, (28, 40, 75), (px, py), 1 + i % 2)
    label(screen, big, 'NEON  STACK', (42, 24), (84, 230, 252))
    label(screen, small, 'FPGA ARCADE  /  ORIGINAL BLOCK PUZZLE', (46, 69), (136, 151, 185))
    pygame.draw.rect(screen, (17, 24, 48), (OX - 9, OY - 9, COLS * CELL + 18, ROWS * CELL + 18), border_radius=10)
    pygame.draw.rect(screen, (65, 92, 140), (OX - 9, OY - 9, COLS * CELL + 18, ROWS * CELL + 18), 2, border_radius=10)
    for y in range(ROWS):
        for x in range(COLS):
            px, py = OX + x * CELL, OY + y * CELL
            pygame.draw.rect(screen, (23, 31, 56), (px + 1, py + 1, CELL - 2, CELL - 2), border_radius=2)
            if game.board[y][x]:
                block(screen, px, py, COLORS[game.board[y][x]])
    if not game.over:
        ghost_y = game.y
        while game.valid(game.cells, game.x, ghost_y + 1):
            ghost_y += 1
        for dx, dy in game.cells:
            if ghost_y + dy >= 0:
                block(screen, OX + (game.x + dx) * CELL, OY + (ghost_y + dy) * CELL, COLORS[game.kind + 1], ghost=True)
        for dx, dy in game.cells:
            if game.y + dy >= 0:
                block(screen, OX + (game.x + dx) * CELL, OY + (game.y + dy) * CELL, COLORS[game.kind + 1])
    pygame.draw.rect(screen, (19, 27, 52), (42, 128, 255, 230), border_radius=12)
    pygame.draw.rect(screen, (19, 27, 52), (662, 128, 255, 330), border_radius=12)
    label(screen, mid, 'HOLD', (66, 151), (170, 193, 230))
    preview(screen, game, game.hold, 93, 209)
    label(screen, mid, 'SCORE', (686, 150), (170, 193, 230))
    label(screen, big, f'{game.score:06d}', (686, 190), (93, 233, 246))
    label(screen, mid, 'LEVEL', (686, 270), (170, 193, 230))
    label(screen, big, f'{game.level:02d}', (686, 306), (243, 198, 89))
    label(screen, mid, 'LINES', (686, 370), (170, 193, 230))
    label(screen, big, f'{game.lines:03d}', (686, 405), (196, 124, 255))
    label(screen, mid, 'NEXT', (66, 392), (170, 193, 230))
    preview(screen, game, game.next_id, 93, 450)
    label(screen, small, 'LEFT/RIGHT  MOVE    UP/X  ROTATE', (42, 660), (153, 170, 203))
    label(screen, small, 'DOWN  SOFT DROP   SPACE  DROP   C  HOLD   P  PAUSE   R  RESTART', (42, 686), (153, 170, 203))
    if game.paused or game.over:
        overlay = pygame.Surface((COLS * CELL, ROWS * CELL), pygame.SRCALPHA)
        overlay.fill((8, 12, 29, 205))
        screen.blit(overlay, (OX, OY))
        msg = 'GAME OVER' if game.over else 'PAUSED'
        label(screen, mid, msg, (OX + 54, OY + 240), (255, 115, 160))
        label(screen, small, 'R TO RESTART' if game.over else 'P TO RESUME', (OX + 69, OY + 281))

# Both games now use common/protocol.py (28-byte CRC-checked status frames).
# Legacy Tetris-only 0xA5+bitmap serial parsing was removed.
class SerialControls:
    def __init__(self, port):
        from common.tetris_serial import TetrisSerial
        self.manager = TetrisSerial(port)

    def poll(self, game, now):
        self.manager.poll(game, now)

    def close(self):
        self.manager.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', help='3.3V USB-UART serial port (e.g. COM5)')
    args = ap.parse_args()
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption('NEON STACK | FPGA Arcade')
    fonts = (pygame.font.SysFont('consolas', 39, bold=True),
             pygame.font.SysFont('consolas', 27, bold=True),
             pygame.font.SysFont('consolas', 16, bold=True))
    game = Game()
    serial_input = SerialControls(args.port) if args.port else None
    clock = pygame.time.Clock()
    elapsed = 0
    repeat = {pygame.K_LEFT: 0, pygame.K_RIGHT: 0, pygame.K_DOWN: 0}
    mapping = {pygame.K_LEFT: 'left', pygame.K_RIGHT: 'right', pygame.K_DOWN: 'down',
               pygame.K_UP: 'rotate', pygame.K_x: 'rotate', pygame.K_SPACE: 'drop',
               pygame.K_c: 'hold', pygame.K_p: 'pause', pygame.K_r: 'restart'}
    while True:
        dt = clock.tick(60)
        elapsed += dt
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if serial_input:
                    serial_input.close()
                pygame.quit()
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if serial_input:
                        serial_input.close()
                    pygame.quit()
                    return
                if event.key in mapping:
                    game.action(mapping[event.key])
                    if event.key in repeat:
                        repeat[event.key] = elapsed + 180
        keys = pygame.key.get_pressed()
        for key in repeat:
            if keys[key] and elapsed >= repeat[key]:
                game.action(mapping[key])
                repeat[key] = elapsed + 65
        if serial_input:
            serial_input.poll(game, elapsed)
            if serial_input.manager.back_requested:
                serial_input.close()
                pygame.quit()
                return
        game.tick(dt)
        render(screen, game, fonts, elapsed)
        pygame.display.flip()

if __name__ == '__main__':
    main()
