"""Junho (V2) rendered from the supplied Junho V2 pack (game1/assets/junho/).

Task 16.  Pack layout (assets/junho/JUNHO_V2_ASSETS_README.md, animation_metadata.json):
    character/..., skills/hydro_cyclone/..., skills/hydro_prison/...   1024x1024 body frames,
        root (512, 928), facing right, held bottle (and the enlarged guard bottle) embedded
    skills/hydro_prison/<layer>/        1088x1536 giant-bottle layers, root (515, 1470)
    props/, vfx/, portraits/, ui/       independent props / effects / portraits
No headwear anywhere in V2; every V1 (green-cap) image was removed from the project.

ONE body scale s = 162/550; the giant bottle uses the pack's 291.6/1416 (Bellows-speaker
height, 1.8 x the fighter).  Draw formula (README): top_left = root - anchor * scale, mirrored
around the root.  Frames are cropped for speed but keep their anchors, so cropping never moves a
drawing; NO per-frame recentering from alpha bounds (the pack forbids it).  World position,
collision and physics never come from images.  Idle and guard hold are single fixed frames.

HYDRO PRISON layers (pack order): 1 giant_bottle_back, 2 the captured opponent - drawn by the
opponent's OWN renderer (any character, no per-character art) into a scratch surface, given a
deterministic underwater struggle (bob / drift / tilt / brief flips / tick jolts) and clipped by
the pack's interior mask, 3 one interior water layer (fill OR current loop OR drain), 4 the
transparent giant_bottle_front, 5 bubbles / turbulence / damage pulses.  The renderer's
``claims_fighter`` / ``draw_claimed`` hook (renderer.py) hands the captured fighter to this
class only while it is held; afterwards it is drawn normally again.
"""
import json
import math
from pathlib import Path
import pygame as pg
from . import frame_cache
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT
from .benoit_visuals import Visuals
from .cutin_render import CutInRenderer, BAND_H
from .combat_rules import GET_UP_SECONDS
from .junho import (Junho, CHARACTER_ID, HydroPrison, HydroCyclone, JUNHO_ATTACKS, BOTTLE_ATTACKS, COMBO_LABELS,
                    CONTACT_FRAME, ENTRANCE_SECONDS, ENTRANCE_TIMES, ENTRANCE_WALK, CYCLONE_SECONDS,
                    CYCLONE_TIMES, CYCLONE_HITS, PRISON_TIMES, HOLD_TIMES, EMPTY_TIMES, TICKS, BOTTLE_SCALE,
                    CAPTURE_HALF_WIDTH, PRISON_NEAR, CYCLONE_VFX_SCALE, BOTTLE_WIDTH_MULT, BOTTLE_SCALE_X)

ROOT = Path(__file__).resolve().parent / 'assets' / 'junho'
SCALE = 162 / 550
BLUE = (110, 200, 255)
C = 'character/'
CY = 'skills/hydro_cyclone/'
HP = 'skills/hydro_prison/'
P = 'props/water_bottle/'
# Task 17 Hydro Prison water (tint only - the pack art is not regenerated): per-channel multiply
# toward a deep cyan-blue and a small blue lift, over a flat translucent deep-blue water body.
WATER_DEEP_MULTIPLY = (46, 128, 236)
WATER_DEEP_ADD = (0, 10, 34)
WATER_BODY = (10, 70, 175, 84)                   # flat deep-blue body under the streaks (alpha 84/255)
BUBBLE_ALPHA, TURBULENCE_ALPHA = 240, 190        # were 220 / 160: readable over the darker water
V = 'vfx/'
BODY = tuple(C + n for n in (
    'idle', 'walk_forward', 'walk_backward', 'jump/startup', 'jump/rising', 'fall', 'landing', 'turn_around',
    'basic_attack_1_horizontal', 'basic_attack_2_head_smash', 'basic_attack_3_uppercut',
    'hydro_guard/deployment', 'hydro_guard/hold', 'hydro_guard/impact', 'hydro_guard/compression',
    'hydro_guard/slosh', 'hydro_guard/release', 'hit_light', 'hit_heavy', 'knockback', 'knockdown', 'grounded',
    'getup', 'victory', 'defeat', 'defeated_idle')) + tuple(CY + n for n in (
    'startup', 'acceleration', 'spinning_loop', 'moving_spin_loop', 'movement_transitions', 'multi_hit',
    'final_strike', 'recovery')) + tuple(HP + n for n in (
    'activation', 'two_hand_slam', 'caster_hold', 'recovery', 'miss/recovery'))
BOTTLE = tuple(HP + n for n in (
    'giant_bottle_back', 'giant_bottle_front', 'bottle_expansion/back', 'bottle_expansion/front',
    'release/shrink_back', 'release/shrink_front', 'miss/empty_back', 'miss/empty_front',
    'interior_water/fill', 'interior_water/current_loop', 'release/drain', 'bubbles', 'turbulence',
    'damage_pulse'))
PROPS = ((P + 'empty_upright', 'floor'), (P + 'dropped_empty', 'floor'))
TRAIL = 2 * SCALE                # the pack's minimal basic-attack effects, kept small but visible
VFX = {
    V + 'basic_attacks/horizontal_trail': TRAIL, V + 'basic_attacks/downward_impact': TRAIL,
    V + 'basic_attacks/uppercut_trail': TRAIL, V + 'basic_attacks/hit_spark': TRAIL,
    # Task 17: the spin art grows with the Cyclone's larger reach (hitbox radius 92 -> 130).
    V + 'hydro_cyclone/startup': SCALE * 1.1 * CYCLONE_VFX_SCALE,
    V + 'hydro_cyclone/water_vortex': SCALE * 1.1 * CYCLONE_VFX_SCALE,
    V + 'hydro_cyclone/rotational_speed_lines': SCALE * 1.2 * CYCLONE_VFX_SCALE, V + 'hydro_cyclone/small_contact': SCALE,
    V + 'hydro_cyclone/medium_contact': SCALE, V + 'hydro_cyclone/final_strike': SCALE * 1.1,
    V + 'hydro_cyclone/recovery_splash': SCALE, V + 'hydro_cyclone/circular_splash': SCALE * 1.1 * CYCLONE_VFX_SCALE,
    V + 'hydro_guard/shield_impact': SCALE * .8, V + 'hydro_guard/water_slosh': SCALE * .36,
    V + 'hydro_guard/compression_recovery': SCALE * .8, V + 'hydro_guard/recovery': SCALE * .8,
    HP + 'ground_impact/shockwave': .30, V + 'hydro_prison/dust_debris': .30,
    V + 'hydro_prison/expansion_energy': .30, V + 'hydro_prison/release_splash': .32,
    HP + 'release/floor_water': .32, HP + 'damage_effects/hit_flash': .30,
    HP + 'damage_effects/final_impact': .32,
}
ATTACK_ANIMATION = {'swing1': C + 'basic_attack_1_horizontal', 'head_smash': C + 'basic_attack_2_head_smash',
                    'uppercut': C + 'basic_attack_3_uppercut', 'punch': C + 'basic_attack_1_horizontal',
                    'kick': C + 'basic_attack_1_horizontal'}
# Guard presentation (protection itself is gameplay and starts on the press):
RAISE_SECONDS = 4 / 30           # deployment 4 frames at the pack's 30 FPS, then the fixed hold
IMPACT_SECONDS = .24             # impact -> compression -> slosh (one frame each), then hold
RELEASE_SECONDS = .20            # release 4 frames at 20 FPS (only when he goes idle)
TURN_SECONDS = .25               # turn_around 4 frames at 16 FPS
WALK_FPS = 10
SPIN_FPS = 16
EXPANSION_TRACK = (40, 100, 150, 185)        # pack: medium forward offsets per expansion frame


def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def load_plan():
    """Every (animation, scale, anchor mode) the renderer needs before a fight (no load in combat)."""
    plan = [(name, SCALE, 'anchor') for name in BODY]
    plan += [(name, BOTTLE_SCALE, 'anchor') for name in BOTTLE]
    plan += [(name, SCALE, mode) for name, mode in PROPS]
    plan += [(name, sc, 'anchor') for name, sc in VFX.items()]
    return plan


def cache_plans():
    """(root, files, sx, sy, crop) for the frame-cache warm-up (game1/frame_cache.py)."""
    meta = load_metadata()['animations']
    seen, out = set(), []
    for name, sc, _ in load_plan():
        if (name, sc) in seen:
            continue
        seen.add((name, sc))
        sx = sc * BOTTLE_WIDTH_MULT if name in BOTTLE else sc
        out.append((ROOT, [f['path'] for f in meta[name]['frames']], sx, sc, True))
    return out


class AnimationLibrary:
    """Frames decoded and scaled once (frame cache), cropped, with per-frame anchors."""

    def __init__(self, metadata):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}

    def anchor_of(self, name, frame, mode):
        if mode != 'anchor' and (frame.get('attachments') or {}).get(mode):
            return frame['attachments'][mode]
        return frame.get('anchor') or self.meta[name]['anchor']

    def load(self, name, scale, mode='anchor'):
        key = name, round(scale, 5), mode
        if key not in self.frames:
            entry = self.meta[name]
            files = [frame['path'] for frame in entry['frames']]
            sx = scale * BOTTLE_WIDTH_MULT if name in BOTTLE else scale
            cropped = frame_cache.scaled_frames(ROOT, files, sx, scale, crop=True)
            out = []
            for frame, (image, (cx, cy)) in zip(entry['frames'], cropped):
                ax, ay = self.anchor_of(name, frame, mode)
                out.append((image, (ax * sx - cx, ay * scale - cy)))
            self.frames[key] = out
        return key

    def count(self, name):
        return len(self.meta[name]['frames'])

    def by_progress(self, name, k):
        n = self.count(name)
        return min(n - 1, max(0, int(max(0.0, min(1.0, k)) * n)))

    def get(self, name, scale, index, facing=1, mode='anchor'):
        key = self.load(name, scale, mode)
        frames = self.frames[key]
        index = max(0, min(len(frames) - 1, index))
        if facing >= 0:
            return frames[index]
        fkey = key, index
        if fkey not in self.flipped:
            image, (ax, ay) = frames[index]
            flipped = pg.transform.flip(image, True, False)
            self.flipped[fkey] = (flipped, (flipped.get_width() - ax, ay))
        return self.flipped[fkey]

    def blit(self, s, name, scale, index, x, y, facing=1, alpha=None, mode='anchor'):
        image, anchor = self.get(name, scale, index, facing, mode)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        rect = s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)            # never None: that drops per-pixel alpha in pygame 2
        return rect


class TrappedOpponent:
    """Reusable presenter: draws ANY fighter, through its own renderer, inside a masked region.

    The fighter is drawn into one scratch surface (allocated once), the region around it is
    copied, given a deterministic struggle transform and clipped with the interior mask.  The
    fighter's gameplay state is never touched.
    """
    SOURCE = (240, 320)              # region copied around the fighter (w, h), feet near the bottom

    def __init__(self):
        self.scratch = None
        self.local = None

    @staticmethod
    def struggle(a, ticks):
        """(dx, dy, degrees, flip) at hold time a: slow bob / drift / tilt + jolts at damage ticks."""
        dx = 6 * math.sin(a * 4.4 + 1.0)
        dy = 5 * math.sin(a * 8.2)
        deg = 7 * math.sin(a * 6.9 + .5)
        for at in ticks:
            k = a - at
            if 0 <= k < .18:                      # a short jolt on each damage tick
                jolt = 1 - k / .18
                dx += 5 * jolt * (1 if int(at * 10) % 2 else -1)
                deg += 9 * jolt
        flip = int(a / .55) % 3 == 2               # a brief turn every third beat (flailing)
        return dx, dy, deg, flip

    def draw(self, s, draw_fn, f, center_x, mask, mask_pos, a, ticks, shift=0.0):
        if self.scratch is None:
            self.scratch = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        if self.local is None or self.local.get_size() != mask.get_size():
            self.local = pg.Surface(mask.get_size(), pg.SRCALPHA)
        self.scratch.fill((0, 0, 0, 0))
        draw_fn(self.scratch)
        w, h = self.SOURCE
        src = pg.Rect(int(f.x - w / 2), int(f.y - h + 40), w, h).clip(self.scratch.get_rect())
        if src.width <= 0 or src.height <= 0:
            return
        piece = self.scratch.subsurface(src)
        dx, dy, deg, flip = self.struggle(a, ticks)
        if flip:
            piece = pg.transform.flip(piece, True, False)
        if abs(deg) > .5:
            piece = pg.transform.rotate(piece, deg)
        cx = src.centerx + (f.x - src.centerx) * (0 if not flip else 2) + shift + dx
        cy = src.centery + dy
        self.local.fill((0, 0, 0, 0))
        self.local.blit(piece, (round(cx - piece.get_width() / 2 - mask_pos[0]),
                                round(cy - piece.get_height() / 2 - mask_pos[1])))
        self.local.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        s.blit(self.local, mask_pos)


class JunhoPackVisuals:
    def __init__(self, ui):
        self.ui = ui
        meta = load_metadata()
        self.lib = AnimationLibrary(meta)
        self.prison_meta = meta.get('hydro_prison', {})
        for name, sc, mode in load_plan():
            self.lib.load(name, sc, mode)
        self.portrait = image_cache.load(ROOT / 'portraits' / 'hud' / 'frame_000.png')
        self.portrait_cache = {}
        self.masks = {}
        self.deep = {}                                   # Task 17 deep-water frames
        self.ko_times = {}
        self.track = {}
        self.contacts = []               # (start, effect, x, y, facing, life) minimal attack effects
        self.guard_fx = []
        self.trapped = TrappedOpponent()
        self.drawn = {}                  # id(f) -> (animation, frame, prop) drawn this frame (tests)
        self.prison_drawn = {}           # cast id -> list of layers drawn this frame (tests)
        self.front_done = None
        self._arena = None
        self.lane = pg.Surface((WIDTH, 40), pg.SRCALPHA)
        # 2026-12-02: build the bottle's interior masks now (during the VS preload); they were
        # read from disk the first time a prison captured someone (~45 ms hitch mid-ultimate).
        for direction in (1, -1):
            try:
                self.interior_mask(direction)
            except (OSError, pg.error):
                pass

    # ---- compatibility --------------------------------------------------------------------------
    @property
    def frames(self):
        return list(self.lib.frames[self.lib.load(C + 'idle', SCALE)])

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.smoothscale(
                crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    # ---- helpers ----------------------------------------------------------------------------------
    def vfx(self, s, name, k, x, y, facing=1, alpha=None, index=None):
        idx = self.lib.by_progress(name, k) if index is None else index
        return self.lib.blit(s, name, VFX[name], idx, x, y, facing, alpha)

    def frame_meta(self, name, index):
        frames = self.lib.meta[name]['frames']
        return frames[max(0, min(len(frames) - 1, index))]

    def grip(self, name, index, x, y, facing):
        """The pack's handle_grip annotation of a body frame in world space, or None."""
        frame = self.frame_meta(name, index)
        p = (frame.get('bottle_attachment') or {}).get('handle_grip')
        if not p:
            return None
        ax, ay = frame.get('anchor') or self.lib.meta[name]['anchor']
        return x + facing * (p[0] - ax) * SCALE, y + (p[1] - ay) * SCALE

    def body(self, s, name, index, x, y, facing, alpha=None, shadow=True):
        if shadow and y >= FLOOR - 2:
            pg.draw.ellipse(s, (10, 12, 10), (int(x) - 44, FLOOR - 8, 88, 16))
        return self.lib.blit(s, name, SCALE, index, x, y, facing, alpha)

    def jug(self, s, view, x, y, facing, mode='floor'):
        self.lib.blit(s, view, SCALE, 0, x, y, facing, None, mode=mode)

    def bottle_layer(self, s, name, index, x, direction, alpha=None):
        return self.lib.blit(s, name, BOTTLE_SCALE, index, x, FLOOR, direction, alpha)

    def deep_water(self, s, name, index, x, direction):
        """Task 17: the interior water layer, deeper and more saturated (cached per frame).

        The pack frame is colour-multiplied toward a dark cyan-blue, nudged further into blue and
        laid over a flat, translucent deep-blue body covering the same water footprint, so the filled bottle reads clearly against
        the pale empty bottle while the trapped opponent stays visible through it.  Built once
        per (layer, frame, facing)."""
        key = (name, index, direction)
        baked = self.deep.get(key)
        if baked is None:
            image, anchor = self.lib.get(name, BOTTLE_SCALE, index, direction)
            tinted = image.copy()
            tinted.fill(WATER_DEEP_MULTIPLY + (255,), special_flags=pg.BLEND_RGBA_MULT)
            tinted.fill(WATER_DEEP_ADD, special_flags=pg.BLEND_RGB_ADD)
            # A uniform deep-blue body of water over the layer's own footprint (its alpha
            # saturated to a flat WATER_BODY alpha), with the tinted streaks / ripples on top.
            body = image.copy()
            body.fill((255, 255, 255, 0), special_flags=pg.BLEND_RGBA_MAX)
            for _ in range(4):                           # a -> a + a(1 - a): ~.23 -> ~.98 inside
                body.blit(body.copy(), (0, 0))
            body.fill(WATER_BODY, special_flags=pg.BLEND_RGBA_MULT)
            body.blit(tinted, (0, 0))
            baked = self.deep[key] = (body, anchor)
        image, anchor = baked
        return s.blit(image, (round(x - anchor[0]), round(FLOOR - anchor[1])))

    @staticmethod
    def prisons(arena):
        return [e for e in getattr(arena, 'ability_objects', ()) if isinstance(e, HydroPrison) and not e.expired
                and e.time < 1e8]

    def clock(self, f, elapsed):
        st = self.track.get(id(f))
        if st is None:
            if len(self.track) > 8:
                self.track.clear()
            st = self.track[id(f)] = {'air': None, 'land': None, 'grounded': f.grounded, 'guard': None,
                                      'guarding': False, 'release': None, 'impact': None, 'stun': 0.0,
                                      'anim': None, 'start': elapsed, 'ko_floor': False, 'attack': None,
                                      'trail': None, 'facing': 1 if f.facing >= 0 else -1, 'turn': None,
                                      'turn_from': 1, 'travel': 0, 'travel_change': None}
        return st

    # ---- entrance (countdown only) ------------------------------------------------------------------
    @staticmethod
    def entrance_time(arena, f):
        if arena is None or not isinstance(f, Junho) or getattr(arena, 'entrance_done', True):
            return None
        t = getattr(arena, 'entrance_time', 0.0)
        return t if 0.0 < t < ENTRANCE_SECONDS else None

    @staticmethod
    def entrance_frame(t):
        if t < ENTRANCE_TIMES['stop']:
            return C + 'walk_forward', int(t * WALK_FPS) % 4
        return C + 'idle', 0

    def draw_entrance(self, s, f, t):
        name, index = self.entrance_frame(t)
        facing = 1 if f.facing >= 0 else -1
        k = min(1.0, t / ENTRANCE_TIMES['stop'])
        x = f.x - facing * ENTRANCE_WALK * (1 - k * (2 - k))
        self.drawn[id(f)] = (name, index, None)
        self.body(s, name, index, x, f.y, facing)

    # ---- state selection -------------------------------------------------------------------------
    def choose(self, f, hp, elapsed, victory=False):
        """(body animation, frame, prop, draw facing) - prop = None or (view, x, y)."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)
        facing = 1 if f.facing >= 0 else -1
        dropped = (P + 'dropped_empty', f.x - facing * 52, FLOOR)

        def prog(name, k, prop=None, face=facing):
            return name, lib.by_progress(name, k), prop, face

        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        guarding = (f.blocking or f.guard_stun > 0) and hp > 0 and not f.reaction and not f.ability and f.grounded
        if guarding and not st['guarding']:
            st['guard'], st['release'], st['impact'] = elapsed, None, None
        elif st['guarding'] and not guarding:
            st['release'] = elapsed if hp > 0 and not f.reaction else None
            if st['release'] is not None:
                self.guard_fx.append(('release', elapsed, f.x + facing * 6, f.y - 95, facing))
        st['guarding'] = guarding
        if f.guard_stun > st['stun'] + 1e-6 and guarding:                 # a blocked hit landed
            st['impact'] = elapsed
            self.guard_fx.append(('impact', elapsed, f.x + facing * 6, f.y - 95, facing))
        st['stun'] = f.guard_stun
        if facing != st['facing']:                                         # turnaround (visual only)
            if f.grounded and not f.reaction and not f.ability and not f.attack and not guarding and hp > 0:
                st['turn'], st['turn_from'] = elapsed, st['facing']
            st['facing'] = facing

        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = elapsed
                st['ko_floor'] = f.reaction in ('fall', 'down', 'getup') or not f.grounded
            since = elapsed - self.ko_times[key]
            if st['ko_floor']:
                return prog(C + 'knockdown', since / .3, dropped) if since < .3 else (C + 'grounded', 0, dropped, facing)
            if since < .45:
                return prog(C + 'defeat', since / .45, dropped)
            return C + 'defeated_idle', 0, dropped, facing
        self.ko_times.pop(key, None)
        st['ko_floor'] = False
        if victory:
            if st['anim'] != 'victory':
                st['anim'], st['start'] = 'victory', elapsed
            name, index, _, _ = prog(C + 'victory', (elapsed - st['start']) / .5)
            jug = None if self.frame_meta(name, index).get('embedded_bottle') else \
                (P + 'empty_upright', f.x + facing * 50, FLOOR)
            return name, index, jug, facing
        st['anim'] = None
        if f.reaction == 'hit':
            name = C + ('hit_heavy' if f.reaction_duration >= .25 else 'hit_light')
            return prog(name, f.reaction_age / max(.05, f.reaction_duration), dropped)
        if f.reaction == 'fall':
            return C + 'knockback', 0, dropped, facing
        if f.reaction == 'down':
            if f.reaction_age < .25:
                return prog(C + 'knockdown', f.reaction_age / .25, dropped)
            return C + 'grounded', 0, dropped, facing
        if f.reaction == 'getup':
            k = f.reaction_age / GET_UP_SECONDS
            name, index, _, face = prog(C + 'getup', k)
            return name, index, (None if index == 3 else dropped), face
        if f.ability == 'cyclone':
            return self.cyclone_frame(f, st, elapsed)
        if guarding:
            if st['impact'] is not None and elapsed - st['impact'] < IMPACT_SECONDS:
                k = (elapsed - st['impact']) / IMPACT_SECONDS
                stage = ('impact', 'compression', 'slosh')[min(2, int(k * 3))]
                return C + 'hydro_guard/' + stage, 0, None, facing
            held = elapsed - st['guard']
            if held < RAISE_SECONDS:
                return prog(C + 'hydro_guard/deployment', held / RAISE_SECONDS)
            return C + 'hydro_guard/hold', 0, None, facing            # one fixed hold frame
        if (st['release'] is not None and elapsed - st['release'] < RELEASE_SECONDS and f.grounded
                and not f.moving and not f.attack and not f.stun):
            return prog(C + 'hydro_guard/release', (elapsed - st['release']) / RELEASE_SECONDS)
        st['release'] = None
        if f.attack:
            name, index = self.attack_frame(f)
            return name, index, None, facing
        if f.stun:
            return C + 'hydro_guard/compression', 0, None, facing
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                return (C + 'jump/startup', 0, None, facing) if air < .07 else (C + 'jump/rising', 0, None, facing)
            return C + 'fall', 0, None, facing
        if st['land'] is not None and elapsed - st['land'] < .14 and not f.moving:
            return prog(C + 'landing', (elapsed - st['land']) / .14)
        if st['turn'] is not None and elapsed - st['turn'] < TURN_SECONDS and not f.moving:
            return prog(C + 'turn_around', (elapsed - st['turn']) / TURN_SECONDS, None, st['turn_from'])
        st['turn'] = None
        if f.moving:
            name = C + ('walk_forward' if f.moving * f.facing > 0 else 'walk_backward')
            return name, int(f.anim_time * WALK_FPS) % 4, None, facing
        return C + 'idle', 0, None, facing                                   # static: no idle bob

    @staticmethod
    def attack_frame(f):
        name = ATTACK_ANIMATION.get(f.attack, C + 'basic_attack_1_horizontal')
        spec = JUNHO_ATTACKS.get(f.attack)
        contact = CONTACT_FRAME.get(f.attack, 3)
        if spec is None or f.attack not in CONTACT_FRAME:
            return name, 0
        t = f.age
        if t < spec.startup:                                            # frames before the contact
            return name, min(contact - 1, int(t / spec.startup * contact))
        if t < spec.startup + spec.active:
            return name, contact                                       # contact frame == active window
        k = (t - spec.startup - spec.active) / max(1e-6, spec.recovery)
        tail = 5 - contact                                             # frames after the contact
        return name, contact + 1 + min(tail - 1, int(k * tail))

    def cyclone_frame(self, f, st, elapsed):
        """(animation, frame, prop, facing): startup -> acceleration -> (moving) spin -> final."""
        t = f.ability_age
        T = CYCLONE_TIMES
        facing = 1 if f.facing >= 0 else -1
        travel = getattr(f, 'cyclone_travel', 0)
        if travel != st['travel']:
            st['travel_change'] = elapsed if travel and st['travel'] and travel != st['travel'] else st['travel_change']
            st['travel'] = travel
        if t < T['acceleration']:
            return CY + 'startup', min(1, int(t / T['acceleration'] * 2)), None, facing
        if t < T['spin']:
            return CY + 'acceleration', min(1, int((t - T['acceleration']) / (T['spin'] - T['acceleration']) * 2)), None, facing
        if t < T['final']:
            for i, at in enumerate(CYCLONE_HITS):                       # a contact pose at each hit
                if at <= t < at + .05:
                    return CY + 'multi_hit', i % 4, None, facing
            if st['travel_change'] is not None and elapsed - st['travel_change'] < .11:
                return CY + 'movement_transitions', 0 if elapsed - st['travel_change'] < .055 else 1, None, travel
            frame = int((t - T['spin']) * SPIN_FPS) % 4
            if travel:
                return CY + 'moving_spin_loop', frame, None, travel    # mirrored by travel direction
            return CY + 'spinning_loop', frame, None, facing
        if t < T['recovery']:
            return CY + 'final_strike', 0, None, facing
        k = (t - T['recovery']) / max(.01, CYCLONE_SECONDS - T['recovery'])
        return CY + 'recovery', min(1, int(k * 2)), None, facing

    # ---- Hydro Prison: Junho's own frames and the bottle state ------------------------------------
    @staticmethod
    def prison_frame(p):
        """Junho's (animation, frame) at prison time t: activation -> ONE slam -> hold -> recovery."""
        t = p.time
        T = PRISON_TIMES
        if t < T['slam']:
            return HP + 'activation', min(3, int(t / T['slam'] * 4))
        if t < T['expand']:
            return HP + 'two_hand_slam', min(3, int((t - T['slam']) / (T['expand'] - T['slam']) * 4))
        if p.captured_at is not None:
            a = t - p.captured_at
            if a >= HOLD_TIMES['recovery']:
                k = (a - HOLD_TIMES['recovery']) / (HOLD_TIMES['end'] - HOLD_TIMES['recovery'])
                return HP + 'recovery', min(2, int(k * 3))
        elif p.missed_at is not None:
            a = t - p.missed_at
            if a >= EMPTY_TIMES['recovery']:
                k = (a - EMPTY_TIMES['recovery']) / (EMPTY_TIMES['end'] - EMPTY_TIMES['recovery'])
                return HP + 'miss/recovery', min(2, int(k * 3))
        return HP + 'caster_hold', 0

    @staticmethod
    def bottle_state(p):
        """(phase, back layer, front layer, frame, root x, water layer or None, water frame)."""
        t = p.time
        T = PRISON_TIMES
        if t < T['expand'] or p.bottle_x is None:
            return None
        d = p.direction
        offset = (p.bottle_x - p.origin) * d
        if t < T['capture'] or (p.captured_at is None and p.missed_at is None):
            k = min(3, int((t - T['expand']) / (T['capture'] - T['expand']) * 4))
            track = EXPANSION_TRACK[k]
            x = p.origin + d * (40 + (offset - 40) * (track - 40) / (EXPANSION_TRACK[-1] - 40))
            return ('expand', HP + 'bottle_expansion/back', HP + 'bottle_expansion/front', k, x, None, 0)
        x = p.bottle_x
        if p.captured_at is not None:
            a = t - p.captured_at
            H = HOLD_TIMES
            if a < H['current']:
                return ('hold', HP + 'giant_bottle_back', HP + 'giant_bottle_front', 0, x,
                        HP + 'interior_water/fill', min(4, int(a / H['current'] * 5)))
            if a < H['drain']:
                return ('hold', HP + 'giant_bottle_back', HP + 'giant_bottle_front', 0, x,
                        HP + 'interior_water/current_loop', int((a - H['current']) * 10) % 4)
            if a < H['shrink']:
                return ('drain', HP + 'giant_bottle_back', HP + 'giant_bottle_front', 0, x,
                        HP + 'release/drain', min(5, int((a - H['drain']) / (H['shrink'] - H['drain']) * 6)))
            if a < H['floor_water']:
                k = min(4, int((a - H['shrink']) / (H['floor_water'] - H['shrink']) * 5))
                return ('shrink', HP + 'release/shrink_back', HP + 'release/shrink_front', k, x, None, 0)
            return ('gone', None, None, 0, x, None, 0)
        a = t - p.missed_at
        E = EMPTY_TIMES
        if a < E['shrink']:
            return ('empty', HP + 'miss/empty_back', HP + 'miss/empty_front', 0, x, None, 0)
        if a < E['recovery']:
            k = min(4, int((a - E['shrink']) / (E['recovery'] - E['shrink']) * 5))
            return ('shrink', HP + 'release/shrink_back', HP + 'release/shrink_front', k, x, None, 0)
        return ('gone', None, None, 0, x, None, 0)

    def interior_mask(self, direction):
        """The pack's interior mask at the bottle scale (mirrored), cropped to its bounds; cached."""
        if direction not in self.masks:
            image = image_cache.load(ROOT / self.prison_meta.get('interior_mask',
                                                                 'skills/hydro_prison/interior_mask/frame_000.png'))
            w, h = image.get_size()
            scaled = pg.transform.smoothscale(image, (round(w * BOTTLE_SCALE_X), round(h * BOTTLE_SCALE)))
            if direction < 0:
                scaled = pg.transform.flip(scaled, True, False)
            box = scaled.get_bounding_rect(min_alpha=8)
            mask = scaled.subsurface(box).copy()
            mask.fill((255, 255, 255, 0), special_flags=pg.BLEND_RGBA_MAX)     # white, keep alpha
            ax, ay = 515 * BOTTLE_SCALE_X, 1470 * BOTTLE_SCALE
            if direction < 0:
                ax = scaled.get_width() - ax
            self.masks[direction] = (mask, (box.x - ax, box.y - ay))
        return self.masks[direction]

    # ---- renderer claim hook: the captured fighter -------------------------------------------------
    def held_prison(self, arena, f):
        for p in self.prisons(arena):
            if p.target_ref is f and p.holding and not p.carry.done and f.alive:
                return p
        return None

    def claims_fighter(self, arena, f):
        return self.held_prison(arena, f) is not None

    def draw_claimed(self, s, arena, f, draw_fn, elapsed):
        """Layers 2-5 for a captured fighter (layer 1, the back wall, is drawn behind everyone)."""
        p = self.held_prison(arena, f)
        if p is None:
            draw_fn(s)
            return
        state = self.bottle_state(p)
        mask, (mx, my) = self.interior_mask(p.direction)
        x = p.bottle_x
        a = p.time - p.captured_at
        shift = 0.0
        if getattr(f, 'body_anchored', False):                         # training dummy stays anchored
            k = min(1.0, a / HOLD_TIMES['pull'])
            shift = (x - f.x) * k * (2 - k)
        self.trapped.draw(s, draw_fn, f, x, mask, (round(x + mx), round(FLOOR + my)), a, TICKS, shift)
        layers = self.prison_drawn.setdefault(p.cast_id, [])
        layers.append('opponent')
        self.draw_front(s, p, state, elapsed, layers)
        self.front_done = (p.cast_id, elapsed)

    def draw_front(self, s, p, state, elapsed, layers):
        """Layers 3-5: one water layer, the transparent front wall, bubbles / pulses."""
        if state is None or state[2] is None:
            return
        phase, back, front, k, x, water, wk = state
        d = p.direction
        if water is not None:
            self.deep_water(s, water, wk, x, d)          # Task 17: darker, saturated water
            layers.append('water')
        self.bottle_layer(s, front, k, x, d)
        layers.append('front')
        if p.captured_at is not None and phase == 'hold':
            a = p.time - p.captured_at
            self.bottle_layer(s, HP + 'bubbles', int(a * 12) % 4, x, d, BUBBLE_ALPHA)
            if a >= HOLD_TIMES['current']:
                self.bottle_layer(s, HP + 'turbulence', int(a * 12) % 4, x, d, TURBULENCE_ALPHA)
            for at in TICKS:
                if 0 <= a - at < .25:
                    self.bottle_layer(s, HP + 'damage_pulse', min(3, int((a - at) / .25 * 4)), x, d, 200)
            layers.append('bubbles')

    # ---- drawing ------------------------------------------------------------------------------------
    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        arena = self._arena
        if arena is not None and f in arena.fighters:
            t = self.entrance_time(arena, f)
            if t is not None and hp > 0:
                self.draw_entrance(s, f, t)
                return
            if f.ability == 'prison' and hp > 0:
                for p in self.prisons(arena):
                    if p.caster is f:
                        name, index = self.prison_frame(p)
                        self.drawn[id(f)] = (name, index, None)
                        self.body(s, name, index, f.x, f.y, p.direction)
                        return
        name, index, prop, face = self.choose(f, hp, elapsed, victory)
        self.drawn[id(f)] = (name, index, prop)
        facing = 1 if f.facing >= 0 else -1
        if prop is not None:
            self.jug(s, prop[0], prop[1], prop[2], facing)
        if f.ability == 'cyclone' and hp > 0:
            self.cyclone_back(s, f)
        self.body(s, name, index, f.x, f.y, face)
        if hp > 0:
            self.attack_fx(s, f, name, index, elapsed, facing)
            if f.ability == 'cyclone':
                self.cyclone_front(s, f, facing)

    def attack_fx(self, s, f, name, index, elapsed, facing):
        """Minimal basic-attack effects: small trails on the swing frames, a spark on a hit."""
        if f.attack not in BOTTLE_ATTACKS:
            return
        st = self.track[id(f)]
        contact = CONTACT_FRAME[f.attack]
        if f.attack == 'swing1' and index in (2, 3):
            p = self.grip(name, index, f.x, f.y, facing)
            if p is not None:
                self.vfx(s, V + 'basic_attacks/horizontal_trail', 0, p[0], p[1], facing, 200, index=min(3, index - 1))
        if f.attack == 'uppercut' and index in (1, 2, 3):
            p = self.grip(name, index, f.x, f.y, facing)
            if p is not None:
                self.vfx(s, V + 'basic_attacks/uppercut_trail', 0, p[0], p[1], facing, 220, index=index)
        if getattr(f, 'last_result', None) == 'hit' and st['attack'] != f.attack_id:
            st['attack'] = f.attack_id                                # once per CONFIRMED hit
            p = self.grip(name, contact, f.x, f.y, facing) or (f.x + facing * 60, f.y - 100)
            self.contacts.append((elapsed, V + 'basic_attacks/hit_spark', p[0], p[1], facing, .17))
            if f.attack == 'head_smash':                              # small downward impact
                self.contacts.append((elapsed, V + 'basic_attacks/downward_impact', p[0], p[1] + 8, facing, .17))

    def cyclone_back(self, s, f):
        t = f.ability_age
        T = CYCLONE_TIMES
        d = 1 if f.facing >= 0 else -1
        cy = f.y - 260 * SCALE
        if t < T['spin']:
            self.vfx(s, V + 'hydro_cyclone/startup', t / T['spin'], f.x, cy, d, 200)
        elif t < T['final']:
            self.vfx(s, V + 'hydro_cyclone/water_vortex', 0, f.x, cy, d, 170, index=int(t * 18) % 4)

    def cyclone_front(self, s, f, facing):
        t = f.ability_age
        T = CYCLONE_TIMES
        if T['spin'] <= t < T['final']:
            self.vfx(s, V + 'hydro_cyclone/rotational_speed_lines', 0, f.x, f.y - 300 * SCALE, facing, 120,
                     index=int(t * 20) % 4)
        elif t >= T['recovery']:
            k = (t - T['recovery']) / max(.01, CYCLONE_SECONDS - T['recovery'])
            self.vfx(s, V + 'hydro_cyclone/recovery_splash', k, f.x + facing * 20, FLOOR, facing, 200)
        elif T['final'] <= t < T['final'] + .1:
            self.vfx(s, V + 'hydro_cyclone/circular_splash', (t - T['final']) / .1, f.x, FLOOR, facing, 210)

    # ---- renderer interface ----------------------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: the capture-zone floor marker, then the bottle's back wall."""
        self._arena = arena
        self.prison_drawn = {}
        for p in self.prisons(arena):
            layers = self.prison_drawn.setdefault(p.cast_id, [])
            if p.time < PRISON_TIMES['capture']:
                self.draw_zone(s, p, arena)
                layers.append('zone')
            state = self.bottle_state(p)
            if state is not None and state[1] is not None:
                phase, back, front, k, x, water, wk = state
                self.bottle_layer(s, back, k, x, p.direction)
                layers.append('back')

    def draw_zone(self, s, p, arena):
        """Dodge warning: the capture footprint on the floor, where the bottle will stand."""
        x = p.preview_x(arena)
        k = min(1.0, p.time / PRISON_TIMES['capture'])
        w = 2 * CAPTURE_HALF_WIDTH
        self.lane.fill((0, 0, 0, 0))
        pg.draw.ellipse(self.lane, (110, 200, 255, int(50 + 80 * k)), (0, 8, w, 24))
        pg.draw.ellipse(self.lane, (200, 240, 255, int(90 + 120 * k)), (0, 8, w, 24), 2)
        s.blit(self.lane, (round(x - w / 2), FLOOR - 20), (0, 0, w, 40))

    def draw_foreground(self, s, arena, elapsed):
        """The front wall (and any water) when no captured fighter was drawn this frame."""
        for p in self.prisons(arena):
            if self.front_done == (p.cast_id, elapsed):
                continue
            state = self.bottle_state(p)
            self.draw_front(s, p, state, elapsed, self.prison_drawn.setdefault(p.cast_id, []))

    def draw_effects(self, s, arena, elapsed):
        self._arena = arena
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.character_id != CHARACTER_ID:
                continue
            k = min(.999, event.age / max(.01, event.life))
            if event.kind == 'cyclone_hit':
                self.vfx(s, V + 'hydro_cyclone/small_contact', k, event.x, event.y + 40, event.direction, 220)
            elif event.kind == 'cyclone_final':
                self.vfx(s, V + 'hydro_cyclone/final_strike', k, event.x, event.y + 40, event.direction)
                if k < .6:
                    self.vfx(s, V + 'hydro_cyclone/medium_contact', k / .6, event.x, event.y + 40, event.direction)
            elif event.kind == 'prison_slam':
                self.vfx(s, HP + 'ground_impact/shockwave', k, event.x, FLOOR - 30, event.direction)
                if k > .2:
                    self.vfx(s, V + 'hydro_prison/dust_debris', (k - .2) / .8, event.x, FLOOR - 25, event.direction, 200)
            elif event.kind == 'prison_tick':
                self.vfx(s, HP + 'damage_effects/hit_flash', k, event.x, event.y, event.direction)
            elif event.kind == 'prison_release':
                self.vfx(s, V + 'hydro_prison/release_splash', k, event.x, FLOOR - 70, event.direction)
                if k > .45:
                    self.vfx(s, HP + 'release/floor_water', (k - .45) / .55, event.x, FLOOR - 30, event.direction)
        for p in self.prisons(arena):                                  # expansion burst at the base
            if PRISON_TIMES['expand'] <= p.time < PRISON_TIMES['capture'] and p.bottle_x is not None:
                k = (p.time - PRISON_TIMES['expand']) / (PRISON_TIMES['capture'] - PRISON_TIMES['expand'])
                self.vfx(s, V + 'hydro_prison/expansion_energy', k, p.bottle_x, FLOOR - 40, p.direction, 190)
        self.contacts = [c for c in self.contacts if elapsed - c[0] < c[5]]
        for t0, name, x, y, d, life in self.contacts:
            if elapsed >= t0:
                self.vfx(s, name, (elapsed - t0) / life, x, y, d)
        self.guard_fx = [g for g in self.guard_fx if elapsed - g[1] < IMPACT_SECONDS + .12]
        for kind, t0, x, y, d in self.guard_fx:
            a = elapsed - t0
            if kind == 'release':
                if a < RELEASE_SECONDS:
                    self.vfx(s, V + 'hydro_guard/recovery', a / RELEASE_SECONDS, x, y, d, 180)
            elif a < IMPACT_SECONDS:
                self.vfx(s, V + 'hydro_guard/shield_impact', a / IMPACT_SECONDS, x + d * 22, y, d)
                self.vfx(s, V + 'hydro_guard/water_slosh', a / IMPACT_SECONDS, x, y + 10, d, 200)
            else:
                self.vfx(s, V + 'hydro_guard/compression_recovery', (a - IMPACT_SECONDS) / .12, x, y, d, 200)

    def draw_sequence(self, s, arena, elapsed):
        return                                           # Hydro Prison uses the shared cut-in

    # ---- HUD -----------------------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        return

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Junho):
            if f.attack in COMBO_LABELS:
                self.ui.text(s, COMBO_LABELS[f.attack], 46, 118, 16, BLUE, bold=True)
            elif f.ability == 'cyclone':
                self.ui.text(s, 'HYDRO CYCLONE', 46, 118, 16, BLUE, bold=True)
            elif f.ability == 'prison':
                self.ui.text(s, 'HYDRO PRISON', 46, 118, 16, BLUE, bold=True)


# ---- cut-in theme: water streaks and bubbles ---------------------------------------------------
def theme_hydro(r, layer, cut, state, stage):
    t = state['t']
    face = state['face_rect']
    if stage == 'back':
        for i in range(14):
            y = 8 + i * (BAND_H - 16) / 13
            x = (t * 1300 + i * 173) % (WIDTH + 400) - 200
            pg.draw.line(layer, (90, 190, 255, 160), (x, y), (x - 260, y), 3)
        for i in range(10):
            bx = (i * 131 + t * 90) % WIDTH
            by = BAND_H - ((t * 160 + i * 37) % BAND_H)
            pg.draw.circle(layer, (200, 240, 255, 170), (int(bx), int(by)), 3 + i % 4, 1)
        return
    for i in range(4):
        bx = face.x + (i * 47 + t * 60) % max(1, face.width)
        by = face.bottom - ((t * 120 + i * 29) % max(1, face.height))
        pg.draw.circle(layer, (210, 245, 255, 200), (int(bx), int(by)), 4, 1)


CutInRenderer.register_theme('hydro', theme_hydro)
