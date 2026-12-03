"""Training Mode presentation: martial-arts dojo stage, straw dummy, HUD and pause menu.

All artwork is original and procedurally drawn once at start-up into cached
surfaces (no downloads, no new image files).  Per frame only a few glows, the
swaying dummy and the HUD are drawn.  Fighters, effects, impact feedback and the
special-ability cut-in reuse the versus Renderer's registered systems.
"""
import math
import random
import pygame as pg
from common.settings import WIDTH, HEIGHT, FLOOR
from common.ui import WHITE, MUTED, RED, INK
from .professor import ProfessorFighter
from .flow import PAUSE_ITEMS
from .impact_fx import NORMAL, SKILL, SPECIAL, BLOCK
from .training import COMBO_WINDOW

WALL_BOTTOM = 452
GOLD = (255, 195, 72)
TIER_COLORS = {BLOCK: (142, 226, 255), NORMAL: (255, 236, 196), SKILL: (255, 168, 72), SPECIAL: (120, 236, 255)}


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgradient(surface, rect, top, bottom):
    x, y, w, h = rect
    for i in range(h):
        pg.draw.line(surface, mix(top, bottom, i / max(1, h - 1)), (x, y + i), (x + w - 1, y + i))


class DojoStage:
    """Cached traditional training hall sized to the existing 1280x720 canvas."""

    def __init__(self):
        self.rng = random.Random(3700)
        self.background = self.build()
        # Visible trim (pillars, scrolls, baseboard, props) for cosmetic chips: (x, y, size).
        self.trim = ([(x, y, 5) for x in (214, 470, 810, 1066) for y in (300, 380, 440)]
                     + [(300, 410, 4), (1000, 410, 4), (1176, 380, 4), (92, 440, 5)]
                     + [(x, WALL_BOTTOM - 4, 3) for x in range(80, WIDTH, 140)])
        self.glow = self.radial((110, 110), (255, 176, 92), 18)
        self.floor_glow = self.radial((220, 60), (255, 170, 90), 10)
        self.shaft = self.build_shaft()
        self.dummy_upper, self.dummy_pivot = self.build_dummy()
        self.dummy_base = self.build_base()

    # ---- helpers --------------------------------------------------------
    @staticmethod
    def radial(size, color, strength):
        w, h = size
        image = pg.Surface(size, pg.SRCALPHA)
        steps = 40
        for i in range(steps, 0, -1):
            k = i / steps
            alpha = int(strength * (1 - k) ** 1.5 * 6)
            pg.draw.ellipse(image, (*color, min(255, alpha)), (w / 2 - w / 2 * k, h / 2 - h / 2 * k, w * k, h * k))
        return image

    def wood(self, s, rect, base, grain=True, vertical=True):
        pg.draw.rect(s, base, rect)
        x, y, w, h = rect
        if grain:
            rng = self.rng
            for _ in range(max(2, (w if vertical else h) // 5)):
                if vertical:
                    gx = x + rng.randrange(1, max(2, w - 1))
                    pg.draw.line(s, mix(base, (0, 0, 0), rng.uniform(.12, .3)), (gx, y), (gx + rng.randrange(-2, 3), y + h), 1)
                else:
                    gy = y + rng.randrange(1, max(2, h - 1))
                    pg.draw.line(s, mix(base, (0, 0, 0), rng.uniform(.12, .3)), (x, gy), (x + w, gy + rng.randrange(-2, 3)), 1)
        light = mix(base, (255, 230, 190), .22)
        if vertical:
            pg.draw.line(s, light, (x + 2, y), (x + 2, y + h), 2)
            pg.draw.line(s, mix(base, (0, 0, 0), .45), (x + w - 2, y), (x + w - 2, y + h), 2)
        else:
            pg.draw.line(s, light, (x, y + 1), (x + w, y + 1), 2)
            pg.draw.line(s, mix(base, (0, 0, 0), .45), (x, y + h - 2), (x + w, y + h - 2), 2)

    # ---- static hall --------------------------------------------------------
    def build(self):
        s = pg.Surface((WIDTH, HEIGHT))
        # Ceiling and rafters
        vgradient(s, (0, 0, WIDTH, 150), (30, 18, 14), (54, 33, 22))
        for x in range(-40, WIDTH + 40, 92):
            pg.draw.rect(s, (24, 14, 10), (x, 0, 18, 132))
            pg.draw.line(s, (78, 50, 32), (x + 2, 0), (x + 2, 132), 1)
        self.wood(s, (0, 118, WIDTH, 30), (74, 44, 28), vertical=False)
        # Back wall: warm plaster upper band, shoji lower band
        vgradient(s, (0, 148, WIDTH, 52), (120, 82, 52), (138, 96, 60))
        vgradient(s, (0, 200, WIDTH, WALL_BOTTOM - 200), (196, 152, 100), (164, 118, 74))
        # Shoji panels with lattice and warm back-light
        pillars = (0, 214, 470, 810, 1066, WIDTH)
        for left, right in zip(pillars, pillars[1:]):
            x0, x1 = left + 22, right - 22
            if x1 - x0 < 40:
                continue
            panel = pg.Rect(x0, 214, x1 - x0, WALL_BOTTOM - 232)
            vgradient(s, panel, (246, 226, 186), (222, 192, 142))
            for gx in range(panel.x, panel.right, 38):
                pg.draw.line(s, (128, 88, 54), (gx, panel.y), (gx, panel.bottom), 2)
            for gy in range(panel.y, panel.bottom, 48):
                pg.draw.line(s, (128, 88, 54), (panel.x, gy), (panel.right, gy), 2)
            pg.draw.rect(s, (92, 58, 34), panel, 4)
        # Wooden pillars and the carved transom beam
        for x in pillars[1:-1]:
            self.wood(s, (x - 18, 140, 36, WALL_BOTTOM - 140), (82, 50, 30))
            pg.draw.rect(s, (52, 30, 18), (x - 22, WALL_BOTTOM - 26, 44, 26))
        self.wood(s, (0, 196, WIDTH, 20), (88, 54, 32), vertical=False)
        for x in range(10, WIDTH, 60):
            pg.draw.arc(s, (106, 68, 40), (x, 154, 50, 40), 0, math.pi, 2)
        # Moon window between the fighters, showing a dusk mountain range
        self.moon_window(s, (640, 318), 118)
        # Hanging scrolls (abstract ink brushwork, no lettering)
        for x in (300, 1000):
            self.scroll(s, x, 236)
        # Baseboard and floor
        self.wood(s, (0, WALL_BOTTOM - 8, WIDTH, 16), (58, 34, 20), vertical=False)
        self.floor(s)
        # Props standing on the floor by the wall: drum on the left, staff rack on the right
        self.drum(s, 92, WALL_BOTTOM + 34)
        self.rack(s, 1176, WALL_BOTTOM + 26)
        # Contact shadow where wall meets floor, gentle vignette
        shade = pg.Surface((WIDTH, 60), pg.SRCALPHA)
        for i in range(60):
            pg.draw.line(shade, (20, 10, 6, int(110 * (1 - i / 60) ** 2)), (0, i), (WIDTH, i))
        s.blit(shade, (0, WALL_BOTTOM + 8))
        vignette = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        for i in range(140):
            a = int(120 * (1 - i / 140) ** 2)
            pg.draw.rect(vignette, (10, 6, 4, a), (i, i, WIDTH - 2 * i, HEIGHT - 2 * i), 1)
        s.blit(vignette, (0, 0))
        return s.convert() if pg.display.get_surface() else s

    def moon_window(self, s, center, r):
        cx, cy = center
        sky = pg.Surface((r * 2, r * 2), pg.SRCALPHA)
        vgradient(sky, (0, 0, r * 2, r * 2), (64, 52, 112), (246, 150, 96))
        rng = random.Random(7)
        for layer, (color, base) in enumerate((((110, 84, 132), .62), ((70, 52, 96), .74), ((42, 32, 64), .86))):
            pts = [(0, r * 2)]
            for i in range(0, r * 2 + 12, 12):
                pts.append((i, r * 2 * base - abs(math.sin(i * .03 + layer * 2)) * (40 - layer * 9) - rng.randrange(0, 8)))
            pts.append((r * 2, r * 2))
            pg.draw.polygon(sky, color, pts)
        for i in range(5):
            pg.draw.circle(sky, (255, 220, 170), (40 + i * 37, 50 + (i * 23) % 30), 1)
        mask = pg.Surface((r * 2, r * 2), pg.SRCALPHA)
        pg.draw.circle(mask, (255, 255, 255, 255), (r, r), r)
        sky.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        s.blit(sky, (cx - r, cy - r))
        # Lattice and thick wooden frame
        for k in (-.5, 0, .5):
            pg.draw.line(s, (92, 58, 34), (cx + k * r * 1.2, cy - math.sqrt(max(0, 1 - (k * 1.2) ** 2)) * r),
                         (cx + k * r * 1.2, cy + math.sqrt(max(0, 1 - (k * 1.2) ** 2)) * r), 2)
        pg.draw.circle(s, (70, 42, 24), center, r + 10, 14)
        pg.draw.circle(s, (120, 78, 46), center, r + 3, 3)
        pg.draw.circle(s, (44, 26, 14), center, r + 17, 2)

    def scroll(self, s, x, y):
        w, h = 74, 168
        pg.draw.rect(s, (40, 26, 18), (x - w // 2 - 6, y - 8, w + 12, 10), border_radius=4)
        pg.draw.rect(s, (88, 52, 40), (x - w // 2 - 2, y, w + 4, h + 6))
        vgradient(s, (x - w // 2 + 4, y + 6, w - 8, h - 8), (240, 228, 200), (224, 208, 176))
        rng = random.Random(x)
        for i in range(3):      # abstract ink strokes and a red seal
            yy = y + 26 + i * 44
            pts = [(x - 18 + rng.randrange(-4, 5), yy), (x + rng.randrange(-6, 7), yy + 16),
                   (x + 16 + rng.randrange(-4, 5), yy + 30)]
            pg.draw.lines(s, (36, 28, 26), False, pts, 6)
            pg.draw.circle(s, (36, 28, 26), pts[0], 4)
        pg.draw.rect(s, (176, 46, 40), (x + 12, y + h - 32, 14, 14))
        pg.draw.rect(s, (40, 26, 18), (x - w // 2 - 6, y + h + 4, w + 12, 10), border_radius=4)
        pg.draw.line(s, (60, 40, 30), (x, y - 8), (x, y - 26), 2)

    def drum(self, s, x, y):
        pg.draw.rect(s, (52, 32, 20), (x - 46, y - 10, 10, 40))
        pg.draw.rect(s, (52, 32, 20), (x + 36, y - 10, 10, 40))
        pg.draw.ellipse(s, (128, 48, 34), (x - 54, y - 92, 108, 100))
        pg.draw.ellipse(s, (160, 70, 46), (x - 48, y - 86, 96, 88), 4)
        pg.draw.ellipse(s, (230, 210, 170), (x - 30, y - 74, 60, 64))
        pg.draw.ellipse(s, (200, 176, 136), (x - 30, y - 74, 60, 64), 3)
        for a in range(0, 360, 30):
            px = x + math.cos(math.radians(a)) * 46
            py = y - 42 + math.sin(math.radians(a)) * 44
            pg.draw.circle(s, (220, 190, 120), (int(px), int(py)), 2)

    def rack(self, s, x, y):
        self.wood(s, (x - 64, y - 150, 10, 150), (78, 48, 30))
        self.wood(s, (x + 54, y - 150, 10, 150), (78, 48, 30))
        self.wood(s, (x - 70, y - 120, 140, 10), (92, 56, 34), vertical=False)
        self.wood(s, (x - 70, y - 40, 140, 10), (92, 56, 34), vertical=False)
        for i in range(5):
            sx = x - 44 + i * 22
            pg.draw.line(s, (150, 104, 62), (sx, y - 4), (sx + 6, y - 196), 6)
            pg.draw.line(s, (196, 150, 98), (sx - 1, y - 4), (sx + 5, y - 196), 1)

    def floor(self, s):
        top, bottom = WALL_BOTTOM + 8, HEIGHT
        vgradient(s, (0, top, WIDTH, bottom - top), (104, 64, 36), (150, 96, 54))
        vx = WIDTH / 2
        k = .58          # perspective: planks converge toward a vanishing point above the wall
        edges = list(range(-1400, WIDTH + 1400, 68))
        for i, (a, b) in enumerate(zip(edges, edges[1:])):
            tone = (120, 74, 42) if i % 2 else (134, 84, 48)
            tone = mix(tone, (90, 54, 30), (i * 37 % 5) / 12)
            poly = [(vx + (a - vx) * k, top), (vx + (b - vx) * k, top), (b, bottom), (a, bottom)]
            pg.draw.polygon(s, tone, poly)
            pg.draw.line(s, (70, 40, 22), poly[0], poly[3], 2)
        # Staggered butt joints, drawn on a perspective grid
        rng = random.Random(11)
        for row in range(9):
            t = row / 9
            y = top + (bottom - top) * (t ** 1.4)
            for a in edges[::2]:
                if rng.random() < .55:
                    xa = vx + (a - vx) * (k + (1 - k) * (y - top) / (bottom - top))
                    xb = vx + (a + 68 - vx) * (k + (1 - k) * (y - top) / (bottom - top))
                    pg.draw.line(s, (78, 46, 26), (xa, y), (xb, y), 1)
        # Polished sheen
        sheen = pg.Surface((WIDTH, bottom - top), pg.SRCALPHA)
        for i in range(bottom - top):
            pg.draw.line(sheen, (255, 214, 160, int(26 * math.sin(math.pi * i / (bottom - top)))), (0, i), (WIDTH, i))
        s.blit(sheen, (0, top))

    def build_shaft(self):
        shaft = pg.Surface((420, 360), pg.SRCALPHA)
        for i in range(30):
            alpha = int(16 * (1 - i / 30))
            pg.draw.polygon(shaft, (255, 214, 150, alpha), [(150 + i * 2, 0), (270 - i * 2, 0), (410 - i * 3, 360), (10 + i * 3, 360)])
        return shaft

    # ---- straw dummy ----------------------------------------------------------
    def build_dummy(self):
        """Straw-wrapped practice post (upper part rotates around its base)."""
        w, h = 170, 230
        s = pg.Surface((w, h), pg.SRCALPHA)
        cx, base = w // 2, h - 6
        # central wooden post
        pg.draw.rect(s, (92, 58, 34), (cx - 11, 40, 22, base - 40))
        pg.draw.line(s, (138, 92, 56), (cx - 8, 40), (cx - 8, base), 3)
        pg.draw.line(s, (54, 32, 18), (cx + 9, 40), (cx + 9, base), 2)
        # straw torso bundle
        rng = random.Random(5)
        torso = pg.Rect(cx - 30, 70, 60, 112)
        pg.draw.rect(s, (196, 156, 82), torso, border_radius=14)
        for i in range(46):
            x = torso.x + 3 + rng.randrange(0, torso.width - 6)
            color = rng.choice(((226, 190, 108), (172, 132, 66), (236, 206, 128), (150, 112, 54)))
            pg.draw.line(s, color, (x, torso.y + 4 + rng.randrange(0, 8)), (x + rng.randrange(-2, 3), torso.bottom - 4 - rng.randrange(0, 8)), 2)
        pg.draw.rect(s, (120, 86, 40), torso, 2, border_radius=14)
        # crossbar arms with straw bundles
        pg.draw.rect(s, (86, 54, 32), (cx - 74, 86, 148, 12), border_radius=4)
        for side in (-1, 1):
            arm = pg.Rect(cx + side * 62 - 15, 80, 30, 26)
            pg.draw.ellipse(s, (206, 166, 90), arm)
            for i in range(8):
                ax = arm.x + 3 + i * 3
                pg.draw.line(s, (166, 126, 62), (ax, arm.y + 3), (ax, arm.bottom - 3), 1)
            pg.draw.line(s, (122, 40, 34), (arm.centerx, arm.y + 1), (arm.centerx, arm.bottom - 1), 3)
        # rope bindings
        for y in (90, 128, 166):
            pg.draw.rect(s, (128, 40, 34), (torso.x - 2, y, torso.width + 4, 6), border_radius=3)
            pg.draw.line(s, (186, 76, 60), (torso.x, y + 1), (torso.right, y + 1), 1)
        # painted target circle on the chest
        pg.draw.circle(s, (238, 228, 200), (cx, 112), 13)
        pg.draw.circle(s, (186, 44, 40), (cx, 112), 13, 4)
        pg.draw.circle(s, (186, 44, 40), (cx, 112), 4)
        # straw head with tufts and a neck tie
        pg.draw.rect(s, (92, 58, 34), (cx - 6, 50, 12, 22))
        head = pg.Rect(cx - 24, 14, 48, 44)
        pg.draw.ellipse(s, (210, 172, 94), head)
        for i in range(14):
            hx = head.x + 6 + i * 3
            pg.draw.line(s, (176, 136, 70), (hx, head.y + 6), (hx + rng.randrange(-2, 3), head.bottom - 6), 1)
        pg.draw.ellipse(s, (132, 96, 44), head, 2)
        for i in range(7):
            tx = head.x + 8 + i * 5
            pg.draw.line(s, (232, 200, 120), (tx, head.y + 4), (tx + rng.randrange(-6, 7), head.y - 8 - rng.randrange(0, 6)), 2)
        pg.draw.rect(s, (128, 40, 34), (cx - 14, 56, 28, 6), border_radius=3)
        return s, (cx, base)

    def build_base(self):
        s = pg.Surface((120, 46), pg.SRCALPHA)
        pg.draw.ellipse(s, (20, 12, 8, 120), (0, 22, 120, 22))          # contact shadow
        pg.draw.ellipse(s, (64, 38, 22), (12, 14, 96, 24))
        pg.draw.rect(s, (64, 38, 22), (12, 20, 96, 10))
        pg.draw.ellipse(s, (104, 66, 38), (12, 8, 96, 24))
        pg.draw.ellipse(s, (138, 92, 54), (24, 12, 72, 14), 2)
        return s

    # ---- per-frame ------------------------------------------------------------
    def draw_background(self, s, elapsed):
        s.blit(self.background, (0, 0))
        flicker = .85 + .1 * math.sin(elapsed * 7.1) + .05 * math.sin(elapsed * 17.3)
        self.shaft.set_alpha(int(150 + 40 * math.sin(elapsed * .7)))
        s.blit(self.shaft, (430, 200))
        for x in (190, 1090):
            y = 150 + int(3 * math.sin(elapsed * 1.3 + x))
            pg.draw.line(s, (40, 26, 18), (x, 118), (x, y - 26), 2)
            self.glow.set_alpha(int(255 * flicker))
            s.blit(self.glow, (x - 55, y - 55))
            pg.draw.ellipse(s, (232, 82, 50), (x - 20, y - 26, 40, 50))
            pg.draw.ellipse(s, (255, 168, 96), (x - 12, y - 20, 24, 38))
            for k in (-12, 0, 12):
                pg.draw.line(s, (170, 50, 32), (x - 18, y + k), (x + 18, y + k), 1)
            pg.draw.rect(s, (40, 26, 18), (x - 10, y - 30, 20, 6))
            pg.draw.rect(s, (40, 26, 18), (x - 10, y + 22, 20, 6))
            self.floor_glow.set_alpha(int(200 * flicker))
            s.blit(self.floor_glow, (x - 110, 560))
        for i in range(14):      # dust motes drifting through the light shaft
            px = 470 + ((i * 53 + elapsed * (6 + i % 4)) % 300)
            py = 230 + ((i * 97 + elapsed * (9 + i % 3)) % 330)
            pg.draw.circle(s, (255, 230, 186), (int(px), int(py)), 1)

    def draw_dummy(self, s, dummy, elapsed):
        x = int(dummy.x)
        s.blit(self.dummy_base, (x - 60, FLOOR - 32))
        angle = -dummy.sway_angle            # pygame rotates counter-clockwise
        image = self.dummy_upper
        hop = getattr(dummy, 'hop', 0.0)
        if hop > .01:                        # launch reaction: the straw body stretches upward
            w, h = image.get_size()
            stretch = int(h * .22 * hop)
            image = pg.transform.scale(image, (w, h + stretch))
            image_pivot = (self.dummy_pivot[0], self.dummy_pivot[1] + stretch)
        else:
            image_pivot = self.dummy_pivot
        px, py = image_pivot
        jitter = 0
        if dummy.reacting and dummy.sway_tier == SPECIAL and dummy.sway_age < .25:
            jitter = int(3 * math.sin(dummy.sway_age * 120))
        if abs(angle) > .05:
            rotated = pg.transform.rotate(image, angle)
            # Rotate about the base pivot rather than the image centre.
            cx, cy = image.get_width() / 2, image.get_height() / 2
            vx, vy = px - cx, py - cy
            rad = math.radians(-angle)
            rvx = vx * math.cos(rad) - vy * math.sin(rad)
            rvy = vx * math.sin(rad) + vy * math.cos(rad)
            rect = rotated.get_rect(center=(x - rvx + jitter, FLOOR - 14 - rvy))
            s.blit(rotated, rect)
        else:
            s.blit(image, (x - px + jitter, FLOOR - 14 - py))
        # straw debris for skill/special reactions
        if dummy.reacting and dummy.sway_tier in (SKILL, SPECIAL) and dummy.sway_age < .5:
            t = dummy.sway_age
            n = 10 if dummy.sway_tier == SKILL else 18
            for i in range(n):
                ang = (i * 2.39996) % math.tau
                speed = 120 + (i * 37) % 160
                bx = x + math.cos(ang) * speed * t * dummy.sway_dir + dummy.sway_dir * 40 * t
                by = FLOOR - 120 + math.sin(ang) * speed * t * .6 + 520 * t * t
                if by < FLOOR:
                    pg.draw.line(s, (230, 196, 116), (bx, by), (bx + 5 * math.cos(ang + t * 9), by + 5 * math.sin(ang + t * 9)), 2)


class TrainingView:
    def __init__(self, renderer):
        self.r = renderer
        self.stage = DojoStage()
        self.character = None
        self.dim = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        self.top = pg.Surface((WIDTH, 112), pg.SRCALPHA)
        for y in range(112):
            pg.draw.line(self.top, (10, 12, 20, int(225 * (1 - (y / 112) ** 2.2))), (0, y), (WIDTH, y))

    def set_character(self, character):
        self.character = character
        self.r.preload((character,))           # build before the first training frame

    # ---- frame --------------------------------------------------------------
    def draw(self, s, arena, flow, elapsed, mode, message='', debug=False, chord=0.0):
        r = self.r
        player, dummy = arena.fighters
        character = self.character or arena.character
        real = elapsed
        elapsed = r.world_clock(arena, real)
        r.scenery, r.scenery_surface = self.stage.trim, self.stage.background
        self.stage.draw_background(s, elapsed)
        r.specials.backdrop(s, arena)
        for visual in r.visuals.values():
            visual.backdrop(s, arena)
            visual.draw_companions(s, arena, elapsed)
        self.stage.draw_dummy(s, dummy, elapsed)
        r.impacts.knockback_streaks(s, player)
        r.visuals[player.character_id].draw_fighter(s, player, 100, elapsed)
        for visual in r.visuals.values():
            foreground = getattr(visual, 'draw_foreground', None)
            if foreground:
                foreground(s, arena, elapsed)
        r.draw_hit_rings(s, arena)
        for visual in r.visuals.values():
            visual.draw_effects(s, arena, elapsed)
        r.draw_presentation_fx(s, arena)
        r.draw_sequences(s, arena, real)
        self.damage_popup(s, arena)
        self.hud(s, arena, character, real, chord)
        self.footer(s, mode)
        if debug:
            for f in arena.fighters:
                pg.draw.rect(s, (60, 235, 147), f.body, 2)
                if f.attack:
                    pg.draw.rect(s, (255, 188, 48), f.hitbox, 2)
        r.draw_cutin(s, arena, real)
        if flow.paused:
            self.pause_menu(s, flow, mode, real)
        if message:
            r.panel(s, message, '', 28)

    # ---- HUD ----------------------------------------------------------------
    def hud(self, s, arena, character, elapsed, chord):
        r = self.r
        stats = arena.stats
        player = arena.fighters[0]
        s.blit(self.top, (0, 0))
        accent = character.accent
        # Name plate (same slanted plate language as versus mode)
        plate = [(42, 46), (56, 18), (380, 18), (366, 46)]
        pg.draw.polygon(s, (2, 5, 10), [(x, y + 3) for x, y in plate])
        pg.draw.polygon(s, accent, plate)
        label = r._plate_label('01 / ' + character.name, (12, 14, 24))
        if label.get_width() > 300:
            label = pg.transform.smoothscale(label, (300, max(1, round(label.get_height() * 300 / label.get_width()))))
        s.blit(label, (211 - label.get_width() // 2, 32 - label.get_height() // 2))
        # Special gauge and skill readiness directly under the name
        status = getattr(player, 'skill_status', None)
        if status is not None:
            label, ready = status()
        else:
            ready = player.skill_cooldown <= 0
            label = player.skill_label + ('  READY' if ready else f'  {player.skill_cooldown:.1f}s')
        r.text(s, label, 46, 58, 20, (120, 236, 255) if ready else (182, 190, 205))
        gauge = player.special_gauge
        pg.draw.rect(s, (24, 32, 46), (46, 86, 300, 10))
        pg.draw.rect(s, GOLD if gauge >= 100 else (120, 236, 255), (46, 86, round(300 * gauge / 100), 10))
        pg.draw.rect(s, (160, 180, 210), (45, 85, 302, 12), 1)
        r.text(s, 'SPECIAL READY' if gauge >= 100 else f'SPECIAL {gauge:02}/100', 356, 82, 18,
               GOLD if gauge >= 100 else MUTED)
        # Centre badge
        badge = [(506, 14), (774, 14), (796, 40), (774, 66), (506, 66), (484, 40)]
        pg.draw.polygon(s, (52, 34, 12), badge)
        pg.draw.polygon(s, GOLD, badge, 2)
        r.text(s, 'TRAINING MODE', 640, 24, 34, WHITE, True, True, track=3)
        r.text(s, 'NO TIMER  /  NO KO  /  PRACTICE FREELY', 640, 76, 16, (214, 196, 160), True, track=2)
        # Stats card
        x0 = 892
        pg.draw.rect(s, (14, 18, 28), (x0, 14, 350, 84), border_radius=6)
        pg.draw.rect(s, (70, 60, 40), (x0, 14, 350, 84), 1, border_radius=6)
        tier_color = TIER_COLORS.get(stats.last_tier, WHITE)
        r.text(s, 'LAST HIT', x0 + 16, 22, 16, MUTED, track=2)
        r.text(s, str(stats.last_damage) if stats.hits else '--', x0 + 16, 44, 44, tier_color if stats.hits else MUTED, bold=True)
        if stats.last_tier:
            r.text(s, stats.last_tier.upper(), x0 + 92, 72, 15, tier_color, track=2)
        r.text(s, 'COMBO', x0 + 180, 22, 16, MUTED, track=2)
        live = stats.since_hit <= COMBO_WINDOW
        r.text(s, str(stats.combo if live else 0), x0 + 180, 44, 32, GOLD if live and stats.combo >= 2 else WHITE, bold=True)
        r.text(s, f'BEST {stats.best_combo}', x0 + 250, 46, 16, MUTED)
        r.text(s, f'TOTAL {stats.total}', x0 + 250, 70, 16, MUTED)
        pg.draw.line(s, GOLD, (0, 111), (WIDTH, 111), 2)
        visual = r.visuals.get(player.character_id)
        extra = getattr(visual, 'training_hud', None)
        if extra:
            extra(s, arena)
        # Combo popup
        if stats.combo_live:
            k = min(1.0, stats.since_hit / .12)
            size = int(74 - 18 * k)
            r.text(s, f'{stats.combo} HITS', 1210, 182, size, GOLD, right=True, bold=True)
            r.text(s, f'COMBO  {stats.combo_damage} DMG', 1206, 182 + size + 2, 20, WHITE, right=True, track=2)
        # Hold-to-open feedback for the hardware pause chord
        if chord > 0:
            pg.draw.circle(s, (40, 46, 60), (640, 140), 18, 3)
            pg.draw.arc(s, GOLD, (622, 122, 36, 36), math.pi / 2, math.pi / 2 + math.tau * chord, 4)

    def damage_popup(self, s, arena):
        stats = arena.stats
        if arena.fx.special_contacts or not stats.hits or stats.since_hit > .7:
            return
        dummy = arena.fighters[1]
        t = stats.since_hit
        y = int(FLOOR - 230 - 60 * t)
        color = TIER_COLORS.get(stats.last_tier, WHITE)
        size = 46 if stats.last_tier in (SKILL, SPECIAL) else 34
        self.r.text(s, str(stats.last_damage), int(dummy.x), y, size, color, True, True)

    def footer(self, s, mode):
        pg.draw.rect(s, INK, (0, 640, WIDTH, 80))
        pg.draw.line(s, (80, 60, 24), (0, 640), (WIDTH, 640), 2)

    def pause_menu(self, s, flow, mode, elapsed):
        r = self.r
        self.dim.fill((6, 8, 14, 170))
        s.blit(self.dim, (0, 0))
        panel = pg.Rect(390, 190, 500, 330)
        pg.draw.rect(s, (14, 18, 28), panel, border_radius=8)
        pg.draw.rect(s, GOLD, (panel.x, panel.y, 7, panel.height))
        pg.draw.rect(s, (70, 60, 40), panel, 1, border_radius=8)
        r.text(s, 'TRAINING PAUSED', 640, 214, 44, WHITE, True, True, track=2)
        for i, (label, _) in enumerate(PAUSE_ITEMS):
            y = 290 + i * 62
            active = i == flow.pause_index
            if active:
                pg.draw.rect(s, (52, 40, 16), (420, y - 8, 440, 50), border_radius=4)
                pulse = int(3 * math.sin(elapsed * 8))
                pg.draw.polygon(s, GOLD, [(432 + pulse, y + 4), (446 + pulse, y + 17), (432 + pulse, y + 30)])
            r.text(s, label, 640, y + 2, 32, GOLD if active else (168, 174, 188), True, True, track=2)
