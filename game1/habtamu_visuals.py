"""Professor Habtamu rendered from the supplied named animation pack (game1/assets/habtamu/).

Task 12.  Layout (assets/habtamu/HABTAMU_ASSETS_README.txt, animation_metadata.json):
    character/normal|muscular/<anim>/frame_NNN.png  1024x832, ground anchor (448, 768), faces right
    students/junho|deokho/<anim>/                    independent full-size student shields
    vfx/<effect>/                                    impacts, volleyball, wall burst, landing, transformation
ONE world scale s = 162/550 for every body AND student frame, in both forms (the muscular
raster already contains its bulk; students are never scaled by the muscle factor).

ANTI-JITTER (the Task 12 priority; same fix now used for Fatemeh):
  * World position, collision boxes and physics are never derived from images.
  * The pack's keyframes drift inside their canvas (idle slides ~41 px, a kick ~48 px at game
    scale).  stabilization.json (built by game1/tools/build_stabilization.py) gives a per-frame
    horizontal draw correction: planted poses pin the rear heel, moving/airborne poses pin the
    torso, guard holds use half of each.  Every body frame, attachment point and contact point
    uses the same correction, mirrored with facing.
  * Frames are cropped to their visible pixels to save memory, but each keeps its own anchor,
    so cropping never moves a drawing.
  * The held student is pinned to Habtamu's ACTUAL gripping hand of the drawn frame (grab point
    on the student = hand point on the body, both from shield_attachments), and the guard hold
    loops only the two calm hand frames, so the shield does not oscillate.
Nothing here changes gameplay state.
"""
import json
import math
from pathlib import Path
from . import frame_cache
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT
from .benoit_visuals import Visuals
from .cutin_render import CutInRenderer, BAND_H
from .combat_rules import GET_UP_SECONDS
from .stabilization import FrameStabilizer
from .habtamu import (Habtamu, HABTAMU_ATTACKS, PHYSICAL, MUSCLE_CAST, MUSCLE_TEAR_T, MUSCLE_SECONDS,
                      SPIKE_LAUNCH_T, SPIKE_JUMP_T, SPIKE_HIT_T, SPIKE_DURATION, DEFLATE_SECONDS, STUDENTS,
                      SHIELD_PULL, SHIELD_RELEASE, SHIELD_FRONT, RECOVER_SECONDS, SLAM_RADIUS)

ROOT = Path(__file__).resolve().parent / 'assets' / 'habtamu'
GOLD = (255, 196, 70)
RED = (232, 60, 52)
COMBAT_HEIGHT = 162
SCALE = COMBAT_HEIGHT / 550           # README section 4: bodies AND students, both forms
FORMS = ('normal', 'muscular')
BODY = ('idle', 'walk_forward', 'walk_backward', 'jump_start', 'jump_rise', 'fall', 'landing',
        'attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick', 'block_student_grab',
        'block_student_hold', 'block_student_impact', 'block_student_release', 'volleyball_startup',
        'volleyball_launch', 'volleyball_auto_jump', 'volleyball_spike', 'volleyball_landing', 'hit_light',
        'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'victory', 'defeat')
NORMAL_ONLY = ('ultimate_activation', 'transformation_start', 'transformation_growth', 'transformation_complete')
MUSCULAR_ONLY = ('transformation_end', 'return_to_normal')
STUDENT_ANIMS = ('idle_waiting', 'surprised_grab', 'pitiful_shield_hold', 'distressed_shield_impact',
                 'relieved_recovery', 'return_to_waiting')
VFX_SCALE = {'melee_impact': .30, 'volleyball_launch': .45, 'volleyball_spike': .45, 'volleyball_landing': .45,
             'muscular_landing_dust': .50, 'muscular_landing_impact': .45,
             'muscular_landing_shockwave': SLAM_RADIUS * 2 / 506,     # drawn width == gameplay reach
             'student_shield_impact': .30, 'transformation_activation': SCALE * 1.1,
             'transformation_growth': SCALE * 1.1, 'transformation_completion': SCALE * 1.1,
             'muscular_aura': SCALE * 1.05, 'transformation_expiration': .32, 'transformation_dissipation': .32,
             'volleyball_wall_impact': .45}
ATTACK_ANIMATION = {'lpunch': 'attack_1_left_punch', 'punch': 'attack_1_left_punch',
                    'rpunch': 'attack_2_right_punch', 'kick_single': 'attack_3_kick',
                    'kick_finisher': 'attack_3_kick', 'kick': 'attack_3_kick'}
GRAB_SECONDS = .09                    # visual pull (the guard itself is active on the press)
# Task 13 instant guard: the grab starts at the first ATTACHED frame (frame 0 is a bare reach
# with the student still at the waiting slot), so a student is in front of Habtamu on the very
# first drawn guard frame; the pull plays 1-2-3 in .09 s (was 0-1-2-3 in .16 s).
GRAB_FRAMES = (1, 2, 3)
# Task 13: waiting students hold ONE idle frame (their idle loop nodded the heads).
WAITING_FRAME = 0
HOLD_FRAMES = (1, 2)                  # calm hand frames of block_student_hold (no oscillation)
HOLD_FPS = 4
TRANSFORM_STAGES = (('ultimate_activation', 0.0, .30), ('transformation_start', .30, MUSCLE_TEAR_T),
                    ('transformation_growth', MUSCLE_TEAR_T, 1.0), ('transformation_complete', 1.0, MUSCLE_CAST))
SPIKE_STAGES = (('volleyball_startup', 0.0, .08), ('volleyball_launch', .08, SPIKE_JUMP_T),
                ('volleyball_auto_jump', SPIKE_JUMP_T, .40), ('volleyball_spike', .40, .60))
AURA_Y = (768 - 640) * SCALE          # transformation effects share the body canvas' vertical frame


def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def load_plan(meta):
    """Every (animation, scale) the renderer needs before a fight (both forms, the two student
    shields, VFX)."""
    plan = [(f'character/{form}/{name}', SCALE) for form in FORMS
            for name in BODY + (NORMAL_ONLY if form == 'normal' else MUSCULAR_ONLY)]
    plan += [(f'students/{student}/{name}', SCALE) for student in STUDENTS for name in STUDENT_ANIMS]
    plan += [('vfx/' + name, scale) for name, scale in VFX_SCALE.items()]
    return plan


def cache_plans():
    """(root, files, sx, sy, crop) for every frame set the constructor loads (frame_cache warm-up)."""
    meta = load_metadata()['animations']
    return [(ROOT, [f['file'] for f in meta[name]['frames']], scale, scale, True)
            for name, scale in load_plan(meta)]


class AnimationLibrary:
    """Frames decoded and scaled once, cropped to their visible pixels with per-frame anchors."""

    def __init__(self, metadata):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}

    def load(self, name, scale):
        key = name, round(scale, 4)
        if key not in self.frames:
            entry = self.meta[name]
            ax, ay = entry['anchor']
            files = [frame['file'] for frame in entry['frames']]
            self.frames[key] = [(image, (ax * scale - cx, ay * scale - cy))
                                for image, (cx, cy) in frame_cache.scaled_frames(ROOT, files, scale, crop=True)]
        return key

    def count(self, name):
        return self.meta[name]['frame_count']

    def index_at(self, name, t, fps=None):
        n = self.count(name)
        i = max(0, int(t * (fps or self.meta[name]['recommended_fps'] or 1)))
        return i % n if self.meta[name]['loop'] else min(i, n - 1)

    def by_progress(self, name, k):
        n = self.count(name)
        return min(n - 1, max(0, int(max(0.0, min(1.0, k)) * n)))

    def get(self, name, scale, index, facing=1):
        key = self.load(name, scale)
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

    def blit(self, s, name, scale, index, x, y, facing=1, alpha=None):
        image, anchor = self.get(name, scale, index, facing)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)          # never None: that drops per-pixel alpha in pygame 2


class HabtamuVisuals:
    def __init__(self, ui):
        self.ui = ui
        meta = load_metadata()
        self.lib = AnimationLibrary(meta)
        self.shield_table = meta['shield_attachments']
        self.stab = FrameStabilizer(ROOT)
        for name, scale in load_plan(meta['animations']):
            self.lib.load(name, scale)
        self.portrait = image_cache.load(ROOT / 'habtamu_portrait.png')
        self.portrait_cache = {}
        self.ko_times = {}
        self.track = {}
        self.contacts = []
        self.seen_contacts = set()
        self.drawn = {}                   # id(f) -> (form, animation, frame) drawn this frame
        self.hand_masks = {}
        self.tint = pg.Surface((WIDTH, HEIGHT))
        self._arena = None

    # ---- compatibility --------------------------------------------------------------------
    @property
    def frames(self):
        return list(self.lib.frames[('character/normal/idle', round(SCALE, 4))])

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.smoothscale(
                crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    def vfx(self, s, name, k, x, y, facing=1, alpha=None, index=None):
        idx = self.lib.by_progress('vfx/' + name, k) if index is None else index
        self.lib.blit(s, 'vfx/' + name, VFX_SCALE[name], idx, x, y, facing, alpha)

    # ---- stable body drawing ----------------------------------------------------------------
    def dx(self, key, index):
        return self.stab.dx(key, index) * SCALE

    def body_key(self, form, name):
        return f'character/{form}/{name}'

    def point(self, key, index, point, x, y, facing):
        """A canvas point of a body/student frame in world space (stabilised, mirrored)."""
        ax, ay = self.lib.meta[key]['anchor']
        return (x + facing * ((point[0] - ax) * SCALE + self.dx(key, index)), y + (point[1] - ay) * SCALE)

    def draw_frame(self, s, key, index, x, y, facing, alpha=None):
        self.lib.blit(s, key, SCALE, index, x + facing * self.dx(key, index), y, facing, alpha)

    # ---- state selection ------------------------------------------------------------------------
    def clock(self, f, elapsed):
        st = self.track.get(id(f))
        if st is None:
            if len(self.track) > 8:
                self.track.clear()
            st = self.track[id(f)] = {'anim': None, 'start': elapsed, 'air': None, 'land': None,
                                      'guard': None, 'grounded': f.grounded, 'ko_floor': False}
        return st

    @staticmethod
    def form_of(f):
        if f.ability == 'muscle':
            return 'normal'
        return 'muscular' if (f.muscular or getattr(f, 'deflate_pending', False)) else 'normal'

    def choose(self, f, hp, elapsed, victory=False):
        """(form, animation, frame) for the fighter's current state."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)
        form = self.form_of(f)

        def at(name, t, fps=None):
            return form, name, lib.index_at(self.body_key(form, name), t, fps)

        def prog(name, k, which=None):
            which = which or form
            return which, name, lib.by_progress(self.body_key(which, name), k)

        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        shield = f.shield
        guarding = shield.phase in ('pull', 'hold') and hp > 0 and not f.reaction and not f.ability
        if guarding and st['guard'] is None:
            st['guard'] = elapsed
        elif not guarding:
            st['guard'] = None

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
        if f.deflate > 0:                               # muscular -> normal (8 frames)
            k = 1 - f.deflate / DEFLATE_SECONDS
            name = 'transformation_end' if k < .5 else 'return_to_normal'
            return prog(name, (k % .5) * 2 if k < .5 else (k - .5) * 2, 'muscular')
        if victory:
            if st['anim'] != 'victory':
                st['anim'], st['start'] = 'victory', elapsed
            return at('victory', elapsed - st['start'])
        if f.reaction == 'hit':
            return at('hit_heavy' if f.reaction_duration >= .3 else 'hit_light', f.reaction_age)
        if f.reaction == 'fall':
            return at('knockback', f.reaction_age)
        if f.reaction == 'down':
            return at('knockdown', f.reaction_age) if f.reaction_age < .4 else at('grounded', f.reaction_age - .4)
        if f.reaction == 'getup':
            return form, 'getup', min(3, int(f.reaction_age / GET_UP_SECONDS * 4))
        if f.ability == 'muscle':
            t = f.ability_age
            for name, a, b in TRANSFORM_STAGES:
                if t < b or name == 'transformation_complete':
                    return prog(name, (t - a) / (b - a), 'normal')
        if f.ability == 'spike':
            return self.spike_frame(f, form, elapsed, st)
        if guarding or shield.phase == 'release' and not f.attack and not f.ability:
            return self.guard_frame(f, form, elapsed, st)
        if f.stun:
            return form, 'hit_light', 0
        if f.attack:
            return self.attack_frame(f, form)
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                if air < .08:
                    return form, 'jump_start', min(3, 1 + int(air / .04))
                return form, 'jump_rise', min(3, int((air - .08) / .1))
            return form, 'fall', min(3, int(max(0.0, f.vy) / 250))
        if f.land_pose > 0 and st['land'] is not None and not f.moving:
            return prog('landing', (elapsed - st['land']) / .2)
        if f.moving:
            return at('walk_forward' if f.moving * f.facing > 0 else 'walk_backward', f.anim_time)
        return at('idle', f.anim_time)

    def guard_frame(self, f, form, elapsed, st):
        shield = f.shield
        lib = self.lib
        if shield.phase == 'release':
            return form, 'block_student_release', lib.by_progress(self.body_key(form, 'block_student_release'),
                                                                 shield.t / SHIELD_RELEASE)
        if shield.struck > 0:
            k = 1 - shield.struck / .32
            return form, 'block_student_impact', lib.by_progress(self.body_key(form, 'block_student_impact'), k)
        held = elapsed - st['guard']
        if held < GRAB_SECONDS:
            return form, 'block_student_grab', GRAB_FRAMES[min(len(GRAB_FRAMES) - 1, int(held / GRAB_SECONDS * len(GRAB_FRAMES)))]
        return form, 'block_student_hold', HOLD_FRAMES[int((held - GRAB_SECONDS) * HOLD_FPS) % len(HOLD_FRAMES)]

    def attack_frame(self, f, form):
        name = ATTACK_ANIMATION.get(f.attack, 'attack_1_left_punch')
        spec = HABTAMU_ATTACKS.get(f.attack)
        if spec is None:
            return form, name, 0
        t = f.age
        if t < spec.startup:
            return form, name, min(2, int(t / spec.startup * 3))
        if t < spec.startup + spec.active:
            return form, name, 3                                     # contact == active window
        return form, name, 4

    def spike_frame(self, f, form, elapsed, st):
        t = f.ability_age
        lib = self.lib
        for name, a, b in SPIKE_STAGES:
            if t < b:
                return form, name, lib.by_progress(self.body_key(form, name), (t - a) / (b - a))
        if not f.grounded:                                           # descending after the spike
            return form, 'volleyball_landing', 0 if f.vy < 300 else 1
        land = st['land'] if st['land'] is not None else elapsed
        return form, 'volleyball_landing', min(3, 2 + int((elapsed - land) / .12))

    # ---- students --------------------------------------------------------------------------------
    def student_key(self, student, name):
        return f'students/{student}/{name}'

    def attached(self, form, student, phase, body_frame):
        records = self.shield_table[form][student][phase]
        return records[max(0, min(len(records) - 1, body_frame))]

    def held_student(self, f, form, name, index):
        """(student key, frame, root x) of the held student, pinned to the drawn hand."""
        shield = f.shield
        student = shield.selected
        phase = name.replace('block_student_', '')
        rec = self.attached(form, student, phase, index)
        key = rec['student_animation']
        frame = rec['student_frame']
        if not rec.get('attached'):
            if phase == 'grab':                                       # still waiting / reaching
                x = shield.positions.get(student, shield.slot_x(f, student))
                return key, frame, x
            return None
        body = self.body_key(form, name)
        hand_x, _ = self.point(body, index, rec['body_hand_point'], f.x, f.y, f.facing)
        ax = self.lib.meta[key]['anchor'][0]
        grip = (rec['student_grab_point'][0] - ax) * SCALE          # raw student art: pinned AT the grip
        return key, frame, hand_x - f.facing * grip

    def hand_patch(self, s, f, form, name, index):
        """Redraw Habtamu's gripping hand over the student's shoulder (same body image)."""
        rec = self.attached(form, f.shield.selected, name.replace('block_student_', ''), index)
        if not rec.get('attached') or rec.get('body_hand_point') is None:
            return
        body = self.body_key(form, name)
        image, anchor = self.lib.get(body, SCALE, index, f.facing)
        hx, hy = self.point(body, index, rec['body_hand_point'], f.x, f.y, f.facing)
        r = max(4, round(rec.get('hand_redraw_radius', 28) * SCALE))
        left = round(f.x + f.facing * self.dx(body, index) - anchor[0])
        top = round(f.y - anchor[1])
        mask_key = r
        mask = self.hand_masks.get(mask_key)
        if mask is None:
            mask = pg.Surface((2 * r, 2 * r), pg.SRCALPHA)
            pg.draw.circle(mask, (255, 255, 255, 255), (r, r), r)
            self.hand_masks[mask_key] = mask
        patch = pg.Surface((2 * r, 2 * r), pg.SRCALPHA)
        patch.blit(image, (left - round(hx - r), top - round(hy - r)))
        patch.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MIN)
        s.blit(patch, (round(hx - r), round(hy - r)))

    def waiting_frame(self, f, student, x, elapsed):
        shield = f.shield
        if shield.recovering.get(student, 0) > 0:
            k = 1 - shield.recovering[student] / RECOVER_SECONDS
            return 'relieved_recovery', min(3, 2 + int(k * 2))
        # Task 17: following Habtamu = a real walk.  The pack has no dedicated student walk, so the
        # stride frames of return_to_waiting (0-1-2-1) are cycled by distance travelled; standing
        # still shows the calm idle frame.
        walking, index, _ = shield.walking(student)
        if walking:
            return 'return_to_waiting', index
        return 'idle_waiting', WAITING_FRAME

    def waiting_facing(self, f, student):
        walking, _, direction = f.shield.walking(student)
        return direction if walking and direction else f.facing

    # ---- renderer interface ----------------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena
        for f in arena.fighters:
            if isinstance(f, Habtamu) and f.ability == 'muscle':
                self.tint.fill((60, 10, 4))
                self.tint.set_alpha(int(90 * min(1.0, f.ability_age / .2)))
                s.blit(self.tint, (0, 0))
                self.tint.set_alpha(255)

    def draw_companions(self, s, arena, elapsed):
        """Junho and Deokho waiting behind Habtamu (the held one is drawn in front, never twice)."""
        for f in arena.fighters:
            if not isinstance(f, Habtamu):
                continue
            shield = f.shield
            for student in STUDENTS:
                if shield.active and shield.selected == student:
                    continue
                x = shield.positions.get(student, shield.slot_x(f, student))
                name, index = self.waiting_frame(f, student, x, elapsed)
                facing = self.waiting_facing(f, student)      # faces the way it walks, else Habtamu's
                key = self.student_key(student, name)
                pg.draw.ellipse(s, (14, 18, 26), (int(x) - 26, FLOOR - 5, 52, 10))
                self.draw_frame(s, key, index, x, FLOOR, facing)

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        form, name, index = self.choose(f, hp, elapsed, victory)
        key = self.body_key(form, name)
        pg.draw.ellipse(s, (10, 16, 24), (int(f.x) - 50, FLOOR - 8, 100, 17))
        if form == 'muscular' and hp > 0 and f.muscular:          # subtle loop, not a barrier
            self.vfx(s, 'muscular_aura', 0, f.x, f.y - AURA_Y, f.facing, 110,
                     index=self.lib.index_at('vfx/muscular_aura', elapsed))
            # Brief outline of the actual muscular sprite immediately after completion.
            glow_age = MUSCLE_SECONDS - f.muscle_time
            if 0 <= glow_age < .4:
                image, anchor = self.lib.get(key, SCALE, index, f.facing)
                cache = getattr(self, '_power_outlines', None)
                if cache is None:
                    self._power_outlines = cache = {}
                outline_key = (key, index, f.facing)
                if outline_key not in cache:
                    if len(cache) >= 24: cache.clear()
                    cache[outline_key] = pg.mask.from_surface(image).to_surface(
                        setcolor=(255, 211, 100, 255), unsetcolor=(0, 0, 0, 0))
                glow = cache[outline_key]
                glow.set_alpha(int(170*(1-glow_age/.4)))
                ox = f.x + f.facing*self.dx(key,index)-anchor[0]
                oy = f.y-anchor[1]
                for dx, dy in ((-4,0),(4,0),(0,-4),(0,4)):
                    s.blit(glow, (round(ox+dx),round(oy+dy)))
        # Energy and expiry effects sit BEHIND the body so his growing silhouette stays readable.
        if f.ability == 'muscle':
            self.transformation_fx(s, f, front=False)
        if f.deflate > 0 and hp > 0:
            k = 1 - f.deflate / DEFLATE_SECONDS
            self.vfx(s, 'transformation_expiration' if k < .5 else 'transformation_dissipation',
                     (k % .5) * 2, f.x, f.y - 95, f.facing, 200)
        self.draw_frame(s, key, index, f.x, f.y, f.facing)
        self.drawn[id(f)] = (form, name, index, hp)
        if f.ability == 'muscle':
            self.transformation_fx(s, f, front=True)
        self.track_contact(f, form, name, index, elapsed)

    def transformation_fx(self, s, f, front):
        t = f.ability_age
        y = f.y - AURA_Y
        if front:                                   # only the completion flash crosses the body
            if t >= 1.0:
                self.vfx(s, 'transformation_completion', (t - 1.0) / (MUSCLE_CAST - 1.0), f.x, y, f.facing, 170)
            return
        if t < MUSCLE_TEAR_T:
            self.vfx(s, 'transformation_activation', t / MUSCLE_TEAR_T, f.x, y, f.facing, 230)
        elif t < 1.0:
            self.vfx(s, 'transformation_growth', (t - MUSCLE_TEAR_T) / (1.0 - MUSCLE_TEAR_T), f.x, y, f.facing, 230)

    def track_contact(self, f, form, name, index, elapsed):
        """Physical impact sprite once per confirmed hit (never electrical, never on a miss)."""
        if f.attack not in PHYSICAL or f.last_result != 'hit':
            return
        uid = (id(f), f.attack_id)
        if uid in self.seen_contacts:
            return
        if len(self.seen_contacts) > 64:
            self.seen_contacts.clear()
        self.seen_contacts.add(uid)
        key = self.body_key(form, ATTACK_ANIMATION[f.attack])
        contact = self.lib.meta[key]['frames'][3].get('contact_point')
        if contact:
            x, y = self.point(key, 3, contact, f.x, f.y, f.facing)
        else:
            x, y = f.x + f.facing * 70, f.y - 100
        self.contacts.append((x, y, f.facing, elapsed, f.attack == 'kick_finisher'))
        self.contacts = self.contacts[-8:]

    def draw_foreground(self, s, arena, elapsed):
        """The held student stands in front (the blocked hit lands on them), then the hand patch."""
        for f in arena.fighters:
            if not isinstance(f, Habtamu) or not f.shield.active:
                continue
            drawn = self.drawn.get(id(f))
            if drawn is None:
                continue
            form, name, index, hp = drawn
            if not name.startswith('block_student_'):     # e.g. hit while guarding: let go at once
                self.draw_loose_student(s, f, form, elapsed)
                continue
            phase = name.replace('block_student_', '')
            if phase == 'release':
                self.draw_loose_student(s, f, form, elapsed, f.shield.t / SHIELD_RELEASE)
                continue
            held = self.held_student(f, form, name, index)
            if held is None:
                continue
            key, frame, x = held
            self.lib.blit(s, key, SCALE, frame, x, FLOOR, f.facing)
            self.hand_patch(s, f, form, name, index)
            if phase == 'impact':
                k = 1 - f.shield.struck / .32
                rec = self.attached(form, f.shield.selected, phase, index)
                hx, hy = self.point(self.body_key(form, name), index, rec['body_hand_point'], f.x, f.y, f.facing)
                self.vfx(s, 'student_shield_impact', k, hx + f.facing * 34, hy + 10, f.facing)

    def draw_loose_student(self, s, f, form, elapsed, k=1.0):
        """Released (or interrupted) student at the shield spot, relieved, never in two places."""
        student = f.shield.selected
        if student is None:
            return
        x = f.x + f.facing * SHIELD_FRONT[form == 'muscular']
        key = self.student_key(student, 'relieved_recovery')
        self.draw_frame(s, key, min(1, int(k * 2)), x, FLOOR, f.facing)

    def draw_effects(self, s, arena, elapsed):
        alive = []
        for x, y, facing, start, big in self.contacts:
            k = (elapsed - start) / .22
            if 0 <= k < 1:
                alive.append((x, y, facing, start, big))
                self.vfx(s, 'melee_impact', k, x, y, facing)
        self.contacts = alive
        fx = getattr(arena, 'fx', None)
        if fx is None:
            return
        for event in fx.sprite_events:
            if event.character_id != Habtamu.character_id:
                continue
            k = event.progress
            if event.kind == 'launch':
                self.vfx(s, 'volleyball_launch', k, event.x, event.y, event.direction)
            elif event.kind == 'spike':
                self.vfx(s, 'volleyball_spike', k, event.x, event.y, event.direction)
            elif event.kind == 'spike_land':
                self.vfx(s, 'volleyball_landing', k, event.x, event.y, event.direction)
            elif event.kind == 'wall':
                # Reference art = RIGHT wall, plume into the arena; flip (with anchor) for the left wall.
                self.vfx(s, 'volleyball_wall_impact', min(.999, k * 1.6), event.x, event.y,
                         1 if event.direction > 0 else -1, 255 if k < .62 else 0)
            elif event.kind == 'slam':
                self.vfx(s, 'muscular_landing_impact', k, event.x, event.y, event.direction)
                self.vfx(s, 'muscular_landing_shockwave', k, event.x, event.y, event.direction)
                self.vfx(s, 'muscular_landing_dust', k, event.x, event.y, event.direction)
            elif event.kind == 'transform':
                pass                                             # shirt tear: drawn by transformation_fx

    # ---- HUD ---------------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        for owner, f in enumerate(arena.fighters):
            if isinstance(f, Habtamu) and f.muscular:
                x = 42 if owner == 0 else WIDTH - 365
                self.ui.text(s, f'MUSCLE  {f.muscle_time:.1f}s', x, 145, 21, GOLD, bold=True)
                pg.draw.rect(s, (60, 30, 20), (x + 170, 152, 140, 7))
                pg.draw.rect(s, GOLD, (x + 170, 152, round(140 * f.muscle_time / MUSCLE_SECONDS), 7))



# ---- cut-in theme: gold & red bodybuilding power-up (reuses the shared engine) -------------
def theme_muscle(r, layer, cut, state, stage):
    t, p = state['t'], state['p']
    face = state['face_rect']
    if stage == 'back':
        cx, cy = face.centerx, face.y + face.height // 2
        for i in range(18):                                    # explosive gold/red rays
            ang = t * 1.4 + i * math.tau / 18
            col = (255, 190, 60, 70) if i % 2 else (230, 50, 40, 60)
            pg.draw.polygon(layer, col, [(cx, cy), (cx + math.cos(ang) * 1100, cy + math.sin(ang) * 1100),
                                         (cx + math.cos(ang + .09) * 1100, cy + math.sin(ang + .09) * 1100)])
        sil = r.cache.get('muscle_silhouette')
        if sil is None:
            try:
                image = image_cache.load(ROOT / 'habtamu_muscle_portrait.png')
            except (OSError, pg.error):
                image = None
            if image is not None:
                k = (BAND_H * 1.15) / image.get_height()
                image = pg.transform.smoothscale(image, (int(image.get_width() * k), int(image.get_height() * k)))
                sil = pg.mask.from_surface(image, 60).to_surface(setcolor=(120, 20, 16, 150), unsetcolor=(0, 0, 0, 0))
            r.cache['muscle_silhouette'] = sil
        if sil is not None:                                    # dramatic double-biceps silhouettes
            pulse = int(8 * math.sin(t * 18))
            for k, off in ((1.0, -1), (1.0, 1)):
                x = (WIDTH * .62 if not state['mirror'] else WIDTH * .08) + off * (180 + 60 * p) - sil.get_width() // 2 + pulse
                layer.blit(sil, (int(x), -20))
        return
    for i in range(14):                                        # rising energy sparks
        k = (t * 2.2 + i / 14) % 1
        x = face.x + (i * 37) % max(1, face.width + 120) - 60
        y = BAND_H - k * BAND_H
        pg.draw.line(layer, (255, 220, 120, int(230 * (1 - k))), (x, y), (x, y + 14), 3)


CutInRenderer.register_theme('muscle', theme_muscle)
