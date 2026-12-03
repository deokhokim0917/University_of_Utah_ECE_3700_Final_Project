"""Professor Bellows's rendering from the supplied named animation pack (assets/bellows/).

Asset layout (see assets/bellows/BELLOWS_ASSETS_README.txt and animation_metadata.json):
    character/<animation>/frame_NNN.png   768x640, ground anchor (384, 600), faces right, NO baked
                                          equipment (foam wedge / hammer / wrench are attachments)
    equipment/<item>/...                  foam wedge (grip anchor 80,256), hammer / wrench (grip
                                          256,320), logic-gate turret, giant speaker stages, bolts
    vfx/<effect>/frame_NNN.png            512x512 centre anchor; sonic wave / blast 832x448 with
                                          the LEFT emission tip (80, 230) as anchor
Scales (README section 4): body 162/550 for every character frame (never per-frame), turret
162*0.6/300, speaker 162*1.8/660 for every stage; attachment scale = body scale * record scale.
Flips mirror the anchor (width - x) and attachment offsets are mirrored around the body anchor.
Draw order: behind_body attachments, body, front attachments (the foam wedge).

Attack, deployment and ultimate poses follow the gameplay clocks in bellows.py so the drawn
impact frames match the authoritative active windows.  Nothing here changes gameplay state.
"""
import json
import math
from dataclasses import replace
from pathlib import Path
from . import frame_cache
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT
from .benoit_visuals import Visuals
from .cinematics import CutIn
from .combat_rules import GET_UP_SECONDS
from .bellows import (Bellows, CHARACTER_ID, BELLOWS_ATTACKS, GiantSpeaker, LogicGateTurret, TurretShell,
                      TURRET_SHOT_TIMES, WAVE_START, PRESSURE_END, SONIC_SECONDS, EMIT_HEIGHT, WAVE_TOP,
                      READY, DEPLOYED, RECHARGING, RESERVED, DEPLOY_POSE, CONSTRUCTION_SECONDS,
                      ACTIVATION_END, HAMMER_STRIKES, HAMMER_SWINGS, BUILD_PHASES, build_phase, build_time)

ROOT = Path(__file__).resolve().parent / 'assets' / 'bellows'
STANDING = 162
SCALE = STANDING / 550                 # README: ONE scale for every character frame
TURRET_SCALE = STANDING * .6 / 300
SPEAKER_SCALE = STANDING * 1.8 / 660
LIME = (206, 250, 70)
AMBER = (255, 184, 64)
CREAM = (248, 238, 214)
CHARACTER = ('idle', 'walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing',
             'return_to_idle', 'attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick', 'block',
             'block_impact', 'hit_light', 'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup',
             'foam_shield_activation', 'foam_shield_hold', 'foam_shield_impact', 'foam_shield_recovery',
             'turret_deployment', 'ultimate_activation', 'victory', 'defeat', 'hammer_draw', 'hammer_swing',
             'wrench_draw', 'wrench_tightening', 'hammer_impact', 'construction_completion',
             'stepping_backward', 'sonic_blast_reaction', 'ultimate_recovery')
TURRET_STATES = ('deploy', 'idle', 'charge', 'fire', 'cooldown', 'disappear')
SPEAKER_STAGES = ('assembly', 'partial', 'final_assembly', 'complete', 'charge', 'vibrate', 'fire',
                  'disappear', 'frame')
COMPONENTS = ('panel', 'cone')
VFX_SCALE = {'turret_projectile': .30, 'turret_projectile_trail': .30, 'turret_muzzle': .45,
             'turret_impact': .50, 'construction_sparks': .42, 'sonic_impact': .70, 'floor_dust': .80,
             'foam_shield_impact': .32, 'turret_deployment': .34, 'turret_charge': .24, 'hammer_impact': .30,
             'screen_distortion': .95, 'sonic_dissipation': .85, 'speaker_charge': .55}
WAVE_SY = 300 / 330                    # display height of the pressure cone (as before Task 10)
WAVE_ALPHA = 215
ATTACK_ANIMATION = {'lpunch': 'attack_1_left_punch', 'punch': 'attack_1_left_punch',
                    'rpunch': 'attack_2_right_punch', 'kick_single': 'attack_3_kick',
                    'kick_finisher': 'attack_3_kick', 'kick': 'attack_3_kick'}
# Foam guard presentation timing (cosmetic; the shared guard decides blocking and damage).
FOAM_RAISE, FOAM_IMPACT, FOAM_LOWER = .16, .28, .16
# Construction staging: Bellows works at f.work_x (BUILD_OFFSET behind the device), then the
# step-back phase walks him to his gameplay position f.x (STEP_BACK further back) - no snap.
WORK_POINT = (-70, 128)                # cabinet work point relative to the speaker base (facing right)
# The giant speaker's emission point is base + direction*SPEAKER_FACE (bellows.py).


def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def ease(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def load_plan(meta):
    """Every (animation, scale) the renderer needs before a fight (body, held equipment at its
    attachment scale, turret, speaker stages/components, VFX)."""
    plan = [('character/' + name, SCALE) for name in CHARACTER]
    for name in CHARACTER:
        for frame in meta['character/' + name]['frames']:
            for item in frame.get('attachments', ()):
                plan.append((item['asset'], SCALE * item['scale']))
    plan += [('equipment/logic_gate_turret/' + state, TURRET_SCALE) for state in TURRET_STATES]
    plan += [('equipment/giant_speaker/' + stage, SPEAKER_SCALE) for stage in SPEAKER_STAGES]
    plan += [('equipment/giant_speaker/components/' + part, SPEAKER_SCALE * .55) for part in COMPONENTS]
    plan.append(('equipment/giant_speaker/bolts', .16))
    plan += [('vfx/' + name, scale) for name, scale in VFX_SCALE.items()]
    seen, unique = set(), []
    for name, scale in plan:
        if (name, round(scale, 5)) not in seen:
            seen.add((name, round(scale, 5))); unique.append((name, scale))
    return unique


def cache_plans():
    """(root, files, sx, sy, crop) for every frame set the constructor loads (frame_cache warm-up)."""
    meta = load_metadata()['animations']
    return [(ROOT, [f['file'] for f in meta[name]['frames']], scale, scale, False)
            for name, scale in load_plan(meta)]


class AnimationLibrary:
    """Each (animation, scale) is decoded and scaled once; flips are cached per frame."""

    def __init__(self, metadata):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}

    def load(self, name, scale):
        key = name, round(scale, 5)
        if key not in self.frames:
            entry = self.meta[name]
            anchor = entry['anchor']
            files = [frame['file'] for frame in entry['frames']]
            frames = [image for image, _ in frame_cache.scaled_frames(ROOT, files, scale)]
            self.frames[key] = (frames, (anchor[0] * scale, anchor[1] * scale))
        return key

    def count(self, name):
        return self.meta[name]['count']

    def index_at(self, name, t, fps=None, loop=None):
        n = self.count(name)
        i = max(0, int(t * (fps or self.meta[name]['fps'] or 1)))
        if self.meta[name]['loop'] if loop is None else loop:
            return i % n
        return min(i, n - 1)

    def by_progress(self, name, k):
        n = self.count(name)
        return min(n - 1, max(0, int(max(0.0, min(1.0, k)) * n)))

    def get(self, name, scale, index, facing=1):
        key = self.load(name, scale)
        frames, anchor = self.frames[key]
        index = max(0, min(len(frames) - 1, index))
        if facing >= 0:
            return frames[index], anchor
        fkey = key, index
        if fkey not in self.flipped:
            image = pg.transform.flip(frames[index], True, False)
            self.flipped[fkey] = (image, (image.get_width() - anchor[0], anchor[1]))
        return self.flipped[fkey]

    def blit(self, s, name, scale, index, x, y, facing=1, alpha=None):
        image, anchor = self.get(name, scale, index, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)          # never None: that drops per-pixel alpha in pygame 2


def turret_visual(turret):
    """(state, local value, normalised?) for a live turret (asset pack's integration rules)."""
    if turret.expired or turret.shots >= len(TURRET_SHOT_TIMES):
        return None
    if turret.reserved:
        return 'idle', 0.0, False
    if turret.shots:
        since = max(0.0, turret.age - TURRET_SHOT_TIMES[turret.shots - 1])
        if since < .08:
            return 'fire', since / .08, True
        if since < .18:
            return 'cooldown', (since - .08) / .10, True
    if turret.age < .12:
        return 'deploy', turret.age / .12, True
    remaining = TURRET_SHOT_TIMES[turret.shots] - turret.age
    if remaining < .15:
        return 'charge', 1.0, True
    if remaining < .32:
        return 'charge', 0.0, True
    return 'idle', turret.age, False


class BellowsVisuals:
    def __init__(self, ui):
        self.ui = ui
        self.lib = AnimationLibrary(load_metadata())
        for name, scale in load_plan(self.lib.meta):
            self.lib.load(name, scale)
        self.wave_meta = {k: self.lib.meta['vfx/' + k] for k in ('sonic_wave', 'sonic_blast')}
        self.wave_src = {}                # unscaled wave frames, cropped from the emission tip
        for kind, entry in self.wave_meta.items():
            cells = []
            for frame in entry['frames']:
                image = pg.image.load(str(ROOT / frame['file'])).convert_alpha()
                right = image.get_bounding_rect(min_alpha=8).right
                tip_x, tip_y = entry['anchor']
                crop = image.subsurface((tip_x, 0, max(1, right - tip_x), image.get_height())).copy()
                cells.append((crop, tip_y))
            self.wave_src[kind] = cells
        self.wave_cache = {}
        self.portrait = image_cache.load(ROOT / 'bellows_portrait.png')
        self.portrait_cache = {}
        self.ko_times = {}
        self.track = {}                   # id(f) -> per-fighter presentation clocks
        self.foam_hits = []               # (x, y, facing, start) foam impact bursts
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self.glow = self.radial(230, (150, 200, 60))
        self._proxy = {}
        self._arena = None
        self._debris_done = {}

    @staticmethod
    def radial(radius, color):
        image = pg.Surface((radius * 2, radius * 2))
        image.fill((0, 0, 0))
        for r in range(radius, 0, -4):
            k = (1 - r / radius) ** 2 * .5
            pg.draw.circle(image, tuple(int(c * k) for c in color), (radius, radius), r)
        return image

    # ---- compatibility helpers ------------------------------------------------------------
    @property
    def frames(self):
        """Old sprite list interface: (image, anchor) of the idle animation."""
        images, anchor = self.lib.frames[('character/idle', round(SCALE, 5))]
        return [(image, anchor) for image in images]

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.smoothscale(
                crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    def vfx(self, s, name, index, x, y, facing=1, alpha=None):
        self.lib.blit(s, 'vfx/' + name, VFX_SCALE[name], index, x, y, facing, alpha)

    def vfx_progress(self, s, name, k, x, y, facing=1, alpha=None):
        self.vfx(s, name, self.lib.by_progress('vfx/' + name, k), x, y, facing, alpha)

    # ---- character drawing with attachments ---------------------------------------------------
    def draw_body(self, s, name, index, x, y, facing, alpha=None):
        """Body frame plus its metadata attachments (behind_body first, front after)."""
        name = 'character/' + name
        frame = self.lib.meta[name]['frames'][max(0, min(self.lib.count(name) - 1, index))]
        items = frame.get('attachments', ())
        ax, ay = self.lib.meta[name]['anchor']

        def attach(item):
            dx = (item['point'][0] - ax) * SCALE
            dy = (item['point'][1] - ay) * SCALE
            self.lib.blit(s, item['asset'], SCALE * item['scale'], item['frame'],
                          x + (dx if facing >= 0 else -dx), y + dy, facing, alpha)

        for item in items:
            if item['layer'] == 'behind_body':
                attach(item)
        self.lib.blit(s, name, SCALE, index, x, y, facing, alpha)
        for item in items:
            if item['layer'] != 'behind_body':
                attach(item)

    def foam_front(self, name, index, x, y, facing):
        """World position of the foam wedge's front face for the given body frame (or None)."""
        frame = self.lib.meta['character/' + name]['frames'][index]
        for item in frame.get('attachments', ()):
            if item['asset'] == 'equipment/foam_wedge':
                ax, ay = self.lib.meta['character/' + name]['anchor']
                dx = (item['point'][0] - ax) * SCALE + 60      # grip is the rear face; front ~60 px ahead
                dy = (item['point'][1] - ay) * SCALE + 8
                return x + facing * dx, y + dy
        return None

    # ---- per-fighter animation state ----------------------------------------------------------
    def clock(self, f, elapsed):
        key = id(f)
        state = self.track.get(key)
        if state is None:
            if len(self.track) > 8:
                self.track.clear()
            state = self.track[key] = {'anim': None, 'start': elapsed, 'air': None, 'land': None,
                                       'guard': None, 'release': None, 'impact': None, 'gs': 0.0,
                                       'grounded': f.grounded, 'ko_floor': False}
        return state

    def choose(self, f, hp, elapsed, victory=False):
        """(animation name, frame index) for the fighter's current state."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)

        def at(name, t, fps=None, loop=None):
            return name, lib.index_at('character/' + name, t, fps, loop)

        def timed(name):
            if st['anim'] != name:
                st['anim'], st['start'] = name, elapsed
            return at(name, elapsed - st['start'])

        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        # Foam guard bookkeeping (a rising guard_stun is a new blocked hit).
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
            if st['ko_floor'] or elapsed - start > 5:     # KO already on the floor: stay prone
                if not f.grounded:
                    return at('knockback', elapsed - start)
                return at('grounded', elapsed - start)
            return at('defeat', elapsed - start)
        self.ko_times.pop(key, None)
        st['ko_floor'] = False
        if victory:
            return timed('victory')
        if f.reaction == 'hit':
            name = 'hit_heavy' if f.reaction_duration >= .3 else 'hit_light'
            return at(name, f.reaction_age)
        if f.reaction == 'fall':
            return at('knockback', f.reaction_age)
        if f.reaction == 'down':
            if f.reaction_age < .4:
                return at('knockdown', f.reaction_age)
            return at('grounded', f.reaction_age - .4)
        if f.reaction == 'getup':
            return 'getup', min(3, int(f.reaction_age / GET_UP_SECONDS * 4))
        if f.ability == 'sonic':
            t = f.ability_age
            if t < WAVE_START:
                return 'sonic_blast_reaction', 3                     # commands the speaker to fire
            if t < WAVE_START + .12:
                return 'sonic_blast_reaction', 0                     # braces against the blast
            if t < PRESSURE_END:
                return 'sonic_blast_reaction', 1 + int((t - WAVE_START) * 8) % 2
            return 'ultimate_recovery', lib.by_progress('character/ultimate_recovery',
                                                        (t - PRESSURE_END) / (SONIC_SECONDS - PRESSURE_END))
        if f.ability == 'turret':
            return 'turret_deployment', lib.by_progress('character/turret_deployment', f.ability_age / DEPLOY_POSE)
        # ---- the Foam Wedge guard ----
        if guarding:
            if st['impact'] is not None and elapsed - st['impact'] < FOAM_IMPACT:
                return 'foam_shield_impact', min(3, int((elapsed - st['impact']) / FOAM_IMPACT * 4))
            held = elapsed - st['guard']
            if held < FOAM_RAISE:
                return 'foam_shield_activation', min(3, int(held / FOAM_RAISE * 4))
            return at('foam_shield_hold', held - FOAM_RAISE)
        if f.stun:
            return 'hit_light', 0
        if f.attack:
            return self.attack_frame(f)
        if getattr(f, 'deploy_pose', 0) > 0 and f.grounded and not f.moving:
            return 'turret_deployment', lib.by_progress('character/turret_deployment',
                                                        1 - f.deploy_pose / DEPLOY_POSE)
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                if air < .08:
                    return 'jump_start', min(3, 1 + int(air / .04))
                return 'jump_rise', min(3, int((air - .08) / .1))
            return timed('fall')
        if st['release'] is not None and elapsed - st['release'] < FOAM_LOWER and not f.moving:
            return 'foam_shield_recovery', min(3, int((elapsed - st['release']) / FOAM_LOWER * 4))
        if st['land'] is not None and elapsed - st['land'] < .2 and not f.moving:
            return 'landing', min(3, int((elapsed - st['land']) / .05))
        if f.moving:
            name = 'walk_forward' if f.moving * f.facing > 0 else 'walk_backward'
            return at(name, f.anim_time)
        return at('idle', f.anim_time)

    def attack_frame(self, f):
        """Attack frames follow the gameplay phases (impact frame == active window)."""
        name = ATTACK_ANIMATION.get(f.attack, 'attack_1_left_punch')
        spec = BELLOWS_ATTACKS.get(f.attack)
        if spec is None:
            return name, 0
        t = f.age
        if t < spec.startup:
            return name, 0 if t < spec.startup * .55 else 1          # startup -> extension
        if t < spec.startup + spec.active:
            return name, 2                                            # impact == active window
        if name == 'attack_3_kick':
            return name, 3 if t < spec.startup + spec.active + spec.recovery / 2 else 4
        return name, 3

    # ---- renderer interface -----------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def sequence_cut(self, arena):
        director = getattr(arena, 'cinematics', None) if arena is not None else None
        cut = director.active if director is not None else None
        if cut is None or getattr(cut.profile, 'kind', 'cutin') != 'sequence':
            return None
        if cut.profile.character_id != CHARACTER_ID:
            return None
        return cut

    def constructing(self, arena, owner):
        cut = self.sequence_cut(arena)
        return cut is not None and cut.owner == owner

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: floor dust, turrets (and their exits), the giant speaker and wave."""
        self._arena = arena
        fx = getattr(arena, 'fx', None)
        if fx is not None:
            for event in fx.sprite_events:
                if event.character_id != CHARACTER_ID:
                    continue
                if event.kind == 'dust':
                    self.vfx_progress(s, 'floor_dust', event.progress, event.x, event.y - 18, event.direction)
                elif event.kind == 'turret_gone':          # cosmetic exit; the turret is already gone
                    self.lib.blit(s, 'equipment/logic_gate_turret/disappear', TURRET_SCALE,
                                  self.lib.by_progress('equipment/logic_gate_turret/disappear', event.progress / .7),
                                  event.x, event.y, event.direction, 255 * (1 - max(0, event.progress - .7) / .3))
        for effect in arena.ability_objects:
            if isinstance(effect, LogicGateTurret) and not effect.expired:
                self.draw_turret(s, effect, elapsed)
            elif isinstance(effect, GiantSpeaker) and not self.constructing(arena, effect.owner):
                self.draw_speaker(s, effect)
                self.draw_wave(s, effect)        # behind the actors: a pinned target stays visible

    def draw_turret(self, s, turret, elapsed):
        choice = turret_visual(turret)
        if choice is None:
            return
        state, local, normalised = choice
        name = 'equipment/logic_gate_turret/' + state
        index = self.lib.by_progress(name, local) if normalised else self.lib.index_at(name, local)
        self.lib.blit(s, name, TURRET_SCALE, index, turret.x, FLOOR, turret.direction)
        if state == 'charge':
            mx, my = turret.muzzle
            nxt = turret.next_shot_time
            k = 1 - (nxt - turret.age) / .32 if nxt is not None else 1
            self.vfx_progress(s, 'turret_charge', k, mx, my, turret.direction)
        owner = turret.fighter
        if owner.special_gauge >= 100 and owner.eligible_turret() is turret and not owner.ability:
            pulse = .5 + .5 * math.sin(elapsed * 9)
            y = FLOOR - 112 - int(4 * pulse)
            pts = [(turret.x - 9, y), (turret.x + 9, y), (turret.x, y + 11)]
            pg.draw.polygon(s, LIME, pts)
            pg.draw.polygon(s, (30, 40, 10), pts, 2)

    def speaker_frame(self, speaker):
        t = speaker.time
        if t < WAVE_START:
            return 'charge', self.lib.by_progress('equipment/giant_speaker/charge', t / WAVE_START)
        if t < PRESSURE_END:
            if t < WAVE_START + 5 / 24:
                return 'fire', min(4, int((t - WAVE_START) * 24))
            return 'vibrate', self.lib.index_at('equipment/giant_speaker/vibrate', t - WAVE_START)
        return 'disappear', self.lib.by_progress('equipment/giant_speaker/disappear',
                                                 (t - PRESSURE_END) / (SONIC_SECONDS - PRESSURE_END))

    def draw_speaker(self, s, speaker):
        stage, index = self.speaker_frame(speaker)
        self.lib.blit(s, 'equipment/giant_speaker/' + stage, SPEAKER_SCALE, index, speaker.x, FLOOR,
                      speaker.direction)                                   # base stays anchored
        t = speaker.time
        if t < WAVE_START + .05:                                           # hollow charge rings
            self.vfx_progress(s, 'speaker_charge', t / (WAVE_START + .05), speaker.emit_x,
                              FLOOR - EMIT_HEIGHT, speaker.direction)

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        arena = self._arena
        if arena is not None and self.constructing(arena, arena.fighters.index(f) if f in arena.fighters else -1):
            return            # drawn undimmed by draw_sequence (no dim duplicate beneath)
        name, index = self.choose(f, hp, elapsed, victory)
        pg.draw.ellipse(s, (10, 16, 24), (int(f.x) - 48, FLOOR - 8, 96, 17))
        self.draw_body(s, name, index, f.x, f.y, f.facing)
        st = self.track.get(id(f))
        if name == 'foam_shield_impact' and st is not None and st['impact'] is not None:
            k = (elapsed - st['impact']) / FOAM_IMPACT
            front = self.foam_front(name, 0, f.x, f.y, f.facing)
            if front is not None and k < 1:
                self.vfx_progress(s, 'foam_shield_impact', k, front[0], front[1], f.facing)
        if getattr(f, 'feedback_time', 0) > 0 and f.feedback:
            alpha = min(1.0, f.feedback_time / .3)
            image = self.ui.text_image(f.feedback, 18, LIME if 'TURRET' in f.feedback else CREAM, True, 1, True)[0]
            image.set_alpha(int(255 * alpha))
            s.blit(image, (round(f.x - image.get_width() / 2), round(f.y - 200 - (1 - alpha) * 8)))
            image.set_alpha(255)

    def draw_effects(self, s, arena, elapsed):
        fx = getattr(arena, 'fx', None)
        for effect in arena.ability_objects:
            if isinstance(effect, TurretShell) and not effect.expired:
                trail_x = effect.x - effect.direction * 26
                self.vfx(s, 'turret_projectile_trail', min(3, int(effect.age * 16)), trail_x, effect.y,
                         effect.direction, 190)
                self.vfx(s, 'turret_projectile', int(effect.age * 20) % 4, effect.x, effect.y, effect.direction)
            elif isinstance(effect, GiantSpeaker) and not self.constructing(arena, effect.owner):
                self.scenery_debris(arena, effect)
                self.distortion(s, effect, elapsed)
        if fx is None:
            return
        for event in fx.sprite_events:
            if event.character_id != CHARACTER_ID:
                continue
            k = event.progress
            if event.kind == 'muzzle':
                self.vfx_progress(s, 'turret_muzzle', k, event.x, event.y, event.direction)
            elif event.kind in ('turret_impact', 'sparks'):
                self.vfx_progress(s, 'turret_impact', k, event.x, event.y, event.direction)
            elif event.kind == 'deploy':
                self.vfx_progress(s, 'turret_deployment', k, event.x, event.y - 40, event.direction)
            elif event.kind == 'sonic_impact':
                self.vfx_progress(s, 'sonic_impact', k, event.x, event.y, event.direction)
            elif event.kind == 'wall':
                # Pressure against the wall: the impact art bursts away from the wall it hits.
                self.vfx_progress(s, 'sonic_impact', k, event.x - event.direction * 30, event.y,
                                  1 if event.direction > 0 else -1)
            elif event.kind == 'sonic_dissipation':
                self.vfx_progress(s, 'sonic_dissipation', k, event.x, event.y, event.direction, 230)

    # ---- sonic wave ---------------------------------------------------------------------------
    def wave_choice(self, speaker):
        t = speaker.time
        if t < WAVE_START or t >= SONIC_SECONDS:
            return None
        if t >= PRESSURE_END:              # fading residue while the speaker folds away
            k = (t - PRESSURE_END) / (SONIC_SECONDS - PRESSURE_END)
            return 'sonic_blast', 5, int(WAVE_ALPHA * (1 - k) * .7)
        if t < WAVE_START + .4:
            return 'sonic_blast', min(5, int((t - WAVE_START) * 15)), WAVE_ALPHA
        return 'sonic_wave', int(t * 15) % 3, WAVE_ALPHA

    def wave_image(self, kind, index, length, flip):
        length = max(24, int(length) // 16 * 16)
        key = (kind, index, length, flip)
        image = self.wave_cache.get(key)
        if image is None:
            crop, tip_y = self.wave_src[kind][index]
            sx = length / max(1, crop.get_width())
            image = pg.transform.smoothscale(crop, (max(1, round(crop.get_width() * sx)),
                                                    max(1, round(crop.get_height() * WAVE_SY))))
            if flip:
                image = pg.transform.flip(image, True, False)
            image = (image, tip_y * WAVE_SY)
            if len(self.wave_cache) > 90:
                self.wave_cache.clear()
            self.wave_cache[key] = image
        return image

    def draw_wave(self, s, speaker):
        """The visible reach is scaled to the authoritative front (never a bigger implied hitbox)."""
        choice = self.wave_choice(speaker)
        if choice is None:
            return
        kind, index, alpha = choice
        front = speaker.front_x if speaker.time < PRESSURE_END else speaker.wall_edge
        length = abs(front - speaker.emit_x)
        if length < 8 or alpha <= 0:
            return
        image, tip_y = self.wave_image(kind, index, length, speaker.direction < 0)
        y = FLOOR - EMIT_HEIGHT - tip_y
        x = speaker.emit_x if speaker.direction > 0 else speaker.emit_x - image.get_width()
        image.set_alpha(alpha)             # the stage stays visible through the pressure
        s.blit(image, (round(x), round(y)))
        image.set_alpha(255)

    def distortion(self, s, speaker, elapsed):
        """Light screen-distortion ripples over the pressure region (presentation only)."""
        if not speaker.pressure:
            return
        lo, hi = sorted((speaker.emit_x, speaker.front_x))
        if hi - lo < 60:
            return
        n = 3
        for i in range(n):
            x = lo + (hi - lo) * (i + .5) / n
            k = (elapsed * 2.2 + i / n) % 1
            self.vfx_progress(s, 'screen_distortion', k, x, FLOOR - EMIT_HEIGHT, speaker.direction, 70)

    def scenery_debris(self, arena, speaker):
        """Chips leave visible stage trim when the leading pressure front passes it."""
        fx = getattr(arena, 'fx', None)
        scenery = getattr(self.ui, 'scenery', None) or ()
        if fx is None or not speaker.pressure:
            return
        done = self._debris_done.setdefault(id(speaker), set())
        if len(self._debris_done) > 6:
            for k in list(self._debris_done)[:-3]:
                self._debris_done.pop(k, None)
        source = getattr(self.ui, 'scenery_surface', None)
        lo, hi = sorted((speaker.emit_x, speaker.front_x))
        for i, (x, y, size) in enumerate(scenery):
            if i in done or not lo <= x <= hi or not FLOOR - WAVE_TOP - 80 <= y <= FLOOR:
                continue
            done.add(i)
            color = source.get_at((int(x), int(y)))[:3] if source is not None else (120, 116, 110)
            color = tuple(min(255, c + 25) for c in color)
            for k in range(3):
                fx.add_debris(x + k * 3, y + k * 2, speaker.direction * (380 + 140 * k), -160 - 90 * k,
                              color, size - (k == 2), life=1.4 + .2 * k)
            fx.sprite_event('dust', x, min(FLOOR, y + 40), speaker.direction, CHARACTER_ID)

    # ---- GIANT SPEAKER CONSTRUCTION (world frozen and darkened) --------------------------------
    def proxy_cut(self, cut):
        """The shared portrait cut-in band, drawn as the opening of this sequence."""
        key = id(cut.profile)
        profile = self._proxy.get(key)
        if profile is None:
            profile = replace(cut.profile, kind='cutin', duration=.5, cues=())
            self._proxy[key] = profile
        return CutIn(cut.owner, profile, cut.cast_id, cut.ability, min(cut.age, profile.duration))

    def construction_body(self, age):
        """(animation, frame) of Bellows at a presentation age (construction_timeline.json)."""
        phase, k = build_phase(age)
        lib = self.lib
        if phase == 'activation':
            return 'ultimate_activation', lib.by_progress('character/ultimate_activation', k)
        if phase == 'draw_hammer':
            return 'hammer_draw', lib.by_progress('character/hammer_draw', k)
        if phase == 'hammer':                         # HAMMER_SWINGS full strokes
            stroke = min(.999, k * HAMMER_SWINGS % 1)
            return 'hammer_swing', lib.by_progress('character/hammer_swing', stroke)
        if phase == 'draw_wrench':
            return 'wrench_draw', lib.by_progress('character/wrench_draw', k)
        if phase == 'tighten':
            return 'wrench_tightening', lib.index_at('character/wrench_tightening', k * .36)
        if phase == 'complete':
            return 'construction_completion', lib.by_progress('character/construction_completion', k)
        return 'stepping_backward', lib.by_progress('character/stepping_backward', k)

    def construction_speaker(self, age):
        """(speaker stage, frame) - the device grows progressively with the build."""
        phase, k = build_phase(age)
        lib = self.lib
        if phase == 'activation':                     # the consumed turret opens into a frame
            return 'assembly', min(2, int(k * 3))
        if phase == 'draw_hammer':
            return 'frame', 0
        if phase == 'hammer':
            strokes = sum(age + 1e-9 >= t for t in HAMMER_STRIKES)
            return 'partial', min(2, strokes)
        if phase == 'draw_wrench':
            return 'partial', 2
        if phase == 'tighten':
            return 'final_assembly', lib.by_progress('equipment/giant_speaker/final_assembly', k)
        return 'complete', 0

    def draw_sequence(self, s, arena, elapsed):
        cut = self.sequence_cut(arena)
        if cut is None:
            return
        f = arena.fighters[cut.owner]
        if not isinstance(f, Bellows):
            return
        speaker = next((e for e in arena.ability_objects if isinstance(e, GiantSpeaker) and e.owner == cut.owner), None)
        sx = speaker.x if speaker is not None else (f.speaker_x if f.speaker_x is not None else f.x)
        d = f.ability_direction
        age = cut.age
        phase, k = build_phase(age)
        # 1) darken the frozen world (the HUD is drawn afterwards and stays readable)
        self.dim.fill((4, 6, 10))
        self.dim.set_alpha(int(185 * min(1.0, age / .15)))
        s.blit(self.dim, (0, 0))
        self.dim.set_alpha(255)
        s.blit(self.glow, (round((sx + f.x) / 2) - self.glow.get_width() // 2, FLOOR - 120 - self.glow.get_height() // 2),
               special_flags=pg.BLEND_ADD)
        # 2) the speaker, stage by stage
        stage, index = self.construction_speaker(age)
        self.lib.blit(s, 'equipment/giant_speaker/' + stage, SPEAKER_SCALE, index, sx, FLOOR, d)
        self.draw_components(s, age, sx, d)
        # 3) Bellows with his hammer / wrench (works close to the cabinet, then steps back)
        work = f.work_x if getattr(f, 'work_x', None) is not None else f.x
        bx = work + (f.x - work) * ease(k) if phase == 'step_back' else work
        name, frame = self.construction_body(age)
        pg.draw.ellipse(s, (10, 16, 24), (int(bx) - 48, FLOOR - 8, 96, 17))
        self.draw_body(s, name, frame, bx, FLOOR, d)
        # 4) tool contact effects at the cabinet work point
        wx, wy = sx + d * WORK_POINT[0], FLOOR - WORK_POINT[1]
        for t in HAMMER_STRIKES:                      # one impact event per stroke
            since = age - t
            if 0 <= since < .25:
                self.vfx_progress(s, 'hammer_impact', since / .25, wx, wy, d)
                self.vfx_progress(s, 'construction_sparks', since / .2, wx + d * 6, wy - 6, d)
        if phase == 'tighten':
            bolt = self.lib.by_progress('equipment/giant_speaker/bolts', k * 2 % 1)
            by = wy - 40 if k < .5 else wy + 30
            self.lib.blit(s, 'equipment/giant_speaker/bolts', .16, bolt, wx + d * 4, by, d)
            if int(k * 8) % 4 == 0:
                self.vfx_progress(s, 'construction_sparks', (k * 8) % 1, wx, by, d, 160)
        if phase == 'step_back':                       # the finished speaker starts to charge
            self.vfx_progress(s, 'speaker_charge', k, sx + d * 78, FLOOR - EMIT_HEIGHT, d, 200 * k)
        # 5) title, then the shared portrait cut-in band over the opening
        alpha = int(255 * min(1.0, max(0.0, age - .45) / .2) * min(1.0, (CONSTRUCTION_SECONDS - age) / .15))
        if alpha > 0:
            name_img = self.ui.text_image(cut.profile.display_name, 22, CREAM, True, 3, True)[0]
            title = self.ui.text_image(cut.profile.ability_title, 40, LIME, True, 3, True)[0]
            for image, y in ((name_img, 150), (title, 176)):
                image.set_alpha(alpha)
                s.blit(image, (WIDTH // 2 - image.get_width() // 2, y))
                image.set_alpha(255)
        if age < .5:
            cutins = getattr(self.ui, 'cutins', None)
            if cutins is not None:
                cutins.draw(s, self.proxy_cut(cut), elapsed)

    def draw_components(self, s, age, sx, d):
        """Panel and cone are carried in just before the hammer stroke that fixes them, then merge
        into the speaker (never drawn over an assembly frame that already contains them)."""
        flights = (('panel', build_time(.06), HAMMER_STRIKES[0] - .04, -30, -190),
                   ('cone', HAMMER_STRIKES[0] + .02, HAMMER_STRIKES[1] - .04, 30, -190))
        for part, start, end, dx, dy in flights:
            if not start <= age < end:
                continue
            k = ease((age - start) / max(.01, end - start))
            x = sx + d * (dx * (1 - k))
            y = FLOOR - 150 + dy * (1 - k)          # lowered into the frame from above
            self.lib.blit(s, 'equipment/giant_speaker/components/' + part, SPEAKER_SCALE * .55, 0, x, y, d,
                          255 * min(1.0, (1 - k) * 3))

    # ---- HUD ------------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def draw_slots(self, s, f, x, y):
        for i, slot in enumerate(f.slots):
            box = pg.Rect(x + i * 40, y, 34, 16)
            pg.draw.rect(s, (20, 24, 32), box, border_radius=3)
            if slot.state == READY:
                pg.draw.rect(s, LIME, box.inflate(-4, -4), border_radius=2)
            elif slot.state in (DEPLOYED, RESERVED):
                pg.draw.rect(s, AMBER, box, 2, border_radius=3)
                pg.draw.rect(s, AMBER, (box.x + 9, box.y + 5, 10, 7))
                pg.draw.rect(s, AMBER, (box.x + 19, box.y + 7, 7, 3))
            elif slot.state == RECHARGING:
                pg.draw.rect(s, (70, 76, 86), box.inflate(-4, -4), border_radius=2)
                fill = round((box.width - 4) * slot.progress)
                pg.draw.rect(s, (120, 150, 60), (box.x + 2, box.y + 2, fill, box.height - 4), border_radius=2)
                self.ui.text(s, f'{slot.remaining:.1f}', box.centerx, box.y + 1, 13, CREAM, True)
            pg.draw.rect(s, (110, 120, 130), box, 1, border_radius=3)

    def ultimate_tag(self, f):
        if f.special_gauge < 100 or f.ability:
            return None
        reason = f.ultimate_block_reason()
        return ('SPEAKER READY', LIME) if not reason else (reason, (170, 176, 188))

    def extra_hud(self, s, arena):
        for owner, f in enumerate(arena.fighters):
            if not isinstance(f, Bellows):
                continue
            x = 40 if owner == 0 else WIDTH - 365
            self.draw_slots(s, f, x + 238, 594)
            tag = self.ultimate_tag(f)
            if tag:
                self.ui.text(s, tag[0], x + 8, 566, 18, tag[1], bold=True)

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Bellows):
            self.draw_slots(s, f, 250, 58)
            tag = self.ultimate_tag(f)
            if tag:
                self.ui.text(s, tag[0], 46, 118, 16, tag[1], bold=True)
