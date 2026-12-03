"""Draws ImpactFeedback state. One renderer serves every tier and every character.

Everything here is cached by (colour, size) and drawn from immutable per-burst
data, so a frame costs only a handful of blits/lines per active burst.
"""
import math
import pygame as pg
from common.settings import WIDTH, FLOOR
from .impact_fx import STYLES, BLOCK, NORMAL, SKILL, SPECIAL

# 2026-12-02: the HUD now overlays a full-screen stage (drawn after the shake), so the whole
# screen shakes; the old 142..640 band left visible seams at its edges.
PLAYFIELD = pg.Rect(0, 0, WIDTH, 720)
WARM = (255, 226, 150)
HOT = (255, 168, 72)
WHITE = (255, 251, 238)
BLOCK_BLUE = (142, 226, 255)


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _ease_out(t):
    return 1 - (1 - t) ** 3


class ImpactRenderer:
    def __init__(self, accents=None):
        self.accents = dict(accents or {})
        self._glows = {}
        self._flash = pg.Surface(PLAYFIELD.size)
        self._dust = {}

    # ---- cached sprites -------------------------------------------------
    def glow(self, color, radius, level):
        """Additive radial glow (RGB on black), bucketed so the cache stays small."""
        radius = max(4, int(radius) // 4 * 4)
        level = max(1, min(8, level))
        key = (color, radius, level)
        image = self._glows.get(key)
        if image is None:
            image = pg.Surface((radius * 2, radius * 2))
            image.fill((0, 0, 0))
            for r in range(radius, 0, -2):
                k = (1 - r / radius) ** 1.6 * level / 8
                pg.draw.circle(image, tuple(min(255, int(c * k)) for c in color), (radius, radius), r)
            if len(self._glows) > 220:
                self._glows.clear()
            self._glows[key] = image
        return image

    def palette(self, burst):
        accent = self.accents.get(burst.character_id)
        if burst.tier == BLOCK:
            return BLOCK_BLUE, WHITE
        if burst.tier == NORMAL:
            return WARM, WHITE
        if burst.tier == SKILL:
            return (_mix(HOT, accent, .35) if accent else HOT), WHITE
        return (accent or (255, 120, 90)), WHITE

    # ---- drawing ----------------------------------------------------------
    def draw_burst(self, s, burst):
        style = STYLES[burst.tier]
        p = burst.progress
        color, core = self.palette(burst)
        x, y = int(burst.x), int(burst.y)
        fade = 1 - p
        # 1) white-hot core / glow (additive)
        if p < .55:
            g = self.glow(color, style.core * (1.15 - p) * (2.0 if burst.tier == SPECIAL else 1.6),
                          int(8 * (1 - p / .55)) + 1)
            s.blit(g, (x - g.get_width() // 2, y - g.get_height() // 2), special_flags=pg.BLEND_ADD)
            if p < .18:
                pg.draw.circle(s, core, (x, y), max(2, int(style.core * .45 * (1 - p / .18))))
        # 2) expanding shock ring(s)
        ring = style.radius * _ease_out(p)
        width = max(1, int((5 if burst.tier in (SKILL, SPECIAL) else 3) * fade))
        if ring > 3:
            pg.draw.circle(s, _mix(core, color, p), (x, y), int(ring), width)
            if burst.tier == SPECIAL and p > .12:
                pg.draw.circle(s, color, (x, y), int(style.radius * _ease_out(p - .12) * .7), max(1, width - 1))
        # 3) radial spark streaks
        reach = style.radius * (.55 + .7 * _ease_out(p))
        for angle, length in burst.sparks:
            r0 = reach * (.25 + .55 * p)
            r1 = reach * length
            if r1 <= r0:
                continue
            ca, sa = math.cos(angle), math.sin(angle)
            pg.draw.line(s, core if p < .3 else color, (x + ca * r0, y + sa * r0), (x + ca * r1, y + sa * r1),
                         max(1, int((3 if burst.tier != NORMAL else 2) * fade + .5)))
        # 4) energy particles (ballistic, precomputed vectors)
        t = burst.age
        for angle, speed, size, hue in burst.particles:
            px = x + math.cos(angle) * speed * t
            py = y + math.sin(angle) * speed * t + 780 * t * t
            if py > FLOOR + 6:
                continue
            c = _mix(core, color, hue * .6 + p * .6)
            sz = max(1, int(size * (1.1 - p)))
            pg.draw.rect(s, c, (int(px) - sz // 2, int(py) - sz // 2, sz, sz))
        # 5) special-only flourish: crossed slash streaks and a vertical light pillar
        if burst.tier == SPECIAL and p < .5:
            k = 1 - p / .5
            for sign in (-1, 1):
                pg.draw.line(s, core, (x - 90 * k, y + sign * 34 * k), (x + 90 * k, y - sign * 34 * k), max(1, int(4 * k)))
            if burst.source == 'special':
                g = self.glow(color, 60, int(6 * k) + 1)
                tall = pg.transform.scale(g, (max(4, int(70 * k)), 360))
                s.blit(tall, (x - tall.get_width() // 2, FLOOR - 360), special_flags=pg.BLEND_ADD)

    def draw_dust(self, s, dust):
        p = min(1.0, dust.age / dust.life)
        big = dust.tier == SPECIAL
        key = (big, int(p * 12))
        image = self._dust.get(key)
        if image is None:
            w, h = (360, 90) if big else (260, 70)
            image = pg.Surface((w, h), pg.SRCALPHA)
            alpha = int(150 * (1 - p) ** 1.3)
            for i in range(9 if big else 6):
                side = -1 if i % 2 else 1
                spread = (.15 + .85 * _ease_out(p)) * (w * .42) * (.35 + .65 * (i // 2) / max(1, (9 if big else 6) // 2))
                r = int((10 + 6 * (i % 3)) * (1 + 1.4 * p))
                cx = int(w / 2 + side * spread)
                cy = int(h - 14 - (i % 3) * 5 - 22 * _ease_out(p) * (i % 2))
                pg.draw.circle(image, (176, 160, 138, alpha), (cx, cy), r)
            # A flattened shock ring on the floor
            rw = int(w * (.2 + .8 * _ease_out(p)))
            pg.draw.ellipse(image, (238, 222, 196, int(alpha * .9)), (w // 2 - rw // 2, h - 22, rw, 16), 2)
            self._dust[key] = image
        s.blit(image, (int(dust.x) - image.get_width() // 2, int(dust.y) - image.get_height() + 8))

    def draw_debris(self, s, fx):
        for d in getattr(fx, 'debris', ()):
            fade = 1.0 if d.age < d.life - .4 else max(0.0, (d.life - d.age) / .4)
            if fade <= 0:
                continue
            color = tuple(int(c * (.55 + .45 * fade)) for c in d.color)
            r = max(1, d.size)
            a = d.age * d.spin
            pts = [(d.x + math.cos(a + k * 2.1) * r, d.y + math.sin(a + k * 2.1) * r * .8) for k in range(3)]
            pg.draw.polygon(s, (24, 22, 26), [(x + 1, y + 1) for x, y in pts])
            pg.draw.polygon(s, color, pts)

    def draw(self, s, fx):
        self.draw_debris(s, fx)
        for dust in fx.dust:
            self.draw_dust(s, dust)
        for burst in fx.bursts:
            self.draw_burst(s, burst)

    def draw_flash(self, s, fx):
        alpha = fx.flash_alpha
        if alpha <= 0:
            return
        color = (255, 255, 255) if fx.flash_tier != SPECIAL else (235, 250, 255)
        self._flash.fill(color)
        self._flash.set_alpha(min(255, alpha))
        s.blit(self._flash, PLAYFIELD.topleft)

    @staticmethod
    def knockback_streaks(s, fighter):
        """Emphasise backward knockback with short motion lines behind the body."""
        if getattr(fighter, 'reaction', '') != 'fall':
            return
        vx = getattr(fighter, 'knock_vx', 0)
        if abs(vx) < 40:
            return
        trail = -1 if vx > 0 else 1
        k = min(1.0, abs(vx) / 380)
        for i, h in enumerate((40, 70, 100, 128)):
            length = int((40 + 18 * i) * k)
            y = int(fighter.y - h)
            x0 = int(fighter.x + trail * 30)
            pg.draw.line(s, (236, 240, 248), (x0, y), (x0 + trail * length, y), 2 if i % 2 else 3)

    @staticmethod
    def apply_shake(s, fx, scratch=None):
        """Offset only the playfield band; HP bars and footer stay rock steady."""
        dx, dy = fx.shake_offset()
        if not dx and not dy:
            return scratch
        if scratch is None or scratch.get_size() != PLAYFIELD.size:
            scratch = pg.Surface(PLAYFIELD.size)
        scratch.blit(s, (0, 0), PLAYFIELD)
        s.blit(scratch, (PLAYFIELD.x + dx, PLAYFIELD.y + dy))
        return scratch
