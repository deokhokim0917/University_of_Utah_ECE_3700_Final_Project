"""Professor Bhutta's rendering from the supplied named animations (assets/bhutta/).

Asset layout (see assets/bhutta/BHUTTA_ASSETS_README.txt and animation_metadata.json):
    character/<animation>/frame_NNN.png   768x640, ground anchor (384, 600), faces right
    clones/<animation>/frame_NNN.png      same canvas and anchor (dark violet shadow clones)
    vfx/<effect>/frame_NNN.png            512x512, centre anchor (256, 256) unless listed
Every character and clone frame uses the ONE scale 162/550 (nominal standing height ->
the game's 162-px fighters) and the common anchor; frames are never individually rescaled
or re-anchored, so airborne / prone poses keep their authored clearance.  Horizontal flips
mirror the anchor (width - x).  Text VFX (SYNTAX ERROR, the code) are never mirrored.

Animation timing comes from the metadata FPS / loop flags for state-driven poses; attack,
skill and ultimate poses are driven by the gameplay clocks so visual impact frames match
the authoritative active windows in bhutta.py.  Nothing here changes gameplay.
"""
import json
import math
import random
from pathlib import Path
from . import frame_cache
import pygame as pg
from common.settings import FLOOR, WIDTH, HEIGHT
from .benoit_visuals import Visuals
from .cutin_render import CutInRenderer, BAND_H
from .stabilization import FrameStabilizer
from .fpga_board import BoardShield
from .combat_rules import GET_UP_SECONDS
from .bhutta import (Bhutta, CHARACTER_ID, BHUTTA_ATTACKS, SyntaxErrorBlast, CloneManager, SYNTAX_TIMES,
                     SYNTAX_BLAST_WIDTH, SYNTAX_BLAST_TOP, SHADOW_SECONDS, CLONE_TIMES, CLONE_PREVIEW_SECONDS)

ROOT = Path(__file__).resolve().parent / 'assets' / 'bhutta'
SCALE = 162 / 550                    # README: one scale for EVERY character / clone frame
VIOLET = (150, 92, 255)
CYAN = (90, 225, 255)
RED = (235, 40, 46)
GOLD = (255, 195, 72)
# Animations the renderer uses (all of the supplied ones).
CHARACTER = ('idle', 'walk_forward', 'walk_backward', 'fall', 'landing', 'jump_start', 'jump_rise',
             'attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick', 'block', 'block_impact',
             'hit_light', 'hit_heavy', 'knockback', 'knockdown', 'grounded', 'getup', 'skill_syntax_error',
             'ultimate_activation', 'ultimate_recovery', 'victory', 'defeat', 'recovery_to_idle')
CLONES = ('idle', 'run', 'attack_startup', 'attack', 'attack_recovery', 'disappear', 'summon')
VFX_SCALE = {'holographic_terminal': .40, 'programming_code': .22, 'syntax_error_warning': .52,
             'digital_glitch': .55, 'digital_explosion': .62, 'digital_particles': .62,
             'residual_digital_fragments': .55, 'clone_attack_impact': .45, 'ultimate_dark_energy': .62,
             'clone_spawn': .48, 'clone_shadow_trail': .42, 'clone_disappearance': .45}
UNMIRRORED = ('programming_code', 'syntax_error_warning')
DEMUX_SECONDS = 1.0                 # Task 13: the restored 1x4 DEMUX cast visual
TERMINAL_SCREEN = (256, 250)        # monitor centre on the terminal canvas (code overlays it)
ATTACK_ANIMATION = {'lpunch': 'attack_1_left_punch', 'punch': 'attack_1_left_punch',
                    'rpunch': 'attack_2_right_punch', 'kick_single': 'attack_3_kick',
                    'kick_finisher': 'attack_3_kick', 'kick': 'attack_3_kick'}


def load_metadata():
    return json.loads((ROOT / 'animation_metadata.json').read_text())


def load_plan(meta):
    """Every (animation, scale) the renderer needs before a fight."""
    plan = [('character/' + name, SCALE) for name in CHARACTER]
    plan += [('clones/' + name, SCALE) for name in CLONES]
    plan += [('vfx/' + name, scale) for name, scale in VFX_SCALE.items()]
    return plan


def cache_plans():
    """(root, files, sx, sy, crop) for every frame set the constructor loads (frame_cache warm-up)."""
    meta = load_metadata()['animations']
    return [(ROOT, [f['file'] for f in meta[name]['frames']], scale, scale, False)
            for name, scale in load_plan(meta)]


class AnimationLibrary:
    """Loads each named animation once, scaled; flips are cached per facing."""

    def __init__(self, metadata, stab=None):
        self.meta = metadata['animations']
        self.frames = {}
        self.flipped = {}
        self.scales = {}
        self.stab = stab                  # Task 13: per-frame anti-drift corrections (body + clones)

    def load(self, name, scale):
        entry = self.meta[name]
        anchor = entry['anchor']
        files = [frame['file'] for frame in entry['frames']]
        frames = [image for image, _ in frame_cache.scaled_frames(ROOT, files, scale)]
        self.frames[name] = (frames, (anchor[0] * scale, anchor[1] * scale))
        self.scales[name] = scale

    def count(self, name):
        return len(self.frames[name][0])

    def fps(self, name):
        return self.meta[name]['fps']

    def loop(self, name):
        return self.meta[name]['loop']

    def index_at(self, name, t, fps=None, loop=None):
        n = self.count(name)
        i = max(0, int(t * (fps or self.fps(name))))
        if self.loop(name) if loop is None else loop:
            return i % n
        return min(i, n - 1)

    def get(self, name, index, facing=1):
        frames, anchor = self.frames[name]
        index = max(0, min(len(frames) - 1, index))
        if facing >= 0 or name.split('/')[-1] in UNMIRRORED:
            return frames[index], anchor
        key = name, index
        if key not in self.flipped:
            image = pg.transform.flip(frames[index], True, False)
            self.flipped[key] = (image, (image.get_width() - anchor[0], anchor[1]))
        return self.flipped[key]

    def frame_dx(self, name, index):
        """Stabilising draw offset (world px, facing right) of one body/clone frame."""
        if self.stab is None:
            return 0.0
        n = len(self.frames[name][0]) if name in self.frames else 1
        return self.stab.dx(name, max(0, min(n - 1, index))) * self.scales.get(name, 0.0)

    def blit(self, s, name, index, x, y, facing=1, alpha=None):
        image, anchor = self.get(name, index, facing)
        x += (1 if facing >= 0 else -1) * self.frame_dx(name, index)
        if alpha is not None:
            image.set_alpha(max(0, min(255, int(alpha))))
        s.blit(image, (round(x - anchor[0]), round(y - anchor[1])))
        if alpha is not None:
            image.set_alpha(255)          # never None: that drops per-pixel alpha in pygame 2


class BhuttaVisuals:
    def __init__(self, ui):
        self.ui = ui
        # Task 13: the punches/kick keyframes drift 16-21 px inside one animation; corrections
        # from assets/bhutta/stabilization.json keep the feet planted (drawing only).
        self.lib = AnimationLibrary(load_metadata(), FrameStabilizer(ROOT))
        for name, scale in load_plan(self.lib.meta):
            self.lib.load(name, scale)
        from . import image_cache
        self.portrait = image_cache.load(ROOT / 'portrait.png')
        self.clone_kick = None
        try:
            kick = image_cache.load(ROOT / 'clone_kick.png')
            bounds = kick.get_bounding_rect(min_alpha=128)
            if bounds.width and bounds.height:
                kick = kick.subsurface(bounds)
                self.clone_kick = pg.transform.smoothscale(kick, (round(kick.get_width()*162/kick.get_height()), 162))
        except (OSError, pg.error):
            pass
        self.board = BoardShield()
        self.demux_layer = None
        self.portrait_cache = {}
        self.ko_times = {}
        self.track = {}               # id(f) -> per-fighter animation clocks
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self._arena = None

    # ---- compatibility helpers ------------------------------------------------------------
    @property
    def frames(self):
        """Old sprite list interface: (image, anchor) of the idle animation."""
        images, anchor = self.lib.frames['character/idle']
        return [(image, anchor) for image in images]

    def portrait_image(self, size):
        if size not in self.portrait_cache:
            box = self.portrait.get_bounding_rect(min_alpha=128)
            crop = self.portrait.subsurface(box)
            k = min(size[0] / box.width, size[1] / box.height)
            self.portrait_cache[size] = pg.transform.scale(crop, (max(1, round(box.width * k)), max(1, round(box.height * k))))
        return self.portrait_cache[size]

    # ---- per-fighter animation state ------------------------------------------------------
    def clock(self, f, elapsed):
        key = id(f)
        state = self.track.get(key)
        if state is None:
            if len(self.track) > 8:
                self.track.clear()
            state = self.track[key] = {'anim': None, 'start': elapsed, 'air': None, 'land': None,
                                       'block': None, 'grounded': f.grounded, 'victory': None}
        return state

    def choose(self, f, hp, elapsed, victory=False):
        """(animation name, frame index) for the original fighter's current state."""
        st = self.clock(f, elapsed)
        lib = self.lib
        key = id(f)

        def timed(name):
            if st['anim'] != name:
                st['anim'], st['start'] = name, elapsed
            return name, lib.index_at(name, elapsed - st['start'])

        # Ground / air transitions (landing pose after an airborne state).
        if st['grounded'] and not f.grounded:
            st['air'] = elapsed
        if not st['grounded'] and f.grounded and not f.reaction:
            st['land'] = elapsed
        st['grounded'] = f.grounded
        if hp <= 0:
            if key not in self.ko_times:
                if len(self.ko_times) > 8:
                    self.ko_times.clear()
                self.ko_times[key] = (elapsed, f.reaction in ('fall', 'down') or not f.grounded)
            entry = self.ko_times[key]
            # The renderer pre-seeds a plain start time (float) when the KO lands on a fighter that
            # is already lying down: that KO is on the floor.  Bhutta's own entries are tuples.
            start, floored = entry if isinstance(entry, tuple) else (entry, True)
            if floored:                     # KO already on the floor: hold the prone poses
                if not f.grounded:
                    return 'character/knockback', lib.index_at('character/knockback', elapsed - start)
                return 'character/grounded', lib.index_at('character/grounded', elapsed - start)
            return 'character/defeat', lib.index_at('character/defeat', elapsed - start)
        self.ko_times.pop(key, None)
        if victory:
            return timed('character/victory')
        if f.reaction == 'hit':
            name = 'character/hit_heavy' if f.reaction_duration >= .3 else 'character/hit_light'
            return name, lib.index_at(name, f.reaction_age)
        if f.reaction == 'fall':
            return 'character/knockback', lib.index_at('character/knockback', f.reaction_age)
        if f.reaction == 'down':
            if f.reaction_age < .4:
                return 'character/knockdown', lib.index_at('character/knockdown', f.reaction_age)
            return 'character/grounded', lib.index_at('character/grounded', f.reaction_age - .4)
        if f.reaction == 'getup':
            return 'character/getup', min(3, int(f.reaction_age / GET_UP_SECONDS * 4))
        if f.ability == 'syntax':
            return 'character/skill_syntax_error', min(11, int(f.ability_age * 12))
        if f.ability == 'shadow':
            t = f.ability_age
            if t < .4:
                return 'character/ultimate_activation', min(3, int(t * 10))
            if t < .6:
                return 'character/ultimate_activation', 3            # summoning hold
            return 'character/ultimate_recovery', min(3, int((t - .6) / (SHADOW_SECONDS - .6) * 4))
        if f.guard_stun > 0:
            return 'character/block_impact', min(3, int((.12 - f.guard_stun) / .12 * 4))
        if f.blocking:
            if st['block'] is None:
                st['block'] = elapsed
            return 'character/block', lib.index_at('character/block', elapsed - st['block'])
        st['block'] = None
        if f.attack:
            return self.attack_frame(f)
        if not f.grounded:
            air = elapsed - (st['air'] if st['air'] is not None else elapsed)
            if f.vy < 0:
                if air < .07:
                    return 'character/jump_start', 2                  # push-off
                return 'character/jump_rise', 0 if air < .2 else 1
            return timed('character/fall')
        if st['land'] is not None and elapsed - st['land'] < .2 and not f.moving:
            return 'character/landing', min(3, int((elapsed - st['land']) / .05))
        if f.moving:
            name = 'character/walk_forward' if f.moving * f.facing > 0 else 'character/walk_backward'
            return name, lib.index_at(name, f.anim_time)
        return 'character/idle', lib.index_at('character/idle', f.anim_time)

    def attack_frame(self, f):
        """Attack frames follow the gameplay phases (impact frame == active window)."""
        name = 'character/' + ATTACK_ANIMATION.get(f.attack, 'attack_1_left_punch')
        spec = BHUTTA_ATTACKS.get(f.attack)
        if spec is None:
            return name, 0
        t = f.age
        if name.endswith('kick'):
            if t < spec.startup:
                return name, 0 if t < spec.startup / 2 else 1
            if t < spec.startup + spec.active:
                return name, 2 if t < spec.startup + spec.active / 2 else 3
            return name, 4 if t < spec.startup + spec.active + spec.recovery / 2 else 5
        if t < spec.startup:
            return name, min(2, int(t / spec.startup * 3))
        if t < spec.startup + spec.active:
            return name, 3
        return name, 4

    # ---- renderer interface ---------------------------------------------------------------
    def backdrop(self, s, arena):
        self._arena = arena

    def draw_companions(self, s, arena, elapsed):
        """Behind the actors: ultimate dark energy and the independent shadow clones."""
        self._arena = arena
        for f in arena.fighters:
            if isinstance(f, Bhutta) and f.ability == 'shadow':
                self.draw_dark_energy(s, f)
        for owner, manager in arena.clone_managers.items():
            if isinstance(manager, CloneManager):
                target = arena.fighters[manager.clones[0].target]
                positions = self.clone_preview_positions(target.x)
                for clone, x in zip(manager.clones, positions):
                    if clone.state == 'pending' and not manager.cancelled:
                        # Pending clones are visual previews only, not active fighters or hitboxes.
                        alpha = round(145 * min(1.0, manager.age / .12))
                        facing = 1 if x < target.x else -1
                        self.lib.blit(s, 'clones/idle', 0, x, target.y, facing, alpha)
                for clone in manager.clones:
                    self.draw_clone(s, clone)

    @staticmethod
    def clone_preview_positions(target_x):
        """Four separated silhouettes remain visible even when the target is near a wall."""
        center = max(292, min(WIDTH - 292, target_x))
        return tuple(center + offset for offset in (-240, -120, 120, 240))

    def draw_dark_energy(self, s, f):
        t = f.ability_age
        if t < .3:
            frame = min(2, int(t / .1))
        else:
            frame = 2 + int(t * 10) % 2                                # alternate 2-3 (steady aura)
        alpha = 255 if t < .6 else 255 * max(0.0, 1 - (t - .6) / (SHADOW_SECONDS - .6))
        self.dim.fill((8, 4, 20))
        self.dim.set_alpha(int(90 * (alpha / 255)))
        s.blit(self.dim, (0, 0))
        self.lib.blit(s, 'vfx/ultimate_dark_energy', frame, f.x, FLOOR + 4, f.facing, alpha)

    def draw_clone(self, s, c):
        lib, t = self.lib, c.state_time
        state = c.state
        if state in ('pending', 'gone'):
            return
        if state == 'summon':
            lib.blit(s, 'vfx/clone_spawn', min(3, int(t * 16)), c.spawn_x, FLOOR + 4, c.facing)
            name, index = 'clones/summon', min(3, int(t * 4 / CLONE_TIMES['summon']))
        elif state == 'idle':
            name, index = 'clones/idle', lib.index_at('clones/idle', c.age)
        elif state == 'run':
            name, index = 'clones/run', lib.index_at('clones/run', t)
            lib.blit(s, 'vfx/clone_shadow_trail', int(t * 16) % 4, c.x - c.facing * 52, c.y - 78, c.facing, 200)
        elif state == 'startup':
            name, index = 'clones/attack_startup', min(3, int(t * 4 / CLONE_TIMES['startup']))
        elif state == 'attack':
            name, index = 'clones/attack', min(3, int(t * 4 / CLONE_TIMES['attack']))
        elif state == 'recovery':
            name, index = 'clones/attack_recovery', min(3, int(t * 4 / CLONE_TIMES['recovery']))
        else:                                                          # disappear
            name, index = 'clones/disappear', min(3, int(t * 4 / CLONE_TIMES['disappear']))
        if state != 'disappear':
            pg.draw.ellipse(s, (18, 10, 30), (int(c.x) - 34, FLOOR - 6, 68, 12))
        if state == 'attack' and c.slot == 3 and index >= 1 and self.clone_kick is not None:
            kick = self.clone_kick if c.facing >= 0 else pg.transform.flip(self.clone_kick, True, False)
            s.blit(kick, kick.get_rect(midbottom=(round(c.x), round(c.y))))
        else:
            lib.blit(s, name, index, c.x, c.y, c.facing)
        if state == 'disappear':
            lib.blit(s, 'vfx/clone_disappearance', min(3, int(t * 16)), c.x, c.y - 80, c.facing)

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        self._elapsed = elapsed
        name, index = self.choose(f, hp, elapsed, victory)
        if f.grounded or f.reaction or hp <= 0:
            pg.draw.ellipse(s, (10, 10, 14), (int(f.x) - 46, FLOOR - 8, 92, 16))
        self.lib.blit(s, name, index, f.x, f.y, f.facing)
        if name in ('character/block', 'character/block_impact'):
            # Task 13: the DE10-Lite board guard (code-drawn, see fpga_board.py), gripped at
            # the stabilised forearm position of this frame and mirrored with facing.
            bx = f.x + f.facing * self.lib.frame_dx(name, index)
            flash = max(0.0, min(1.0, f.guard_stun / .12)) if name.endswith('impact') else 0.0
            self.board.draw(s, name, index, bx, f.y, f.facing, flash)

    def sprite(self, s, index, x, y, facing):
        """Old helper: draw an idle frame (index wraps)."""
        n = self.lib.count('character/idle')
        self.lib.blit(s, 'character/idle', index % n, x, y, facing)

    def frame_index(self, f, hp, elapsed, victory=False):
        """(animation, frame) - the named-animation replacement of the old atlas index."""
        return self.choose(f, hp, elapsed, victory)

    def draw_foreground(self, s, arena, elapsed):
        return

    def draw_effects(self, s, arena, elapsed):
        self._arena = arena
        for owner, origin, direction, age in getattr(arena, 'demux_effects', ()):
            if 0 <= owner < len(arena.fighters) and isinstance(arena.fighters[owner], Bhutta):
                self.draw_demux(s, arena, owner, arena.fighters[owner], direction, age)
        for effect in [e for e in arena.ability_objects if isinstance(e, SyntaxErrorBlast) and not e.expired]:
            self.draw_syntax(s, arena, effect, elapsed)
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.character_id != CHARACTER_ID:
                continue
            if event.kind == 'clone_impact':
                p = min(.999, event.age / max(.01, event.life))
                self.lib.blit(s, 'vfx/clone_attack_impact', min(3, int(p * 4)), event.x, event.y, event.direction)

    def draw_demux(self, s, arena, owner, f, direction, age):
        """Task 13: the 1x4 DEMUX that routes the cast into the four shadow clones.

        One input from Bhutta's raised hand -> DEMUX block above him -> four outputs O0-O3, each
        wired to its own clone, with signal pulses travelling input -> block -> output -> clone
        as that clone materialises; select bits S1 S0 count the routed output.  Facing-aware
        (inputs on his back side), text never mirrored, ~1 s then gone (arena ages it out).
        """
        manager = arena.clone_managers.get(owner)
        if age >= DEMUX_SECONDS and not (isinstance(manager, CloneManager) and manager.active):
            return
        fade = min(1.0, age / .1)
        if fade <= 0:
            return
        d = 1 if direction >= 0 else -1
        layer = self.demux_layer
        if layer is None:
            layer = self.demux_layer = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        layer.fill((0, 0, 0, 0))
        bw, bh = 64, 96
        cx = max(140, min(WIDTH - 140, f.x + d * 18))
        cy = FLOOR - 262
        back, front = cx - d * bw / 2, cx + d * bw / 2
        # trapezoid DEMUX symbol: tall input side, short output side
        pts = [(back, cy - bh / 2), (front, cy - bh / 2 + 16), (front, cy + bh / 2 - 16), (back, cy + bh / 2)]
        pg.draw.polygon(layer, (10, 22, 40, 235), pts)
        pg.draw.polygon(layer, GOLD, pts, 3)
        # input: from the hand up into the block's back side
        hand = (f.x + d * 6, FLOOR - 150)
        bend = (back - d * 34, cy)
        pg.draw.lines(layer, (238, 230, 210), False, [hand, (bend[0], hand[1]), bend, (back, cy)], 3)
        k_in = min(1.0, age / .25)                        # input pulse reaches the block
        px = bend[0] + (back - bend[0]) * k_in if age < .25 else None
        if px is not None:
            pg.draw.circle(layer, (255, 255, 255), (round(px), round(cy)), 5)
        # select lines
        sel = min(3, manager.next_slot) if isinstance(manager, CloneManager) else 0
        pg.draw.lines(layer, GOLD, False, [(cx, cy + bh / 2 - 8), (cx, cy + bh / 2 + 14)], 2)
        clones = manager.clones if isinstance(manager, CloneManager) else []
        out_x = front + d * 34
        for i in range(4):
            oy = cy - 36 + i * 24
            on = i == sel and i < len(clones) and not manager.cancelled
            color = VIOLET if on else (70, 60, 100)
            pg.draw.line(layer, color, (front, oy), (out_x, oy), 3)
            pg.draw.circle(layer, color, (round(out_x), round(oy)), 5)
            if i < len(clones) and on:
                c = clones[i]
                if c.state != 'gone':
                    target = arena.fighters[c.target]
                    tx = self.clone_preview_positions(target.x)[i] if c.state == 'pending' else c.x
                    ty = target.y - 150 if c.state == 'pending' else c.y - 150
                    pg.draw.line(layer, (150, 92, 255, 150), (out_x, oy), (tx, ty), 2)
                    k = max(0.0, min(1.0, (age - .2 - .1 * i) / .25))
                    pg.draw.circle(layer, (230, 210, 255), (round(out_x + (tx - out_x) * k),
                                                            round(oy + (ty - oy) * k)), 4)
                    pg.draw.circle(layer, (150, 92, 255, 200), (round(tx), round(ty)), 7, 2)
            if on and age < .2 + .1 * i + .2:             # output-side pulse
                k = (age - .2 - .1 * i) / .2
                pg.draw.rect(layer, (255, 245, 220), (round(front + d * 34 * k) - 4, round(oy) - 3, 8, 6))
        ui = self.ui                                       # labels (never mirrored)
        ui.text(layer, '1x4', cx, cy - 26, 24, GOLD, True, True)
        ui.text(layer, 'DEMUX', cx, cy - 2, 17, (238, 230, 210), True, True)
        ui.text(layer, 'IN', bend[0] - d * 4, cy - 26, 15, (238, 230, 210), True, True)
        ui.text(layer, f'S1 S0 = {sel >> 1}{sel & 1}', cx, cy + bh / 2 + 16, 15, GOLD, True, True)
        for i in range(4):
            oy = cy - 36 + i * 24
            ui.text(layer, f'O{i}', out_x + d * 18, oy - 9, 15,
                    VIOLET if i == sel else (110, 100, 140), True, True)
        layer.set_alpha(int(255 * fade))
        s.blit(layer, (0, 0))
        layer.set_alpha(255)

    def draw_syntax(self, s, arena, e, elapsed):
        """Separate VFX schedule from the README, driven by the effect's own clock."""
        lib, T, t = self.lib, SYNTAX_TIMES, e.age
        caster = e.caster
        d = e.direction
        tx, ty = e.terminal_x, caster.y - 95
        if T['terminal'] <= t < T['explosion'] + .1:
            a = 255 if t < T['explosion'] else 255 * (1 - (t - T['explosion']) / .1)
            frame = min(1, int((t - T['terminal']) * 10))          # 0 -> 1, then the blank monitor
            lib.blit(s, 'vfx/holographic_terminal', frame, tx, ty, d, a)
            if t >= T['code']:
                k = VFX_SCALE['holographic_terminal']
                sx = tx + d * (TERMINAL_SCREEN[0] - 256) * k
                sy = ty + (TERMINAL_SCREEN[1] - 256) * k
                code = min(3, int((t - T['code']) * 10))
                lib.blit(s, 'vfx/programming_code', code, sx, sy, 1, a)    # code is never mirrored
        if e.lock_x is None:
            return
        x = e.lock_x
        if T['warning'] <= t < T['hit']:
            # Telegraph: the real blast area on the floor + the unmirrored warning above it.
            box = pg.Rect(*map(round, e.blast_box()))
            blink = int(t * 14) % 2 == 0
            color = RED if blink else (120, 20, 26)
            for cx, cy, dx, dy in ((box.left, box.top, 1, 1), (box.right, box.top, -1, 1),
                                   (box.left, box.bottom, 1, -1), (box.right, box.bottom, -1, -1)):
                pg.draw.line(s, color, (cx, cy), (cx + dx * 22, cy), 3)
                pg.draw.line(s, color, (cx, cy), (cx, cy + dy * 22), 3)
            wy = max(170, FLOOR - 180)
            wx = max(90, min(WIDTH - 90, x))
            lib.blit(s, 'vfx/syntax_error_warning', lib.index_at('vfx/syntax_error_warning', t - T['warning']), wx, wy, 1)
        if T['glitch'] <= t < T['glitch'] + .25:
            self.glitch_strips(s, x, t)
            lib.blit(s, 'vfx/digital_glitch', min(3, int((t - T['glitch']) * 16)), x, FLOOR - 75, d)
        if T['explosion'] <= t < T['explosion'] + .25:
            lib.blit(s, 'vfx/digital_explosion', min(3, int((t - T['explosion']) * 16)), x, FLOOR - 75, d)
        if T['particles'] <= t < T['particles'] + .25:
            lib.blit(s, 'vfx/digital_particles', min(3, int((t - T['particles']) * 16)), x, FLOOR - 75, d)
        if T['residual'] <= t < T['residual'] + .25:
            lib.blit(s, 'vfx/residual_digital_fragments', min(3, int((t - T['residual']) * 16)), x, FLOOR - 90, d)

    @staticmethod
    def glitch_strips(s, x, t):
        """Engine-side displacement of the target area (the PNG only provides scanlines)."""
        rng = random.Random(int(t * 60))
        left = int(max(0, x - SYNTAX_BLAST_WIDTH / 2 - 10))
        width = int(min(WIDTH, x + SYNTAX_BLAST_WIDTH / 2 + 10) - left)
        if width <= 8:
            return
        top = int(FLOOR - SYNTAX_BLAST_TOP - 10)
        for row in range(top, FLOOR - 6, 9):
            if rng.random() < .45:
                shift = rng.choice((-7, -4, 4, 7))
                height = min(6, FLOOR - row)
                strip = s.subsurface((left, row, width, height)).copy()
                s.blit(strip, (left + shift, row))

    # ---- HUD ------------------------------------------------------------------------------
    def hud(self, s, arena):
        Visuals.hud(self, s, arena)

    def extra_hud(self, s, arena):
        self.clone_hud(s, arena)

    def clone_hud(self, s, arena):
        for owner, manager in arena.clone_managers.items():
            if not isinstance(manager, CloneManager):
                continue
            x = 42 if owner == 0 else WIDTH - 365
            self.ui.text(s, f'SHADOW CLONES  {manager.remaining}', x, 145, 21, VIOLET, bold=True)

    def training_hud(self, s, arena):
        f = arena.fighters[0]
        if isinstance(f, Bhutta) and f.combo_stage:
            self.ui.text(s, f'COMBO {f.combo_stage}/3', 46, 118, 16, GOLD, bold=True)


# ---- cut-in theme: dark violet energy and shadow silhouettes ------------------------------------
def theme_shadow(r, layer, cut, state, stage):
    t = state['t']
    face = state['face_rect']
    rng = random.Random(int(t * 24) + 3)
    if stage == 'back':
        for i in range(9):
            x = face.centerx + (i - 4) * 130 + math.sin(t * 3 + i) * 20
            h = 60 + 40 * math.sin(t * 5 + i * 1.7)
            pg.draw.ellipse(layer, (40, 18, 80, 150), (x - 40, BAND_H - h - 10, 80, h + 30))
        for i in range(4):
            a = (face.centerx + rng.uniform(-320, 320), BAND_H)
            b = (a[0] + rng.uniform(-60, 60), rng.uniform(0, BAND_H * .5))
            pg.draw.line(layer, (150, 92, 255, 200), a, b, 3)
        return
    pg.draw.rect(layer, (120, 70, 230, 120), face.inflate(8, 8), 2)


CutInRenderer.register_theme('shadow', theme_shadow)
