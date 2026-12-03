"""Rendering for Deokho's drill-instructor commands (ATTENTION! / WRONG ANSWER!).

``DeokhoCommandVisuals`` extends the original ``DeokhoVisuals`` (deokho_visuals.py, unchanged):
entrance, parachute, tactical shield, basic attacks, reactions and every original frame are drawn
by the parent class.  This class only adds the command frames and effects:

  assets/deokho_commands/animation_manifest.json  frame paths, per-frame anchors and scales
  deokho_whistle_raise / deokho_attention_whistle  whistle raise / blow       (Deokho, faces right)
  deokho_kick_tuck / deokho_kick_extended          airborne flying kick      (Deokho, faces right)
  deokho_judgment                                  furious judgment gesture  (Deokho, faces right)
  deokho_attention_soundwave                       whistle wave (code-moved)
  deokho_wrong_answer_stamp                        the stamp (never mirrored: readable text)
  pushups/<fighter>/frame_000-003                  kneel, top, middle, bottom (faces right)

Original Deokho frames reused: body 0-2 (fighting stance), 7 (falling), 8 (crouch / landing),
ability 14 (pointing command), ability 15 (military finishing pose).
Opponents keep their own renderer for every pose except the push-ups (``claims_fighter`` hook).
Bubbles, captions, timer, darkening and stamp motion are code-drawn.  Presentation only.
"""
import json
import math
import random
from pathlib import Path
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT
from .cutin_render import CutInRenderer, BAND_H
from .deokho import Deokho
from .deokho_commands import (AttentionCommand, WrongAnswerCommand, ATTENTION_TIMES, TAKEOFF, LANDING,
                              ANSWER_WINDOW, BRANCH_REACT, JUDGMENT, STAMP_DROP, IMPACT_RECOVERY, CAPTIONS,
                              PUSHUP_GET_DOWN, PUSHUP_STEP, PUSHUP_LOOP, pushup_frame)
from .deokho_visuals import DeokhoVisuals, RED, BONE

ROOT = Path(__file__).resolve().parent / 'assets' / 'deokho_commands'
MANIFEST = ROOT / 'animation_manifest.json'
PUSHUP_KEYS = {'professor_bhutta': 'bhutta', 'professor_benoit': 'benoit', 'professor_habtamu': 'habtamu',
               'professor_bellows': 'bellows', 'professor_fatemeh': 'fatemeh', 'junho': 'junho'}
INK = (24, 20, 22)
PAPER = (250, 246, 236)
GOLD = (255, 206, 80)
DIM = (130, 126, 120)
HEAD = 172                       # bubbles sit this far above a fighter's feet


def pushup_key(f):
    key = PUSHUP_KEYS.get(getattr(f, 'character_id', ''))
    if key == 'habtamu' and getattr(f, 'muscular', False):
        return 'habtamu_muscular'
    return key


def stamp_motion(cmd, t):
    """(centre y offset above the floor, x scale, y scale, alpha) of the stamp, or None."""
    if cmd.stamp_at is None or t < cmd.stamp_at:
        return None
    target_y = FLOOR - 150
    if cmd.impact_at is None or t < cmd.impact_at:
        k = min(1.0, (t - cmd.stamp_at) / STAMP_DROP)
        return -120 + (target_y + 120) * k * k, 1.0, 1.0, 255
    a = t - cmd.impact_at
    if a < .12:                                   # squash on impact, then spring back
        q = math.sin(math.pi * a / .12)
        return target_y + 18 * q, 1 + .12 * q, 1 - .22 * q, 255
    fade = max(0.0, min(1.0, (a - .35) / (IMPACT_RECOVERY - .45)))
    return target_y, 1.0, 1.0, int(255 * (1 - fade))


class DeokhoCommandVisuals(DeokhoVisuals):
    def __init__(self, ui):
        super().__init__(ui)
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        load = lambda rel: image_cache.load(ROOT / rel)
        self.cmd = {}
        for name, entry in manifest['deokho'].items():
            self.cmd[name] = self._scaled(load(entry['path']), entry['scale'], entry['anchor'])
        wave, stamp = manifest['effects']['wave'], manifest['effects']['stamp']
        self.wave = self._scaled(load(wave['path']), wave['scale'], wave['anchor'])
        self.stamp = self._scaled(load(stamp['path']), stamp['scale'], stamp['anchor'])
        # Push-up frames (timing: deokho_commands.pushup_frame = manifest order) are loaded only for
        # the actual opponent, on demand: decoding all 28 at fight start froze the VS screen ~0.6 s.
        self.pushup_specs = manifest['pushups']
        self.pushups = {}
        self.cmd_flip = {}
        self.stamp_cache = {}

    def pushup_paths(self, key):
        spec = self.pushup_specs.get(key)
        return [ROOT / fr['path'] for fr in spec['frames']] if spec else []

    def prepare_opponent(self, character_id):
        """Renderer.set_characters: decode this opponent's push-up frames in the background."""
        keys = [k for k in self.pushup_specs if PUSHUP_KEYS.get(character_id) and k.startswith(PUSHUP_KEYS[character_id])]
        image_cache.prefetch([p for k in keys for p in self.pushup_paths(k)])
        # 2026-12-02: scale them now too (fight start); converting + scaling them on the first
        # WRONG ANSWER frame cost ~25 ms mid-ultimate.
        for key in keys:
            self.pushup_frames(key)

    def pushup_frames(self, key):
        frames = self.pushups.get(key)
        if frames is None and key in self.pushup_specs:
            spec = self.pushup_specs[key]
            frames = [self._scaled(image_cache.load(ROOT / fr['path']), spec['scale'], fr['anchor'])
                      for fr in spec['frames']]
            self.pushups[key] = frames
        return frames

    @staticmethod
    def _scaled(image, scale, anchor):
        size = (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
        return pg.transform.smoothscale(image, size), (anchor[0] * scale, anchor[1] * scale)

    def flipped(self, group, key, image_anchor, facing):
        if facing >= 0:
            return image_anchor
        cache_key = (group, key)
        hit = self.cmd_flip.get(cache_key)
        if hit is None:
            image, anchor = image_anchor
            hit = (pg.transform.flip(image, True, False), (image.get_width() - anchor[0], anchor[1]))
            self.cmd_flip[cache_key] = hit
        return hit

    # ---- lookups --------------------------------------------------------------------------------
    def commands(self, arena=None):
        arena = arena or self._arena
        if arena is None:
            return []
        return [e for e in getattr(arena, 'ability_objects', ()) if isinstance(e, (AttentionCommand, WrongAnswerCommand))
                and not e.expired and e.time < 1e8]

    def command_of(self, f):
        for c in self.commands():
            if c.caster is f:
                return c
        return None

    # ---- Deokho's frames during a command -----------------------------------------------------
    def command_frame(self, f):
        """('cmd', name) | ('body', index) | ('ability', index) while commanding, else None."""
        c = self.command_of(f) if f.ability in ('attention', 'wrong_answer') else None
        if c is None:
            return None
        t = c.time
        stance = ('body', (0, 1, 2, 1)[int(f.anim_time * 3) % 4])
        if isinstance(c, AttentionCommand):
            if t < ATTENTION_TIMES['prepare']:
                return ('body', 0)
            if t < ATTENTION_TIMES['raise']:
                return ('cmd', 'whistle_raise')
            if t < ATTENTION_TIMES['blow_end']:
                return ('cmd', 'whistle_blow')
            if c.outcome != 'confirmed':
                return ('cmd', 'whistle_raise') if t < ATTENTION_TIMES['blow_end'] + .12 else stance
            if c.hit_at is None:
                if t < ATTENTION_TIMES['blow_end'] + .05:
                    return ('body', 8)                    # crouch: launch
                if t < c.travel_at:
                    return ('cmd', 'kick_tuck')           # takeoff, leg chambered
                k = (t - c.travel_at) / max(.01, c.travel_time)
                return ('cmd', 'kick_tuck' if k < .25 else 'kick_extended')
            a = t - c.hit_at
            if a < .08:
                return ('cmd', 'kick_extended')           # contact
            if a < LANDING:
                return ('body', 7)                        # dropping to the floor
            if a < LANDING + .12:
                return ('body', 8)                        # landing crouch
            return stance                                 # back to the fighting stance
        phase = c.phase(t)
        if phase in ('question', 'answer', 'branch'):
            return ('ability', 14)                        # pointing at the opponent
        if phase in ('judgment', 'stamp'):
            return ('cmd', 'judgment')
        a = t - c.impact_at
        if a < .35:
            return ('cmd', 'judgment')
        return ('ability', 15) if a < .55 else stance

    def draw_fighter(self, s, f, hp, elapsed, victory=False):
        frame = self.command_frame(f) if hp > 0 and isinstance(f, Deokho) else None
        if frame is None:
            return super().draw_fighter(s, f, hp, elapsed, victory)
        sheet, key = frame
        lift = max(0.0, FLOOR - f.y)
        w = max(40, int(92 - lift * .25))
        pg.draw.ellipse(s, (10, 10, 14), (int(f.x) - w // 2, FLOOR - 8, w, 16))
        if sheet == 'cmd':
            image, anchor = self.flipped('cmd', (key, f.facing), self.cmd[key], f.facing)
            s.blit(image, (round(f.x - anchor[0]), round(f.y - anchor[1])))
        else:
            self.blit(s, sheet, key, f.x, f.y, f.facing)

    # ---- opponents: push-ups (the only pose drawn by this class) --------------------------------
    def pushup_command(self, arena, f):
        for c in self.commands(arena):
            if isinstance(c, WrongAnswerCommand) and c.target is f and c.pushing_up and pushup_key(f) in self.pushup_specs:
                return c
        return None

    def claims_fighter(self, arena, f):
        return self.pushup_command(arena, f) is not None

    def draw_claimed(self, s, arena, f, draw_fn, elapsed):
        c = self.pushup_command(arena, f)
        if c is None:
            draw_fn(s)
            return
        key = pushup_key(f)
        index = pushup_frame(c.pushup_time())
        image, anchor = self.flipped('pushup', (key, index, f.facing), self.pushup_frames(key)[index], f.facing)
        pg.draw.ellipse(s, (10, 10, 14), (int(f.x) - 70, FLOOR - 8, 140, 16))
        s.blit(image, (round(f.x - anchor[0]), round(FLOOR - anchor[1])))

    # ---- renderer passes ------------------------------------------------------------------------
    def draw_companions(self, s, arena, elapsed):
        super().draw_companions(s, arena, elapsed)
        for c in self.commands(arena):
            if not isinstance(c, WrongAnswerCommand) or c.judgment_at is None:
                continue
            t = c.time
            if t < c.judgment_at:
                continue
            if c.impact_at is None:
                k = min(1.0, (t - c.judgment_at) / JUDGMENT)
                alpha = int(150 * k)
            else:
                alpha = int(150 * max(0.0, 1 - (t - c.impact_at) / .45))
            if alpha > 0:
                self.dim.fill((20, 4, 8))
                self.dim.set_alpha(alpha)
                s.blit(self.dim, (0, 0))

    def draw_effects(self, s, arena, elapsed):
        super().draw_effects(s, arena, elapsed)
        rng = random.Random(int(elapsed * 30) + 5)
        for c in self.commands(arena):
            if isinstance(c, AttentionCommand):
                self.draw_attention(s, c, rng, elapsed)
            else:
                self.draw_wrong_answer(s, arena, c, rng, elapsed)
        fx = getattr(arena, 'fx', None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.character_id != 'deokho_kim':
                continue
            p = min(.999, event.age / max(.01, event.life))
            if event.kind == 'attention_kick':
                self.draw_burst(s, event.x, event.y, p, (255, 236, 160), 70)
            elif event.kind == 'stamp_impact':
                self.draw_shockwave(s, event.x, p)

    # ---- ATTENTION! -------------------------------------------------------------------------------
    def draw_attention(self, s, c, rng, elapsed):
        f, t = c.caster, c.time
        blow = ATTENTION_TIMES['raise']
        if blow <= t < ATTENTION_TIMES['blow_end'] + .3:
            mouth = (f.x + f.facing * 26, f.y - 140)
            for i, start in enumerate((blow, blow + .09, blow + .18)):
                a = t - start
                if 0 <= a < .45:
                    k = a / .45
                    x = mouth[0] + f.facing * (30 + 640 * k)
                    image, anchor = self.flipped('wave', f.facing, self.wave, f.facing)
                    size = .55 + .9 * k
                    scaled = pg.transform.smoothscale(image, (max(1, int(image.get_width() * size)),
                                                              max(1, int(image.get_height() * size))))
                    scaled.set_alpha(int(235 * (1 - k)))
                    s.blit(scaled, (round(x - anchor[0] * size), round(mouth[1] - anchor[1] * size)))
            self.speech(s, 'ATTENTION!', f.x, f.y - HEAD - 20, 30, RED)
        target = c.target
        if target is None:
            return
        if c.outcome == 'blocked' and .3 <= t < 1.0:
            self.ui.text(s, 'RESISTED!', int(target.x), int(target.y - HEAD - 26), 24, (142, 226, 255),
                         center=True, bold=True)
        elif c.outcome == 'confirmed' and c.hit_at is None and t >= .3:
            if int(elapsed * 10) % 2 == 0:
                self.ui.text(s, '!', int(target.x), int(target.y - HEAD - 40), 54, GOLD, center=True, bold=True)
            if t >= c.travel_at:                             # speed lines behind the flying kick
                for i in range(6):
                    y = f.y - 40 - i * 14 + rng.uniform(-3, 3)
                    x0 = f.x - f.facing * (60 + rng.uniform(0, 30))
                    pg.draw.line(s, (255, 250, 235), (x0, y), (x0 - f.facing * rng.uniform(50, 120), y), 2)

    # ---- WRONG ANSWER! ----------------------------------------------------------------------------
    def draw_wrong_answer(self, s, arena, c, rng, elapsed):
        f, t, target = c.caster, c.time, c.target
        if target is None:
            return
        if c.answer is None and pushup_key(target) in self.pushup_specs:
            self.pushup_frames(pushup_key(target))           # ready before any NO answer
        phase = c.phase(t)
        tx = max(150, min(WIDTH - 150, target.x))
        top = max(150, target.y - HEAD)
        motion = stamp_motion(c, t)
        if motion is not None:
            self.draw_stamp(s, c, target, motion)
        if phase == 'question':
            self.speech(s, 'ARE YOU TIRED?', f.x, f.y - HEAD - 20, 30, RED)
        elif phase == 'answer':
            self.answer_bubble(s, c, tx, top, True)
        elif c.answered_at is not None and t < c.answered_at + .5 and phase == 'branch':
            word = {'yes': 'YES', 'no': 'NO', 'timeout': '. . .'}[c.answer]
            self.speech(s, word, tx, top - 20, 30, INK)
        if phase in ('branch', 'judgment', 'stamp') and c.answer is not None:
            self.speech(s, CAPTIONS[c.answer], f.x, f.y - HEAD - 20, 30 if c.answer != 'no' else 26, RED)
            a = t - c.answered_at
            if c.answer == 'yes' and a >= BRANCH_REACT * .5:
                self.draw_fear(s, target, a)
            elif c.answer == 'timeout':
                self.draw_confused(s, target, a)
            elif c.answer == 'no' and c.pushing_up:
                pt = c.pushup_time() - PUSHUP_GET_DOWN
                done = 0 if pt < 0 else min(3, int((pt + 3 * PUSHUP_STEP) / (PUSHUP_STEP * len(PUSHUP_LOOP))))
                self.ui.text(s, f'PUSH-UPS  {done}/100', int(tx), int(FLOOR - 118), 22, GOLD, center=True, bold=True)

    def answer_bubble(self, s, c, x, top, live):
        w, h = 260, 112
        rect = pg.Rect(int(x - w / 2), int(top - h - 22), w, h)
        pg.draw.rect(s, PAPER, rect, border_radius=14)
        pg.draw.rect(s, INK, rect, 3, border_radius=14)
        tip = [(x - 14, rect.bottom - 2), (x + 14, rect.bottom - 2), (x, rect.bottom + 18)]
        pg.draw.polygon(s, PAPER, tip)
        pg.draw.lines(s, INK, False, [tip[0], tip[2], tip[1]], 3)
        self.ui.text(s, 'ARE YOU TIRED?', rect.centerx, rect.y + 8, 18, INK, center=True, bold=True, fx=False)
        for i, (choice, label) in enumerate((('yes', '< YES'), ('no', 'NO >'))):
            box = pg.Rect(rect.x + 16 + i * 120, rect.y + 36, 108, 40)
            chosen = live and c.selected == choice
            pg.draw.rect(s, GOLD if chosen else (226, 222, 212), box, border_radius=8)
            pg.draw.rect(s, RED if chosen else DIM, box, 3 if chosen else 2, border_radius=8)
            self.ui.text(s, label, box.centerx, box.y + 8, 22, INK if live else DIM, center=True, bold=True, fx=False)
        if live:
            k = c.remaining / ANSWER_WINDOW
            bar = pg.Rect(rect.x + 16, rect.bottom - 24, rect.width - 32, 10)
            pg.draw.rect(s, (210, 204, 196), bar, border_radius=5)
            fill = bar.copy()
            fill.width = max(0, int(bar.width * k))
            pg.draw.rect(s, RED if k < .34 else (240, 150, 40) if k < .67 else (90, 180, 90), fill, border_radius=5)
            self.ui.text(s, f'{c.remaining:.1f}s', rect.centerx, rect.bottom + 22, 16, BONE,
                         center=True, bold=True)

    def speech(self, s, text, x, y, size, color):
        """High-contrast speech bubble, positioned above its speaker and inside the arena."""
        lines = ['THEN DO', '100 PUSH-UPS!'] if text == 'THEN DO 100 PUSH-UPS!' else [text]
        size = max(size, 30)
        width = max(146, max(self.ui.measure(line, size, True, track=1) for line in lines) + 38)
        width = min(width, WIDTH - 32)
        line_height = size + 3
        height = 22 + line_height * len(lines)
        center = max(width / 2 + 12, min(WIDTH - width / 2 - 12, x))
        bottom = max(178 + height, min(FLOOR - 110, y))
        rect = pg.Rect(round(center - width / 2), round(bottom - height), round(width), height)
        tip_x = max(rect.left + 20, min(rect.right - 20, int(x)))
        tip = [(tip_x - 10, rect.bottom - 2), (tip_x + 10, rect.bottom - 2),
               (max(16, min(WIDTH - 16, int(x))), rect.bottom + 16)]
        shadow = rect.move(4, 5)
        pg.draw.rect(s, (14, 12, 18), shadow, border_radius=12)
        pg.draw.polygon(s, PAPER, tip)
        pg.draw.lines(s, INK, False, [tip[0], tip[2], tip[1]], 3)
        pg.draw.rect(s, PAPER, rect, border_radius=12)
        pg.draw.rect(s, INK, rect, 3, border_radius=12)
        for index, line in enumerate(lines):
            self.ui.text(s, line, rect.centerx, rect.y + 10 + index * line_height, size,
                         color, center=True, bold=True, track=1, fx=False)

    def draw_fear(self, s, target, a):
        for i in range(3):                                   # sweat drops
            k = ((a * 1.6) + i / 3) % 1
            x = target.x + (i - 1) * 22
            y = target.y - HEAD + 30 + k * 60
            pg.draw.circle(s, (150, 210, 255), (int(x), int(y)), 5)
            pg.draw.polygon(s, (150, 210, 255), [(x - 5, y), (x + 5, y), (x, y - 11)])
        for i in range(3):                                   # embarrassed blush lines
            x = target.x - 16 + i * 10
            pg.draw.line(s, (255, 110, 120), (x, target.y - HEAD + 52), (x + 6, target.y - HEAD + 44), 3)

    def draw_confused(self, s, target, a):
        for i in range(2):
            bob = math.sin(a * 6 + i * 2) * 6
            self.ui.text(s, '?', int(target.x - 22 + i * 40), int(target.y - HEAD - 10 + bob), 40 - i * 8,
                         (255, 240, 120), center=True, bold=True)

    def draw_stamp(self, s, c, target, motion):
        cy, sx, sy, alpha = motion
        sx *= 1.15
        sy *= 1.15
        x = c.stamp_x if c.stamp_x is not None else target.x
        image, anchor = self.stamp
        key = (round(sx, 2), round(sy, 2))
        scaled = self.stamp_cache.get(key)
        if scaled is None:
            scaled = pg.transform.smoothscale(image, (max(1, int(image.get_width() * sx)),
                                                      max(1, int(image.get_height() * sy))))
            if len(self.stamp_cache) > 40:
                self.stamp_cache.clear()
            self.stamp_cache[key] = scaled
        if c.impact_at is None:                              # shadow growing on the floor
            k = max(0.0, min(1.0, (cy + 120) / (FLOOR + 30)))
            w = int(80 + 220 * k)
            shadow = pg.Surface((w, 22), pg.SRCALPHA)
            pg.draw.ellipse(shadow, (0, 0, 0, int(60 + 120 * k)), shadow.get_rect())
            s.blit(shadow, (int(x - w / 2), FLOOR - 11))
        scaled.set_alpha(alpha)
        s.blit(scaled, (round(x - anchor[0] * sx), round(cy - anchor[1] * sy)))
        scaled.set_alpha(255)

    def draw_burst(self, s, x, y, p, color, radius):
        r = radius * (.4 + .8 * p)
        for i in range(10):
            a = i * math.tau / 10
            inner, outer = r * .35, r * (1.0 if i % 2 else .7)
            pg.draw.line(s, color, (x + math.cos(a) * inner, y + math.sin(a) * inner),
                         (x + math.cos(a) * outer, y + math.sin(a) * outer), max(1, int(5 * (1 - p))))

    def draw_shockwave(self, s, x, p):
        w = int(120 + 420 * p)
        h = max(6, int(w * .18))
        ring = pg.Surface((w, h), pg.SRCALPHA)
        pg.draw.ellipse(ring, (230, 30, 40, int(220 * (1 - p))), ring.get_rect(), max(2, int(8 * (1 - p))))
        s.blit(ring, (int(x - w / 2), FLOOR - h // 2))
        if p < .4:
            self.draw_burst(s, x, FLOOR - 70, p / .4, (255, 220, 210), 120)


# ---- cut-in theme: red drill-sergeant stripes and question marks --------------------------------
def theme_drill(r, layer, cut, state, stage):
    t = state['t']
    if stage == 'back':
        for i in range(12):
            x = (i * 160 + t * 900) % (WIDTH + 320) - 160
            pg.draw.polygon(layer, (150, 14, 24, 150), [(x, 0), (x + 70, 0), (x - 50, BAND_H), (x - 120, BAND_H)])
        rng = random.Random(int(t * 12) + 3)
        for i in range(6):
            font_x = rng.uniform(40, WIDTH - 40)
            pg.draw.circle(layer, (255, 230, 120, 120), (int(font_x), int(rng.uniform(20, BAND_H - 20))), 4)


CutInRenderer.register_theme('drill', theme_drill)
