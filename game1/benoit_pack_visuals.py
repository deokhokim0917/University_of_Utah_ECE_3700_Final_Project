"""Professor Benoit rendered from the supplied named animation pack (game1/assets/benoit/).

Task 14.  Layout (assets/benoit/BENOIT_ASSETS_README.txt, animation_metadata.json):
    character/<anim>/frame_NNN.png   1024x832, ground anchor (448, 768), faces right
    bicycle/shield_*                 the SAME canvas/root as the body: drawn at the body's anchor
    bicycle/skill_*                  1024x640, ground anchor (512, 576), 8-frame rolling loop
    satellite/<stage>                one satellite design, anchor = the downward laser emitter
    vfx/...                          impacts, headlight, dust, three Triple-Orbital-Strike folders
    portraits/ultimate_cut_in        used by the shared cut-in (roster CinematicProfile.portrait)
ONE world scale s = 162/550 for every body, shield-bicycle and rolling-bicycle frame.

ANTI-JITTER (same rules as Habtamu / Fatemeh / Bhutta):
  * World position, collision and physics never come from images; frames are cropped to their
    visible pixels but keep their own anchors, so cropping never moves a drawing.
  * stabilization.json (game1/tools/build_stabilization.py benoit) pins the rear heel of planted
    poses and the torso of moving / airborne ones.  The pack is already well registered (idle and
    punches drift < 1 px raw); the kick's rear foot moved ~7 px and is now pinned.
  * The shield bicycle and the gripping-hand patch use EXACTLY the body frame's transform
    (same anchor, same stabilisation, same mirror), and the guard is held on the pack's single
    hold frame: the bicycle cannot oscillate, drift or change scale while DOWN is held.
Nothing here changes gameplay state.
"""
import json
import math
from pathlib import Path
import pygame as pg
from . import frame_cache
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT, BODY_W
from .benoit_visuals import Visuals
from .benoit_cycling_visuals import CyclingVisuals
from .combat_rules import GET_UP_SECONDS
from .stabilization import FrameStabilizer
from .benoit import (Benoit, BENOIT_ATTACKS, Bicycle, TripleOrbitalStrike, BICYCLE_SUMMON_SECONDS,
                     BICYCLE_WHEEL_RADIUS, ORBITAL_INTRO, ORBITAL_SECONDS, BEAM_ACTIVE, STRIKE_RECOVERY,
                     STRIKE_3_CHARGE, FINISHER_AFTERMATH, SATELLITE_EXIT, STRIKE_WIDTHS, STRIKE_NAMES,
                     LASER_TOP, BICYCLE_SKILL_SECONDS)

ROOT = Path(__file__).resolve().parent / 'assets' / 'benoit'
SCALE = 162 / 550
CYAN = (88, 233, 244)
CREAM = (245, 253, 234)
ORANGE = (255, 138, 24)
AMBER = (255, 196, 70)
BODY = ('idle', 'walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing',
        'attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick', 'bicycle_shield_raise',
        'bicycle_shield_hold', 'bicycle_shield_impact', 'bicycle_shield_release', 'bicycle_skill_summon',
        'ultimate_activation', 'special_orbital_targeting', 'special_recovery', 'hit_light', 'hit_heavy',
        'knockback', 'knockdown', 'grounded', 'getup', 'victory', 'defeat')
BIKE = ('shield_raise', 'shield_hold', 'shield_impact', 'shield_release', 'skill_rolling', 'skill_spawn',
        'skill_collision')
SATELLITE = ('appearance', 'idle_orbit', 'target_acquisition', 'charging', 'firing', 'recharging',
             'final_discharge', 'disappearance')
T = 'vfx/triple_orbital_strike/'
S1, S2, S3 = T + 'strike_1_current_position/', T + 'strike_2_predictive/', T + 'strike_3_finisher/'
SAT_SCALE = .26
SAT_Y = LASER_TOP - 4                      # emitter aperture just above the beam column's top


def _beam_scale(width, peak):
    """(sx, sy): beam top at LASER_TOP, ground contact on the floor, glow ~25 % wider than the hitbox."""
    return width * 1.25 / peak, (FLOOR - LASER_TOP) / (864 - 236.5)


# name -> (sx, sy).  Warning rings are scaled so their final frame is EXACTLY the damaging width.
VFX = {
    'vfx/melee_impact': (.26, .26), 'vfx/bicycle_shield_impact': (.30, .30),
    'vfx/bicycle_headlight': (SCALE, SCALE), 'vfx/bicycle_rolling_dust': (SCALE * 1.1, SCALE * 1.1),
    'vfx/bicycle_collision': (.40, .40),
    T + 'shared/satellite_activation': (.42, .42), T + 'shared/targeting_interface': (.40, .40),
    S1 + 'targeting_reticle': (.30, .30), S1 + 'ground_warning': (STRIKE_WIDTHS[0] / 425,) * 2,
    S1 + 'laser_beam': _beam_scale(STRIKE_WIDTHS[0], 187), S1 + 'ground_impact': (.30, .30),
    S1 + 'dissipation': (.30, .30),
    # Strike II is an AUTO-LOCK on the opponent's current position (no prediction): it reuses the
    # Strike I acquisition reticle + ground ring (at its own width) and only the LAST frame of the
    # pack's double reticle (the lock corners, no direction chevrons).  Its own beam, impact and
    # dissipation are used as delivered.
    S1 + 'ground_warning@2': (STRIKE_WIDTHS[1] / 425,) * 2,
    S2 + 'predicted_target': (.30, .30), S2 + 'laser_beam': _beam_scale(STRIKE_WIDTHS[1], 305),
    S2 + 'ground_impact': (.32, .32), S2 + 'dissipation': (.32, .32),
    S3 + 'maximum_charge': (.34, .34), S3 + 'wide_area_warning': (STRIKE_WIDTHS[2] / 504,) * 2,
    S3 + 'giant_laser_beam': (STRIKE_WIDTHS[2] * 1.15 / 540, (FLOOR - LASER_TOP) / (864 - 236.5)),
    S3 + 'ground_impact': (.56, .56), S3 + 'shockwave': (2.2 * STRIKE_WIDTHS[2] / 556,) * 2,
    S3 + 'smoke_debris': (.56, .56), S3 + 'dissipation': (.56, .56),
}
ATTACK_ANIMATION = {'lpunch': 'attack_1_left_punch', 'punch': 'attack_1_left_punch',
                    'rpunch': 'attack_2_right_punch', 'kick_single': 'attack_3_kick',
                    'kick_finisher': 'attack_3_kick', 'kick': 'attack_3_kick'}
# Guard presentation (protection itself is gameplay and starts on the press):
RAISE_FRAMES = (1, 2, 3)        # frame 0 is a bare reach with the bike on the floor: skipped
RAISE_SECONDS = .12
IMPACT_SECONDS = .28
RELEASE_SECONDS = .30
IDLE_FPS = 5                    # the pack's 4 breathing frames, calm
WHEEL_STEP = 2 * math.pi * BICYCLE_WHEEL_RADIUS / 8      # travel per rolling phase (45 degrees)


def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def load_plan(meta):
    """Every (animation, sx, sy) the renderer needs before a fight (no load during combat)."""
    plan = [('character/' + n, SCALE, SCALE) for n in BODY]
    plan += [('bicycle/' + n, SCALE, SCALE) for n in BIKE]
    plan += [('satellite/' + n, SAT_SCALE, SAT_SCALE) for n in SATELLITE]
    plan += [(name.split('@')[0], sx, sy) for name, (sx, sy) in VFX.items()]
    return plan


def cache_plans():
    """(root, files, sx, sy, crop) for the frame-cache warm-up (game1/frame_cache.py)."""
    meta = load_metadata()['animations']
    return [(ROOT, [f['file'] for f in meta[name]['frames']], sx, sy, True) for name, sx, sy in load_plan(meta)]


class AnimationLibrary:
    """Frames decoded and scaled once (cached), cropped with per-frame anchors."""

    def __init__(self, metadata):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}

    def load(self, name, sx, sy=None):
        sy = sx if sy is None else sy
        key = name, round(sx, 5), round(sy, 5)
        if key not in self.frames:
            entry = self.meta[name]
            ax, ay = entry['ground_anchor']
            files = [frame['file'] for frame in entry['frames']]
            self.frames[key] = [(image, (ax * sx - cx, ay * sy - cy))
                                for image, (cx, cy) in frame_cache.scaled_frames(ROOT, files, sx, sy, crop=True)]
        return key

    def count(self, name):
        return self.meta[name]['frame_count']

    def by_progress(self, name, k):
        n = self.count(name)
        return min(n - 1, max(0, int(max(0.0, min(1.0, k)) * n)))

    def get(self, name, sx, sy, index, facing=1):
        key = self.load(name, sx, sy)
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

    def blit(self, s, name, sx, sy, index, x, y, facing=1, alpha=None):
        image, anchor = self.get(name, sx, sy, index, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        rect = s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)            # never None: that drops per-pixel alpha in pygame 2
        return rect


class BenoitVisuals:
    def __init__(self, ui):
        self.ui = ui
        meta = load_metadata()
        self.lib = AnimationLibrary(meta)
        self.shield_table = meta['shield_attachments']
        self.stab = FrameStabilizer(ROOT)
        for name, sx, sy in load_plan(meta['animations']):
            self.lib.load(name, sx, sy)
        self.portrait = image_cache.load(Path(__file__).resolve().parent / 'assets' / 'portraits' / 'vs' / 'professor_benoit.png')
        self.portrait_cache = {}
        self.ko_times = {}
        self.track = {}
        self.contacts = []               # pack melee impacts at confirmed Benoit hits
        self.shield_hits = []            # bicycle-shield impact sparks
        self.bike_hits = {}              # id(bike) -> elapsed of its (one) collision
        self.hand_masks = {}
        self.tint = pg.Surface((WIDTH, HEIGHT))
        self.column = pg.Surface((max(STRIKE_WIDTHS), FLOOR - LASER_TOP), pg.SRCALPHA)
        self.drawn = {}                  # id(f) -> (animation, frame, shield) drawn this frame (tests)
        self._arena = None
        self.cycling = CyclingVisuals()

    # ---- compatibility --------------------------------------------------------------------
    @property
    def frames(self):
        return list(self.lib.frames[self.lib.load('character/idle', SCALE)])

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.smoothscale(
                crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    # ---- helpers ------------------------------------------------------------------------------
    def vfx(self, s, name, k, x, y, facing=1, alpha=None, index=None, scale_key=None):
        sx, sy = VFX[scale_key or name]
        idx = self.lib.by_progress(name, k) if index is None else index
        return self.lib.blit(s, name, sx, sy, idx, x, y, facing, alpha)

    def dx(self, name, index):
        return self.stab.dx(name, index) * SCALE

    def point(self, name, index, point, x, y, facing):
        """A source point of a body-canvas frame in world space (stabilised, mirrored)."""
        ax, ay = self.lib.meta[name]['ground_anchor']
        return (x + facing * ((point[0] - ax) * SCALE + self.dx(name, index)), y + (point[1] - ay) * SCALE)

    def clock(self, f, elapsed):
        st = self.track.get(id(f))
        if st is None:
            if len(self.track) > 8:
                self.track.clear()
            st = self.track[id(f)] = {'air': None, 'land': None, 'grounded': f.grounded, 'guard': None,
                                      'guarding': False, 'release': None, 'impact': None, 'stun': 0.0,
                                      'anim': None, 'start': elapsed, 'ko_floor': False, 'attack': None}
        return st

    # ---- state selection -------------------------------------------------------------------------
    def choose(self, f, hp, elapsed, victory=False):
        """(body animation, frame, shield) where shield = None or (phase, attachment index)."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)

        def prog(name, k):
            return 'character/' + name, lib.by_progress('character/' + name, k), None

        def loop(name, t, fps):
            return 'character/' + name, int(max(0.0, t) * fps) % lib.count('character/' + name), None

        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        guarding = (f.blocking or f.guard_stun > 0) and hp > 0 and not f.reaction and not f.ability and f.grounded
        if guarding and not st['guarding']:
            st['guard'], st['release'] = elapsed, None
        elif st['guarding'] and not guarding:
            st['release'] = elapsed if hp > 0 and not f.reaction else None
        st['guarding'] = guarding
        if f.guard_stun > st['stun'] + 1e-6 and guarding:                 # a blocked hit landed
            st['impact'] = elapsed
            self.shield_hits.append((elapsed, f.x + f.facing * 58, f.y - 92, f.facing))
        st['stun'] = f.guard_stun

        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = elapsed
                st['ko_floor'] = f.reaction in ('fall', 'down', 'getup') or not f.grounded
            start = self.ko_times[key]
            if st['ko_floor']:
                return prog('knockdown', (elapsed - start) / .35) if elapsed - start < .35 else loop('grounded', elapsed, 4)
            return prog('defeat', (elapsed - start) / .4)
        self.ko_times.pop(key, None)
        st['ko_floor'] = False
        if victory:
            if st['anim'] != 'victory':
                st['anim'], st['start'] = 'victory', elapsed
            return prog('victory', (elapsed - st['start']) / .35)
        st['anim'] = None
        if f.reaction == 'hit':
            return prog('hit_heavy' if f.reaction_duration >= .3 else 'hit_light', f.reaction_age / max(.05, f.reaction_duration))
        if f.reaction == 'fall':
            return prog('knockback', f.reaction_age / .45)
        if f.reaction == 'down':
            return prog('knockdown', f.reaction_age / .35) if f.reaction_age < .35 else loop('grounded', f.reaction_age, 4)
        if f.reaction == 'getup':
            return prog('getup', f.reaction_age / GET_UP_SECONDS)
        if f.ability == 'orbital':
            t = f.ability_age
            if t < ORBITAL_INTRO:
                return prog('ultimate_activation', t / ORBITAL_INTRO)
            if t > ORBITAL_SECONDS - .33:
                return prog('special_recovery', (t - (ORBITAL_SECONDS - .33)) / .33)
            return prog('special_orbital_targeting', (t - ORBITAL_INTRO) / .33)    # then holds the command pose
        if f.ability == 'bicycle':
            return prog('bicycle_skill_summon', f.ability_age / .33)
        if guarding:
            if st['impact'] is not None and elapsed - st['impact'] < IMPACT_SECONDS:
                i = lib.by_progress('character/bicycle_shield_impact', (elapsed - st['impact']) / IMPACT_SECONDS)
                return 'character/bicycle_shield_impact', i, ('impact', i)
            held = elapsed - st['guard']
            if held < RAISE_SECONDS:
                i = RAISE_FRAMES[min(len(RAISE_FRAMES) - 1, int(held / RAISE_SECONDS * len(RAISE_FRAMES)))]
                return 'character/bicycle_shield_raise', i, ('raise', i)
            return 'character/bicycle_shield_hold', 0, ('hold', 0)
        if (st['release'] is not None and elapsed - st['release'] < RELEASE_SECONDS and f.grounded
                and not f.moving and not f.attack and not f.stun):
            i = lib.by_progress('character/bicycle_shield_release', (elapsed - st['release']) / RELEASE_SECONDS)
            return 'character/bicycle_shield_release', i, ('release', i)
        st['release'] = None
        if f.stun:
            return 'character/hit_light', 0, None
        if f.attack:
            return self.attack_frame(f)
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                if air < .08:
                    return 'character/jump_start', min(3, 1 + int(air / .04)), None
                return 'character/jump_rise', min(3, int((air - .08) / .1)), None
            return 'character/fall', min(3, int(max(0.0, f.vy) / 250)), None
        if st['land'] is not None and elapsed - st['land'] < .2 and not f.moving:
            return prog('landing', (elapsed - st['land']) / .2)
        if f.moving:
            return loop('walk_forward' if f.moving * f.facing > 0 else 'walk_backward', f.anim_time, 8)
        return loop('idle', f.anim_time, IDLE_FPS)

    def attack_frame(self, f):
        name = 'character/' + ATTACK_ANIMATION.get(f.attack, 'attack_1_left_punch')
        spec = BENOIT_ATTACKS.get(f.attack)
        if spec is None:
            return name, 0, None
        t = f.age
        if t < spec.startup:
            return name, 0 if t < spec.startup * .4 else 1, None
        if t < spec.startup + spec.active:
            return name, 2, None                                   # contact frame == active window
        k = (t - spec.startup - spec.active) / max(1e-6, spec.recovery)
        return name, 3 if k < .5 else 4, None

    # ---- drawing -------------------------------------------------------------------------------
    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        if f.ability == 'bicycle' and f.ride is not None:
            self.cycling.draw(s, f)
            self.drawn[id(f)] = ('bicycle_riding', int(f.ride.distance/28)%4, None)
            return
        name, index, shield = self.choose(f, hp, elapsed, victory)
        self.drawn[id(f)] = (name, index, shield)
        pg.draw.ellipse(s, (10, 16, 24), (int(f.x) - 46, FLOOR - 8, 92, 17))
        facing = 1 if f.facing >= 0 else -1
        bx = f.x + facing * self.dx(name, index)
        self.lib.blit(s, name, SCALE, SCALE, index, bx, f.y, facing)
        if shield is not None:
            self.draw_shield(s, f, name, index, shield, facing)
        self.note_contact(f, elapsed)

    def draw_shield(self, s, f, name, index, shield, facing):
        """Body, then the paired bicycle frame (same root, same stabilisation, same mirror), then
        the gripping hand re-drawn from the SAME body frame so the fingers wrap the orange tube."""
        phase, i = shield
        records = self.shield_table[phase]
        rec = records[max(0, min(len(records) - 1, i))]
        bx = f.x + facing * self.dx(name, index)
        self.lib.blit(s, rec['bicycle_animation'], SCALE, SCALE, rec['bicycle_frame'], bx, f.y, facing)
        if rec.get('attached'):
            self.hand_patch(s, f, name, index, rec, facing)

    def hand_patch(self, s, f, name, index, rec, facing):
        image, anchor = self.lib.get(name, SCALE, SCALE, index, facing)
        hx, hy = self.point(name, index, rec['hand_point'], f.x, f.y, facing)
        r = max(4, round(rec.get('hand_redraw_radius', 22) * SCALE))
        left = round(f.x + facing * self.dx(name, index) - anchor[0])
        top = round(f.y - anchor[1])
        mask = self.hand_masks.get(r)
        if mask is None:
            mask = pg.Surface((2 * r, 2 * r), pg.SRCALPHA)
            pg.draw.circle(mask, (255, 255, 255, 255), (r, r), r)
            self.hand_masks[r] = mask
        patch = pg.Surface((2 * r, 2 * r), pg.SRCALPHA)
        patch.blit(image, (left - round(hx - r), top - round(hy - r)))
        patch.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MIN)
        s.blit(patch, (round(hx - r), round(hy - r)))

    def note_contact(self, f, elapsed):
        """One pack melee impact per CONFIRMED Benoit hit (never on a miss or a block)."""
        if not isinstance(f, Benoit) or not f.attack or getattr(f, 'last_result', None) != 'hit':
            return
        st = self.track[id(f)]
        if st['attack'] == f.attack_id:
            return
        st['attack'] = f.attack_id
        spec = BENOIT_ATTACKS.get(f.attack)
        reach = spec.reach if spec else 70
        self.contacts.append((elapsed, f.x + f.facing * (BODY_W / 2 + reach * .55), f.y - (78 if 'kick' in f.attack else 100),
                              f.facing))

    # Night-sky darkening behind the fighters for the whole TRIPLE ORBITAL STRIKE (2026-11-28: was a
    # light 70-90 tint only at the start and around the third beam).  Fighters, satellites and beams
    # are drawn on top, so they stand out.  Presentation only.
    ORBITAL_DARK = 165              # held through the cast
    ORBITAL_DARK_PEAK = 205         # third-beam charge and fire
    ORBITAL_DARK_FADE = .25         # fade in at the start / out at the end (s)

    def orbital_darkness(self, o):
        t = o.age
        s3 = o.strikes[2]
        if s3.lock_time - STRIKE_3_CHARGE <= t < s3.fire_time + BEAM_ACTIVE:
            dark = self.ORBITAL_DARK_PEAK
        else:
            dark = self.ORBITAL_DARK
        dark *= min(1.0, t / self.ORBITAL_DARK_FADE)
        dark *= max(0.0, min(1.0, (ORBITAL_SECONDS - t) / self.ORBITAL_DARK_FADE))
        return int(dark)

    # ---- renderer interface ----------------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena
        for o in getattr(arena, 'orbitals', ()):
            if not isinstance(o, TripleOrbitalStrike):
                continue
            dark = self.orbital_darkness(o)
            if dark:
                self.tint.fill((5, 10, 32))
                self.tint.set_alpha(dark)
                s.blit(self.tint, (0, 0))
                self.tint.set_alpha(255)

    def draw_companions(self, s, arena, elapsed):
        pass

    def draw_effects(self, s, arena, elapsed):
        self._arena = arena
        for bike in getattr(arena, 'bicycles', ()):
            if isinstance(bike, Bicycle):
                self.draw_bicycle(s, bike, elapsed)
        for o in getattr(arena, 'orbitals', ()):
            if isinstance(o, TripleOrbitalStrike):
                self.draw_orbital(s, o)
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.kind == 'cycling_skid' and event.character_id == 'professor_benoit':
                self.cycling.skid_residue(s,event)
            if event.kind == 'bike_hit' and event.character_id == 'professor_benoit':
                self.vfx(s, 'vfx/bicycle_collision', event.progress, event.x, event.y + 10, event.direction)
        self.contacts = [c for c in self.contacts if elapsed - c[0] < .22]
        for t0, x, y, d in self.contacts:
            self.vfx(s, 'vfx/melee_impact', (elapsed - t0) / .22, x, y, d)
        self.shield_hits = [h for h in self.shield_hits if elapsed - h[0] < .25]
        for t0, x, y, d in self.shield_hits:
            self.vfx(s, 'vfx/bicycle_shield_impact', (elapsed - t0) / .25, x, y, d)

    # ---- rolling bicycle --------------------------------------------------------------------------
    def draw_bicycle(self, s, bike, elapsed):
        d = 1 if bike.direction >= 0 else -1
        x, y = bike.x, FLOOR
        if not bike.active and not bike.consumed:                  # short materialisation
            k = bike.age / BICYCLE_SUMMON_SECONDS
            self.lib.blit(s, 'bicycle/skill_spawn', SCALE, SCALE, self.lib.by_progress('bicycle/skill_spawn', k), x, y, d)
            return
        hit_at = self.bike_hits.get(id(bike))
        if bike.hit_fighter and hit_at is None:
            hit_at = self.bike_hits[id(bike)] = elapsed
            if len(self.bike_hits) > 16:
                self.bike_hits = {id(bike): elapsed}
        # Wheel/crank phase from the distance actually travelled (45 degrees per phase).
        phase = int(bike.distance / WHEEL_STEP) % 8
        name = 'bicycle/skill_rolling'
        if hit_at is not None and elapsed - hit_at < .22:          # keeps rolling through the hit
            name, phase = 'bicycle/skill_collision', phase % 4
        dust_k = (bike.distance / 140) % 1
        self.vfx(s, 'vfx/bicycle_rolling_dust', 0, x - d * 70, y - 6, d, alpha=170,
                 index=int(dust_k * 4))
        self.lib.blit(s, name, SCALE, SCALE, phase, x, y, d)
        hx, hy = self.lib.meta['bicycle/skill_rolling']['frames'][0]['attachment_points']['headlight']
        lx = x + d * (hx - 512) * SCALE
        ly = y + (hy - 576) * SCALE
        self.vfx(s, 'vfx/bicycle_headlight', 0, lx, ly, d, index=int(bike.age * 18) % 4)

    # ---- Triple Orbital Strike ---------------------------------------------------------------------
    def satellite_stage(self, o):
        """(satellite animation, progress, looped index or None) for the orbital's age."""
        t = o.age
        if t < ORBITAL_INTRO:
            return 'appearance', t / ORBITAL_INTRO, None
        if t > o.end_time - SATELLITE_EXIT:
            return 'disappearance', (t - (o.end_time - SATELLITE_EXIT)) / SATELLITE_EXIT, None
        for s in o.strikes:
            if s.locked_x is None:
                if s.index == 2 and t >= s.lock_time - STRIKE_3_CHARGE:
                    return 'charging', (t - (s.lock_time - STRIKE_3_CHARGE)) / STRIKE_3_CHARGE, None
                continue
            if t < s.lock_time + .12:
                return 'target_acquisition', (t - s.lock_time) / .12, None
            if t < s.fire_time:
                return 'charging', (t - s.lock_time) / max(.01, s.fire_time - s.lock_time), None
            if t < s.fire_time + BEAM_ACTIVE + .1:
                return ('final_discharge' if s.index == 2 else 'firing'), (t - s.fire_time) / (BEAM_ACTIVE + .1), None
            if s.index < 2 and t < s.fire_time + BEAM_ACTIVE + STRIKE_RECOVERY:
                return 'recharging', (t - s.fire_time - BEAM_ACTIVE) / STRIKE_RECOVERY, None
        return 'idle_orbit', 0, int(t * 10) % 4

    def draw_orbital(self, s, o):
        t = o.age
        name, k, idx = self.satellite_stage(o)
        sat = 'satellite/' + name
        i = idx if idx is not None else self.lib.by_progress(sat, k)
        sx = o.satellite_x
        if t < ORBITAL_INTRO:
            self.vfx(s, T + 'shared/satellite_activation', t / ORBITAL_INTRO, sx, SAT_Y - 30)
        for st in o.strikes:
            if st.locked_x is not None:
                self.draw_strike(s, o, st)
        if o.strikes[2].locked_x is None and t >= o.strikes[2].lock_time - STRIKE_3_CHARGE:
            kk = (t - (o.strikes[2].lock_time - STRIKE_3_CHARGE)) / STRIKE_3_CHARGE
            self.vfx(s, S3 + 'maximum_charge', kk, sx, SAT_Y + 40)
        self.lib.blit(s, sat, SAT_SCALE, SAT_SCALE, i, sx, SAT_Y)

    def draw_zone(self, s, x0, x1, k, color):
        """The exact damaging column (translucent) with its two edges: what you see is the hitbox."""
        w = max(1, round(x1 - x0))
        self.column.fill((0, 0, 0, 0))
        self.column.fill((*color, int(26 + 40 * k)), (0, 0, w, FLOOR - LASER_TOP))
        s.blit(self.column, (round(x0), LASER_TOP), (0, 0, w, FLOOR - LASER_TOP))
        for x in (x0, x1):
            for y in range(LASER_TOP, FLOOR, 16):
                pg.draw.line(s, color, (round(x), y), (round(x), min(FLOOR, y + 9)), 2)

    def draw_strike(self, s, o, st):
        t = o.age
        x = st.locked_x
        x0, x1 = st.zone
        idx = st.index
        warning = st.fire_time - st.lock_time
        if t < st.fire_time:                                            # Lock -> Warn
            k = (t - st.lock_time) / warning
            if idx == 2:
                self.draw_zone(s, x0, x1, k, AMBER)
                self.vfx(s, S3 + 'wide_area_warning', k, x, FLOOR)
            else:
                self.draw_zone(s, x0, x1, k, CYAN)
                self.vfx(s, S1 + 'ground_warning', k, x, FLOOR, scale_key=S1 + 'ground_warning' + ('@2' if idx == 1 else ''))
                if idx == 0 or t - st.lock_time < .15:
                    self.vfx(s, S1 + 'targeting_reticle', min(1.0, (t - st.lock_time) / .15), x, FLOOR - 78)
                else:
                    self.vfx(s, S2 + 'predicted_target', 0, x, FLOOR - 78, index=3)      # lock corners only
                if t - st.lock_time < .2:
                    self.vfx(s, T + 'shared/targeting_interface', (t - st.lock_time) / .2, x, FLOOR - 78, alpha=170)
            self.ui.text(s, STRIKE_NAMES[idx], max(130, min(WIDTH - 130, x)), LASER_TOP + 8, 20,
                         AMBER if idx == 2 else CREAM, True, True)
            ignite = (t - (st.fire_time - .1)) / .1                     # beam ignition frames 0-1
            if ignite >= 0:
                self.draw_beam(s, st, 0 if ignite < .5 else 1)
            return
        since = t - st.fire_time
        if since < BEAM_ACTIVE:
            self.draw_beam(s, st, 2 if since < BEAM_ACTIVE / 2 else 3)
        elif since < BEAM_ACTIVE + .12:
            self.draw_beam(s, st, 4 if since < BEAM_ACTIVE + .06 else 5)
        if idx < 2:
            base = S1 if idx == 0 else S2
            if since < .25:
                self.vfx(s, base + 'ground_impact', since / .25, x, FLOOR)
            elif since < .25 + STRIKE_RECOVERY * .6:
                self.vfx(s, base + 'dissipation', (since - .25) / (STRIKE_RECOVERY * .6), x, FLOOR)
            return
        span = BEAM_ACTIVE + FINISHER_AFTERMATH
        if since < span:
            self.vfx(s, S3 + 'shockwave', since / span, x, FLOOR)
            if since < span * .55:
                self.vfx(s, S3 + 'ground_impact', since / (span * .55), x, FLOOR)
            else:
                self.vfx(s, S3 + 'smoke_debris', (since - span * .55) / (span * .45), x, FLOOR)
        elif since < span + .25:
            self.vfx(s, S3 + 'dissipation', (since - span) / .25, x, FLOOR)

    def draw_beam(self, s, st, frame):
        name = (S1 + 'laser_beam', S2 + 'laser_beam', S3 + 'giant_laser_beam')[st.index]
        self.vfx(s, name, 0, st.locked_x, FLOOR, index=frame)

    # ---- HUD -----------------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        for o in getattr(arena, 'orbitals', ()):
            if not isinstance(o, TripleOrbitalStrike):
                continue
            x = 42 if o.owner == 0 else WIDTH - 365
            marks = ''.join('X' if st.fired else ('>' if st.locked_x is not None else '.') for st in o.strikes)
            self.ui.text(s, f'TRIPLE ORBITAL STRIKE  [{marks}]', x, 145, 21, CYAN, bold=True)
