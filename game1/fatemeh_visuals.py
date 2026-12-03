"""Professor Fatemeh ("Professor Fatima") rendered from the supplied named animation pack.

Task 11.  Asset layout (assets/fatemeh/FATIMA_ASSETS_README.txt, animation_metadata.json):
    character/<animation>/frame_NNN.png  896x768, ground anchor (384, 720), faces right.  The
                                         breadboard (block frames) and the electric bow + string
                                         (bow frames) are EMBEDDED in the body art: never drawn twice.
    equipment/red_wire                   independent red jumper cable (held-connector anchor 128,224),
                                         attached per frame from the metadata, drawn BEHIND the body.
    vfx/<effect>                         physical impacts (no electricity) and the Thunder Arrow /
                                         CIRCUIT DOMINATION electrical effects.
One body scale (162/550) for every frame; flips mirror anchors and attachment offsets together.

Task 11 glitch fix (root causes found in the pre-Task-11 renderer, all removed here):
  * ordinary wire hits drew the ELECTRICAL fx_wire row and the old wire atlas had cyan sparks
    baked in; the breadboard draw added fx_charge arcs on blocked hits; the boxing spark row was
    picked by attack name from a shared 4x4 effect sheet; the breadboard/bow props were overlaid
    on body frames from a second atlas with a different scale (props could float or double up).
  Now ordinary punches / kick / wire / block use only the physical impact effects, the board and
  bow are drawn once (embedded), and every effect is an event-owned sprite that expires.
Nothing here changes gameplay state: every hit region comes from fatemeh.py geometry.
"""
import json
import math
import random
from dataclasses import replace
from pathlib import Path
from . import frame_cache
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT, BODY_W
from .benoit_visuals import Visuals
from .stabilization import FrameStabilizer
from .cinematics import CutIn
from .cutin_render import CutInRenderer, BAND_H
from .combat_rules import GET_UP_SECONDS
from .fatemeh import (Fatemeh, CHARACTER_ID, CircuitOverload, ThunderArrow, FATEMEH_ATTACKS, PHYSICAL,
                      ARROW_RELEASE, ARROW_SECONDS, ARROW_FORWARD, ARROW_SPEED, ARROW_HEIGHT, PULSE_TIMES, FINAL_TIME,
                      OVERLOAD_END, OVERLOAD_SECONDS, PILLAR_HEIGHT, ACTIVATION_SECONDS,
                      ARROW_HOLD_STEP, ARROW_COOLDOWN)

ROOT = Path(__file__).resolve().parent / 'assets' / 'fatemeh'
CYAN = (118, 206, 255)
VIOLET = (178, 110, 255)
PINK = (236, 166, 188)
CREAM = (248, 240, 226)
COMBAT_HEIGHT = 162
SCALE = COMBAT_HEIGHT / 550            # README section 4: ONE scale for every body frame
CHARACTER = ('idle', 'walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing',
             'return_to_idle', 'attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick', 'hit_light',
             'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'victory', 'defeat',
             'red_wire_startup', 'red_wire_extension', 'red_wire_attack', 'red_wire_retraction',
             'red_wire_recovery', 'breadboard_block_activation', 'breadboard_block_hold',
             'breadboard_block_impact', 'breadboard_block_recovery', 'electric_bow_summon', 'electric_bow_aim',
             'electric_bow_draw', 'thunder_arrow_charge', 'thunder_arrow_release', 'thunder_arrow_recovery',
             'ultimate_activation', 'ultimate_circuit_control', 'ultimate_final_charge',
             'ultimate_shockwave_release', 'ultimate_recovery')
VFX_SCALE = {'melee_physical_impact': .42, 'red_wire_physical_impact': .42, 'breadboard_physical_impact': .40,
             'thunder_arrow_projectile': .20, 'thunder_arrow_trail': .20, 'thunder_arrow_charge': .22,
             'thunder_arrow_impact': .45, 'thunder_arrow_sparks': .36,
             'circuit_domination_activation': .42, 'circuit_domination_aura': .40, 'ground_illumination': .50,
             'electrical_charging_particles': .40, 'circuit_network_appearance': .48,
             'circuit_network_expansion': .48, 'circuit_nodes': .26, 'circuit_node_warning': .30,
             'electric_pillar_warning': .34, 'node_discharge': .34, 'final_energy_charge': .30,
             'energy_convergence': .32, 'final_electrical_impact': .55, 'electrical_dissipation': .40,
             'final_shockwave_warning': .34}
PLATE_SRC_W = 544                      # visible width of the circuit floor plates (traces / discharge)
PLATE_FLAT = .55                       # floor plates are flattened further onto the stage floor
CIRCUIT_TILE = 140                     # max display width of one hazard tile (as before Task 11)
PILLAR_SRC_H = 524                     # pillar art height above its base anchor
PILLAR_SRC_W = 351
SHOCKWAVE_SCALE = .95                  # massive_final_shockwave (896 canvas) at its largest frame
# Task 17 performance (Circuit Overload lag).  Measured: every cast drew plates / pillars /
# warning rings at the exact width of each hazard tile (97 distinct widths, 2-140 px), so the
# renderer decoded and smooth-scaled PNGs from disk DURING the ultimate (~160 loads per cast,
# 125-130 ms hitches) and kept growing an LRU of one-off scales.  Widths are now snapped to a
# small fixed set that is preloaded with the fight (load_plan), and the constant-alpha pillars
# are drawn from alpha-baked cached frames.  Gameplay (zones, hitboxes, damage) is untouched.
TILE_QUANTUM = 10                      # floor plates: drawn width snapped up to a multiple of 10 px
PILLAR_QUANTUM = 20                    # pillars: width snapped up to a multiple of 20 px
TILE_WIDTHS = tuple(range(TILE_QUANTUM, 170 + 1, TILE_QUANTUM))       # covers w * 1.1 for w <= 140 + 14
PILLAR_WIDTHS = tuple(range(PILLAR_QUANTUM, 160 + 1, PILLAR_QUANTUM))
WARNING_STEP = .05                     # ground_target_warning scale snapped to 0.05
WARNING_SCALES = tuple(round(.2 + WARNING_STEP * i, 2) for i in range(13))   # .20 - .80
PILLAR_ALPHA = 215
PLATE_NAMES = ('circuit_traces', 'circuit_disappearance', 'circuit_wide_discharge')
PILLAR_NAMES = ('electric_pillar_startup', 'electric_pillars')
ATTACK_ANIMATION = {'lpunch': 'attack_1_left_punch', 'rpunch': 'attack_2_right_punch',
                    'kick_single': 'attack_3_kick', 'kick_finisher': 'attack_3_kick', 'kick': 'attack_3_kick',
                    'punch': 'attack_1_left_punch', 'box': 'attack_1_left_punch'}
WIRE_PHASES = (('red_wire_startup', 'red_wire_extension'), ('red_wire_attack',),
               ('red_wire_retraction', 'red_wire_recovery'))
BOARD_RAISE, BOARD_IMPACT, BOARD_LOWER = .16, .28, .16
HOLD_FPS = 6                           # Task 12: calm guard-hold loop (pack suggests 10)
# Task 13 anti-jitter: the pack's idle loop sways the head ~10 px (frames 2-3 lean back) and the
# 4 guard-hold frames shift the torso ~7 px; read in game as shaking.  Idle now breathes calmly
# between the two nearly identical upright frames, and the guard is held on ONE stable frame
# (hold frame 2, which continues the activation's last pose: torso/head within ~1 px).
IDLE_FRAMES = (0, 1)
IDLE_FPS = 2.0
BLOCK_HOLD_FRAME = 2
# Blocked-hit recoil: the pack's impact frames 0-1 lean ~15 px FORWARD of the held guard before
# recoiling, which popped.  The recoil plays the two backward frames, then the guard resumes.
BLOCK_IMPACT_FRAMES = (2, 3)
# Thunder Arrow body timeline (seconds into the .30 s skill; release frame == the gameplay event)
BOW_TIMELINE = (('electric_bow_summon', 0.0, .04), ('electric_bow_aim', .04, .07),
                ('electric_bow_draw', .07, .11), ('thunder_arrow_charge', .11, ARROW_RELEASE))
NOCK = (78.25, -116.97)                # bow-front spawn point of the art at 162 px (metadata)
ARROW_EASE = .08                       # visual-only glide from the bow's nock to the gameplay line
BOW_HAND = 40                          # bow grip ahead of her centre at 162 px (release art)


# ---- legacy atlas helpers (still imported by deokho_visuals) ------------------
def slice_sheet(image, cols, rows):
    w, h = image.get_size()
    cells = []
    for r in range(rows):
        for c in range(cols):
            left, right = round(c * w / cols), round((c + 1) * w / cols)
            top, bottom = round(r * h / rows), round((r + 1) * h / rows)
            cells.append(image.subsurface((left, top, right - left, bottom - top)).copy())
    return cells


def foot_anchors(cells, cols, x, airborne=()):
    """Per-frame (x, feet-y) anchors in source pixels; airborne frames use their row's ground."""
    bottoms = [cell.get_bounding_rect(min_alpha=128).bottom for cell in cells]
    rows = {}
    for i, bottom in enumerate(bottoms):
        if i not in airborne:
            rows.setdefault(i // cols, []).append(bottom)
    anchors = []
    for i, bottom in enumerate(bottoms):
        if i in airborne:
            line = sorted(rows.get(i // cols, [bottom]))
            bottom = line[len(line) // 2]
        anchors.append((x, bottom))
    return anchors


def thick_wire(image, anchor):
    """Readability pass for the thin downscaled wire: dark outline, 1 px thicker red core and a
    light highlight, all derived from the supplied frame (same length, so the reach is unchanged)."""
    pad = 3
    mask = pg.mask.from_surface(image, 90)
    dark = mask.to_surface(setcolor=(28, 6, 12, 255), unsetcolor=(0, 0, 0, 0))
    core = mask.to_surface(setcolor=(226, 34, 44, 255), unsetcolor=(0, 0, 0, 0))
    light = mask.to_surface(setcolor=(255, 176, 168, 150), unsetcolor=(0, 0, 0, 0))
    out = pg.Surface((image.get_width() + pad * 2, image.get_height() + pad * 2), pg.SRCALPHA)
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if dx * dx + dy * dy <= 5:
                out.blit(dark, (pad + dx, pad + dy))
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)):
        out.blit(core, (pad + dx, pad + dy))
    out.blit(image, (pad, pad))
    out.blit(light, (pad, pad - 1), special_flags=pg.BLEND_RGBA_MAX)
    return out, (anchor[0] + pad, anchor[1] + pad)


def scaled(cells, scale, anchors, smooth):
    """(image, anchor) with one source scale per sheet; anchors may differ per frame."""
    out = []
    for i, cell in enumerate(cells):
        size = (max(1, round(cell.get_width() * scale)), max(1, round(cell.get_height() * scale)))
        image = (pg.transform.smoothscale if smooth else pg.transform.scale)(cell, size)
        ax, ay = anchors[i] if isinstance(anchors, list) else anchors
        out.append((image, (ax * scale, ay * scale)))
    return out


def bolt(s, color, a, b, rng, segments=7, spread=16, width=2):
    """Jagged lightning polyline (procedural decoration only)."""
    points = [a]
    for i in range(1, segments):
        k = i / segments
        points.append((a[0] + (b[0] - a[0]) * k + rng.uniform(-spread, spread),
                       a[1] + (b[1] - a[1]) * k + rng.uniform(-spread, spread)))
    points.append(b)
    pg.draw.lines(s, color, False, points, width + 2)
    pg.draw.lines(s, (240, 248, 255), False, points, max(1, width - 1))




def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def snap(width, quantum):
    """Snap a drawn width UP to the fixed set (never leaves a gap between neighbouring tiles)."""
    return max(quantum, math.ceil(width / quantum - 1e-9) * quantum)


def plate_scales(width):
    sx = round(snap(width, TILE_QUANTUM) / PLATE_SRC_W, 4)
    return sx, round(sx * PLATE_FLAT, 4)


def pillar_scales(width):
    return round(min(.5, snap(width * 1.05, PILLAR_QUANTUM) / PILLAR_SRC_W), 4), round(PILLAR_HEIGHT / PILLAR_SRC_H, 4)


def warning_scale(zone_width):
    k = max(.2, zone_width / 372 * .95)
    return round(min(WARNING_SCALES[-1], round(k / WARNING_STEP) * WARNING_STEP), 2)


def load_plan(meta):
    """Every (animation, scale) the renderer needs before a fight (body, the red wire at its
    attachment scale, VFX at their fixed scales)."""
    plan = [('character/' + name, SCALE) for name in CHARACTER]
    for name in CHARACTER:
        for frame in meta['character/' + name]['frames']:
            for item in frame.get('attachments', ()):
                plan.append((item['asset'], SCALE * item['scale_relative_to_body']))
    plan += [('vfx/' + name, scale) for name, scale in VFX_SCALE.items()]
    plan.append(('vfx/massive_final_shockwave', SHOCKWAVE_SCALE))   # Task 17: was loaded mid-ultimate
    plan = [(name, scale, scale) for name, scale in plan]
    # Circuit Overload floor plates / pillars / warning rings: the fixed snapped set (Task 17)
    for width in TILE_WIDTHS:
        sx, sy = plate_scales(width)
        plan += [('vfx/' + name, sx, sy) for name in PLATE_NAMES]
    for width in PILLAR_WIDTHS:
        sx, sy = pillar_scales(width / 1.05)
        plan += [('vfx/' + name, sx, sy) for name in PILLAR_NAMES]
    plan += [('vfx/ground_target_warning', k, k) for k in WARNING_SCALES]
    seen, unique = set(), []
    for name, sx, sy in plan:
        key = name, round(sx, 4), round(sy, 4)
        if key not in seen:
            seen.add(key); unique.append((name, sx, sy))
    return unique


def cache_plans():
    """(root, files, sx, sy, crop) for every frame set the constructor loads (frame_cache warm-up)."""
    meta = load_metadata()['animations']
    return [(ROOT, [f['file'] for f in meta[name]['frames']], sx, sy, False)
            for name, sx, sy in load_plan(meta)]


class AnimationLibrary:
    """Each (asset, x-scale, y-scale) is decoded and scaled once; flips are cached per frame."""

    def __init__(self, metadata):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}
        self.alpha_baked = {}

    def load(self, name, sx, sy=None):
        sy = sx if sy is None else sy
        key = name, round(sx, 4), round(sy, 4)
        if key not in self.frames:
            entry = self.meta[name]
            files = [frame['file'] for frame in entry['frames']]
            # Task 17: every stretched plate / pillar scale comes from the fixed snapped set, so all
            # of them can be persisted in the frame cache like the rest of the pack.
            frames = [image for image, _ in frame_cache.scaled_frames(ROOT, files, sx, sy, persist=True)]
            ax, ay = entry['anchor']
            self.frames[key] = (frames, (ax * sx, ay * sy))
            if len(self.frames) > 400:            # dynamic (zone-width) scales stay bounded
                for k in [k for k in self.frames if k[0].startswith('vfx/')][:40]:
                    self.frames.pop(k, None)
        return key

    def count(self, name):
        return self.meta[name]['frame_count']

    def fps(self, name):
        return self.meta[name]['recommended_fps'] or 0

    def index_at(self, name, t, loop=None):
        n, fps = self.count(name), self.fps(name)
        if fps <= 0:
            return 0
        i = max(0, int(t * fps))
        return i % n if (self.meta[name]['loop'] if loop is None else loop) else min(i, n - 1)

    def by_progress(self, name, k):
        n = self.count(name)
        return min(n - 1, max(0, int(max(0.0, min(1.0, k)) * n)))

    def get(self, name, sx, index, facing=1, sy=None):
        key = self.load(name, sx, sy)
        frames, anchor = self.frames[key]
        index = max(0, min(len(frames) - 1, index))
        if facing >= 0:
            return frames[index], anchor
        fkey = key, index
        if fkey not in self.flipped:
            if len(self.flipped) > 600:
                self.flipped.clear()
            image = pg.transform.flip(frames[index], True, False)
            self.flipped[fkey] = (image, (image.get_width() - anchor[0], anchor[1]))
        return self.flipped[fkey]

    def baked(self, name, sx, index, facing, alpha, sy=None):
        """A frame with a CONSTANT alpha multiplied in once (4x cheaper than set_alpha per blit)."""
        key = name, round(sx, 4), round(sy if sy is not None else sx, 4), index, facing, alpha
        found = self.alpha_baked.get(key)
        if found is None:
            image, anchor = self.get(name, sx, index, facing, sy)
            image = image.copy()
            image.fill((255, 255, 255, alpha), special_flags=pg.BLEND_RGBA_MULT)
            found = self.alpha_baked[key] = (image, anchor)
        return found

    def blit_baked(self, s, name, sx, index, x, y, facing=1, alpha=255, sy=None):
        image, anchor = self.baked(name, sx, index, facing, alpha, sy)
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))

    def blit(self, s, name, sx, index, x, y, facing=1, alpha=None, sy=None):
        image, anchor = self.get(name, sx, index, facing, sy)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)          # never None: that drops per-pixel alpha in pygame 2


def ease(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


class FatemehVisuals:
    def __init__(self, ui):
        self.ui = ui
        self.lib = AnimationLibrary(load_metadata())
        # Task 12 anti-jitter: per-frame horizontal corrections (the pack's keyframes drift up to
        # ~50 px inside one animation; see game1/stabilization.py).  Drawing only.
        self.stab = FrameStabilizer(ROOT)
        for name, sx, sy in load_plan(self.lib.meta):
            self.lib.load(name, sx, sy)
        self.portrait = image_cache.load(ROOT / 'fatemeh_portrait.png')
        self.portrait_cache = {}
        self.ko_times = {}
        self.track = {}                   # id(f) -> presentation clocks (guard, landing, ...)
        self.contacts = []                # (kind, x, y, facing, start, big) confirmed physical hits
        self.seen_contacts = set()
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self.darkeners = {}               # Task 17: cached multiply surfaces per darkness step
        self.glow = self.radial(160, (90, 120, 255))
        self._arena = None
        self._elapsed = 0.0
        self._proxy = {}

    def darken(self, s, alpha, tint):
        """Darken the frame like an alpha overlay of `tint` (Task 17: a cached multiply blit is
        ~3x cheaper than a full-screen alpha blend; the slight purple tint is kept per channel)."""
        alpha = max(0, min(255, int(alpha) // 6 * 6))      # 43 steps: fades stay smooth
        if alpha <= 0:
            return
        surface = self.darkeners.get((alpha, tint))
        if surface is None:
            if len(self.darkeners) > 64:
                self.darkeners.clear()
            a = alpha / 255
            factor = tuple(min(255, round(255 * (1 - a) + c * a)) for c in tint)
            surface = pg.Surface((WIDTH, HEIGHT))
            surface.fill(factor)
            self.darkeners[(alpha, tint)] = surface
        s.blit(surface, (0, 0), special_flags=pg.BLEND_RGB_MULT)

    @staticmethod
    def radial(radius, color):
        image = pg.Surface((radius * 2, radius * 2))
        image.fill((0, 0, 0))
        for r in range(radius, 0, -4):
            k = (1 - r / radius) ** 2 * .5
            pg.draw.circle(image, tuple(int(c * k) for c in color), (radius, radius), r)
        return image

    # ---- compatibility --------------------------------------------------------------------
    @property
    def frames(self):
        images, anchor = self.lib.frames[('character/idle', round(SCALE, 4), round(SCALE, 4))]
        return [(image, anchor) for image in images]

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.smoothscale(
                crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    def vfx(self, s, name, index, x, y, facing=1, alpha=None, scale=None, sy=None):
        self.lib.blit(s, 'vfx/' + name, scale or VFX_SCALE[name], index, x, y, facing, alpha, sy)

    def vfx_progress(self, s, name, k, x, y, facing=1, alpha=None, scale=None, sy=None):
        self.vfx(s, name, self.lib.by_progress('vfx/' + name, k), x, y, facing, alpha, scale, sy)

    # ---- body + attachments -------------------------------------------------------------------
    def frame_dx(self, name, index):
        """Stabilising draw offset of one body frame (world px, facing right)."""
        return self.stab.dx('character/' + name, index) * SCALE

    def body_point(self, name, index, point, x, y, facing):
        ax, ay = self.lib.meta['character/' + name]['anchor']
        return (x + facing * ((point[0] - ax) * SCALE + self.frame_dx(name, index)),
                y + (point[1] - ay) * SCALE)

    def draw_body(self, s, name, index, x, y, facing, alpha=None):
        """Body frame plus its metadata attachments (the red wire is drawn behind the hand)."""
        key = 'character/' + name
        index = max(0, min(self.lib.count(key) - 1, index))
        frame = self.lib.meta[key]['frames'][index]
        items = frame.get('attachments', ())
        bx = x + facing * self.frame_dx(name, index)      # stable feet: see stabilization.py
        for layer in ('behind_body', 'front'):
            if layer == 'front':
                self.lib.blit(s, key, SCALE, index, bx, y, facing, alpha)
            for item in items:
                if (item['layer'] == 'behind_body') == (layer == 'behind_body'):
                    px, py = self.body_point(name, index, item['point'], x, y, facing)
                    self.lib.blit(s, item['asset'], SCALE * item['scale_relative_to_body'], item['frame'],
                                  px, py, facing, alpha)

    # ---- per-fighter state --------------------------------------------------------------------
    def clock(self, f, elapsed):
        state = self.track.get(id(f))
        if state is None:
            if len(self.track) > 8:
                self.track.clear()
            state = self.track[id(f)] = {'anim': None, 'start': elapsed, 'air': None, 'land': None,
                                         'guard': None, 'release': None, 'impact': None, 'gs': 0.0,
                                         'grounded': f.grounded, 'ko_floor': False}
        return state

    def choose(self, f, hp, elapsed, victory=False):
        """(animation name, frame index) for the fighter's current state."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)

        def at(name, t, loop=None):
            return name, lib.index_at('character/' + name, t, loop)

        def prog(name, k):
            return name, lib.by_progress('character/' + name, k)

        def timed(name):
            if st['anim'] != name:
                st['anim'], st['start'] = name, elapsed
            return at(name, elapsed - st['start'])

        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        guarding = (f.blocking or f.guard_stun > 0) and hp > 0 and not f.reaction and not f.ability
        if f.guard_stun > st['gs'] + 1e-6 and guarding:
            st['impact'] = elapsed
        st['gs'] = f.guard_stun
        if guarding:
            if st['guard'] is None:
                st['guard'] = elapsed
            st['release'] = None
        elif st['guard'] is not None:
            st['guard'], st['release'], st['impact'] = None, elapsed, None

        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = elapsed
                st['ko_floor'] = f.reaction in ('fall', 'down', 'getup') or not f.grounded
            start = self.ko_times[key]
            if st['ko_floor'] or elapsed - start > 5:
                return at('knockback', elapsed - start) if not f.grounded else at('grounded', elapsed - start)
            return at('defeat', elapsed - start)
        self.ko_times.pop(key, None)
        st['ko_floor'] = False
        if victory:
            return timed('victory')
        if f.reaction == 'hit':
            return at('hit_heavy' if f.reaction_duration >= .3 else 'hit_light', f.reaction_age)
        if f.reaction == 'fall':
            return at('knockback', f.reaction_age)
        if f.reaction == 'down':
            return at('knockdown', f.reaction_age) if f.reaction_age < .4 else at('grounded', f.reaction_age - .4)
        if f.reaction == 'getup':
            return 'getup', min(3, int(f.reaction_age / GET_UP_SECONDS * 4))
        if f.ability == 'arrow':
            return self.bow_frame(f.ability_age)
        if f.ability == 'overload':
            return self.overload_body(f.ability_age)
        if getattr(f, 'arrow_holding', False):
            # Summon, pull the string, then sustain the drawn pose without replaying the summon.
            t = f.arrow_hold_time
            if t < .11:
                return self.bow_frame(t)
            k = min(1.0, (t - .11) / (2 * ARROW_HOLD_STEP))
            return 'thunder_arrow_charge', self.lib.by_progress('character/thunder_arrow_charge', k)
        if guarding:                                     # the physical breadboard guard
            if st['impact'] is not None and elapsed - st['impact'] < BOARD_IMPACT:
                k = (elapsed - st['impact']) / BOARD_IMPACT
                return 'breadboard_block_impact', BLOCK_IMPACT_FRAMES[min(len(BLOCK_IMPACT_FRAMES) - 1,
                                                                          int(k * len(BLOCK_IMPACT_FRAMES)))]
            held = elapsed - st['guard']
            if held < BOARD_RAISE:
                return 'breadboard_block_activation', min(3, int(held / BOARD_RAISE * 4))
            return 'breadboard_block_hold', BLOCK_HOLD_FRAME
        if f.stun:
            return 'hit_light', 0
        if f.attack:
            return self.attack_frame(f)
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                if air < .08:
                    return 'jump_start', min(3, 1 + int(air / .04))
                return 'jump_rise', min(3, int((air - .08) / .1))
            return timed('fall')
        if st['release'] is not None and elapsed - st['release'] < BOARD_LOWER and not f.moving:
            return 'breadboard_block_recovery', min(3, int((elapsed - st['release']) / BOARD_LOWER * 4))
        if st['land'] is not None and elapsed - st['land'] < .2 and not f.moving:
            return 'landing', min(3, int((elapsed - st['land']) / .05))
        if f.moving:
            return at('walk_forward' if f.moving * f.facing > 0 else 'walk_backward', f.anim_time)
        return 'idle', IDLE_FRAMES[int(max(0.0, f.anim_time) * IDLE_FPS) % len(IDLE_FRAMES)]

    def attack_frame(self, f):
        """Poses follow the gameplay phases: the contact frame IS the active window."""
        spec = FATEMEH_ATTACKS.get(f.attack)
        t = f.age
        if f.attack == 'wire' and spec is not None:
            phases = ((0.0, spec.startup), (spec.startup, spec.startup + spec.active),
                      (spec.startup + spec.active, spec.startup + spec.active + spec.recovery))
            for names, (a, b) in zip(WIRE_PHASES, phases):
                if t < b or names is WIRE_PHASES[-1]:
                    k = min(.999, max(0.0, (t - a) / max(1e-6, b - a))) * len(names)
                    name = names[min(len(names) - 1, int(k))]
                    return name, self.lib.by_progress('character/' + name, k % 1)
        name = ATTACK_ANIMATION.get(f.attack, 'attack_1_left_punch')
        if spec is None:
            return name, 0
        if t < spec.startup:
            return name, min(2, int(t / spec.startup * 3))           # startup, wind-up, extension
        if t < spec.startup + spec.active:
            return name, 3                                            # contact == active window
        return name, 4

    @staticmethod
    def bow_phase(t):
        for name, a, b in BOW_TIMELINE:
            if t < b:
                return name, (t - a) / (b - a)
        if t < ARROW_RELEASE + .06:
            return 'thunder_arrow_release', (t - ARROW_RELEASE) / .06
        return 'thunder_arrow_recovery', (t - ARROW_RELEASE - .06) / max(.01, ARROW_SECONDS - ARROW_RELEASE - .06)

    def bow_frame(self, t):
        name, k = self.bow_phase(t)
        if name == 'thunder_arrow_release':           # frame 1 = the open hand at the release event
            return name, min(3, 1 + int(max(0.0, k) * 3))
        return name, self.lib.by_progress('character/' + name, k)

    def overload_body(self, t):
        lib = self.lib
        if t < PULSE_TIMES[-1]:
            return 'ultimate_circuit_control', lib.index_at('character/ultimate_circuit_control', t)
        if t < FINAL_TIME:
            return 'ultimate_final_charge', lib.by_progress('character/ultimate_final_charge',
                                                            (t - PULSE_TIMES[-1]) / (FINAL_TIME - PULSE_TIMES[-1]))
        if t < OVERLOAD_END:
            return 'ultimate_shockwave_release', lib.by_progress('character/ultimate_shockwave_release',
                                                                 (t - FINAL_TIME) / (OVERLOAD_END - FINAL_TIME))
        return 'ultimate_recovery', lib.by_progress('character/ultimate_recovery',
                                                    (t - OVERLOAD_END) / (OVERLOAD_SECONDS - OVERLOAD_END))

    # ---- renderer interface -----------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def sequence_cut(self, arena):
        director = getattr(arena, 'cinematics', None) if arena is not None else None
        cut = director.active if director is not None else None
        if cut is None or getattr(cut.profile, 'kind', 'cutin') != 'sequence':
            return None
        return cut if cut.profile.character_id == CHARACTER_ID else None

    def overloads(self, arena):
        return [e for e in arena.ability_objects if isinstance(e, CircuitOverload) and not e.expired]

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: the floor network, warnings and pillars (a caught fighter stays legible)."""
        self._arena = arena
        self._elapsed = elapsed
        for effect in self.overloads(arena):
            if self.sequence_cut(arena) is not None:
                continue
            self.draw_floor(s, effect, elapsed)
            self.draw_pillars(s, effect)

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        arena = self._arena
        cut = self.sequence_cut(arena) if arena is not None else None
        if cut is not None and arena.fighters[cut.owner] is f:
            return                          # drawn undimmed by draw_sequence
        name, index = self.choose(f, hp, elapsed, victory)
        pg.draw.ellipse(s, (10, 16, 24), (int(f.x) - 46, FLOOR - 8, 92, 16))
        self.draw_body(s, name, index, f.x, f.y, f.facing)
        st = self.track.get(id(f))
        if name == 'breadboard_block_impact' and st is not None and st['impact'] is not None:
            k = (elapsed - st['impact']) / BOARD_IMPACT
            frames = self.lib.meta['character/' + name]['frames']
            center = frames[index].get('breadboard_center', frames[0]['breadboard_center'])
            bx, by = self.body_point(name, index, center, f.x, f.y, f.facing)
            if k < 1:                       # physical feedback on the board's face (no arcs)
                self.vfx_progress(s, 'breadboard_physical_impact', k, bx + f.facing * 14, by, f.facing)
        if f.ability == 'arrow':
            self.draw_arrow_charge(s, f)
        elif getattr(f, 'arrow_holding', False):
            self.draw_hold_charge(s, f)
        self.track_contact(f, elapsed)

    @staticmethod
    def charge_color(level):
        return ((118, 206, 255), (188, 133, 255), (255, 224, 113))[max(1, min(3, level)) - 1]

    def draw_hold_charge(self, s, f):
        t, level = f.arrow_hold_time, f.charging_level
        color = self.charge_color(level)
        x, y = round(f.x + f.facing * 40), round(f.y + NOCK[1])
        k = min(1.0, t / (2 * ARROW_HOLD_STEP))
        self.vfx_progress(s, 'thunder_arrow_charge', k, x, y, f.facing, 230,
                          scale=VFX_SCALE['thunder_arrow_charge'] * (1 + .3 * (level - 1)))
        # Pixel sparks flow into the nock; each level adds another orbit and a thicker core.
        for i in range(level * 4):
            angle = i * math.tau / (level * 4) + t * 3
            radius = 10 + ((i * 7 - t * 55) % (18 + level * 8))
            px, py = round(x + math.cos(angle) * radius), round(y + math.sin(angle) * radius * .65)
            pg.draw.rect(s, color, (px, py, 3 + level, 3 + level))
        pg.draw.line(s, color, (x - f.facing * 20, y), (x + f.facing * (18 + 8 * level), y), level * 2)
        if level >= 2:
            for side in (-1, 1):
                points = [(x - 24, y + side * 13), (x - 10, y + side * (20 + int(t * 30) % 5)),
                          (x + 5, y + side * 10), (x + 26, y + side * 15)]
                pg.draw.lines(s, color, False, points, 2)
        if level == 3:
            pg.draw.circle(s, color, (x, y), 29 + int(t * 12) % 5, 2)
            self.ui.text(s, 'UNBLOCKABLE', f.x, max(150, f.y - 212), 16, color, True, bold=True)

    def draw_arrow_charge(self, s, f):
        """The arrow forming on the drawn string (charge phase only; one visual per state)."""
        t = f.ability_age
        name, k = self.bow_phase(t)
        if name == 'thunder_arrow_charge':
            index = self.lib.by_progress('character/' + name, k)
            nx, ny = f.x + f.facing * (NOCK[0] + self.frame_dx(name, index)), f.y + NOCK[1]
            self.vfx_progress(s, 'thunder_arrow_charge', k, nx - f.facing * 18, ny, f.facing, 230)

    def track_contact(self, f, elapsed):
        """Physical impact sprite once per confirmed hit (never electrical, never on a miss)."""
        if f.attack not in PHYSICAL + ('wire',) or getattr(f, 'last_result', None) != 'hit':
            return
        key = (id(f), f.attack_id)
        if key in self.seen_contacts:
            return
        if len(self.seen_contacts) > 64:
            self.seen_contacts.clear()
        self.seen_contacts.add(key)
        spec = FATEMEH_ATTACKS[f.attack]
        x = f.x + f.facing * (BODY_W / 2 + spec.reach - 10)
        y = f.y - (60 if f.attack.startswith('kick') else 100)
        kind = 'red_wire_physical_impact' if f.attack == 'wire' else 'melee_physical_impact'
        self.contacts.append((kind, x, y, f.facing, elapsed, f.attack == 'kick_finisher'))
        self.contacts = self.contacts[-8:]

    def draw_effects(self, s, arena, elapsed):
        fx = getattr(arena, 'fx', None)
        for effect in arena.ability_objects:
            if isinstance(effect, ThunderArrow) and not effect.expired:
                self.draw_projectile(s, effect)
        alive = []
        for kind, x, y, facing, start, big in self.contacts:
            k = (elapsed - start) / .25
            if 0 <= k < 1:
                alive.append((kind, x, y, facing, start, big))
                self.vfx_progress(s, kind, k, x, y, facing, scale=VFX_SCALE[kind] * (1.4 if big else 1))
        self.contacts = alive
        for effect in arena.ability_objects:
            if isinstance(effect, CircuitOverload) and not effect.expired and self.sequence_cut(arena) is None:
                self.draw_overload_front(s, arena, effect)
        if fx is None:
            return
        for event in fx.sprite_events:
            if event.character_id != CHARACTER_ID:
                continue
            k = event.progress
            if event.kind == 'arrow_hit':
                self.vfx_progress(s, 'thunder_arrow_impact', k, event.x, event.y, event.direction)
                self.vfx_progress(s, 'thunder_arrow_sparks', k, event.x - event.direction * 10, event.y,
                                  event.direction)
            elif event.kind == 'burst':
                self.vfx_progress(s, 'final_electrical_impact', k, event.x, event.y, event.direction)
            elif event.kind == 'shock':       # electrical hit-stun on a fighter struck by arrow/ultimate
                target = getattr(event, 'target', None)
                if target is not None and 0 <= target < len(arena.fighters):
                    t = arena.fighters[target]
                    x, y = t.x, t.y - 80
                else:
                    x, y = event.x, event.y
                self.vfx(s, 'thunder_arrow_sparks', int(event.age * 16) % 4, x, y, event.direction, 220)

    def draw_projectile(self, s, arrow):
        """One rendered arrow per projectile (leading tip = gameplay x) plus its trail."""
        d = arrow.direction
        lift = NOCK[1] + ARROW_HEIGHT                 # bow nock sits a little above the gameplay line
        y = arrow.y + lift * (1 - ease(arrow.age / ARROW_EASE))
        scale = VFX_SCALE['thunder_arrow_projectile'] * (1 + .3 * (arrow.level - 1))
        tail = arrow.x - d * (672 - 129) * scale
        # Nothing of the projectile is drawn behind the bow hand it left from (no arrow or trail
        # through her body on the release frames); the clip only trims the picture.
        bow_x = arrow.x - d * (ARROW_SPEED * arrow.age + ARROW_FORWARD - BOW_HAND)
        clip = s.get_clip()
        s.set_clip(pg.Rect(round(bow_x), 0, WIDTH, HEIGHT) if d > 0 else pg.Rect(0, 0, round(bow_x), HEIGHT))
        self.vfx(s, 'thunder_arrow_trail', min(3, int(arrow.age * 18)), tail, y, d,
                 int(220 * min(1.0, arrow.age / .1)), scale=VFX_SCALE['thunder_arrow_trail'] * (1 + .3 * (arrow.level - 1)))
        self.vfx(s, 'thunder_arrow_projectile', int(arrow.age * 20) % 4, arrow.x, y, d, scale=scale)
        if arrow.level >= 2:
            color = self.charge_color(arrow.level)
            for side in (-1, 1):
                points = [(round(arrow.x - d * n), round(y + side * (7 + (n + int(arrow.age * 90)) % 11)))
                          for n in range(8, 90 + arrow.level * 15, 14)]
                pg.draw.lines(s, color, False, points, arrow.level - 1)
        if arrow.level == 3:
            pg.draw.circle(s, (255, 246, 203), (round(arrow.x - d * 16), round(y)), 17, 2)
        s.set_clip(clip)

    # ---- CIRCUIT DOMINATION -------------------------------------------------------------------
    @staticmethod
    def tiles(zone):
        x0, x1 = zone
        n = max(1, math.ceil((x1 - x0) / CIRCUIT_TILE))
        w = (x1 - x0) / n
        return [(x0 + w * (i + .5), w) for i in range(n)]

    def plate(self, s, name, k, cx, width, alpha=None, index=None):
        """A circuit floor plate stretched to a tile width and flattened onto the floor."""
        sx, sy = plate_scales(width)                     # snapped to the preloaded set (Task 17)
        idx = self.lib.by_progress('vfx/' + name, k) if index is None else index
        self.lib.blit(s, 'vfx/' + name, sx, idx, cx, FLOOR + 6, 1, alpha, sy)

    def draw_floor(self, s, effect, elapsed):
        t = effect.time
        darkness = 60 if t < FINAL_TIME else int(60 * max(0.0, 1 - (t - FINAL_TIME) / (OVERLOAD_END - FINAL_TIME)))
        if darkness:
            self.darken(s, darkness, (6, 4, 18))
        self.draw_connections(s, effect, t)
        fade = 1.0 if t < FINAL_TIME + .12 else max(0.0, 1 - (t - FINAL_TIME - .12) / (OVERLOAD_END - FINAL_TIME - .12))
        bright = 170 if t < PULSE_TIMES[0] else 215 if t < PULSE_TIMES[-1] else 255
        for zone in effect.zones:                        # one warning per floor section
            if t < PULSE_TIMES[0]:
                self.draw_warning(s, zone, t)
            for cx, w in self.tiles(zone):
                if t < FINAL_TIME + .12:
                    self.plate(s, 'circuit_traces', 0, cx, w, bright, self.lib.index_at('vfx/circuit_traces', t))
                elif fade > 0:
                    self.plate(s, 'circuit_disappearance', 1 - fade, cx, w * 1.1, 255 * fade)
                if t < PULSE_TIMES[0]:
                    k = t / PULSE_TIMES[0]
                    self.vfx_progress(s, 'circuit_node_warning', k, cx, FLOOR + 2, 1)
                    self.vfx_progress(s, 'electric_pillar_warning', k, cx, FLOOR + 2, 1)
                elif t < FINAL_TIME:
                    self.vfx(s, 'circuit_nodes', 3 if t < PULSE_TIMES[-1] else int(t * 16) % 4, cx, FLOOR - 2)
                if PULSE_TIMES[-1] <= t < FINAL_TIME:        # final build-up on the hazards
                    k = (t - PULSE_TIMES[-1]) / (FINAL_TIME - PULSE_TIMES[-1])
                    self.vfx_progress(s, 'final_shockwave_warning', k, cx, FLOOR + 2, 1)

    def draw_connections(self, s, effect, t):
        """Dim, non-damaging circuit traces linking Fatemeh to each hazard (orthogonal PCB runs)."""
        if t >= FINAL_TIME + .12:
            return
        y0 = FLOOR + 10
        for i, zone in enumerate(effect.zones):
            cx = (zone[0] + zone[1]) / 2
            lane = y0 + (i % 3) * 3
            pts = [(effect.origin, y0 - 2), (effect.origin + (cx - effect.origin) * .15, lane),
                   (cx, lane)]
            pg.draw.lines(s, (44, 92, 150), False, pts, 2)
            if t >= PULSE_TIMES[0]:                   # energy travelling along the real path
                k = (t * 2.4 + i * .3) % 1
                px = effect.origin + (cx - effect.origin) * k
                pg.draw.circle(s, (170, 225, 255), (round(px), lane), 3)

    def draw_warning(self, s, zone, t):
        """Warning outline = exactly the gameplay danger box (floor up to PILLAR_HEIGHT); hollow and
        dashed, so it is easy to tell apart from an active pillar."""
        x0, x1 = (max(0, round(zone[0])), min(WIDTH, round(zone[1])))
        if x1 <= x0:
            return
        pulse = .5 + .5 * math.sin(t * 38)
        color = (190, 120, 255) if pulse > .5 else (120, 190, 255)
        top = FLOOR - PILLAR_HEIGHT
        for x in (x0, x1 - 1):
            for y in range(top + 20, FLOOR, 16):
                pg.draw.line(s, color, (x, y), (x, min(FLOOR, y + 9)), 2)
        cx = (zone[0] + zone[1]) / 2
        self.vfx_progress(s, 'ground_target_warning', t / PULSE_TIMES[0], cx, FLOOR + 4, 1,
                          scale=warning_scale(x1 - x0))

    def pillar_state(self, t, delay):
        """(asset, frame) of one pillar whose pulse train starts `delay` s after the first pulse."""
        start = PULSE_TIMES[0] + delay
        if t < start or t >= FINAL_TIME:
            return None
        local = t - start
        if local < .08:
            return 'electric_pillar_startup', min(3, int(local / .02))
        return 'electric_pillars', int(local * 16) % 4

    def draw_pillars(self, s, effect):
        t = effect.time
        tiles = [tile for zone in effect.zones for tile in self.tiles(zone)]
        for i, (cx, w) in enumerate(tiles):
            order = abs(cx - effect.origin) / WIDTH      # nearer nodes fire first (sequential)
            state = self.pillar_state(t, min(.05, order * .06))
            if state is None:
                continue
            name, index = state
            sx, sy = pillar_scales(w)                    # snapped + alpha baked once (Task 17)
            self.lib.blit_baked(s, 'vfx/' + name, sx, index, cx, FLOOR + 4, 1, PILLAR_ALPHA, sy)
            for pulse in PULSE_TIMES:                    # node discharge on every pulse event
                if 0 <= t - pulse < .15:
                    self.vfx_progress(s, 'node_discharge', (t - pulse) / .15, cx, FLOOR - 6, 1)

    def draw_overload_front(self, s, arena, effect):
        """Final charge, the massive shockwave and the circuit-wide discharge (in front)."""
        t = effect.time
        f = effect.caster
        hands = (f.x + effect.direction * 6, f.y - 175)
        if PULSE_TIMES[-1] <= t < FINAL_TIME:
            k = (t - PULSE_TIMES[-1]) / (FINAL_TIME - PULSE_TIMES[-1])
            self.vfx_progress(s, 'energy_convergence', k, hands[0], hands[1] + 30, effect.direction)
            self.vfx_progress(s, 'final_energy_charge', k, hands[0], hands[1], effect.direction)
        if FINAL_TIME <= t < OVERLOAD_END:
            k = (t - FINAL_TIME) / (OVERLOAD_END - FINAL_TIME)
            # the radial blast: a presentation of the final event, clipped to the playfield
            clip = s.get_clip()
            s.set_clip(pg.Rect(0, 0, WIDTH, FLOOR + 40))
            self.lib.blit(s, 'vfx/massive_final_shockwave', SHOCKWAVE_SCALE,
                          self.lib.by_progress('vfx/massive_final_shockwave', k),
                          f.x + effect.direction * 40, f.y - 100, effect.direction, int(235 * (1 - max(0, k - .6) / .4)))
            s.set_clip(clip)
            for zone in effect.zones:
                for cx, w in self.tiles(zone):
                    self.plate(s, 'circuit_wide_discharge', k, cx, w * 1.05, 255 * (1 - k * .5))
            if k > .45:
                self.vfx_progress(s, 'electrical_dissipation', (k - .45) / .55, f.x, f.y - 90, effect.direction)

    # ---- activation sequence (world frozen, starts on the press) ---------------------------------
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
        if not isinstance(f, Fatemeh):
            return
        age = cut.age
        d = f.facing
        self.darken(s, 150 * min(1.0, age / .12), (8, 4, 22))
        s.blit(self.glow, (round(f.x) - 160, FLOOR - 110 - 160), special_flags=pg.BLEND_ADD)
        # activation: aura, ground illumination and the circuit startup at her feet
        k = min(1.0, age / .85)
        self.vfx_progress(s, 'ground_illumination', k, f.x, FLOOR + 30, d)
        self.vfx_progress(s, 'circuit_domination_activation', k, f.x, FLOOR + 14, d)
        # network formation: appears under her, then expands toward the planned hazards
        if age >= .6:
            k2 = min(1.0, (age - .6) / .45)
            name = 'circuit_network_appearance' if age < 1.05 else 'circuit_network_expansion'
            k3 = k2 if age < 1.05 else min(1.0, (age - 1.05) / .45)
            self.vfx_progress(s, name, k3, f.x, FLOOR + 10, d)
        effect = next((e for e in arena.ability_objects if isinstance(e, CircuitOverload)
                       and e.owner == cut.owner and not e.expired), None)
        if effect is not None and age >= 1.05:
            spread = min(1.0, (age - 1.05) / .4) * WIDTH
            for zone in effect.zones:
                for cx, w in self.tiles(zone):
                    if abs(cx - f.x) <= spread:
                        self.plate(s, 'circuit_traces', 0, cx, w, 190, self.lib.index_at('vfx/circuit_traces', age))
                        self.vfx(s, 'circuit_nodes', 1, cx, FLOOR - 2)
        # Fatemeh, undimmed
        name = 'ultimate_activation' if age < 1.05 else 'ultimate_circuit_control'
        index = (self.lib.by_progress('character/ultimate_activation', age / 1.05) if age < 1.05
                 else self.lib.index_at('character/ultimate_circuit_control', age - 1.05))
        self.draw_body(s, name, index, f.x, f.y, d)
        # constant-alpha layers drawn from alpha-baked cached frames (Task 17)
        self.lib.blit_baked(s, 'vfx/circuit_domination_aura', VFX_SCALE['circuit_domination_aura'],
                            self.lib.by_progress('vfx/circuit_domination_aura', (age * 1.5) % 1), f.x, f.y - 4, d, 210)
        self.lib.blit_baked(s, 'vfx/electrical_charging_particles', VFX_SCALE['electrical_charging_particles'],
                            self.lib.by_progress('vfx/electrical_charging_particles', (age * 2) % 1),
                            f.x + d * 4, f.y - 120, d, 220)
        if age < .85:
            cutins = getattr(self.ui, 'cutins', None)
            if cutins is not None:
                cutins.draw(s, self.proxy_cut(cut), elapsed)

    # ---- HUD -----------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def style_tag(self, f):
        if f.ability:
            return None
        if getattr(f, 'combo_stage', 0):
            return (f'COMBO {f.combo_stage}', CREAM)
        return ('WIRE', (255, 120, 120)) if f.basic_style == 'wire' else ('MELEE', CREAM)

    def extra_hud(self, s, arena):
        for owner, f in enumerate(arena.fighters):
            if not isinstance(f, Fatemeh):
                continue
            x = 40 if owner == 0 else WIDTH - 365
            self.draw_arrow_slots(s, f, x + 192, 594)
            tag = self.style_tag(f)
            if tag:
                self.ui.text(s, tag[0], x + 317, 570, 16, tag[1], right=True, bold=True)

    def draw_arrow_slots(self, s, f, x, y):
        for index in range(3):
            box = pg.Rect(x + index * 42, y, 36, 18)
            ready = index < f.arrow_charges
            filling = index == f.arrow_charges
            color = self.charge_color(index + 1)
            pg.draw.rect(s, (27, 34, 48), box)
            fill = round((box.width - 4) * f.arrow_slot_fill(index))
            if fill:
                pg.draw.rect(s, color if ready else (78, 115, 149), (box.x + 2, box.y + 2, fill, box.height - 4))
            pg.draw.rect(s, color if ready else (105, 117, 132), box, 1)
            if not ready and filling:
                self.ui.text(s, f'{max(0, ARROW_COOLDOWN - f.arrow_recharge):.1f}', box.centerx, y + 1, 13, CREAM, True)
            else:
                pg.draw.lines(s, (255, 250, 222), False,
                              [(box.centerx + 3, y + 3), (box.centerx - 3, y + 9),
                               (box.centerx + 2, y + 9), (box.centerx - 2, y + 15)], 2)

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Fatemeh):
            self.draw_arrow_slots(s, f, 250, 58)
            tag = self.style_tag(f)
            if tag:
                self.ui.text(s, 'BASIC: ' + tag[0], 46, 118, 16, tag[1], bold=True)




# ---- cut-in theme: blue / violet circuit traces and lightning ---------------------------------
def theme_circuit(r, layer, cut, state, stage):
    t = state['t']
    face = state['face_rect']
    rng = random.Random(int(t * 24) + 7)
    if stage == 'back':
        # Glowing circuit traces running across the band toward the portrait.
        for i in range(14):
            y = 20 + i * (BAND_H - 40) / 13
            x = (t * 900 + i * 173) % (WIDTH + 400) - 200
            col = (118, 206, 255, 150) if i % 2 else (178, 110, 255, 140)
            pts = [(x - 360, y), (x - 160, y), (x - 120, y - 18 if i % 3 else y + 18), (x + 40, y - 18 if i % 3 else y + 18)]
            pg.draw.lines(layer, col, False, pts, 3)
            pg.draw.circle(layer, (230, 240, 255, 220), (int(pts[-1][0]), int(pts[-1][1])), 5)
        cx, cy = face.centerx, face.y + face.height // 2
        for i in range(5):
            a = (cx + rng.uniform(-260, 260), rng.uniform(0, 40))
            b = (cx + rng.uniform(-300, 300), BAND_H - rng.uniform(0, 40))
            bolt(layer, (150, 120, 255, 200) if i % 2 else (110, 200, 255, 200), a, b, rng, 7, 26, 2)
        return
    for i in range(3):                                          # sparks crossing the face edge
        a = (face.x + rng.uniform(0, face.width), face.y + rng.uniform(0, 60))
        b = (a[0] + rng.uniform(-80, 80), a[1] + rng.uniform(40, 120))
        bolt(layer, (190, 150, 255, 230), a, b, rng, 5, 10, 1)


CutInRenderer.register_theme('circuit', theme_circuit)
