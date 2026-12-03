"""Deokho Kim's rendering, built only from the supplied sheets in game1/assets/deokho/.

Frame meanings follow assets/deokho/readme.txt (zero-based, left->right, top->bottom):
  deokho_fighter_6x6          combat body (one scale from the standing idle; per-frame feet)
  deokho_abilities_4x4        entrance 0-5, EMP 6-11, ultimate 12-15 (calibrated to the same height)
  deokho_parachute_3x2        canopy states; harness connector at the raised hands
  deokho_shield_2x2           guard prop, drawn UNMIRRORED so the Black Dragon badge stays readable
  deokho_emp_device_3x2       thrown gadget (flight / landed warning / ignition)
  deokho_emp_fx_4x2           pulse ring, anchored at the landed gadget
  deokho_dragon_summon_2x2    emergence behind Deokho (eyes, outline, roar, forward-ready)
  deokho_dragon_charge_2x2    horizontal charge poses, head tip on the gameplay hitbox front
  deokho_dragon_capture_4x2   catch / coil / dive / ground contact / rise / dissolve
  deokho_combat_fx_4x3        landing dust, metal sparks, red attack-path warning
  deokho_slam_fx_4x2          black / red slam explosion
  deokho_portrait             select / VS / HUD / cut-in
Code-drawn extras are presentation only (darkening, smoke puffs, bolts, rings, text).
Nothing here changes gameplay: every hit region comes from deokho.py geometry.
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
from .fatemeh_visuals import slice_sheet, foot_anchors, scaled
from .deokho import (Deokho, CHARACTER_ID, TITLE, EMPGrenade, BlackDragon, EMP_RADIUS, EMP_PULSE, EMP_LINGER,
                     EMP_WARNING, DRAGON_WARNING, CAPTURE_TIMES, COIL_HITS, LANE_TOP, LANE_BOTTOM, MISS_FADE,
                     ENTRANCE_SECONDS, ENTRANCE_TIMES, DEOKHO_ATTACKS, SEQUENCE_TIMES as SEQ)

ROOT = Path(__file__).resolve().parent / 'assets' / 'deokho'
RED = (236, 34, 44)
DARK_RED = (120, 14, 22)
CYAN = (90, 220, 255)
ICE = (210, 246, 255)
BONE = (238, 232, 220)
COMBAT_HEIGHT = 162
BODY_X = 107                              # combat frame feet x (idle 0)
AIRBORNE_BODY = (6, 7, 26, 27)
GUARD_WRIST = {9: (140, 96), 10: (144, 132), 11: (134, 95)}
ABILITY_STANDING = 12                     # salute: the standing calibration pose
HARNESS = {0: (181, 24), 1: (170, 45), 2: (164, 65)}          # ability frames: between raised hands
EYES = {12: ((178, 63), (196, 63)), 13: ((157, 65), (178, 65)), 14: ((157, 66), (173, 66))}
CHUTE_HARNESS = [(258, 470), (280, 470), (252, 467), (245, 452), (222, 452), (103, 457)]
CHUTE_WIDTH = 200                         # canopy ~2.5 standing body widths
SHIELD_HEIGHT = 122                       # ~75 % of the standing fighter
SHIELD_SCALE_SRC = 561                    # frame 0 visible height
DEVICE_SCALE = .085                       # palm-sized gadget
EMP_RING_SRC = 205                        # peak-ring width (frame 4) -> gameplay diameter
EMP_RING_CENTER = (222, 252)
SUMMON_SCALE = .8                         # frame 2 ~ 475 px: ~3 fighter heights
CHARGE_SCALE = .85
CHARGE_TIP = [(694, 250), (739, 250), (723, 245), (741, 248)]
CAPTURE_SCALE = 1.15
CAPTURE_HOLD = [(230, 250), (205, 228), (195, 245), (227, 237), (231, 360)]   # target centre (0-4)
CAPTURE_GROUND = {5: (225, 345), 6: (217, 372), 7: (212, 370)}               # bottom-centre (5-7)
COIL_FRONT_CUT = 30                       # source px below the hold point: masked front coil band
SLAM_SCALE = 1.5
SLAM_CENTER = (215, 290)
DUST_SCALE = .5
DUST_GROUND = (190, 270)
SPARK_SCALE = .35
SPARK_CENTER = (195, 185)
ARROW_SCALE = .6
ARROW_TIP = (350, 172)
HANGUL_TITLE = '흑룡 강림'
DESCENT_HEIGHT = 400                     # starts with the canopy behind the HUD (from the sky)


def feet_x(cell):
    """Centre of the lowest opaque rows (the feet) in source pixels."""
    box = cell.get_bounding_rect(min_alpha=128)
    band = pg.Rect(box.x, box.bottom - max(6, box.height // 9), box.width, max(6, box.height // 9))
    sub = cell.subsurface(band).get_bounding_rect(min_alpha=128)
    return band.x + sub.centerx


def smoke_puff(radius, color=(14, 10, 14)):
    image = pg.Surface((radius * 2, radius * 2), pg.SRCALPHA)
    for r in range(radius, 0, -3):
        a = int(150 * (1 - r / radius) ** 1.4)
        pg.draw.circle(image, (*color, a), (radius, radius), r)
    return image


def bolt(s, color, a, b, rng, segments=7, spread=14, width=2, core=(255, 236, 236)):
    points = [a]
    for i in range(1, segments):
        k = i / segments
        points.append((a[0] + (b[0] - a[0]) * k + rng.uniform(-spread, spread),
                       a[1] + (b[1] - a[1]) * k + rng.uniform(-spread, spread)))
    points.append(b)
    pg.draw.lines(s, color, False, points, width + 2)
    pg.draw.lines(s, core, False, points, max(1, width - 1))


_HANGUL = {}


def hangul_font(size):
    """A font that really has Hangul glyphs (Malgun Gothic on Windows, Noto CJK / Nanum / Apple SD
    elsewhere) or None.  pygame renders missing glyphs as boxes, so each candidate is verified by
    comparing a rendered syllable with a code point no font defines."""
    if size in _HANGUL:
        return _HANGUL[size]
    found = None
    for name in ('malgungothic', 'malgun gothic', 'notosanscjkkr', 'notosanscjk', 'notosanskr', 'nanumgothic',
                 'applesdgothicneo', 'applegothic', 'gulim', 'dotum', 'batang', 'unbatang', 'baekmukgulim'):
        try:
            path = pg.font.match_font(name)
            if not path:
                continue
            font = pg.font.Font(path, size)
            probe = pg.image.tostring(font.render('흑', True, (255, 255, 255)), 'RGBA')
            missing = pg.image.tostring(font.render('\U000F0000', True, (255, 255, 255)), 'RGBA')
            if probe != missing:
                found = font
                break
        except Exception:
            continue
    _HANGUL[size] = found
    return found


class DeokhoVisuals:
    def __init__(self, ui):
        self.ui = ui
        load = lambda name: image_cache.load(ROOT / name)
        body = slice_sheet(load('deokho_fighter_6x6.png'), 6, 6)
        self.scale = COMBAT_HEIGHT / body[0].get_bounding_rect(min_alpha=128).height
        ability = slice_sheet(load('deokho_abilities_4x4.png'), 4, 4)
        self.ability_scale = COMBAT_HEIGHT / ability[ABILITY_STANDING].get_bounding_rect(min_alpha=128).height
        ability_feet = foot_anchors(ability, 4, 0)
        self.anchors = {'body': foot_anchors(body, 6, BODY_X, AIRBORNE_BODY),
                        'ability': [(feet_x(cell), ability_feet[i][1]) for i, cell in enumerate(ability)]}
        self.sheets = {'body': scaled(body, self.scale, self.anchors['body'], False),
                       'ability': scaled(ability, self.ability_scale, self.anchors['ability'], False)}
        # Props / dragon / FX: one scale per sheet, explicit per-frame anchors.
        chute = slice_sheet(load('deokho_parachute_3x2.png'), 3, 2)
        self.chute_scale = CHUTE_WIDTH / chute[0].get_bounding_rect(min_alpha=128).width
        self.sheets['chute'] = scaled(chute, self.chute_scale, CHUTE_HARNESS, True)
        shield = slice_sheet(load('deokho_shield_2x2.png'), 2, 2)
        self.shield_scale = SHIELD_HEIGHT / SHIELD_SCALE_SRC
        centres = [cell.get_bounding_rect(min_alpha=128).center for cell in shield]
        centres[2] = centres[0]                       # frame 2's bounds include the sparks
        self.sheets['shield'] = scaled(shield, self.shield_scale, centres, True)
        device = slice_sheet(load('deokho_emp_device_3x2.png'), 3, 2)
        device_anchor = []
        for i, cell in enumerate(device):
            box = cell.get_bounding_rect(min_alpha=128)
            device_anchor.append((box.centerx, box.bottom) if i >= 4 else box.center)
        self.sheets['device'] = scaled(device, DEVICE_SCALE, device_anchor, True)
        self.ring_scale = 2 * EMP_RADIUS / EMP_RING_SRC
        self.sheets['emp'] = scaled(slice_sheet(load('deokho_emp_fx_4x2.png'), 4, 2), self.ring_scale,
                                    EMP_RING_CENTER, True)
        summon = slice_sheet(load('deokho_dragon_summon_2x2.png'), 2, 2)
        self.sheets['summon'] = scaled(summon, SUMMON_SCALE,
                                       [(c.get_bounding_rect(min_alpha=128).centerx,
                                         c.get_bounding_rect(min_alpha=128).bottom) for c in summon], True)
        self.sheets['charge'] = scaled(slice_sheet(load('deokho_dragon_charge_2x2.png'), 2, 2), CHARGE_SCALE,
                                       CHARGE_TIP, True)
        capture = slice_sheet(load('deokho_dragon_capture_4x2.png'), 4, 2)
        anchors = CAPTURE_HOLD + [CAPTURE_GROUND[i] for i in (5, 6, 7)]
        self.sheets['capture'] = scaled(capture, CAPTURE_SCALE, anchors, True)
        # Occlusion: the lower coil band of frames 1-2 drawn again in front of the caught fighter.
        self.coil_front = {}
        for i in (1, 2):
            image, anchor = self.sheets['capture'][i]
            front = image.copy()
            cut = round((CAPTURE_HOLD[i][1] + COIL_FRONT_CUT) * CAPTURE_SCALE)
            front.fill((0, 0, 0, 0), (0, 0, front.get_width(), cut))
            self.coil_front[i] = (front, anchor)
        self.sheets['slam'] = scaled(slice_sheet(load('deokho_slam_fx_4x2.png'), 4, 2), SLAM_SCALE, SLAM_CENTER, True)
        self.sheets['slam_small'] = scaled(slice_sheet(load('deokho_slam_fx_4x2.png'), 4, 2), .55, SLAM_CENTER, True)
        fx = slice_sheet(load('deokho_combat_fx_4x3.png'), 4, 3)
        self.sheets['dust'] = scaled(fx[0:4], DUST_SCALE, DUST_GROUND, True)
        self.sheets['spark'] = scaled(fx[4:8], SPARK_SCALE, SPARK_CENTER, True)
        self.sheets['arrow'] = scaled(fx[8:12], ARROW_SCALE, ARROW_TIP, True)
        self.portrait = load('deokho_portrait.png')
        self.flip_cache = {}
        self.ko_times = {}
        self.guard_seen = {}          # id(f) -> (last time blocking, last guard_stun)
        self.sparks = []              # (x, y, start) metal sparks on the shield
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self.puff = smoke_puff(46)
        self.red_glow = self.radial(70, (255, 40, 40))
        self.cyan_glow = self.radial(46, (80, 200, 255))
        self.eye_glow = self.radial(16, (255, 40, 40))
        self._arena = None
        self._elapsed = 0.0
        self._proxy = {}

    @staticmethod
    def radial(radius, color):
        image = pg.Surface((radius * 2, radius * 2))
        image.fill((0, 0, 0))
        for r in range(radius, 0, -3):
            k = (1 - r / radius) ** 2 * .7
            pg.draw.circle(image, tuple(int(c * k) for c in color), (radius, radius), r)
        return image

    # ---- helpers ----------------------------------------------------------------------------
    def frame(self, sheet, index, facing):
        key = (sheet, index, facing)
        if key not in self.flip_cache:
            image, anchor = self.sheets[sheet][index]
            if facing < 0:
                image = pg.transform.flip(image, True, False)
                anchor = (image.get_width() - anchor[0], anchor[1])
            self.flip_cache[key] = (image, anchor)
        return self.flip_cache[key]

    def blit(self, s, sheet, index, x, y, facing, alpha=None, image_anchor=None):
        image, anchor = image_anchor or self.frame(sheet, index, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)

    def point(self, f, sheet, point, index, x=None, y=None):
        """World position of a cell point on a body / ability frame (same per-frame feet anchor)."""
        origin = self.anchors[sheet][index]
        scale = self.scale if sheet == 'body' else self.ability_scale
        x = f.x if x is None else x
        y = f.y if y is None else y
        return (x + f.facing * (point[0] - origin[0]) * scale, y + (point[1] - origin[1]) * scale)

    def sequence_cut(self, arena):
        director = getattr(arena, 'cinematics', None) if arena is not None else None
        cut = director.active if director is not None else None
        if cut is None or getattr(cut.profile, 'kind', 'cutin') != 'sequence' or cut.profile.character_id != CHARACTER_ID:
            return None
        return cut

    @staticmethod
    def effects(arena, kind):
        return [e for e in getattr(arena, 'ability_objects', ()) if isinstance(e, kind) and not e.expired]

    # ---- entrance ------------------------------------------------------------------------------
    @staticmethod
    def entrance_time(arena, f):
        """Seconds into this round's airborne insertion, or None (finished / not playing)."""
        if arena is None or not isinstance(f, Deokho) or getattr(arena, 'entrance_done', True):
            return None
        t = getattr(arena, 'entrance_time', 0.0)
        return t if 0.0 < t < ENTRANCE_SECONDS else None

    @staticmethod
    def descent(t):
        """Height above the floor and horizontal drift while hanging under the canopy."""
        k = min(1.0, t / ENTRANCE_TIMES['touchdown'])
        return DESCENT_HEIGHT * (1 - k) ** 1.3, math.sin(t * 3.1) * 26 * (1 - k)

    def entrance_frame(self, t):
        T = ENTRANCE_TIMES
        if t < .55: return 0
        if t < 1.0: return 1
        if t < T['touchdown']: return 2
        if t < T['detach']: return 3
        if t < T['ready']: return 4
        return 5

    def draw_entrance(self, s, f, t):
        T = ENTRANCE_TIMES
        index = self.entrance_frame(t)
        height, drift = self.descent(t)
        x, y = f.x - f.facing * drift, f.y - height
        if t < T['touchdown']:
            shadow = max(.25, 1 - height / DESCENT_HEIGHT)
            pg.draw.ellipse(s, (10, 10, 14), (int(f.x - 46 * shadow), FLOOR - 8, int(92 * shadow), 16))
        else:
            pg.draw.ellipse(s, (10, 10, 14), (int(f.x) - 46, FLOOR - 8, 92, 16))
        # Canopy behind the body: attached at the harness until detachment, then collapsing behind.
        if t < T['touchdown']:
            chute = 0 if t < 1.0 and int(t / .25) % 2 == 0 else 1 if t < 1.0 else 2
            hx, hy = self.point(f, 'ability', HARNESS[index], index, x, y)
            self.blit(s, 'chute', chute, hx, hy, f.facing)
        elif t < T['detach']:
            hx, hy = self.point(f, 'ability', HARNESS[2], 2)
            k = (t - T['touchdown']) / (T['detach'] - T['touchdown'])
            self.blit(s, 'chute', 3, hx - f.facing * 30 * k, hy + 40 * k, f.facing)
        else:
            k = min(1.0, (t - T['detach']) / (T['ready'] - T['detach']))
            if t < T['ready']:
                self.blit(s, 'chute', 4, f.x - f.facing * (70 + 60 * k), FLOOR - 70 + 50 * k, f.facing)
            else:
                fade = 1 - (t - T['ready']) / (2.4 - T['ready'])
                if fade > 0:
                    image, anchor = self.frame('chute', 5, -f.facing)   # folded, harness end toward him
                    self.blit(s, 'chute', 5, f.x - f.facing * 60, FLOOR + 2, -f.facing, 255 * fade,
                              (image, anchor))
        self.blit(s, 'ability', index, x, y, f.facing)
        # Touchdown dust (combat FX row 1).
        if T['touchdown'] <= t < T['touchdown'] + .45:
            frame = min(3, int((t - T['touchdown']) / .11))
            self.blit(s, 'dust', frame, f.x, FLOOR + 2, f.facing)

    def draw_entrance_title(self, s, f, t):
        start, end = ENTRANCE_TIMES['title']
        if not start <= t <= end:
            return
        k = min(1.0, (t - start) / .18, (end - t) / .25)
        cx = max(240, min(WIDTH - 240, f.x))
        w = 380
        plate = pg.Surface((w, 70), pg.SRCALPHA)
        plate.fill((8, 6, 8, int(205 * k)))
        pg.draw.rect(plate, (*RED, int(255 * k)), (0, 0, w, 70), 2)
        pg.draw.rect(plate, (*RED, int(255 * k)), (0, 0, 8, 70))
        s.blit(plate, (cx - w // 2, 150))
        if k > .4:
            self.ui.text(s, 'DEOKHO KIM', cx, 158, 32, BONE, center=True, bold=True)
            self.ui.text(s, TITLE, cx, 194, 17, RED, center=True, bold=True, track=2)

    # ---- body frames ---------------------------------------------------------------------------
    def frame_index(self, f, hp, elapsed, victory=False):
        key = id(f)
        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = elapsed
            return 'body', (25, 26, 27, 28)[min(3, int((elapsed - self.ko_times[key]) / .14))]
        if f.reaction == 'hit':
            return 'body', 24 if f.reaction_duration < .28 or f.reaction_age < .06 else 25
        if f.reaction == 'fall':
            return 'body', 26 if f.reaction_age < .14 else 27
        if f.reaction == 'down':
            return 'body', 28
        if f.reaction == 'getup':
            return 'body', 29 if f.reaction_age < .2 else 31
        if victory:
            return 'body', 33 if int(elapsed * 1.5) % 2 == 0 else 34
        if f.ability == 'emp':
            t = f.ability_age
            for limit, index in ((.12, 6), (.22, 7), (.30, 8), (.40, 9), (.48, 10)):
                if t < limit:
                    return 'ability', index
            return 'ability', 11
        if f.ability == 'dragon':
            if not f.protected_casting:
                return 'ability', 15                  # military finishing pose (vulnerable)
            dragon = self.dragon_of(f)
            if dragon is not None and dragon.hit_at is not None:
                return 'ability', 13                  # commanding the capture
            return 'ability', 14                      # pointing command: warning + charge
        if f.guard_stun > 0:
            return 'body', 11
        if f.blocking:
            return 'body', 10 if f.crouching else 9
        if f.stun:
            return 'body', 24
        if f.attack:
            return 'body', f.normal_attack_frame()
        if not f.grounded:
            return 'body', 6 if f.vy < 0 else 7
        if f.crouching:
            return 'body', 8
        if f.moving:
            step = int(f.anim_time * 8) % 4
            return 'body', (3, 4, 5, 4)[step if f.moving * f.facing > 0 else 3 - step]
        return 'body', (0, 1, 2, 1)[int(f.anim_time * 3) % 4]

    def dragon_of(self, f):
        arena = self._arena
        if arena is None:
            return None
        for e in self.effects(arena, BlackDragon):
            if e.caster is f:
                return e
        return None

    # ---- renderer interface ----------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: ultimate darkening, summoned dragon, warning lane, capture coil."""
        self._arena = arena
        self._elapsed = elapsed
        if self.sequence_cut(arena) is not None:
            return
        for dragon in self.effects(arena, BlackDragon):
            t = dragon.time
            if t > 1e8:
                continue
            darkness = 150
            if dragon.hit_at is not None:
                after = t - dragon.hit_at
                if after > CAPTURE_TIMES['gone']:
                    darkness = int(150 * max(0.0, 1 - (after - CAPTURE_TIMES['gone']) / .35))
            elif dragon.miss_at is not None:
                darkness = int(150 * max(0.0, 1 - (t - dragon.miss_at) / MISS_FADE))
            if darkness > 0:
                self.dim.fill((14, 2, 6))
                self.dim.set_alpha(darkness)
                s.blit(self.dim, (0, 0))
            if dragon.warning:
                self.draw_summoned(s, dragon, t)
                self.draw_warning(s, dragon, t)
            elif dragon.hit_at is not None:
                self.draw_capture(s, arena, dragon, t - dragon.hit_at, front=False)

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        arena = self._arena
        if arena is not None and f in arena.fighters:
            cut = self.sequence_cut(arena)
            if cut is not None and cut.owner == arena.fighters.index(f):
                return              # drawn undimmed by draw_sequence (no dim duplicate)
            t = self.entrance_time(arena, f)
            if t is not None and hp > 0:
                self.draw_entrance(s, f, t)
                return
        sheet, index = self.frame_index(f, hp, elapsed, victory)
        pg.draw.ellipse(s, (10, 10, 14), (int(f.x) - 46, FLOOR - 8, 92, 16))
        self.blit(s, sheet, index, f.x, f.y, f.facing)
        if hp > 0:
            self.draw_shield(s, f, sheet, index, elapsed)
            if f.ability == 'emp' and sheet == 'ability' and index in (7, 8):
                gx, gy = self.point(f, 'ability', (228, 118) if index == 7 else (94, 64), index)
                if int(elapsed * 14) % 2 == 0:
                    s.blit(self.cyan_glow, (round(gx) - 46, round(gy) - 46), special_flags=pg.BLEND_ADD)

    def draw_shield(self, s, f, sheet, index, elapsed):
        key = id(f)
        last_block, last_stun = self.guard_seen.get(key, (-9.0, 0.0))
        guarding = sheet == 'body' and index in GUARD_WRIST
        if guarding:
            frame = 2 if f.guard_stun > 0 else 1 if index == 10 else 0
            wx, wy = self.point(f, 'body', GUARD_WRIST[index], index)
            recoil = -f.facing * 6 if f.guard_stun > 0 else 0
            x, y = wx + f.facing * 12 + recoil, wy + 8
            if index == 10:
                y -= 8
            self.blit(s, 'shield', frame, x, y, 1)            # never mirrored: readable emblem
            if f.guard_stun > 0 and last_stun <= 0:
                self.sparks.append((x + f.facing * 30, y - 34, elapsed))
            self.guard_seen[key] = (elapsed, f.guard_stun)
        else:
            if 0 < elapsed - last_block < .12 and not f.reaction and not f.attack and not f.ability:
                wx, wy = self.point(f, 'body', GUARD_WRIST[9], 9)
                self.blit(s, 'shield', 3, wx + f.facing * 4, wy + 34, 1, 255 * (1 - (elapsed - last_block) / .12))
            self.guard_seen[key] = (last_block, 0.0)
        if len(self.guard_seen) > 8:
            self.guard_seen.clear()

    def draw_foreground(self, s, arena, elapsed):
        """Over the fighters: the masked lower coil band in front of a caught opponent."""
        if self.sequence_cut(arena) is not None:
            return
        for dragon in self.effects(arena, BlackDragon):
            if dragon.hit_at is not None and dragon.time < 1e8:
                self.draw_capture(s, arena, dragon, dragon.time - dragon.hit_at, front=True)

    def draw_effects(self, s, arena, elapsed):
        self._arena = arena
        frozen = self.sequence_cut(arena) is not None
        rng = random.Random(int(elapsed * 30))
        for grenade in self.effects(arena, EMPGrenade):
            self.draw_grenade(s, grenade, rng)
        if not frozen:
            for dragon in self.effects(arena, BlackDragon):
                if dragon.time < 1e8 and dragon.charging:
                    self.draw_charge(s, dragon, dragon.time - DRAGON_WARNING, rng)
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.character_id != CHARACTER_ID:
                continue
            p = min(.999, event.age / max(.01, event.life))
            if event.kind == 'emp':
                self.draw_pulse(s, event, p, rng)
            elif event.kind == 'emp_shock':
                target = arena.fighters[getattr(event, 'target', 0)]
                for i in range(3):
                    a = (target.x + rng.uniform(-40, 40), target.y - 150 + rng.uniform(0, 30))
                    b = (target.x + rng.uniform(-50, 50), target.y - rng.uniform(0, 40))
                    bolt(s, CYAN, a, b, rng, 6, 12, 2, ICE)
                for i in range(6):
                    px, py = target.x + rng.uniform(-50, 50), target.y - rng.uniform(10, 150)
                    pg.draw.rect(s, ICE if i % 2 else CYAN, (int(px), int(py), 4, 4))
            elif event.kind == 'coil_hit':
                self.blit(s, 'slam_small', min(2, int(p * 3)), event.x, event.y, event.direction)
            elif event.kind == 'dragon_slam':
                self.blit(s, 'slam', min(7, int(p * 8)), event.x, FLOOR - 80, event.direction)
        self.sparks = [sp for sp in self.sparks if elapsed - sp[2] < .3]
        for x, y, start in self.sparks:
            self.blit(s, 'spark', min(3, int((elapsed - start) / .075)), x, y, 1)
        for f in arena.fighters:
            t = self.entrance_time(arena, f)
            if t is not None:
                self.draw_entrance_title(s, f, t)

    # ---- EMP ----------------------------------------------------------------------------------
    def draw_grenade(self, s, grenade, rng):
        phase = grenade.phase
        if phase == 'flight':
            frame = 1 if grenade.age < .06 else 2 + int(grenade.age / .07) % 2
            self.blit(s, 'device', frame, grenade.x, grenade.y - 6, grenade.direction)
            return
        cx = grenade.x
        if phase == 'warning':
            t = grenade.age - grenade.landed_at
            # Avoidable telegraph: the gameplay radius drawn on the floor, blinking faster.
            blink = int(t * (8 + 20 * t / EMP_WARNING)) % 2 == 0
            rect = pg.Rect(0, 0, EMP_RADIUS * 2, 44)
            rect.center = (round(cx), FLOOR - 2)
            pg.draw.ellipse(s, CYAN if blink else (40, 110, 150), rect, 2)
            self.blit(s, 'device', 4, cx, FLOOR + 2, grenade.direction)
            if blink:
                s.blit(self.cyan_glow, (round(cx) - 46, FLOOR - 58), special_flags=pg.BLEND_ADD)
        elif phase == 'pulse':
            self.blit(s, 'device', 5, cx, FLOOR + 2, grenade.direction)
        else:
            k = (grenade.age - grenade.landed_at - EMP_WARNING - EMP_PULSE) / EMP_LINGER
            self.blit(s, 'device', 4, cx, FLOOR + 2, grenade.direction, 255 * (1 - k))

    def draw_pulse(self, s, event, p, rng):
        """Frames 0-4 grow with the gameplay radius (EMP_PULSE), 5-7 are the residue."""
        life = EMP_PULSE + EMP_LINGER
        t = p * life
        if t < EMP_PULSE:
            frame = min(4, int(t / EMP_PULSE * 5))
        else:
            frame = min(7, 4 + int((t - EMP_PULSE) / EMP_LINGER * 4 + .5))
        x, y = event.x, FLOOR - 6
        if t < EMP_PULSE + .12:
            # Heat-haze distortion: horizontal strips inside the pulse are nudged sideways.
            radius = EMP_RADIUS * min(1.0, t / EMP_PULSE)
            top, bottom = int(max(0, y - radius * .45)), int(min(HEIGHT - 80, y + 10))
            for row in range(top, bottom, 6):
                shift = round(math.sin(row * .25 + t * 60) * 2)
                if shift:
                    left = int(max(0, x - radius))
                    width = int(min(WIDTH, x + radius) - left)
                    if width > 8:
                        strip = s.subsurface((left, row, width, min(6, bottom - row))).copy()
                        s.blit(strip, (left + shift, row))
        self.blit(s, 'emp', frame, x, y, event.direction)
        if frame <= 5:
            s.blit(self.cyan_glow, (round(x) - 46, round(y) - 70), special_flags=pg.BLEND_ADD)
            for i in range(3 if frame <= 4 else 1):
                a = (x + rng.uniform(-30, 30), y - rng.uniform(10, 40))
                angle = rng.uniform(math.pi * 1.05, math.pi * 1.95)
                r = EMP_RADIUS * rng.uniform(.6, 1.0)
                bolt(s, CYAN, a, (x + math.cos(angle) * r, y + math.sin(angle) * r * .7), rng, 5, 9, 2, ICE)
        for i in range(10 if frame <= 5 else 4):        # square electronic particles
            angle = rng.uniform(0, math.tau)
            r = EMP_RADIUS * rng.uniform(.2, 1.05)
            pg.draw.rect(s, ICE if i % 3 else CYAN, (int(x + math.cos(angle) * r), int(y - abs(math.sin(angle)) * r * .8), 4, 4))

    # ---- Black Dragon --------------------------------------------------------------------------
    def summon_at(self, caster):
        return caster.x - caster.ability_direction * 80, FLOOR + 30

    def draw_summoned(self, s, dragon, t):
        """Warning phase: the forward-ready dragon (frame 3) coiled behind its commander."""
        x, y = self.summon_at(dragon.caster)
        breathe = math.sin(t * 9) * 4
        self.blit(s, 'summon', 3, x, y + breathe, dragon.direction)

    def draw_warning(self, s, dragon, t):
        """Red attack path along the real lane (never the full screen), mirrored by direction."""
        x0, y0, w, h = dragon.lane_box()
        k = t / DRAGON_WARNING
        frame = 0 if k < .25 else 1 if k < .5 else 2 if int(t * 16) % 2 == 0 else 1
        if k > .9:
            frame = 3
        band = pg.Surface((max(1, int(w)), int(h)), pg.SRCALPHA)
        band.fill((200, 20, 30, int(36 + 46 * k)))
        s.blit(band, (int(x0), int(y0)))
        pg.draw.line(s, RED, (x0, y0), (x0 + w, y0), 2)
        pg.draw.line(s, RED, (x0, y0 + h), (x0 + w, y0 + h), 2)
        image, anchor = self.frame('arrow', frame, dragon.direction)
        step = image.get_width() - 20
        start = dragon.start_x + dragon.direction * (60 + (t * 900) % step)
        cy = y0 + h / 2
        x = start
        while (x < WIDTH + step) if dragon.direction > 0 else (x > -step):
            s.blit(image, (round(x - anchor[0]), round(cy - anchor[1] + 10)))
            x += dragon.direction * step

    def draw_charge(self, s, dragon, t, rng):
        frame = 0 if t < .06 else 1 + int(t / .07) % 3
        y = FLOOR - (LANE_TOP + LANE_BOTTOM) / 2
        head = dragon.head_x
        for ghost, alpha in ((170, 70), (90, 120)):           # motion trail afterimages
            self.blit(s, 'charge', frame, head - dragon.direction * ghost, y, dragon.direction, alpha)
        for i in range(6):                                   # red speed streaks
            sy = y + rng.uniform(-60, 60)
            length = rng.uniform(120, 280)
            tail = head - dragon.direction * (220 + rng.uniform(0, 300))
            pg.draw.line(s, (220, 30, 40) if i % 2 else (90, 10, 16), (tail, sy), (tail - dragon.direction * length, sy), 3)
        self.blit(s, 'charge', frame, head, y, dragon.direction)
        for i in range(2):
            a = (head - dragon.direction * rng.uniform(100, 400), y - rng.uniform(40, 90))
            bolt(s, RED, a, (a[0] - dragon.direction * 120, a[1] + rng.uniform(30, 90)), rng, 5, 12, 2)

    def capture_frame(self, after):
        T = CAPTURE_TIMES
        if after < T['catch']: return 0
        if after < T['coil']:
            hit = any(0 <= after - at < .12 for at in COIL_HITS)
            return 2 if hit or after >= COIL_HITS[-1] else 1
        if after < T['coil'] + .1: return 3
        if after < T['dive']: return 4
        if after < T['dive'] + .2: return 5
        if after < T['rise']: return 5
        if after < T['rise'] + .2: return 6
        return 7

    def draw_capture(self, s, arena, dragon, after, front):
        if after > CAPTURE_TIMES['gone']:
            return
        frame = self.capture_frame(after)
        target = arena.fighters[1 - dragon.owner]
        direction = dragon.direction
        if front:
            if frame in self.coil_front:
                image, anchor = self.coil_front[frame]
                if direction < 0:
                    image = pg.transform.flip(image, True, False)
                    anchor = (image.get_width() - anchor[0], anchor[1])
                s.blit(image, (round(target.x - anchor[0]), round(target.y - 80 - anchor[1])))
            return
        if frame <= 4:
            x, y = target.x, target.y - 80
        else:
            x, y = (dragon.slam_x if dragon.slam_x is not None else target.x), FLOOR + 8
        alpha = None
        if frame == 7:
            alpha = 255 * max(0.0, 1 - (after - CAPTURE_TIMES['rise'] - .2) / (CAPTURE_TIMES['gone'] - CAPTURE_TIMES['rise'] - .2))
        self.blit(s, 'capture', frame, x, y, direction, alpha)
        if frame == 6:                                        # eye flash
            image, anchor = self.frame('capture', 6, direction)
            ex = x - anchor[0] + (269 * CAPTURE_SCALE if direction > 0 else image.get_width() - 269 * CAPTURE_SCALE)
            ey = y - anchor[1] + 123 * CAPTURE_SCALE
            s.blit(self.red_glow, (round(ex) - 70, round(ey) - 70), special_flags=pg.BLEND_ADD)
        if frame >= 6:
            rng = random.Random(int(after * 20))
            for i in range(5):
                px = x + rng.uniform(-150, 150)
                s.blit(self.puff, (round(px) - 46, round(FLOOR - 40 - (after - CAPTURE_TIMES['rise']) * 220 - rng.uniform(0, 160)) - 46))

    # ---- activation sequence (world frozen and darkened) -------------------------------------
    def proxy_cut(self, cut):
        """The shared portrait cut-in band drawn as the first part of this sequence."""
        key = id(cut.profile)
        profile = self._proxy.get(key)
        if profile is None:
            profile = replace(cut.profile, kind='cutin', duration=.85, cues=())
            self._proxy[key] = profile
        return CutIn(cut.owner, profile, cut.cast_id, cut.ability, min(cut.age, profile.duration))

    def draw_sequence(self, s, arena, elapsed):
        cut = self.sequence_cut(arena)
        if cut is None:
            return
        f = arena.fighters[cut.owner]
        if not isinstance(f, Deokho):
            return
        age = cut.age
        rng = random.Random(int(age * 20) + cut.cast_id)
        # 1) darken the frozen arena
        self.dim.fill((10, 2, 6))
        self.dim.set_alpha(int(200 * min(1.0, age / .2)))
        s.blit(self.dim, (0, 0))
        facing = f.ability_direction
        x, y = self.summon_at(f)
        # 2) black smoke rising around him
        for i in range(14):
            phase = (age * .6 + i / 14) % 1
            px = f.x + (i - 7) * 34 + math.sin(i * 2.3 + age * 2) * 20
            py = FLOOR - 20 - phase * 360
            self.puff.set_alpha(int(220 * math.sin(math.pi * phase)))
            s.blit(self.puff, (round(px) - 46, round(py) - 46))
        self.puff.set_alpha(255)
        # 3) the dragon emerges behind him: eyes -> smoky outline -> roaring dragon -> forward-ready
        stages = ((SEQ['eyes'], SEQ['outline'], 0), (SEQ['outline'], SEQ['roar'], 1), (SEQ['roar'], SEQ['command'], 2),
                  (SEQ['command'], 9.0, 3))
        for start, end, frame in stages:
            if start - .15 <= age < end:
                fade = min(1.0, (age - start + .15) / .2) * (1.0 if age < end - .1 else (end - age) / .1)
                self.blit(s, 'summon', frame, x, y, facing, 255 * max(0.0, fade))
        if SEQ['roar'] <= age:
            for i in range(4):                               # red lightning around the dragon
                a = (x + rng.uniform(-260, 260), y - rng.uniform(300, 520))
                bolt(s, RED, a, (a[0] + rng.uniform(-80, 80), a[1] + rng.uniform(80, 220)), rng, 6, 18, 2)
        # 4) Deokho, undimmed: salute -> summon preparation -> pointing command (red eyes)
        index = 12 if age < SEQ['outline'] else 13 if age < SEQ['command'] else 14
        self.blit(s, 'ability', index, f.x, f.y, facing)
        if SEQ['eyes'] <= age < SEQ['command'] and index in EYES:
            for eye in EYES[index]:
                ex, ey = self.point(f, 'ability', eye, index)
                pg.draw.circle(s, (255, 60, 50), (round(ex), round(ey)), 2)
                s.blit(self.eye_glow, (round(ex) - 16, round(ey) - 16), special_flags=pg.BLEND_ADD)
        # 5) title (Hangul when this machine has a Hangul font)
        if age >= SEQ['title']:
            k = min(1.0, (age - SEQ['title']) / .15)
            size = int(70 + 10 * (1 - k))
            self.ui.text(s, 'BLACK DRAGON', WIDTH // 2, 168, size, RED, center=True, bold=True, track=4)
            font = hangul_font(40)
            if font is not None:
                image = font.render(HANGUL_TITLE, True, BONE)
                outline = font.render(HANGUL_TITLE, True, (20, 4, 8))
                left = WIDTH // 2 - image.get_width() // 2
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    s.blit(outline, (left + dx, 250 + dy))
                s.blit(image, (left, 250))
        # 6) the roar shakes the whole frame strongly
        if SEQ['roar'] <= age < SEQ['roar'] + .4:
            amount = 14 * (1 - (age - SEQ['roar']) / .4)
            dx, dy = round(rng.uniform(-amount, amount)), round(rng.uniform(-amount, amount))
            if dx or dy:
                copy = s.copy()
                s.fill((0, 0, 0))
                s.blit(copy, (dx, dy))
        # 7) the shared portrait cut-in band on top for the first part
        if age < .85:
            cutins = getattr(self.ui, 'cutins', None)
            if cutins is not None:
                cutins.draw(s, self.proxy_cut(cut), elapsed)

    # ---- HUD -----------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        for owner, f in enumerate(arena.fighters):
            if not isinstance(f, Deokho) or f.ability:
                continue
            if any(g.owner == owner for g in self.effects(arena, EMPGrenade)):
                x = 40 if owner == 0 else WIDTH - 365
                self.ui.text(s, 'EMP LIVE', x + 317, 594, 16, CYAN, right=True, bold=True)

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Deokho) and f.attack in DEOKHO_ATTACKS and f.attack not in ('punch', 'kick'):
            self.ui.text(s, 'COMBO: ' + f.attack.upper(), 46, 118, 16, RED, bold=True)

    def portrait_image(self, size):
        box = self.portrait.get_bounding_rect(min_alpha=128)
        crop = self.portrait.subsurface(box)
        k = min(size[0] / box.width, size[1] / box.height)
        return pg.transform.smoothscale(crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))


# ---- cut-in theme: black smoke, red lightning and a crimson glow -------------------------------
def theme_dragon(r, layer, cut, state, stage):
    t = state['t']
    face = state['face_rect']
    rng = random.Random(int(t * 24) + 11)
    if stage == 'back':
        for i in range(10):                                  # drifting black smoke bands
            y = 10 + i * (BAND_H - 20) / 9
            x = (t * 700 * (1 if i % 2 else -1) + i * 211) % (WIDTH + 400) - 200
            pg.draw.ellipse(layer, (12, 6, 8, 170), (x - 220, y - 22, 440, 44))
        for i in range(5):
            a = (face.centerx + rng.uniform(-320, 320), rng.uniform(0, 40))
            b = (face.centerx + rng.uniform(-340, 340), BAND_H - rng.uniform(0, 40))
            bolt(layer, (230, 30, 40, 220), a, b, rng, 7, 26, 2, (255, 200, 200, 255))
        return
    for i in range(2):
        a = (face.x + rng.uniform(0, face.width), face.y + rng.uniform(0, 50))
        bolt(layer, (255, 50, 50, 230), a, (a[0] + rng.uniform(-70, 70), a[1] + rng.uniform(40, 110)), rng, 5, 10, 1,
             (255, 220, 220, 255))


CutInRenderer.register_theme('dragon', theme_dragon)
