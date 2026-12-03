"""Junho's rendering, built only from the supplied sheets in game1/assets/junho/.

Frame meanings follow assets/junho/readme.txt (zero-based, left->right, top->bottom):
  junho_core_4x4            idle, walk, crouch, jump, jab / straight, cap-adjust and stretch idles
  junho_bottle_combat_4x4   explicit source rectangles (uneven rows): overhead strike 0-3, two-handed
                            skill 4-7, Hydro Guard 8-11, Overdrive Kick 12-15 (jug baked in 0-11)
  junho_hydration_4x4       entrance / last sip / cap turn / empty-bottle joke
  junho_rush_4x3            ultimate body poses (no jug); green afterimages are tinted copies
  junho_reactions_4x2       hit, knockdown, lying, get-up
  junho_bottle_props_4x2    separate jug states (floor jug in the ultimate, dropped jug on defeat)
  junho_speed_fx_4x3        mixed green effects (fist streak, swoosh, starburst, crescent, sparks,
                            ground ring, aura, low ring, dash streak, aerial arc, warning arrows)
  junho_water_fx_4x2        overhead strike splash (row 1) / horizontal skill splash (row 2)
  junho_ultimate_fx_4x2     final kick explosion
  junho_portrait            select / VS / HUD / cut-in
One body scale per sheet, calibrated so every sheet's standing figure is the same height.
Code-drawn extras are presentation only (darkening, speed lines, bolts, captions).  Every hit
region comes from junho.py geometry; nothing here changes gameplay.
"""
import math
import random
from dataclasses import replace
from pathlib import Path
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT
from .benoit_visuals import Visuals
from .cinematics import CutIn
from .cutin_render import CutInRenderer, BAND_H
from .fatemeh_visuals import slice_sheet, scaled
from .junho import (Junho, CHARACTER_ID, HydroOverdrive, JUNHO_ATTACKS, ENTRANCE_SECONDS, ENTRANCE_TIMES,
                    ENTRANCE_WALK, SEQUENCE_TIMES as SEQ, DASH_WARNING, RUSH_TIMES, MISS_TIMES, JUG_OFFSET)

ROOT = Path(__file__).resolve().parent / 'assets' / 'junho'
GREEN = (80, 240, 100)
DEEP_GREEN = (20, 120, 40)
LIME = (200, 255, 170)
WATER = (150, 215, 255)
COMBAT_HEIGHT = 162
BOTTLE_RECTS = [(0, 0, 314, 344), (314, 0, 313, 344), (627, 0, 313, 344), (940, 0, 314, 344),
                (0, 344, 314, 286), (314, 344, 313, 286), (627, 344, 313, 286), (940, 344, 314, 286),
                (0, 630, 314, 286), (314, 630, 313, 286), (627, 630, 313, 286), (940, 630, 314, 286),
                (0, 916, 314, 338), (314, 916, 313, 338), (627, 916, 313, 338), (940, 916, 314, 338)]
# Calibration: every sheet's standing figure -> COMBAT_HEIGHT (measured source pixels).
CORE_STANDING = 261              # core 00 idle
BOTTLE_STANDING = 259            # bottle 00 carrying (same upright stance)
HYDRATION_STANDING = 251         # hydration 11 ready stance == core 00 stance
REACTION_STANDING = 322          # reactions 07 tired guard == core 00 stance
RUSH_HEAD = (47, 50)             # cap-to-chin: core 00 vs rush 03 (rush is drawn larger)
AIRBORNE_CORE = (7, 12)
AIRBORNE_REACTION = (3,)
GROUNDED_RUSH = (0, 1, 2, 3, 11)
JUG_HEIGHT = 56                  # floor / dropped jug height on screen (bottle 00 jug ~40-50 px)
FIST = {9: (269, 78), 10: (270, 79)}                 # core jab / straight contact
BOTTLE_POINTS = {2: (222, 181), 6: (230, 118), 9: (190, 100), 10: (178, 124), 14: (240, 117)}
RUSH_LEG = {9: (240, 300), 10: (320, 265)}           # glowing leg / downward kick foot
IDLE_VARIATIONS = (('core', 14, .7), ('bottle', 0, .7), ('core', 15, .75))
IDLE_EVERY = 4.5
SPEED_FX = {  # frame: (scale, anchor source px)
    0: (.42, (330, 195)), 1: (.5, (195, 186)), 2: (.42, (190, 183)), 3: (.38, (187, 188)),
    4: (.5, (192, 262)), 5: (.55, (191, 240)), 6: (.72, (186, 290)), 7: (.65, (195, 245)),
    8: (.7, (358, 170)), 9: (1.0, (196, 165)), 10: (.5, (341, 173)), 11: (.5, (327, 175))}
WATER_OVERHEAD = (.48, (222, 330))
WATER_SKILL = (.45, (330, 212))
ULT_FX = (1.6, (222, 330))


def cells_of(image, cols, rows, rects=None):
    if rects:
        return [image.subsurface(r).copy() for r in rects]
    return slice_sheet(image, cols, rows)


def feet_anchor(cell):
    """(feet centre x, feet bottom y) in source pixels."""
    box = cell.get_bounding_rect(min_alpha=128)
    band = pg.Rect(box.x, box.bottom - max(6, box.height // 9), box.width, max(6, box.height // 9))
    sub = cell.subsurface(band).get_bounding_rect(min_alpha=128)
    return (band.x + sub.centerx, box.bottom)


def ground_anchors(cells, cols, airborne=()):
    """Feet anchors; airborne frames keep their row's ground line and the box centre x."""
    feet = [feet_anchor(c) for c in cells]
    rows = {}
    for i, (_, bottom) in enumerate(feet):
        if i not in airborne:
            rows.setdefault(i // cols, []).append(bottom)
    out = []
    for i, cell in enumerate(cells):
        if i in airborne:
            line = sorted(rows.get(i // cols, [feet[i][1]]))
            out.append((cell.get_bounding_rect(min_alpha=128).centerx, line[len(line) // 2]))
        else:
            out.append(feet[i])
    return out


def bolt(s, color, a, b, rng, segments=6, spread=12, width=2, core=(235, 255, 230)):
    points = [a]
    for i in range(1, segments):
        k = i / segments
        points.append((a[0] + (b[0] - a[0]) * k + rng.uniform(-spread, spread),
                       a[1] + (b[1] - a[1]) * k + rng.uniform(-spread, spread)))
    points.append(b)
    pg.draw.lines(s, color, False, points, width + 2)
    pg.draw.lines(s, core, False, points, max(1, width - 1))


def radial(radius, color):
    image = pg.Surface((radius * 2, radius * 2))
    image.fill((0, 0, 0))
    for r in range(radius, 0, -3):
        k = (1 - r / radius) ** 2 * .8
        pg.draw.circle(image, tuple(int(c * k) for c in color), (radius, radius), r)
    return image


class JunhoVisuals:
    def __init__(self, ui):
        self.ui = ui
        load = lambda name: image_cache.load(ROOT / name)
        core = cells_of(load('junho_core_4x4.png'), 4, 4)
        bottle = cells_of(load('junho_bottle_combat_4x4.png'), 4, 4, BOTTLE_RECTS)
        hydration = cells_of(load('junho_hydration_4x4.png'), 4, 4)
        rush = cells_of(load('junho_rush_4x3.png'), 4, 3)
        reactions = cells_of(load('junho_reactions_4x2.png'), 4, 2)
        height = lambda cell: cell.get_bounding_rect(min_alpha=128).height
        self.scale = {'core': COMBAT_HEIGHT / height(core[0])}
        core_scale = self.scale['core']
        self.scale['bottle'] = COMBAT_HEIGHT / height(bottle[0])           # bottle 00 upright (~259 px)
        self.scale['hydration'] = core_scale * CORE_STANDING / height(hydration[11])
        self.scale['reactions'] = core_scale * CORE_STANDING / height(reactions[7])
        self.scale['rush'] = core_scale * RUSH_HEAD[0] / RUSH_HEAD[1]
        rush_anchor = []
        for i, cell in enumerate(rush):
            rush_anchor.append(feet_anchor(cell) if i in GROUNDED_RUSH else cell.get_bounding_rect(min_alpha=128).center)
        self.anchors = {'core': ground_anchors(core, 4, AIRBORNE_CORE),
                        'bottle': ground_anchors(bottle, 4),
                        'hydration': ground_anchors(hydration, 4),
                        'reactions': ground_anchors(reactions, 4, AIRBORNE_REACTION),
                        'rush': rush_anchor}
        source = {'core': core, 'bottle': bottle, 'hydration': hydration, 'rush': rush, 'reactions': reactions}
        self.sheets = {name: scaled(cells, self.scale[name], self.anchors[name], False) for name, cells in source.items()}
        # Separate jug: scaled to the hand-held jug size; upright states stand on their base.
        props = cells_of(load('junho_bottle_props_4x2.png'), 4, 2)
        self.prop_scale = JUG_HEIGHT / height(props[0])
        prop_anchor = []
        for i, cell in enumerate(props):
            box = cell.get_bounding_rect(min_alpha=128)
            prop_anchor.append((box.centerx, box.bottom) if i in (0, 1, 2, 3, 7) else box.center)
        self.sheets['props'] = scaled(props, self.prop_scale, prop_anchor, True)
        speed = cells_of(load('junho_speed_fx_4x3.png'), 4, 3)
        for i, cell in enumerate(speed):
            scale, anchor = SPEED_FX[i]
            self.sheets[('speed', i)] = scaled([cell], scale, anchor, True)
        water = cells_of(load('junho_water_fx_4x2.png'), 4, 2)
        self.sheets['water_over'] = scaled(water[:4], WATER_OVERHEAD[0], WATER_OVERHEAD[1], True)
        self.sheets['water_skill'] = scaled(water[4:], WATER_SKILL[0], WATER_SKILL[1], True)
        self.sheets['ult'] = scaled(cells_of(load('junho_ultimate_fx_4x2.png'), 4, 2), ULT_FX[0], ULT_FX[1], True)
        self.portrait = load('junho_portrait.png')
        self.flip_cache = {}
        self.tint_cache = {}
        self.ko_times = {}
        self.victory_times = {}
        self.idle = {}                 # id(f) -> (idle since, variation counter)
        self.guard_seen = {}           # id(f) -> (last blocking time, guard started)
        self.contacts = {}             # id(f) -> attack_id whose contact FX already spawned
        self.local_fx = []             # (kind, x, y, facing, start)
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self.green_glow = radial(40, (90, 255, 110))
        self.big_glow = radial(90, (90, 255, 110))
        self.eye_glow = radial(10, (120, 255, 120))
        self._arena = None
        self._elapsed = 0.0
        self._proxy = {}

    # ---- helpers -----------------------------------------------------------------------------
    def frame(self, sheet, index, facing):
        key = (sheet, index, facing)
        if key not in self.flip_cache:
            entry = self.sheets[sheet] if not isinstance(sheet, tuple) else self.sheets[sheet]
            image, anchor = entry[index if not isinstance(sheet, tuple) else 0]
            if facing < 0:
                image = pg.transform.flip(image, True, False)
                anchor = (image.get_width() - anchor[0], anchor[1])
            self.flip_cache[key] = (image, anchor)
        return self.flip_cache[key]

    def blit(self, s, sheet, index, x, y, facing, alpha=None):
        image, anchor = self.frame(sheet, index, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)          # keep per-pixel alpha (never None: it drops SRCALPHA)

    def fx(self, s, index, x, y, facing, alpha=None, add=False):
        image, anchor = self.frame(('speed', index), 0, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)

    def tinted(self, sheet, index, facing):
        """Green afterimage made from the actual body frame (visual only)."""
        key = (sheet, index, facing)
        if key not in self.tint_cache:
            image, anchor = self.frame(sheet, index, facing)
            ghost = image.copy()
            ghost.fill((40, 255, 90, 255), special_flags=pg.BLEND_RGBA_MULT)
            ghost.fill((30, 90, 30, 0), special_flags=pg.BLEND_RGBA_ADD)
            self.tint_cache[key] = (ghost, anchor)
        return self.tint_cache[key]

    def ghost(self, s, sheet, index, x, y, facing, alpha):
        image, anchor = self.tinted(sheet, index, facing)
        image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        image.set_alpha(255)

    def point(self, sheet, index, point, x, y, facing):
        """World position of a source point of a body frame drawn with its anchor at (x, y)."""
        ax, ay = self.anchors[sheet][index]
        k = self.scale[sheet]
        return (x + facing * (point[0] - ax) * k, y + (point[1] - ay) * k)

    def sequence_cut(self, arena):
        director = getattr(arena, 'cinematics', None) if arena is not None else None
        cut = director.active if director is not None else None
        if cut is None or getattr(cut.profile, 'kind', 'cutin') != 'sequence' or cut.profile.character_id != CHARACTER_ID:
            return None
        return cut

    @staticmethod
    def effects(arena, kind):
        return [e for e in getattr(arena, 'ability_objects', ()) if isinstance(e, kind) and not e.expired]

    def overdrive_of(self, f):
        if self._arena is None:
            return None
        for e in self.effects(self._arena, HydroOverdrive):
            if e.caster is f and e.time < 1e8:
                return e
        return None

    def shadow(self, s, x, width=92):
        pg.draw.ellipse(s, (10, 10, 14), (int(x) - width // 2, FLOOR - 8, width, 16))

    # ---- entrance: HYDRATION CHECK ---------------------------------------------------------
    @staticmethod
    def entrance_time(arena, f):
        if arena is None or not isinstance(f, Junho) or getattr(arena, 'entrance_done', True):
            return None
        t = getattr(arena, 'entrance_time', 0.0)
        return t if 0.0 < t < ENTRANCE_SECONDS else None

    @staticmethod
    def entrance_frame(t):
        T = ENTRANCE_TIMES
        for limit, frame in ((T['stop'], 0), (T['open'], 1), (T['drink'], 2), (T['drink2'], 3), (T['close'], 4),
                             (T['place'], 6), (T['cap'], 7), (T['cap2'], 8), (T['cap3'], 9), (T['burst'], 10)):
            if t < limit:
                return frame
        return 11

    def entrance_x(self, f, t):
        k = min(1.0, t / ENTRANCE_TIMES['stop'])
        return f.x - f.facing * ENTRANCE_WALK * (1 - k * (2 - k)) ** 1 if k < 1 else f.x

    def draw_entrance(self, s, f, t):
        T = ENTRANCE_TIMES
        x = self.entrance_x(f, t)
        frame = self.entrance_frame(t)
        bob = abs(math.sin(t * 16)) * -3 if t < T['stop'] else 0
        if T['drink'] <= t < T['close']:
            bob = math.sin(t * 22) * 1.5                      # exaggerated gulping
        self.shadow(s, x)
        jug_x = f.x + f.facing * JUG_OFFSET
        if T['cap'] <= t < T['burst'] + .2:                  # jug set down on the floor
            alpha = 255 if t < T['burst'] else 255 * (1 - (t - T['burst']) / .2)
            self.blit(s, 'props', 1, jug_x, FLOOR + 1, f.facing, alpha)
        if t >= T['gather']:
            k = min(1.0, (t - T['gather']) / (T['burst'] - T['gather']))
            if t < T['burst']:
                self.fx(s, 5, f.x, FLOOR - 6, f.facing, 90 + 160 * k)
                self.fx(s, 4, f.x, FLOOR + 2, f.facing, 255 * k)
        if T['burst'] <= t < T['burst'] + .28:
            p = (t - T['burst']) / .28
            self.fx(s, 6, f.x, FLOOR + 4, f.facing, 255 * (1 - p))
        self.blit(s, 'hydration', frame, x, f.y + bob, f.facing)
        if T['burst'] <= t < T['burst'] + .3:
            p = (t - T['burst']) / .3
            self.fx(s, 7, f.x, FLOOR - 4, f.facing, 255 * (1 - p))
            s.blit(self.green_glow, (round(f.x) - 40, FLOOR - 50), special_flags=pg.BLEND_ADD)

    # ---- frames ---------------------------------------------------------------------------------
    def frame_index(self, f, hp, elapsed, victory=False):
        key = id(f)
        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = elapsed
            age = elapsed - self.ko_times[key]
            return 'reactions', 1 if age < .12 else 2 if age < .25 else 3 if age < .42 else 4
        self.ko_times.pop(key, None)
        if f.reaction == 'hit':
            return 'reactions', 0 if f.reaction_duration < .28 or f.reaction_age < .05 else 1
        if f.reaction == 'fall':
            return 'reactions', 2 if f.reaction_age < .12 else 3
        if f.reaction == 'down':
            return 'reactions', 4
        if f.reaction == 'getup':
            return 'reactions', 5 if f.reaction_age < .2 else 6
        if victory:
            start = self.victory_times.setdefault(key, elapsed)
            age = elapsed - start
            for limit, sheet, index in ((.35, 'core', 0), (.8, 'hydration', 10), (1.3, 'hydration', 13),
                                        (1.95, 'hydration', 14)):
                if age < limit:
                    return sheet, index
            return 'hydration', 15
        self.victory_times.pop(key, None)
        if f.ability == 'smash':
            t = f.ability_age
            return 'bottle', 4 if t < .2 else 5 if t < .38 else 6 if t < .55 else 7
        if f.guard_stun > 0:
            return 'bottle', 10
        if f.blocking:
            last, started = self.guard_seen.get(key, (-9.0, elapsed))
            return 'bottle', 8 if elapsed - started < .07 else 9
        if f.stun:
            return 'reactions', 0
        if f.attack in ('jab', 'straight', 'punch'):
            return 'core', f.normal_attack_frame()
        if f.attack == 'bottle':
            spec = JUNHO_ATTACKS['bottle']
            return 'bottle', 0 if f.age < spec.startup * .35 else f.normal_attack_frame()
        if f.attack in ('overdrive', 'kick'):
            spec = JUNHO_ATTACKS['overdrive']
            if f.age < spec.startup * .5:
                return 'bottle', 12
            return 'bottle', f.normal_attack_frame() if f.attack == 'overdrive' else 14
        if not f.grounded:
            return 'core', 7 if f.vy < 0 else 12
        last, _ = self.guard_seen.get(key, (-9.0, 0.0))
        if 0 < elapsed - last < .12:
            return 'bottle', 11                                   # lowering the Hydro Guard
        if f.crouching:
            return 'core', 6
        if f.moving:
            return 'core', (2, 3)[int(f.anim_time * 7) % 2]
        since, count = self.idle.get(key, (elapsed, 0))
        idle_for = elapsed - since
        if idle_for > IDLE_EVERY:
            sheet, index, length = IDLE_VARIATIONS[count % len(IDLE_VARIATIONS)]
            if idle_for < IDLE_EVERY + length:
                return sheet, index
            self.idle[key] = (elapsed, count + 1)
        return 'core', (0, 1)[int(f.anim_time * 2.5) % 2]

    def track(self, f, elapsed, sheet, index):
        key = id(f)
        idle = sheet == 'core' and index in (0, 1, 14, 15) or (sheet, index) == ('bottle', 0) and not f.attack
        if not idle or f.attack or f.moving or f.ability or not f.grounded:
            since, count = self.idle.get(key, (elapsed, 0))
            self.idle[key] = (elapsed, count)
        elif key not in self.idle:
            self.idle[key] = (elapsed, 0)
        last, started = self.guard_seen.get(key, (-9.0, elapsed))
        if f.blocking or f.guard_stun > 0:
            if elapsed - last > .05:
                started = elapsed
            self.guard_seen[key] = (elapsed, started)
        if len(self.idle) > 8:
            self.idle.clear()
        if len(self.guard_seen) > 8:
            self.guard_seen.clear()

    # ---- renderer interface -------------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: ultimate darkening, warning lane, the empty jug on the floor."""
        self._arena = arena
        self._elapsed = elapsed
        if self.sequence_cut(arena) is not None:
            return
        for od in self.effects(arena, HydroOverdrive):
            t = od.time
            if t > 1e8:
                continue
            darkness = 120
            if od.hit_at is not None and t - od.hit_at > RUSH_TIMES['land']:
                darkness = int(120 * max(0.0, 1 - (t - od.hit_at - RUSH_TIMES['land']) / .3))
            elif od.stop_at is not None:
                darkness = int(120 * max(0.0, 1 - (t - od.stop_at) / .3))
            if darkness > 0:
                self.dim.fill((4, 14, 8))
                self.dim.set_alpha(darkness)
                s.blit(self.dim, (0, 0))
            if od.warning:
                self.draw_warning(s, od, t)
            if not self.jug_picked(od):
                self.blit(s, 'props', 3, od.jug_x, FLOOR + 1, od.direction)

    @staticmethod
    def jug_picked(od):
        t = od.time
        if od.hit_at is not None:
            return t - od.hit_at >= RUSH_TIMES['zip']
        if od.stop_at is not None:
            return t - od.stop_at >= MISS_TIMES['pick']
        return False

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        arena = self._arena
        if arena is not None and f in arena.fighters:
            cut = self.sequence_cut(arena)
            if cut is not None and cut.owner == arena.fighters.index(f):
                return                       # drawn undimmed by draw_sequence
            t = self.entrance_time(arena, f)
            if t is not None and hp > 0:
                self.draw_entrance(s, f, t)
                return
            if f.ability == 'overdrive' and hp > 0:
                od = self.overdrive_of(f)
                if od is not None:
                    self.draw_overdrive_body(s, f, od, elapsed)
                    return
        sheet, index = self.frame_index(f, hp, elapsed, victory)
        self.track(f, elapsed, sheet, index)
        self.shadow(s, f.x)
        if f.attack == 'overdrive' and f.age < JUNHO_ATTACKS['overdrive'].startup + .04:
            for back, alpha in ((60, 70), (30, 120)):      # brief acceleration afterimages
                self.ghost(s, sheet, index, f.x - f.facing * back, f.y, f.facing, alpha)
        self.blit(s, sheet, index, f.x, f.y, f.facing)
        if hp > 0:
            self.attack_fx(s, f, sheet, index, elapsed)
        else:
            self.draw_dropped_jug(s, f, elapsed)

    def attack_fx(self, s, f, sheet, index, elapsed):
        """Green trails at the real contact points (presentation only)."""
        if f.attack == 'jab' and index == 9:
            x, y = self.point('core', 9, FIST[9], f.x, f.y, f.facing)
            self.fx(s, 0, x, y, f.facing, 200)
        elif f.attack == 'straight' and index == 10:
            x, y = self.point('core', 10, FIST[10], f.x, f.y, f.facing)
            self.fx(s, 1, x - f.facing * 30, y + 4, f.facing, 210)
            s.blit(self.green_glow, (round(x) - 40, round(y) - 40), special_flags=pg.BLEND_ADD)
        elif f.attack == 'overdrive' and index == 14:
            x, y = self.point('bottle', 14, BOTTLE_POINTS[14], f.x, f.y, f.facing)
            self.fx(s, 3, x - f.facing * 20, y, f.facing, 160)
        elif f.ability == 'smash':
            t = f.ability_age
            if .3 <= t < .42:
                x, y = self.point('bottle', 5, (175, 125), f.x, f.y, f.facing)
                self.blit(s, 'water_skill', 0, x + f.facing * 40, y, f.facing)
            elif .38 <= t < .6 and not self.smash_connected():
                x, y = self.point('bottle', 6, BOTTLE_POINTS[6], f.x, f.y, f.facing)
                frame = 2 if t < .5 else 3                      # whiff: water flies off the swing
                self.blit(s, 'water_skill', frame, x + f.facing * 50, y + 10, f.facing, 220)
        # One contact burst per connected basic attack (bottle splash / kick shockwave).
        if f.struck and f.attack in ('bottle', 'overdrive') and self.contacts.get(id(f)) != f.attack_id:
            self.contacts[id(f)] = f.attack_id
            arena = self._arena
            if arena is not None and f in arena.fighters:
                target = arena.fighters[1 - arena.fighters.index(f)]
                if f.attack == 'bottle':
                    self.local_fx.append(('water_over', target.x - f.facing * 10, target.y - 138, f.facing, elapsed))
                else:
                    self.local_fx.append(('kick_wave', target.x - f.facing * 20, target.y - 95, f.facing, elapsed))
            if len(self.contacts) > 8:
                self.contacts.clear()
        if (sheet, index) == ('bottle', 10) and f.guard_stun > 0:
            x, y = self.point('bottle', 10, BOTTLE_POINTS[10], f.x, f.y, f.facing)
            self.blit(s, 'water_over', 3, x, y + 30, f.facing, 200)

    def smash_connected(self):
        fx = getattr(self._arena, 'fx', None) if self._arena is not None else None
        return any(e.kind == 'smash_hit' and e.character_id == CHARACTER_ID for e in (fx.sprite_events if fx else ()))

    def draw_dropped_jug(self, s, f, elapsed):
        """Defeat: the jug slips, bounces once, settles beside him (no breakage)."""
        start = self.ko_times.get(id(f))
        if start is None:
            return
        t = elapsed - start
        x0, y0 = f.x + f.facing * 25, FLOOR - 110
        rest = f.x - f.facing * 150                # beside his head, away from the opponent
        if t < .38:
            k = t / .38
            x = x0 + (rest + 15 * f.facing - x0) * k
            y = y0 + (FLOOR - 24 - y0) * k * k - 50 * math.sin(math.pi * k)
            self.blit(s, 'props', 5, x, y, f.facing)
        elif t < .62:
            k = (t - .38) / .24
            x = rest + 15 * f.facing * (1 - k)
            y = FLOOR - 26 - 34 * math.sin(math.pi * k)
            self.blit(s, 'props', 6, x, y, f.facing)
        else:
            self.blit(s, 'props', 7, rest, FLOOR + 1, f.facing)

    def draw_foreground(self, s, arena, elapsed):
        """In front of everyone: the Hypersonic Rush choreography."""
        if self.sequence_cut(arena) is not None:
            return
        for od in self.effects(arena, HydroOverdrive):
            if od.hit_at is not None and od.time < 1e8:
                r = od.time - od.hit_at
                if r < RUSH_TIMES['impact']:
                    self.draw_rush(s, arena, od, r, elapsed)

    def draw_effects(self, s, arena, elapsed):
        self._arena = arena
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.character_id != CHARACTER_ID:
                continue
            p = min(.999, event.age / max(.01, event.life))
            if event.kind == 'smash_hit':
                self.blit(s, 'water_skill', 1 + min(2, int(p * 3)), event.x + event.direction * 70, event.y,
                          event.direction)
                if p < .4:
                    self.fx(s, 2, event.x, event.y, event.direction, 255 * (1 - p / .4))
            elif event.kind == 'rush_hit':
                self.fx(s, 2, event.x, event.y, event.direction, 255 * (1 - p))
            elif event.kind == 'final_impact':
                frame = min(7, int(p * 9)) if p < .3 else min(7, 3 + int((p - .3) / .7 * 5))
                self.blit(s, 'ult', frame, event.x, FLOOR + 6, event.direction)
                if p < .25:
                    s.blit(self.big_glow, (round(event.x) - 90, FLOOR - 140), special_flags=pg.BLEND_ADD)
        self.local_fx = [e for e in self.local_fx if 0 <= elapsed - e[4] < .34]
        for kind, x, y, facing, start in self.local_fx:
            p = (elapsed - start) / .34
            if kind == 'water_over':
                self.blit(s, 'water_over', min(3, int(p * 4)), x, y, facing)
            else:
                self.fx(s, 3, x, y, facing, 255 * (1 - p))
                if p < .5:
                    self.fx(s, 2, x + facing * 10, y, facing, 255 * (1 - p * 2))

    # ---- ultimate (simulation phases) --------------------------------------------------------
    def draw_warning(self, s, od, t):
        """Clear warning of the dash along its real lane (never the full screen)."""
        x0, y0, w, h = od.lane_box()
        k = t / DASH_WARNING
        band = pg.Surface((max(1, int(w)), int(h)), pg.SRCALPHA)
        band.fill((90, 255, 110, int(30 + 40 * k)))
        s.blit(band, (int(x0), int(y0)))
        pg.draw.line(s, GREEN, (x0, y0), (x0 + w, y0), 2)
        frame = 11 if k > .85 else 10
        alpha = 255 if frame == 11 or int(t * 14) % 2 == 0 else 150
        image, anchor = self.frame(('speed', frame), 0, od.direction)
        step = image.get_width() + 10
        x = od.origin + od.direction * (90 + (t * 700) % step)
        cy = FLOOR - h / 2
        while (x < x0 + w + step) if od.direction > 0 else (x > x0 - step):
            if x0 - step < x < x0 + w + step:
                self.fx(s, frame, x, cy, od.direction, alpha)
            x += od.direction * step

    def draw_overdrive_body(self, s, f, od, elapsed):
        t = od.time
        d = od.direction
        rng = random.Random(int(elapsed * 30))
        if od.warning:
            self.shadow(s, f.x)
            self.fx(s, 6, f.x - d * 6, FLOOR + 4, d, 150 + 60 * math.sin(t * 30))
            self.fx(s, 5, f.x, FLOOR - 6, d, 200)
            self.blit(s, 'rush', 0, f.x, FLOOR, d)
            for i in range(2):
                a = (f.x + rng.uniform(-40, 40), FLOOR - rng.uniform(90, 160))
                bolt(s, GREEN, a, (a[0] + rng.uniform(-30, 30), a[1] + rng.uniform(30, 70)), rng, 4, 8, 1)
            return
        if od.dashing:
            frame = 1 if t - DASH_WARNING < .05 else 2
            for back, alpha in ((180, 50), (120, 90), (60, 140)):
                self.ghost(s, 'rush', frame, f.x - d * back, FLOOR, d, alpha)
            self.fx(s, 8, f.x - d * 20, FLOOR - 70, d, 230)
            self.blit(s, 'rush', frame, f.x, FLOOR, d)
            self.speed_lines(s, rng, f.x - d * 200, FLOOR - 70, d, 6)
            return
        if od.hit_at is not None:
            r = t - od.hit_at
            T = RUSH_TIMES
            if r < T['impact']:
                return                                   # in the rush (draw_foreground)
            if r < T['land']:
                self.shadow(s, f.x)
                self.blit(s, 'rush', 11, f.x, FLOOR, d)
                return
            self.aftermath(s, f, od, r - T['land'], d, T['zip'] - T['land'],
                           ((T['pick'] - T['land'], 12), (T['drink'] - T['land'], 13), (T['inspect'] - T['land'], 14),
                            (9.0, 15)))
            return
        if od.stop_at is not None:
            after = t - od.stop_at
            if after < MISS_TIMES['zip']:
                self.shadow(s, f.x)
                self.blit(s, 'rush', 11, f.x, FLOOR, d)
                return
            self.aftermath(s, f, od, after - MISS_TIMES['zip'], d, MISS_TIMES['pick'] - MISS_TIMES['zip'],
                           ((9.0, 12),))

    def aftermath(self, s, f, od, t, d, zip_time, frames):
        """Zip back to the jug, then the silent empty-bottle joke (hydration 12-15)."""
        if t < zip_time:
            k = t / zip_time
            start = od.impact_x - d * 60 if od.impact_x is not None else od.dash_x
            end = od.jug_x - d * JUG_OFFSET
            x = start + (end - start) * k
            back = -1 if end < start else 1
            for i, alpha in ((3, 50), (2, 90), (1, 140)):
                self.ghost(s, 'rush', 2, x - back * 45 * i, FLOOR, back, alpha)
            self.blit(s, 'rush', 2, x, FLOOR, back)
            return
        self.shadow(s, f.x)
        t -= zip_time
        for limit, index in frames:
            if t < limit - zip_time:
                self.blit(s, 'hydration', index, f.x, FLOOR, d)
                return
        self.blit(s, 'hydration', frames[-1][1], f.x, FLOOR, d)

    def speed_lines(self, s, rng, x, y, d, count, spread=70):
        for i in range(count):
            sy = y + rng.uniform(-spread, spread)
            length = rng.uniform(120, 300)
            tail = x - d * rng.uniform(0, 200)
            pg.draw.line(s, (60, 200, 80) if i % 2 else (200, 255, 200), (tail, sy), (tail - d * length, sy), 2)

    def draw_rush(self, s, arena, od, r, elapsed):
        """Confirmed hit only: afterimages around the carried target, aerial hits, final kick."""
        target = arena.fighters[1 - od.owner]
        d = od.direction
        cx, cy = target.x, target.y - 80
        rng = random.Random(int(r * 40) + 7)
        T = RUSH_TIMES
        self.speed_lines(s, rng, cx + d * 300, cy, d, 5, 120)
        if r < T['launch']:
            # Strikes from several directions: alternating sides, earlier positions as afterimages.
            slot = int(r / .1)
            for i in range(max(0, slot - 2), slot + 1):
                side = d if i % 2 == 0 else -d
                x = cx - side * 70
                alpha = 255 if i == slot else 70
                if i == slot:
                    self.blit(s, 'rush', 3, x, FLOOR, side, 200)
                else:
                    self.ghost(s, 'rush', 3, x, FLOOR, side, alpha)
            return
        if r < T['hover']:
            k = (r - T['launch']) / (T['hover'] - T['launch'])
            x, y = cx - d * 40, cy + 40 - 40 * k
            self.ghost(s, 'rush', 4, x, y + 60, d, 90)
            self.blit(s, 'rush', 4, x, y, d)
            return
        if r < T['leap']:
            # Rapid direction changes around the airborne target with large green arcs.
            phase = (r - T['hover']) / .09
            slot = int(phase)
            frames = (5, 6, 7, 5, 6, 7)
            angles = (200, 330, 120, 20, 250, 80)
            for i in range(max(0, slot - 2), slot + 1):
                angle = math.radians(angles[i % len(angles)])
                x, y = cx + math.cos(angle) * 95, cy + math.sin(angle) * 70
                face = 1 if cx >= x else -1
                if i == slot:
                    self.blit(s, 'rush', frames[i % len(frames)], x, y, face)
                else:
                    self.ghost(s, 'rush', frames[i % len(frames)], x, y, face, 80)
            arc = 1 if slot % 2 == 0 else -1
            self.fx(s, 9, cx, cy - 10, arc * d, 220)
            return
        top = max(232, cy - 175)                 # stays below the HUD, above the target
        if r < T['dive'] - .09:
            k = min(1.0, (r - T['leap']) / .1)
            x, y = cx - d * 40 * (1 - k), cy - (cy - top) * k
            self.ghost(s, 'rush', 8, x, y + 50, d, 90)
            self.blit(s, 'rush', 8, x, y, d)
            return
        if r < T['dive']:
            # Suspended above the target, energy concentrating in the leg.
            x, y = cx - d * 10, top
            self.fx(s, 6, x, y + 90, d, 140)
            self.blit(s, 'rush', 9, x, y, d)
            lx, ly = self.rush_point(9, RUSH_LEG[9], x, y, d)
            s.blit(self.big_glow, (round(lx) - 90, round(ly) - 90), special_flags=pg.BLEND_ADD)
            return
        k = min(1.0, (r - T['dive']) / (T['impact'] - T['dive']))
        x, y = cx - d * 10, top + (FLOOR - 120 - top) * k
        for i, alpha in ((2, 60), (1, 120)):
            self.ghost(s, 'rush', 10, x, y - 60 * i, d, alpha)
        self.blit(s, 'rush', 10, x, y, d)
        lx, ly = self.rush_point(10, RUSH_LEG[10], x, y, d)
        s.blit(self.green_glow, (round(lx) - 40, round(ly) - 40), special_flags=pg.BLEND_ADD)

    def rush_point(self, index, point, x, y, d):
        ax, ay = self.anchors['rush'][index]
        k = self.scale['rush']
        return (x + d * (point[0] - ax) * k, y + (point[1] - ay) * k)

    # ---- activation sequence (world frozen and darkened) ------------------------------------
    def proxy_cut(self, cut):
        key = id(cut.profile)
        profile = self._proxy.get(key)
        if profile is None:
            profile = replace(cut.profile, kind='cutin', duration=SEQ['band'] + .05, cues=())
            self._proxy[key] = profile
        return CutIn(cut.owner, profile, cut.cast_id, cut.ability, min(cut.age, profile.duration))

    def sequence_frame(self, age):
        sip = SEQ['sip']
        if age < SEQ['open']:
            return 'core', 0
        for limit, sheet, index in ((sip[0], 'hydration', 2), (sip[1], 'hydration', 3), (sip[2], 'hydration', 4),
                                    (sip[3], 'hydration', 5), (SEQ['place'], 'hydration', 6),
                                    (SEQ['floor'], 'hydration', 7), (SEQ['charge'], 'hydration', 10)):
            if age < limit:
                return sheet, index
        return 'rush', 0

    def caption(self, s, text, y, size, color, k):
        if k <= 0:
            return
        image = self.ui.text_image(text, size, color, True, 3, False)[0] if hasattr(self.ui, 'text_image') else None
        if image is None:
            self.ui.text(s, text, WIDTH // 2, y, size, color, center=True, bold=True, track=3)
            return
        plate = pg.Surface((image.get_width() + 60, image.get_height() + 18), pg.SRCALPHA)
        plate.fill((4, 16, 8, int(210 * k)))
        pg.draw.rect(plate, (*GREEN, int(255 * k)), plate.get_rect(), 2)
        x = WIDTH // 2 - plate.get_width() // 2
        s.blit(plate, (x, y - 9))
        image.set_alpha(int(255 * k))
        s.blit(image, (x + 30, y))
        image.set_alpha(255)

    def draw_sequence(self, s, arena, elapsed):
        cut = self.sequence_cut(arena)
        if cut is None:
            return
        f = arena.fighters[cut.owner]
        if not isinstance(f, Junho):
            return
        age = cut.age
        d = f.ability_direction
        rng = random.Random(int(age * 24) + cut.cast_id)
        self.dim.fill((2, 10, 4))
        self.dim.set_alpha(int(190 * min(1.0, age / .2)))
        s.blit(self.dim, (0, 0))
        jug_x = f.x + d * JUG_OFFSET
        sheet, index = self.sequence_frame(age)
        if age >= SEQ['floor']:
            self.blit(s, 'props', 3, jug_x, FLOOR + 1, d)          # the empty jug, on the floor
        if age >= SEQ['charge']:
            k = min(1.0, (age - SEQ['charge']) / .2)
            ring = (age - SEQ['charge']) / (2.0 - SEQ['charge'])
            self.fx(s, 7, f.x, FLOOR - 4, d, 255 * (1 - ring))
            self.fx(s, 6, f.x - d * 6, FLOOR + 4, d, 255 * k)
            for i in range(10):                                  # wind
                y = FLOOR - rng.uniform(10, 260)
                x = f.x + rng.uniform(-300, 300)
                pg.draw.line(s, (120, 255, 140), (x, y), (x - d * rng.uniform(40, 120), y), 2)
            for i in range(3):                                   # green electricity
                a = (f.x + rng.uniform(-70, 70), FLOOR - rng.uniform(120, 220))
                bolt(s, GREEN, a, (a[0] + rng.uniform(-50, 50), a[1] + rng.uniform(50, 110)), rng, 5, 10, 2)
            for i in range(8):                                   # ground particles
                pg.draw.rect(s, LIME, (int(f.x + rng.uniform(-120, 120)), int(FLOOR - rng.uniform(0, 50)), 3, 3))
        self.shadow(s, f.x)
        self.blit(s, sheet, index, f.x, f.y, d)
        if sheet == 'rush':
            ex, ey = self.rush_point(0, (196, 134), f.x, f.y, d)   # glowing eyes (already green in art)
            s.blit(self.eye_glow, (round(ex) - 10, round(ey) - 10), special_flags=pg.BLEND_ADD)
        # Captions: UI text only (not dialogue).
        a, b = SEQ['hydration_text']
        if a <= age < b:
            k = min(1.0, (age - a) / .12, (b - age) / .12)
            self.caption(s, 'HYDRATION LEVEL: 100%', 170, 34, WATER, k)
            meter = pg.Rect(WIDTH // 2 - 160, 228, 320, 14)
            pg.draw.rect(s, (10, 30, 40), meter)
            fill = min(1.0, (age - a) / .5)
            pg.draw.rect(s, WATER, (meter.x, meter.y, int(meter.w * fill), meter.h))
            pg.draw.rect(s, (230, 250, 255), meter, 2)
        a, b = SEQ['overdrive_text']
        if a <= age:
            k = min(1.0, (age - a) / .1)
            self.caption(s, 'OVERDRIVE ACTIVATED', 170, 52, GREEN, k)
        if SEQ['charge'] <= age < SEQ['charge'] + .3:             # the burst shakes the frame
            amount = 12 * (1 - (age - SEQ['charge']) / .3)
            dx, dy = round(rng.uniform(-amount, amount)), round(rng.uniform(-amount, amount))
            if dx or dy:
                copy = s.copy()
                s.fill((0, 0, 0))
                s.blit(copy, (dx, dy))
        if age < SEQ['band'] + .05:
            cutins = getattr(self.ui, 'cutins', None)
            if cutins is not None:
                cutins.draw(s, self.proxy_cut(cut), elapsed)

    # ---- HUD -----------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        return

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Junho) and f.attack in ('jab', 'straight', 'bottle', 'overdrive'):
            names = {'jab': 'QUICK JAB', 'straight': 'POWER STRAIGHT', 'bottle': 'WATER BOTTLE HEAD SMASH',
                     'overdrive': 'OVERDRIVE KICK'}
            self.ui.text(s, names[f.attack], 46, 118, 16, GREEN, bold=True)

    def portrait_image(self, size):
        box = self.portrait.get_bounding_rect(min_alpha=128)
        crop = self.portrait.subsurface(box)
        k = min(size[0] / box.width, size[1] / box.height)
        return pg.transform.smoothscale(crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))


# ---- cut-in theme: green speed streaks and electricity -----------------------------------------
def theme_overdrive(r, layer, cut, state, stage):
    t = state['t']
    face = state['face_rect']
    rng = random.Random(int(t * 30) + 5)
    if stage == 'back':
        for i in range(14):
            y = 8 + i * (BAND_H - 16) / 13
            x = (t * 1400 + i * 173) % (WIDTH + 400) - 200
            pg.draw.line(layer, (70, 230, 90, 170), (x, y), (x - 260, y), 3)
        for i in range(3):
            a = (face.centerx + rng.uniform(-340, 340), rng.uniform(0, 30))
            bolt(layer, (90, 255, 110, 220), a, (a[0] + rng.uniform(-80, 80), BAND_H - rng.uniform(0, 30)), rng, 6, 20, 2,
                 (230, 255, 230, 255))
        return
    for i in range(2):
        a = (face.x + rng.uniform(0, face.width), face.y + rng.uniform(0, 40))
        bolt(layer, (110, 255, 120, 230), a, (a[0] + rng.uniform(-60, 60), a[1] + rng.uniform(40, 90)), rng, 4, 8, 1,
             (240, 255, 240, 255))


CutInRenderer.register_theme('overdrive', theme_overdrive)
