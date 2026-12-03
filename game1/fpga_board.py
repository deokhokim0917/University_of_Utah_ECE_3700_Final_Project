"""Code-drawn DE10-Lite-style FPGA board: Professor Bhutta's guard (Task 13).

The original Bhutta sprite sheet (Task 1-3 build) held a blue DE10-Lite board in front of his
chest while blocking; that board was baked into the old body art, which the named-animation
pack replaced with a crossed-arms guard.  Nothing in the current asset pack contains the
board, so it is drawn here with pygame primitives only (no image files, no generated art):

    blue PCB with a darker rim and corner mounting holes, copper traces, the MAX 10 FPGA
    (black QFP with silver pins), a 4-digit red 7-segment display reading "C0dE",
    10 red LEDs, 10 slide switches, 2 push buttons, a 2x20 GPIO header, Arduino headers,
    the USB-B and VGA connectors.

The board is rendered once at 2x and smooth-scaled down (anti-aliased), cached per facing,
and drawn with its centre on a per-frame grip point of the block animation, so it stays on
his hands, faces the opponent and never jitters.  Drawing only - blocking itself is
unchanged gameplay (bhutta.py / professor.py).
"""
import math
import pygame as pg

BOARD_W, BOARD_H = 92, 60           # world px (Bhutta stands 162 px tall)
TILT = 6.0                          # degrees: the top edge leans toward the opponent

PCB = (28, 84, 182)
PCB_DARK = (14, 44, 108)
PCB_LIGHT = (70, 132, 230)
TRACE = (64, 124, 214)
GOLD = (226, 186, 92)
SILVER = (196, 204, 214)
BLACK = (22, 24, 30)
SEG_ON = (255, 54, 46)
SEG_OFF = (70, 26, 30)
SKIN = (226, 160, 112)
SKIN_SHADE = (184, 116, 78)
SKIN_LINE = (86, 48, 30)

# 7-segment encodings (a b c d e f g)
_SEGMENTS = {'C': 'adef', '0': 'abcdef', 'd': 'bcdeg', 'E': 'adefg', '8': 'abcdefg'}

# Board centre (dx toward the opponent, dy above the feet) per block / block_impact frame,
# measured from the crossed-forearm position in the supplied frames (stabilised).
# The board's top edge stays below his eyes (like the original sheet's guard).
BLOCK_GRIP = ((24, -92), (28, -99), (30, -104), (30, -105))
IMPACT_GRIP = ((30, -105), (25, -101), (18, -94), (30, -104))


def _digit(s, ch, x, y, w, h, k):
    on = _SEGMENTS.get(ch, '')
    t = max(2, int(w * .18))
    segs = {'a': (x + t, y, w - 2 * t, t), 'd': (x + t, y + h - t, w - 2 * t, t),
            'g': (x + t, y + h // 2 - t // 2, w - 2 * t, t),
            'f': (x, y + t, t, h // 2 - t), 'b': (x + w - t, y + t, t, h // 2 - t),
            'e': (x, y + h // 2, t, h // 2 - t), 'c': (x + w - t, y + h // 2, t, h // 2 - t)}
    for name, rect in segs.items():
        pg.draw.rect(s, SEG_ON if name in on else SEG_OFF, rect, border_radius=max(1, k))


def draw_board(k=2):
    """The board face (unrotated) at k x world size, SRCALPHA."""
    W, H = BOARD_W * k, BOARD_H * k
    s = pg.Surface((W, H), pg.SRCALPHA)
    r = 5 * k
    pg.draw.rect(s, PCB_DARK, (0, 0, W, H), border_radius=r)
    pg.draw.rect(s, PCB, (k, k, W - 2 * k, H - 2 * k), border_radius=r)
    pg.draw.line(s, PCB_LIGHT, (r, 2 * k), (W - r, 2 * k), k)                      # top highlight
    # copper traces (fixed pattern)
    for i in range(7):
        y = int(H * (.30 + .07 * i))
        pts = [(int(W * .40), y), (int(W * .47), y), (int(W * .52), y + 4 * k), (int(W * .86), y + 4 * k)]
        pg.draw.lines(s, TRACE, False, pts, k)
    for i in range(5):
        x = int(W * (.10 + .06 * i))
        pg.draw.lines(s, TRACE, False, [(x, int(H * .14)), (x, int(H * .24)), (x + 5 * k, int(H * .30))], k)
    # mounting holes
    for cx, cy in ((5, 5), (BOARD_W - 5, 5), (5, BOARD_H - 5), (BOARD_W - 5, BOARD_H - 5)):
        pg.draw.circle(s, GOLD, (cx * k, cy * k), int(2.6 * k))
        pg.draw.circle(s, PCB_DARK, (cx * k, cy * k), int(1.3 * k))
    # Arduino headers along the top / bottom edges
    pg.draw.rect(s, BLACK, (int(W * .30), int(2.5 * k), int(W * .50), 3 * k))
    pg.draw.rect(s, BLACK, (int(W * .22), H - int(5.5 * k), int(W * .42), 3 * k))
    for i in range(12):
        pg.draw.rect(s, GOLD, (int(W * .31) + i * int(W * .041), int(3.2 * k), k, k + k // 2))
    # USB-B (silver) and VGA (blue D-sub) on the top-left
    pg.draw.rect(s, SILVER, (int(3 * k), int(9 * k), 11 * k, 9 * k), border_radius=k)
    pg.draw.rect(s, (120, 126, 136), (int(5 * k), int(11 * k), 7 * k, 5 * k))
    pg.draw.rect(s, (40, 70, 160), (int(16 * k), int(8 * k), 14 * k, 7 * k), border_radius=2 * k)
    pg.draw.rect(s, SILVER, (int(15 * k), int(9 * k), 16 * k, 5 * k), k, border_radius=2 * k)
    # MAX 10 FPGA (QFP) with pins
    cx, cy, half = int(W * .60), int(H * .40), 11 * k
    for i in range(-8, 9, 2):
        o = int(i * half / 9)
        pg.draw.line(s, SILVER, (cx + o, cy - half - 2 * k), (cx + o, cy + half + 2 * k), k // 2 + 1)
        pg.draw.line(s, SILVER, (cx - half - 2 * k, cy + o), (cx + half + 2 * k, cy + o), k // 2 + 1)
    pg.draw.rect(s, BLACK, (cx - half, cy - half, 2 * half, 2 * half), border_radius=k)
    pg.draw.circle(s, (60, 62, 70), (cx - half + 3 * k, cy - half + 3 * k), k)
    for i in range(3):                                                             # die markings
        pg.draw.line(s, (88, 92, 100), (cx - half // 2, cy - 2 * k + i * 3 * k),
                     (cx + half // 2, cy - 2 * k + i * 3 * k), max(1, k // 2))
    # 4-digit 7-segment display "C0dE" (the programming professor's board)
    dx, dy, dw, dh = int(10 * k), int(22 * k), 30 * k, 17 * k        # clear of the rear hand
    pg.draw.rect(s, (16, 10, 12), (dx, dy, dw, dh), border_radius=k)
    for i, ch in enumerate('C0dE'):
        _digit(s, ch, dx + 2 * k + i * 7 * k, dy + 2 * k, 5 * k, 13 * k, k)
    # LEDs (a few lit) and slide switches
    for i in range(10):
        x = int(W * .07) + i * int(5.6 * k)
        lit = i in (0, 2, 3, 6, 9)
        if lit:
            pg.draw.circle(s, (255, 90, 70, 110), (x + k, int(H * .70) + k), 3 * k)
        pg.draw.rect(s, (255, 70, 60) if lit else (110, 30, 34), (x, int(H * .70), 2 * k + 1, 2 * k + 1))
        pg.draw.rect(s, (52, 54, 62), (x - k // 2, int(H * .78), 3 * k, 6 * k), border_radius=k // 2 + 1)
        knob = int(H * .78) + (k if i % 3 else 3 * k)
        pg.draw.rect(s, SILVER, (x, knob, 2 * k, 2 * k))
    # push buttons
    for i in range(2):
        bx, by = int(W * .70) + i * 8 * k, int(H * .80)
        pg.draw.rect(s, BLACK, (bx, by, 6 * k, 6 * k), border_radius=k)
        pg.draw.circle(s, (70, 74, 84), (bx + 3 * k, by + 3 * k), 2 * k)
    # 2x20 GPIO header along the right edge
    gx = W - 10 * k
    pg.draw.rect(s, BLACK, (gx, int(9 * k), 6 * k, H - 20 * k))
    for i in range(18):
        y = int(10 * k) + i * int((H - 22 * k) / 18)
        pg.draw.rect(s, GOLD, (gx + k, y, k + 1, k + 1))
        pg.draw.rect(s, GOLD, (gx + 4 * k, y, k + 1, k + 1))
    pg.draw.rect(s, (0, 0, 0, 90), (0, 0, W, H), 2 * k, border_radius=r)
    return s


def _hand(s, cx, cy, k):
    """A gripping fist (code-drawn), centred on (cx, cy)."""
    rect = pg.Rect(0, 0, 11 * k, 14 * k)
    rect.center = (cx, cy)
    pg.draw.rect(s, SKIN_LINE, rect.inflate(2 * k, 2 * k), border_radius=5 * k)
    pg.draw.rect(s, SKIN, rect, border_radius=4 * k)
    for i in range(1, 4):                                                          # knuckles
        y = rect.top + i * rect.height // 4
        pg.draw.line(s, SKIN_SHADE, (rect.left + 2 * k, y), (rect.right - 2 * k, y), max(1, k // 2))


def draw_shield(facing=1, k=2):
    """Board + the two gripping hands, tilted toward the opponent, at world size.

    The board face is never mirrored (its "C0dE" display and parts read correctly both ways);
    only the tilt follows the facing (the hands are symmetric)."""
    face = draw_board(k)
    W, H = face.get_size()
    pad = 9 * k
    canvas = pg.Surface((W + 2 * pad, H + 2 * pad), pg.SRCALPHA)
    canvas.blit(face, (pad, pad))
    _hand(canvas, pad + 2 * k, pad + int(H * .52), k)              # rear hand on the near edge
    _hand(canvas, pad + W - k, pad + int(H * .46), k)              # front hand on the far edge
    rotated = pg.transform.rotozoom(canvas, -TILT if facing >= 0 else TILT, 1.0)
    size = (max(1, round(rotated.get_width() / k)), max(1, round(rotated.get_height() / k)))
    return pg.transform.smoothscale(rotated, size)


class BoardShield:
    """Cached, facing-aware shield sprite plus its per-frame grip placement."""

    def __init__(self):
        self.images = {}

    def image(self, facing):
        key = 1 if facing >= 0 else -1
        if key not in self.images:
            self.images[key] = draw_shield(key)
        return self.images[key]

    @staticmethod
    def grip(animation, index):
        table = IMPACT_GRIP if animation.endswith('block_impact') else BLOCK_GRIP
        return table[max(0, min(len(table) - 1, index))]

    def centre(self, animation, index, x, y, facing):
        gx, gy = self.grip(animation, index)
        return x + facing * gx, y + gy

    def draw(self, s, animation, index, x, y, facing, flash=0.0):
        cx, cy = self.centre(animation, index, x, y, facing)
        image = self.image(facing)
        rect = image.get_rect(center=(round(cx), round(cy)))
        s.blit(image, rect)
        if flash > 0:                                       # blocked hit: brief edge glow
            glow = rect.inflate(-14, -14)
            pg.draw.rect(s, (150, 230, 255), glow, max(1, int(3 * flash)), border_radius=6)
        return rect
