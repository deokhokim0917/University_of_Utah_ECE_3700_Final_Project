"""UAC ECE TETRIS: the ECE Lecture Hall edition, with keyboard / FPGA serial support.

Game rules (class Game) are unchanged; everything else is presentation: five professors relay the
blocks across a little stage, the students react, the board is a chalkboard.
Extra controls: M = mute/unmute, F11 = fullscreen.  Options: --port COMx, --mute
"""
import argparse
import random
import sys
import math
import array
import json
import os
import threading
import pygame
import render_cache as _rc


W, H = 1280, 820
COLS, ROWS, CELL = 10, 20, 31
OX, OY = 545, 125
COLORS = [(0, 0, 0), (55, 223, 243), (249, 204, 76), (185, 105, 255),
          (91, 232, 145), (250, 100, 135), (75, 139, 255), (255, 153, 78)]
SHAPES = [
    [(0, 1), (1, 1), (2, 1), (3, 1)],
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
]

class Game:
    def __init__(self):
        self.best = 0
        self.run_id = 0
        self.restart()

    def restart(self):
        self.run_id += 1  # FPGA stopwatch restart epoch
        self.effects = []
        self.shake = 0
        self.flash = 0
        self.combo = -1
        self.board = [[0] * COLS for _ in range(ROWS)]
        self.score = self.lines = 0
        self.level = 1
        self.over = self.paused = False
        self.hold = None
        self.hold_used = False
        self.bag = []
        self.next_id = self.draw_id()
        self.spawn()
        self.fall_ms = 0

    def draw_id(self):
        if not self.bag:
            self.bag = list(range(7))
            random.shuffle(self.bag)
        return self.bag.pop()

    def spawn(self, kind=None):
        self.kind = self.next_id if kind is None else kind
        if kind is None:
            self.next_id = self.draw_id()
        self.cells = SHAPES[self.kind][:]
        self.x, self.y = 3, -1
        if not self.valid(self.cells, self.x, self.y):
            self.over = True

    def valid(self, cells, x, y):
        for dx, dy in cells:
            cx, cy = x + dx, y + dy
            if cx < 0 or cx >= COLS or cy >= ROWS:
                return False
            if cy >= 0 and self.board[cy][cx]:
                return False
        return True

    def move(self, dx, dy):
        if self.over or self.paused:
            return False
        if self.valid(self.cells, self.x + dx, self.y + dy):
            self.x += dx
            self.y += dy
            return True
        if dy > 0:
            self.lock()
        return False

    def rotate(self):
        if self.over or self.paused or self.kind == 1:
            return
        rotated = [(2 - y, x) for x, y in self.cells]
        for offset in (0, -1, 1, -2, 2):
            if self.valid(rotated, self.x + offset, self.y):
                self.cells = rotated
                self.x += offset
                return

    def lock(self):
        for dx, dy in self.cells:
            x, y = self.x + dx, self.y + dy
            if y < 0:
                self.over = True
                return
            self.board[y][x] = self.kind + 1
        full_rows = [i for i, row in enumerate(self.board) if all(row)]
        remaining = [row for row in self.board if not all(row)]
        cleared = ROWS - len(remaining)
        self.board = [[0] * COLS for _ in range(cleared)] + remaining
        if cleared:
            self.combo += 1
            self.shake = min(16, 4 + cleared * 3)
            self.flash = 210
            points = [0, 100, 300, 500, 800][cleared] * self.level
            self.effects.append({'type':'clear', 'rows':full_rows, 'time':0, 'duration':480, 'points':points, 'count':cleared})
            self.lines += cleared
            self.score += [0, 100, 300, 500, 800][cleared] * self.level
            self.level = 1 + self.lines // 10
            self.best = max(self.best, self.score)
        else:
            self.combo = -1
        self.hold_used = False
        self.spawn()

    def hard_drop(self):
        if self.over or self.paused:
            return
        distance = 0
        while self.valid(self.cells, self.x, self.y + 1):
            self.y += 1
            distance += 1
        if distance:
            self.effects.append({'type':'drop', 'cells':[(self.x+dx,self.y+dy) for dx,dy in self.cells], 'distance':distance, 'time':0, 'duration':360, 'color':COLORS[self.kind+1]})
            self.shake = max(self.shake, 3)
        self.score += distance * 2
        self.best = max(self.best, self.score)
        self.lock()

    def swap_hold(self):
        if self.over or self.paused or self.hold_used:
            return
        old = self.hold
        self.hold = self.kind
        self.spawn(old)
        self.hold_used = True

    def action(self, a):
        if a == 'restart':
            self.restart()
        elif a == 'pause':
            if not self.over:
                self.paused = not self.paused
        elif a == 'left':
            self.move(-1, 0)
        elif a == 'right':
            self.move(1, 0)
        elif a == 'down':
            if self.move(0, 1):
                self.score += 1
        elif a == 'rotate':
            self.rotate()
        elif a == 'drop':
            self.hard_drop()
        elif a == 'hold':
            self.swap_hold()

    def tick(self, dt):
        self.effects = [dict(e, time=e['time']+dt) for e in self.effects if e['time']+dt < e['duration']]
        self.shake = max(0, self.shake - dt * .035)
        self.flash = max(0, self.flash - dt)
        if self.paused or self.over:
            return
        self.fall_ms += dt
        interval = max(75, int(780 * (0.83 ** (self.level - 1))))
        if self.fall_ms >= interval:
            self.fall_ms %= interval
            self.move(0, 1)



# =====================================================================
#  PRESENTATION LAYER
#  Everything below is visuals / audio only.  The Game class above is
#  untouched; ArcadeGame merely *announces* what happened (lock, clear,
#  rotate...) so the effects engine can react without altering rules.
# =====================================================================

GOLD = (255, 205, 95)

# (primary, secondary) scenery palettes; they cycle as the level rises.


class ArcadeGame(Game):
    """Same rules as Game; additionally records events for FX / audio.
    The one extra: the secret up-up-down-down-left-right-left-right cheat, which makes every new
    piece an I-piece for 10 seconds of play."""

    cheat_ms = 0

    def draw_id(self):
        if self.cheat_ms > 0:
            return 0                       # 0 = the I-piece; the 7-bag is left alone and resumes afterwards
        return super().draw_id()

    def start_cheat(self, ms=10000):
        if self.over or self.paused or self.cheat_ms > 0:
            return False
        self.cheat_ms = ms
        self.next_id = 0
        self.events.append(('cheat', True))
        return True

    def __init__(self):
        self.events = []
        self.pieces = 0
        self.play_ms = 0
        super().__init__()

    def restart(self):
        self.events = []
        super().restart()
        self.pieces = 0
        self.play_ms = 0
        self.cheat_ms = 0
        self.events.append(('restart',))

    def move(self, dx, dy):
        ok = super().move(dx, dy)
        if ok and dx:
            self.events.append(('move', dx))
        return ok

    def rotate(self):
        before = self.cells[:]
        super().rotate()
        if self.cells != before:
            self.events.append(('rotate',))

    def hard_drop(self):
        if self.over or self.paused:
            return
        d = 0
        while self.valid(self.cells, self.x, self.y + d + 1):
            d += 1
        if d:
            start = [(self.x + dx, self.y + dy) for dx, dy in self.cells]
            self.events.append(('drop', start, d, self.kind))
        super().hard_drop()

    def lock(self):
        cells = [(self.x + dx, self.y + dy) for dx, dy in self.cells]
        kind = self.kind
        lines0, level0, over0 = self.lines, self.level, self.over
        super().lock()
        if self.over and not over0 and self.lines == lines0 and \
                any(cy < 0 for _, cy in cells):
            self.events.append(('gameover',))
            return
        self.pieces += 1
        self.events.append(('lock', cells, kind))
        if self.lines > lines0:
            eff = self.effects[-1]
            self.events.append(('clear', eff['rows'], eff['count'], kind,
                                eff['points'], self.combo))
            if self.level > level0:
                self.events.append(('levelup', self.level))
        if self.over and not over0:
            self.events.append(('gameover',))

    def swap_hold(self):
        used = self.hold_used
        super().swap_hold()
        if self.hold_used and not used:
            self.events.append(('hold',))

    def action(self, a):
        was, s0 = self.paused, self.score
        super().action(a)
        if a == 'down' and self.score == s0 + 1:
            self.events.append(('soft',))
        if self.paused != was:
            self.events.append(('pause', self.paused))

    def tick(self, dt):
        active = not (self.paused or self.over)
        y0 = self.y
        super().tick(dt)
        if active:
            self.play_ms += dt
            if self.cheat_ms > 0:
                self.cheat_ms -= dt
                if self.cheat_ms <= 0:
                    self.cheat_ms = 0
                    self.events.append(('cheat', False))
            if self.y == y0 + 1 and not self.over:
                self.events.append(('gravity',))


# ----------------------------------------------------------------------
#  Small helpers
# ----------------------------------------------------------------------
def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = clamp(t, 0.0, 1.0)
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def scale(c, f):
    return tuple(clamp(int(v * f), 0, 255) for v in c)


def lighten(c, f):
    return tuple(int(v + (255 - v) * f) for v in c)


def ease_out_cubic(t):
    return 1 - (1 - clamp(t, 0, 1)) ** 3


def ease_out_back(t):
    t = clamp(t, 0, 1)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def load_font(size, bold=True):
    return pygame.font.SysFont('consolas,dejavusansmono,couriernew,monospace', size, bold=bold)


def blur(surf, k=4):
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (max(1, w // k), max(1, h // k)))
    return pygame.transform.smoothscale(small, (w, h))


def fast_alpha(surf):
    try:
        return surf.convert_alpha()
    except pygame.error:
        return surf


# ----------------------------------------------------------------------
#  Cached sprites: glows, blocks, frames, panels, text
# ----------------------------------------------------------------------
_glow_cache = {}


def glow_sprite(radius, color):
    """Radial light sprite for additive (BLEND_RGB_ADD) blitting."""
    key = (radius, color)
    spr = _glow_cache.get(key)
    if spr is None:
        if len(_glow_cache) > 1500:
            _glow_cache.clear()
        spr = pygame.Surface((radius * 2, radius * 2))
        spr.fill((0, 0, 0))
        step = max(1, radius // 40)
        for r in range(radius, 0, -step):
            k = (1 - r / radius) ** 1.6
            pygame.draw.circle(spr, (int(color[0] * k), int(color[1] * k), int(color[2] * k)),
                               (radius, radius), r)
        spr = spr.convert()
        _glow_cache[key] = spr
    return spr


def add_glow(surf, cx, cy, radius, color):
    surf.blit(glow_sprite(int(radius), color), (int(cx - radius), int(cy - radius)),
              special_flags=pygame.BLEND_RGB_ADD)


def add_rect(surf, rect, color):
    surf.fill(color, rect, special_flags=pygame.BLEND_RGB_ADD)


def label(surf, font, msg, pos, color=(230, 236, 255)):
    surf.blit(_rc.text(font, str(msg), color), (int(pos[0]), int(pos[1])))


def text_center(surf, font, msg, cx, cy, color):
    img = _rc.text(font, str(msg), color)
    surf.blit(img, (cx - img.get_width() // 2, cy - img.get_height() // 2))


# ----------------------------------------------------------------------
#  Static art: board, overlay (vignette + scanlines), title
# ----------------------------------------------------------------------
BW, BH = COLS * CELL, ROWS * CELL


# ----------------------------------------------------------------------
#  Animated background
# ----------------------------------------------------------------------


# ----------------------------------------------------------------------
#  Particles
# ----------------------------------------------------------------------
class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'max', 'color', 'size', 'grav')

    def __init__(self, x, y, vx, vy, life, color, size=2.0, grav=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max = life
        self.color, self.size, self.grav = color, size, grav


# ----------------------------------------------------------------------
#  Audio (all synthesised in pure Python, no asset files)
# ----------------------------------------------------------------------
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class Audio:
    def __init__(self, muted=False):
        self.ok = False
        self.muted = muted
        self.sfx = {}
        self.music = None
        self.channel = None
        self.volume = 0.0
        self.sr = 22050
        self.channels = 1
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            freq, _fmt, chans = pygame.mixer.get_init()
            self.sr, self.channels = freq, chans
            self.ok = True
            threading.Thread(target=self._build, daemon=True).start()
        except Exception:
            self.ok = False

    # ---- synthesis ----
    def tone(self, freq, dur, wave='sine', vol=.5, attack=.004, decay=6.0, slide=1.0):
        sr = self.sr
        n = max(1, int(sr * dur))
        out = [0.0] * n
        ph = 0.0
        att = max(1.0, attack * sr)
        two_pi = 2 * math.pi
        for i in range(n):
            t = i / n
            ph += freq * (slide ** t) / sr
            p = ph % 1.0
            if wave == 'sine':
                v = math.sin(two_pi * ph)
            elif wave == 'square':
                v = 1.0 if p < .5 else -1.0
            elif wave == 'saw':
                v = 2 * p - 1
            elif wave == 'tri':
                v = 4 * abs(p - .5) - 1
            else:
                v = random.uniform(-1, 1)
            out[i] = v * min(1.0, i / att) * math.exp(-decay * t) * vol
        return out

    @staticmethod
    def mix_in(buf, samples, offset):
        end = min(len(buf), offset + len(samples))
        for i in range(offset, end):
            buf[i] += samples[i - offset]

    def to_sound(self, buf, gain=1.0):
        arr = array.array('h')
        for v in buf:
            s = int(clamp(v * gain, -1.0, 1.0) * 32767)
            arr.append(s)
            if self.channels == 2:
                arr.append(s)
        return pygame.mixer.Sound(buffer=arr.tobytes())

    def seq(self, notes, step, wave='square', vol=.25, decay=5.0):
        """notes: list of midi numbers played back-to-back."""
        total = int(self.sr * step * (len(notes) + 2))
        buf = [0.0] * total
        for i, m in enumerate(notes):
            self.mix_in(buf, self.tone(mtof(m), step * 2.2, wave, vol, decay=decay), int(i * step * self.sr))
        return buf

    def _build(self):
        try:
            tone, sr = self.tone, self.sr
            sfx = {}
            sfx['move'] = self.to_sound(tone(520, .03, 'square', .10, decay=8))
            sfx['rotate'] = self.to_sound(tone(640, .06, 'tri', .22, decay=5, slide=1.6))
            thud = tone(150, .12, 'sine', .55, decay=7, slide=.4)
            self.mix_in(thud, tone(0, .05, 'noise', .12, decay=12), 0)
            sfx['lock'] = self.to_sound(thud)
            whoosh = tone(1100, .22, 'sine', .22, decay=4, slide=.12)
            self.mix_in(whoosh, tone(0, .2, 'noise', .10, decay=7), 0)
            self.mix_in(whoosh, tone(120, .12, 'sine', .5, decay=9, slide=.5), int(.16 * sr))
            sfx['drop'] = self.to_sound(whoosh)
            sfx['hold'] = self.to_sound(self.seq([72, 79], .05, 'tri', .22, 6))
            sfx['pause'] = self.to_sound(self.seq([76, 69], .06, 'square', .12, 7))
            sfx['clear1'] = self.to_sound(self.seq([72, 76, 79], .07, 'square', .20, 5))
            sfx['clear2'] = self.to_sound(self.seq([72, 76, 79, 84], .07, 'square', .20, 5))
            sfx['clear3'] = self.to_sound(self.seq([72, 76, 79, 84, 88], .065, 'square', .20, 4.5))
            sfx['clear4'] = self.to_sound(self.seq([60, 67, 72, 76, 79, 84, 88, 91, 96], .055, 'square', .20, 4))
            sfx['levelup'] = self.to_sound(self.seq([67, 72, 76, 79, 84, 88, 91], .08, 'tri', .30, 3.5))
            sfx['gameover'] = self.to_sound(self.seq([72, 70, 68, 65, 60, 55], .16, 'saw', .18, 2.5))
            sfx['combo'] = self.to_sound(self.seq([79, 84], .05, 'square', .16, 6))
            self.sfx = sfx
            self.music = self.build_music()
        except Exception:
            pass

    def build_music(self):
        sr = self.sr
        step = 60 / 104 / 4            # 16th note
        steps = 64
        buf = [0.0] * int(step * steps * sr)
        chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]   # Am F C G
        roots = [33, 29, 36, 31]
        cache = {}

        def note(m, dur, wave, vol, decay, attack=.004):
            key = (m, dur, wave, vol, decay, attack)
            if key not in cache:
                cache[key] = self.tone(mtof(m), dur, wave, vol, attack, decay)
            return cache[key]

        kick = self.tone(110, .16, 'sine', .50, decay=12, slide=.30)
        hat = self.tone(0, .04, 'noise', .07, decay=22)
        snare = self.tone(0, .13, 'noise', .13, decay=15)
        pattern = [0, 1, 2, 3, 2, 1, 2, 1, 0, 1, 2, 3, 2, 1, 2, 3]
        for bar in range(4):
            base = bar * 16
            chord = chords[bar]
            tones = (chord[0], chord[1], chord[2], chord[0] + 12)
            for m in chord:
                self.mix_in(buf, note(m, step * 15.5, 'sine', .055, .6, .25), int(base * step * sr))
            for s in range(16):
                at = int((base + s) * step * sr)
                self.mix_in(buf, note(tones[pattern[s]] + 12, step * 2, 'square', .07, 9), at)
                if s % 2 == 0:
                    r = roots[bar] + (12 if s % 8 == 6 else 0)
                    self.mix_in(buf, note(r, step * 2, 'tri', .20, 5), at)
                if s % 4 == 0:
                    self.mix_in(buf, kick, at)
                if s % 4 == 2:
                    self.mix_in(buf, hat, at)
                if s in (4, 12):
                    self.mix_in(buf, snare, at)
        peak = max(1e-6, max(abs(v) for v in buf))
        return self.to_sound(buf, .85 / peak)

    # ---- runtime ----
    def toggle(self):
        self.muted = not self.muted

    def play(self, name):
        if self.ok and not self.muted:
            snd = self.sfx.get(name)
            if snd:
                snd.set_volume(.7)
                snd.play()

    def handle(self, events):
        for ev in events:
            k = ev[0]
            if k in ('move', 'rotate', 'hold', 'drop', 'levelup', 'gameover'):
                self.play(k)
            elif k == 'lock':
                self.play('lock')
            elif k == 'clear':
                self.play('clear%d' % clamp(ev[2], 1, 4))
                if ev[5] >= 1:
                    self.play('combo')
            elif k == 'pause':
                self.play('pause')

    def update(self, game, dt):
        if not self.ok:
            return
        if self.music is not None and self.channel is None:
            self.channel = self.music.play(loops=-1)
        if self.music is not None:
            target = 0.0 if self.muted else (.07 if game.paused else (.05 if game.over else .20))
            self.volume += (target - self.volume) * min(1.0, dt / 400)
            self.music.set_volume(self.volume)


# ----------------------------------------------------------------------
#  Renderer + effects engine
# ----------------------------------------------------------------------


class Renderer:
    """Shared state for the stage: fonts, effect lists, the smoothed piece position and the rolling score."""

    def __init__(self, link_label):
        self.link_label = link_label
        self.tiny = load_font(13)
        self.micro = load_font(11)
        self.scene = pygame.Surface((W, H)).convert()
        self.footers = {}
        self.particles, self.fx, self.floats, self.banners = [], [], [], []
        self.vx = self.vy = None
        self.snap = True
        self.disp_score = 0.0
        self.score_pulse = 0.0
        self.last_score = 0
        self.disp_prog = 0.0
        self.rot_flash = 0.0
        self.hold_flash = 0.0
        self.best_start = 0
        self.go_t = 0.0
        self.danger = 0.0

    def reset(self, game):
        self.particles, self.fx, self.floats, self.banners = [], [], [], []
        self.snap = True
        self.disp_score = 0.0
        self.last_score = 0
        self.disp_prog = 0.0
        self.best_start = game.best
        self.go_t = 0.0

    def handle(self, game, events):
        for ev in events:
            k = ev[0]
            if k == 'restart':
                self.reset(game)
            elif k == 'lock':
                self.snap = True
                self.on_lock(ev[1], ev[2])
            elif k == 'drop':
                self.on_drop(ev[1], ev[2], ev[3])
            elif k == 'clear':
                self.on_clear(ev)
            elif k == 'levelup':
                self.on_levelup(ev[1])
            elif k == 'gameover':
                self.go_t = 0.0
                self.on_gameover()
            elif k == 'hold':
                self.snap = True
                self.hold_flash = 1.0
                self.on_hold()
            elif k == 'rotate':
                self.rot_flash = 1.0

    def px(self, cx, cy):
        return OX + cx * CELL, OY + cy * CELL

    def update(self, game, dt):
        dt = min(dt, 50)
        # smoothed piece position (visual only; the logic position is authoritative)
        if self.vx is None or self.snap or game.over:
            self.vx, self.vy = float(game.x), float(game.y)
            self.snap = False
        else:
            self.vx += (game.x - self.vx) * (1 - math.exp(-dt / 26))
            self.vy += (game.y - self.vy) * (1 - math.exp(-dt / 48))
            if abs(game.y - self.vy) > 3:
                self.vy = float(game.y)
        # rolling score
        if game.score != self.last_score:
            if game.score - self.last_score >= 100:
                self.score_pulse = 1.0
            self.last_score = game.score
        self.disp_score += (game.score - self.disp_score) * min(1.0, dt / 140)
        if abs(game.score - self.disp_score) < 1:
            self.disp_score = float(game.score)
        self.score_pulse = max(0.0, self.score_pulse - dt / 500)
        self.rot_flash = max(0.0, self.rot_flash - dt / 160)
        self.hold_flash = max(0.0, self.hold_flash - dt / 500)
        target = (game.lines % 10) / 10
        self.disp_prog += (target - self.disp_prog) * min(1.0, dt / 200)
        if target < self.disp_prog - .5:
            self.disp_prog = target
        top = ROWS
        for i, row in enumerate(game.board):
            if any(row):
                top = i
                break
        want = clamp((7 - top) / 5, 0, 1)
        self.danger += (want - self.danger) * min(1.0, dt / 300)
        if game.over:
            self.go_t += dt
        for f in self.fx:
            f['t'] += dt
        self.fx = [f for f in self.fx if f['t'] < f['dur']]
        for f in self.floats:
            f['t'] += dt
        self.floats = [f for f in self.floats if f['t'] < f['dur']]
        for b in self.banners:
            b['t'] += dt
        self.banners = [b for b in self.banners if b['t'] < b['dur']]
        s = dt / 1000
        drag = .985 ** (dt / 16)
        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.vy += p.grav * s
            p.vx *= drag
            p.x += p.vx * s
            p.y += p.vy * s
            alive.append(p)
        self.particles = alive[-700:]

    def draw_link_pill(self, scene, pill, t):
        pygame.draw.rect(scene, (10, 20, 44), pill, border_radius=pill.h // 2)
        pygame.draw.rect(scene, (51, 100, 160), pill, 1, border_radius=pill.h // 2)
        img = self.tiny.render(self.link_label, True, (190, 225, 250))
        scene.blit(img, (pill.x + 26, pill.centery - img.get_height() // 2))
        led = (80, 255, 160) if (t * 1.4) % 1 < .75 else (30, 110, 70)
        add_glow(scene, pill.x + 13, pill.centery, 10, scale(led, .6))
        pygame.draw.circle(scene, led, (pill.x + 13, pill.centery), 4)

    def draw_footer(self, scene, game):
        if self.muted not in self.footers:
            self.footers[self.muted] = self.build_footer(self.muted)
        scene.blit(self.footers[self.muted], (56, 767))

    muted = False


# =====================================================================
#  THE LECTURE HALL
#  Utah crimson, a chalkboard playfield, five professors who relay the
#  blocks and a cheering section.  Edit the texts below to make it yours.
# =====================================================================
HALL_TITLE = 'UAC Tetris'

UTAH_RED = (190, 30, 45)
CHALK = (238, 238, 228)
PAPER = (245, 240, 224)
INK = (44, 48, 66)

# ------------------------------------------------------------------ what everybody says
# Each professor talks about their own research.  Edit freely - every line is just a string.
PROF_LINES = {'benoit': {'idle': ['Have you started your homework?', 'Study harder.\nYou can do better than this.', 'Read the question\nbefore you answer.', 'Office hours are there\nfor a reason.'], 'worried': ['Slow down.\nThink before you place it.', 'You still have time\nto turn this around.'], 'tetris': 'Excellent work.\nKeep that up.', 'takeover': 'All right, let me try.', 'over': 'Review your mistakes.\nThen try again.'}, 'bellows': {'idle': ['A little practice\nevery day helps.', 'Please put your phone away.', 'One more problem,\nthen we can take a break.', 'Yes, this counts\nas participation.'], 'worried': ['Take a breath.\nOne step at a time.', 'Focus on the next move.'], 'tetris': 'Now that deserves\na round of applause!', 'takeover': 'My turn. Watch closely.', 'over': 'Not your best day.\nCome back prepared.'}, 'bhutta': {'idle': ['Did you get enough sleep?', 'You know more\nthan you think you do.', 'Please do not wait\nuntil the last minute.', 'Any questions before\nwe move on?'], 'worried': ['Stay calm.\nYou can still fix this.', 'Look carefully.\nThere is a better move.'], 'tetris': 'Very good!\nThat is what I wanted.', 'takeover': 'Let me show you\none more example.', 'over': 'Take a break.\nThen give it another try.'}, 'habtamu': {'idle': ['Show your work, please.', 'Understanding matters\nmore than memorizing.', 'A good question\nis always welcome.', 'I can tell who\nhas been practicing.'], 'worried': ['Check your work\none more time.', 'Do not rush\nthe last step.'], 'tetris': 'Excellent improvement.\nKeep practicing.', 'takeover': 'Everyone ready?\nLet us begin.', 'over': 'A mistake is not the end.\nLearn from it.'}, 'fatemeh': {'idle': ['Have you checked\nthe assignment deadline?', 'No, the exam\nis not open book.', 'Do the easy part first.', 'You earned your break.\nAfter this question.'], 'worried': ['Careful.\nWatch where that goes.', 'Think it through.\nYou have got this.'], 'tetris': 'Full marks\nfor that one!', 'takeover': 'Let us work through\nthis together.', 'over': 'See me after class.\nWe will work on it.'}}
CLEAR_LINES = {1: ['Correct!', 'Good work.', 'That is better.'], 2: ['Very good!', 'Nice progress.'], 3: ['Excellent!', 'Keep it up!']}
HOLD_LINES = ['Save that for later.', 'Good planning.']
# about 1 in 40 idle lines is one of these
SECRET_FACTS = ['The deadline is not\na suggestion.', 'Yes, attendance\nstill matters.', 'Enjoy the holidays.\nFinish your homework first.', 'No homework tonight.\nJust kidding.']

# one topic per week; level 1 = week 1
SEMESTER = ['Welcome Back', 'Getting Started', 'Practice Session', 'Homework Review', 'Class Discussion', 'Lab Day', 'Study Group', 'Revision', 'Exam Prep', 'MIDTERM', 'Extra Credit', 'Final Review', 'Almost There', 'Last Lesson', 'FINAL EXAM']
# chalk doodles that appear on the board for each week (and after the final: grad school)
WEEK_DOODLES = [('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', ''), ('', '')]
GRAD_DOODLES = ('', '')


def semester_week(level):
    """(banner title, topic) for a level"""
    if level <= len(SEMESTER):
        return 'WEEK %d' % level, SEMESTER[level - 1]
    return 'GRAD SCHOOL', 'Year %d' % (level - len(SEMESTER))


# the headline and the restart line on the final chalkboard, by grade
GRADE_HEADLINE = {
    'A+': ('GRADUATED\nWITH HONORS', 'press R to start your PhD'),
    'A': ("DEAN'S LIST", 'press R for next semester'),
    'B': ('SOLID B.\nPARENTS: SATISFIED', 'press R for next semester'),
    'C': ("C's GET\nDEGREES", 'press R to try for a B'),
    'D': ('SEE YOU IN\nOFFICE HOURS', 'press R to redeem yourself'),
    'F': ('SEE YOU AGAIN\nNEXT SEMESTER', 'press R to retake the course'),
}
# Deokho's raised hand: (his question, the professor's answer)
CLASS_QUESTIONS = [("Is there a curve?", "Yes. It's a bell curve.\nYou're on the left side."),
                   ("Are the slides posted?", "They've been posted\nsince week 1."),
                   ("Extra credit?", "Clear four lines.\nThat's the extra credit."),
                   ("Will this be on the exam?", "Yes. Everything.\nEven the jokes.")]
DEOKHO_STREAK = {2: 'THE DEOKHO COMBO!', 3: 'DEOKHO TRIPLE THREAT!'}
DEOKHO_STREAK_MAX = 'LEGENDARY!!'
KONAMI = ['up', 'up', 'down', 'down', 'left', 'right', 'left', 'right']


def load_hand(size):
    return pygame.font.SysFont('comicsansms,segoeprint,chalkboard,marker felt,dejavusans', size, bold=True)


def wrap_text(font, text, maxw):
    lines = []
    for para in text.split('\n'):
        cur = ''
        for word in para.split():
            test = (cur + ' ' + word).strip()
            if font.size(test)[0] <= maxw:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def grade_for(score):
    for limit, g in ((10000, 'A+'), (5000, 'A'), (2500, 'B'), (1000, 'C'), (300, 'D')):
        if score >= limit:
            return g
    return 'F'


def chalkify(c):
    return mix(c, CHALK, .6)


_marker_cache = {}


def marker_block(color, size=CELL):
    """A crisp beveled pixel tile, shared by the board, hold and relay."""
    size = max(1, int(size))
    key = (tuple(color), size)
    spr = _marker_cache.get(key)
    if spr is None:
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        edge = mix(color, (16, 18, 29), .78)
        pygame.draw.rect(s, edge, (0, 0, 16, 16))
        pygame.draw.rect(s, color, (1, 1, 14, 14))
        pygame.draw.polygon(s, lighten(color, .58), [(1,1),(14,1),(11,4),(4,4),(4,11),(1,14)])
        pygame.draw.polygon(s, scale(color, .42), [(14,1),(14,14),(1,14),(4,11),(11,11),(11,4)])
        pygame.draw.rect(s, scale(color, .68), (4,4,8,8))
        pygame.draw.rect(s, lighten(color, .10), (5,5,6,6))
        pygame.draw.line(s, lighten(color, .31), (5,5),(10,5))
        pygame.draw.line(s, scale(color, .64), (6,10),(10,10))
        s.set_at((2,2), (255,248,224))
        s.set_at((13,13), edge)
        spr = fast_alpha(pygame.transform.scale(s, (size,size)))
        _marker_cache[key] = spr
    return spr


_ghost_m_cache = {}


def ghost_marker(color):
    spr = _ghost_m_cache.get(color)
    if spr is None:
        s = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        c = lighten(color, .25)
        for i in range(3, CELL - 3, 6):
            pygame.draw.line(s, c, (i, 2), (i + 3, 2), 2)
            pygame.draw.line(s, c, (i, CELL - 3), (i + 3, CELL - 3), 2)
            pygame.draw.line(s, c, (2, i), (2, i + 3), 2)
            pygame.draw.line(s, c, (CELL - 3, i), (CELL - 3, i + 3), 2)
        spr = fast_alpha(s)
        _ghost_m_cache[color] = spr
    return spr


_dust_cache = {}


def dust_sprite(radius, q, color):
    key = (radius, q, color)
    spr = _dust_cache.get(key)
    if spr is None:
        if len(_dust_cache) > 800:
            _dust_cache.clear()
        spr = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(spr, (*color, 40 * q), (radius, radius), radius)
        spr = fast_alpha(spr)
        _dust_cache[key] = spr
    return spr


def vgrad(surf, rect, top, bottom):
    for y in range(rect.h):
        surf.fill(mix(top, bottom, y / max(1, rect.h - 1)), (rect.x, rect.y + y, rect.w, 1))


# ---------------- static scenery ----------------
def spaced(font, text, color, gap=3):
    imgs = [font.render(ch, True, color) for ch in text]
    w = sum(i.get_width() for i in imgs) + gap * (len(text) - 1)
    s = pygame.Surface((w, max(i.get_height() for i in imgs)), pygame.SRCALPHA)
    x = 0
    for i in imgs:
        s.blit(i, (x, 0))
        x += i.get_width() + gap
    return s


def serif(size):
    return pygame.font.SysFont('georgia,rockwell,timesnewroman,dejavuserif', size, bold=True)


GOLD = (238, 196, 98)


def build_banner():
    """crimson masthead: circuit-trace pattern, a seal, serif title, gold trim"""
    s = pygame.Surface((W, 84))
    top, bot = (218, 42, 58), (128, 12, 26)
    vgrad(s, pygame.Rect(0, 0, W, 84), top, bot)
    rng = random.Random(5)
    for _ in range(34):                                       # faint PCB traces
        y = rng.randint(6, 76)
        x = rng.randint(-40, W)
        base = mix(top, bot, y / 84.0)
        col = lighten(base, .13)
        L1, L2 = rng.randint(50, 200), rng.randint(20, 90)
        d = rng.choice((-1, 1)) * rng.randint(8, 20)
        pts = [(x, y), (x + L1, y), (x + L1 + abs(d), y + d), (x + L1 + abs(d) + L2, y + d)]
        pygame.draw.lines(s, col, False, pts, 2)
        pygame.draw.circle(s, col, pts[-1], 4, 2)
        pygame.draw.circle(s, col, pts[0], 3)
    pygame.draw.rect(s, (236, 90, 100), (0, 0, W, 2))
    # seal
    cx, cy = 62, 41
    pygame.draw.circle(s, (70, 6, 16), (cx + 2, cy + 4), 35)
    pygame.draw.circle(s, (248, 240, 220), (cx, cy), 34)
    pygame.draw.circle(s, (150, 18, 32), (cx, cy), 30)
    pygame.draw.circle(s, GOLD, (cx, cy), 27, 2)
    for k in range(12):
        a = k * math.pi / 6
        pygame.draw.circle(s, GOLD, (int(cx + math.cos(a) * 27), int(cy + math.sin(a) * 27)), 2)
    u = serif(40).render('U', True, (250, 244, 228))
    s.blit(serif(40).render('U', True, (84, 8, 20)), (cx - u.get_width() // 2 + 2, cy - u.get_height() // 2 + 3))
    s.blit(u, (cx - u.get_width() // 2, cy - u.get_height() // 2 + 1))
    # text block (laid out from the real font heights so it always fits inside the banner)
    x0 = 112
    size = 38
    while True:
        f1, f2, f3 = serif(12), serif(size), serif(10)
        h1, h2, h3 = f1.size('Ag')[1], f2.size('Ag')[1], f3.size('Ag')[1]
        if h1 + h2 + h3 + 8 <= 74 or size <= 26:
            break
        size -= 2
    y1 = max(1, (79 - (h1 + h2 + h3 + 8)) // 2)
    top_line = spaced(f1, 'UNIVERSITY OF UTAH', GOLD, 5)
    s.blit(top_line, (x0, y1))
    pygame.draw.line(s, GOLD, (x0 + top_line.get_width() + 12, y1 + h1 // 2), (x0 + top_line.get_width() + 150, y1 + h1 // 2), 1)
    y2 = y1 + h1 + 1
    t_sh = f2.render(HALL_TITLE, True, (86, 8, 20))
    t_fg = f2.render(HALL_TITLE, True, (255, 250, 238))
    s.blit(t_sh, (x0 + 3, y2 + 2))
    s.blit(t_fg, (x0, y2))
    tw = t_fg.get_width()
    y3 = y2 + h2 + 1
    pygame.draw.line(s, GOLD, (x0, y3), (x0 + tw, y3), 2)
    s.blit(spaced(f3, 'ELECTRICAL & COMPUTER ENGINEERING', (255, 220, 214), 4), (x0, y3 + 3))
    # trim
    pygame.draw.rect(s, GOLD, (0, 80, W, 2))
    pygame.draw.rect(s, (70, 6, 16), (0, 82, W, 2))
    return s


def build_clock(r=58):
    N = 2 * r + 22
    S = 3
    hs = pygame.Surface((N * S, N * S), pygame.SRCALPHA)
    c = (N * S // 2, N * S // 2)
    R = (r + 10) * S
    for rad, col in ((R, (30, 22, 24)), (R - S, (96, 66, 44)), (R - 3 * S, (176, 134, 78)), (R - 5 * S, (230, 192, 124)),
                     (R - 7 * S, (146, 104, 58)), (R - 9 * S, (44, 32, 28))):
        pygame.draw.circle(hs, col, c, rad)
    dr = r * S
    steps = 26
    for k in range(steps):
        f = k / float(steps - 1)
        pygame.draw.circle(hs, mix((226, 220, 204), (255, 253, 246), f), c, int(dr * (1 - f * .98)))
    pygame.draw.circle(hs, (170, 160, 138), c, dr, S * 2)
    ink = (44, 40, 54)
    for i in range(60):
        a = i * math.pi / 30 - math.pi / 2
        major = i % 5 == 0
        r1, r2 = dr - 3 * S, dr - (11 if major else 6) * S
        pygame.draw.line(hs, ink if major else (110, 106, 120), (c[0] + math.cos(a) * r1, c[1] + math.sin(a) * r1),
                         (c[0] + math.cos(a) * r2, c[1] + math.sin(a) * r2), S * 3 if major else S * 1)
    nf = serif(int(r * (.27 if r >= 52 else .30) * S))
    for h in (range(1, 13) if r >= 52 else (12, 3, 6, 9)):
        a = h * math.pi / 6 - math.pi / 2
        img = nf.render(str(h), True, UTAH_RED if h % 3 == 0 else ink)
        hs.blit(img, (c[0] + math.cos(a) * dr * .70 - img.get_width() / 2, c[1] + math.sin(a) * dr * .70 - img.get_height() / 2))
    for txt, col, dy in (('ECE', UTAH_RED, -.36), ('UTAH', ink, .38)):
        img = spaced(serif(int(r * .13 * S)), txt, col, S * 2)
        hs.blit(img, (c[0] - img.get_width() / 2, c[1] + dr * dy - img.get_height() / 2))
    face = pygame.transform.smoothscale(hs, (N, N))
    gl = pygame.Surface((N * S, N * S), pygame.SRCALPHA)
    R1 = dr * .94
    pts = []
    for a in range(196, 262, 4):
        pts.append((c[0] + R1 * math.cos(math.radians(a)), c[1] + R1 * math.sin(math.radians(a))))
    for a in range(260, 194, -4):
        pts.append((c[0] + R1 * .84 * math.cos(math.radians(a)) + R1 * .09, c[1] + R1 * .84 * math.sin(math.radians(a)) + R1 * .09))
    pygame.draw.polygon(gl, (255, 255, 255, 70), pts)
    glass = pygame.transform.smoothscale(gl, (N, N))
    return face, glass, N


def hand_poly(c, ang, length, width, tail=0.0):
    a = math.radians(ang)
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    b = (c[0] - dx * tail, c[1] - dy * tail)
    m = (c[0] + dx * length * .22, c[1] + dy * length * .22)
    tip = (c[0] + dx * length, c[1] + dy * length)
    return [(b[0] + nx * width * .35, b[1] + ny * width * .35), (m[0] + nx * width * .5, m[1] + ny * width * .5), tip,
            (m[0] - nx * width * .5, m[1] - ny * width * .5), (b[0] - nx * width * .35, b[1] - ny * width * .35)]


def build_gradebook(hand, small):
    w, h = 350, 430
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, PAPER, (0, 0, w, h), border_radius=10)
    for y in range(64, h - 14, 26):
        pygame.draw.line(s, (176, 198, 226), (12, y), (w - 12, y))
    pygame.draw.line(s, (226, 120, 124), (40, 40), (40, h - 6), 2)
    pygame.draw.rect(s, UTAH_RED, (0, 0, w, 40), border_top_left_radius=10, border_top_right_radius=10)
    s.blit(hand[28].render('GRADEBOOK', True, (255, 250, 240)), (16, 1))
    tag = small.render('ECE', True, (255, 214, 214))
    s.blit(tag, (w - tag.get_width() - 16, 13))
    ink = (86, 94, 120)
    for txt, pos in (('POINTS', (54, 47)), ('BEST', (54, 148)), ('WEEK', (54, 226)), ('ERASED', (196, 226)),
                     ('SYLLABUS', (54, 300)), ('LECTURE TIME', (54, 358)), ('SLIDES', (214, 358))):
        s.blit(hand[15].render(txt, True, ink), pos)
    for x in range(54, w - 26, 14):
        pygame.draw.line(s, (170, 176, 196), (x, 214), (x + 7, 214), 2)
    pygame.draw.rect(s, (30, 30, 36), (w // 2 - 20, 416, 40, 7), border_radius=4)
    s.blit(grain((w, h), 44, 236, 255, 64), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return fast_alpha(s)


def build_hold_screen():
    s = pygame.Surface((252, 236), pygame.SRCALPHA)
    pygame.draw.rect(s, (0, 0, 0, 80), (10, 22, 240, 190), border_radius=4)
    fab = pygame.Rect(8, 16, 236, 188)
    vgrad(s, fab, (248, 248, 240), (214, 214, 202))
    pygame.draw.rect(s, (20, 20, 26), fab, 6)
    pygame.draw.rect(s, (255, 255, 255), (fab.x + 6, fab.y + 6, fab.w - 12, 2))
    housing = pygame.Rect(0, 0, 252, 18)
    vgrad(s, housing, (120, 122, 136), (50, 50, 62))
    pygame.draw.rect(s, (24, 24, 30), housing, 2, border_radius=5)
    pygame.draw.rect(s, (190, 192, 206), (6, 2, 240, 2))
    for x in (0, 242):
        pygame.draw.rect(s, (26, 26, 32), (x, 0, 10, 18), border_radius=4)
    bar = pygame.Rect(4, 204, 244, 10)
    vgrad(s, bar, (110, 112, 126), (56, 56, 68))
    pygame.draw.rect(s, (24, 24, 30), bar, 2, border_radius=3)
    pygame.draw.line(s, (214, 200, 170), (126, 214), (126, 226), 2)
    pygame.draw.circle(s, (232, 180, 96), (126, 229), 4)
    pygame.draw.circle(s, (120, 80, 30), (126, 229), 4, 1)
    return s


# ---------------- texture helpers (no numpy needed) ----------------
def mottle(size, seed, lo, hi, cells=(40, 26)):
    """soft large-scale blotches (plaster, wood) - multiply onto a surface"""
    rng = random.Random(seed)
    m = pygame.Surface(cells)
    for y in range(cells[1]):
        for x in range(cells[0]):
            v = rng.randint(lo, hi)
            m.set_at((x, y), (v, v, v))
    return pygame.transform.smoothscale(m, size)


def grain(size, seed, lo, hi, n=96):
    """fine film-grain noise, tiled - multiply onto a surface"""
    rng = random.Random(seed)
    tile = pygame.Surface((n, n))
    for y in range(n):
        for x in range(n):
            v = rng.randint(lo, hi)
            tile.set_at((x, y), (v, v, v))
    g = pygame.Surface(size)
    for y in range(0, size[1], n):
        for x in range(0, size[0], n):
            g.blit(tile, (x, y))
    return g


def wood_fill(surf, rect, base, seed, density=1.0):
    vgrad(surf, rect, lighten(base, .07), scale(base, .88))
    rng = random.Random(seed)
    for _ in range(int(rect.w * rect.h / 240 * density)):
        y = rng.randint(rect.y, rect.bottom - 1)
        x = rng.randint(rect.x - 30, rect.right)
        ln = rng.randint(20, 140)
        c = scale(base, rng.uniform(.8, .95)) if rng.random() < .72 else lighten(base, rng.uniform(.04, .12))
        pygame.draw.line(surf, c, (max(rect.x, x), y), (min(rect.right - 1, x + ln), y))


def raised_panel(s, r, base, seed):
    b = 7
    pygame.draw.rect(s, scale(base, .55), r.inflate(4, 4), 2)
    pygame.draw.polygon(s, lighten(base, .22), [(r.x, r.y), (r.right, r.y), (r.right - b, r.y + b), (r.x + b, r.y + b)])
    pygame.draw.polygon(s, lighten(base, .1), [(r.x, r.y), (r.x + b, r.y + b), (r.x + b, r.bottom - b), (r.x, r.bottom)])
    pygame.draw.polygon(s, scale(base, .6), [(r.x, r.bottom), (r.right, r.bottom), (r.right - b, r.bottom - b), (r.x + b, r.bottom - b)])
    pygame.draw.polygon(s, scale(base, .74), [(r.right, r.y), (r.right, r.bottom), (r.right - b, r.bottom - b), (r.right - b, r.y + b)])
    inner = r.inflate(-2 * b, -2 * b)
    wood_fill(s, inner, lighten(base, .05), seed, .8)
    pygame.draw.line(s, scale(base, .7), inner.topleft, inner.topright)
    pygame.draw.line(s, lighten(base, .2), inner.bottomleft, inner.bottomright)


def scallop(w=280, h=400, col=(255, 222, 160), k=.20):
    """the parabola of light a ceiling can-light throws on a wall (additive)"""
    s = pygame.Surface((w, h))
    s.fill((0, 0, 0))
    n = 16
    for i in range(n):
        f = i / (n - 1.0)
        ew, eh = w * (1 - .72 * f), h * (1.3 - .9 * f)
        pygame.draw.ellipse(s, scale(col, k * (.12 + .88 * f) ** 1.6), (w / 2 - ew / 2, -eh * .42, ew, eh))
    return blur(s, 8)


def build_vignette():
    sw, sh = 32, 21
    v = pygame.Surface((sw, sh))
    for y in range(sh):
        for x in range(sw):
            dx, dy = (x + .5) / sw - .5, (y + .5) / sh - .42
            d = math.sqrt(dx * dx + dy * dy * 1.5)
            g = int(255 * clamp(1.1 - d * .75, .6, 1.0))
            v.set_at((x, y), (g, g, g))
    return pygame.transform.smoothscale(v, (W, H))


def build_bunting():
    lay = pygame.Surface((W, 60), pygame.SRCALPHA)
    shadow = pygame.Surface((W, 60), pygame.SRCALPHA)
    cols = [(246, 240, 222), (196, 30, 46), (44, 44, 58)]
    span = 320

    def sy(x):
        u = ((x % span) - span / 2) / (span / 2)
        return 6 + 9 * (1 - u * u)
    pts = [(x, sy(x)) for x in range(0, W + 1, 4)]
    for i, x in enumerate(range(4, W, 46)):
        y0, y1 = sy(x), sy(x + 40)
        tip = (x + 20, (y0 + y1) / 2 + 25)
        tri = [(x, y0), (x + 40, y1), tip]
        pygame.draw.polygon(shadow, (0, 0, 0, 70), [(px + 3, py + 5) for px, py in tri])
        c = cols[i % 3]
        pygame.draw.polygon(lay, c, tri)
        pygame.draw.polygon(lay, scale(c, .8), [(x + 20, (y0 + y1) / 2), (x + 40, y1), tip])          # fold shading
        pygame.draw.line(lay, lighten(c, .3), (x + 1, y0 + 1), tip, 1)
        pygame.draw.polygon(lay, scale(c, .55), tri, 1)
    pygame.draw.lines(shadow, (0, 0, 0, 60), False, [(px + 2, py + 4) for px, py in pts], 2)
    pygame.draw.lines(lay, (226, 214, 190), False, pts, 2)
    for x in range(0, W + 1, span):
        pygame.draw.circle(lay, (200, 160, 90), (x, int(sy(x))), 3)
    out = pygame.Surface((W, 60), pygame.SRCALPHA)
    out.blit(blur(shadow, 2), (0, 0))
    out.blit(lay, (0, 0))
    return out


def build_seating(s):
    """tiered auditorium seating behind the audience (right side)"""
    x0 = 884
    rows = [(566, .72), (616, .84), (674, .96)]
    back = pygame.Rect(x0, 548, W - x0, 192)                          # rear partition of the tiered section
    vgrad(s, back, (58, 40, 40), (34, 24, 26))
    for i in range(6):
        pygame.draw.line(s, scale((58, 40, 40), .7 + i * .05), (x0, 556 + i), (W, 556 + i))
    cap = pygame.Rect(x0 - 4, 544, W - x0 + 4, 10)
    wood_fill(s, cap, (150, 104, 66), 59, 1.0)
    pygame.draw.line(s, (232, 184, 124), (cap.x, cap.y), (W, cap.y))
    pygame.draw.line(s, (60, 40, 28), (cap.x, cap.bottom), (W, cap.bottom), 2)
    for idx, (top, sc_) in enumerate(rows):
        sh = int(44 * sc_)
        nxt = rows[idx + 1][0] if idx + 1 < len(rows) else 740
        riser = pygame.Rect(x0, top + sh - 6, W - x0, nxt - (top + sh - 6))
        wood_fill(s, riser, (104, 70, 46), 40 + idx, .7)
        pygame.draw.rect(s, (178, 130, 84), (x0, riser.y, W - x0, 3))
        pygame.draw.rect(s, (52, 34, 26), (x0, riser.y + 3, W - x0, 2))
        sw_, gap = int(50 * sc_), int(60 * sc_)
        for k, x in enumerate(range(x0 + 16 + (idx * 13) % (gap // 2), W - 8, gap)):
            r = pygame.Rect(x, top, sw_, sh)
            pygame.draw.rect(s, (30, 14, 20), r.move(2, 3), border_radius=int(11 * sc_))
            back = pygame.Surface(r.size, pygame.SRCALPHA)
            vgrad(back, back.get_rect(), (176, 40, 56), (104, 18, 32))
            mask = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=int(11 * sc_))
            back.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(back, r.topleft)
            pygame.draw.rect(s, (70, 10, 22), r, 2, border_radius=int(11 * sc_))
            pygame.draw.line(s, (214, 90, 104), (r.x + 6, r.y + 3), (r.right - 7, r.y + 3), 2)
            pygame.draw.line(s, (120, 22, 36), (r.centerx, r.y + 8), (r.centerx, r.bottom - 6), 1)
            arm = pygame.Rect(r.right + (gap - sw_) // 2 - int(3 * sc_), r.bottom - int(16 * sc_), int(6 * sc_), int(16 * sc_))
            pygame.draw.rect(s, (46, 32, 26), arm, border_radius=2)
            pygame.draw.rect(s, (120, 84, 54), (arm.x, arm.y, arm.w, 2))
    end = pygame.Rect(x0 - 10, 544, 18, 196)                              # aisle end panel
    wood_fill(s, end, (126, 86, 54), 61, 1.0)
    pygame.draw.rect(s, (60, 40, 28), end, 2, border_radius=4)
    pygame.draw.line(s, (196, 146, 96), (end.x + 3, end.y + 4), (end.x + 3, end.bottom - 4), 2)


def build_lecture_bg(hand):
    s = pygame.Surface((W, H))
    # plaster wall: gradient + soft blotches + fine grain
    vgrad(s, pygame.Rect(0, 0, W, 520), (76, 80, 104), (50, 52, 70))
    s.blit(mottle((W, 520), 7, 214, 255), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    s.blit(grain((W, 520), 9, 236, 255), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    # ceiling can-lights washing the wall
    for x in (150, 395, 645, 885, 1130):
        s.blit(scallop(), (x - 140, 96), special_flags=pygame.BLEND_RGB_ADD)
    # crown moulding under the banner, with its shadow on the wall
    for i in range(12):
        c = mix((24, 20, 28), (64, 66, 88), i / 11.0)
        pygame.draw.line(s, scale(c, .9), (0, 96 + i), (W, 96 + i))
    vgrad(s, pygame.Rect(0, 84, W, 12), (236, 226, 204), (160, 148, 126))
    pygame.draw.line(s, (255, 250, 238), (0, 85), (W, 85))
    pygame.draw.line(s, (120, 108, 90), (0, 90), (W, 90))
    pygame.draw.line(s, (70, 60, 52), (0, 95), (W, 95))
    # wainscot: raised wood panels, chair rail, baseboard
    wood_fill(s, pygame.Rect(0, 520, W, 200), (104, 68, 46), 21, 1.0)
    s.blit(mottle((W, 200), 23, 220, 255, (30, 8)), (0, 520), special_flags=pygame.BLEND_RGB_MULT)
    for i, x in enumerate(range(10, W, 142)):
        raised_panel(s, pygame.Rect(x, 534, 128, 154), (112, 74, 50), 100 + i)
    for i in range(10):                                                    # rail casts a shadow
        pygame.draw.line(s, scale((104, 68, 46), .55 + .045 * i), (0, 522 + i), (W, 522 + i))
    vgrad(s, pygame.Rect(0, 506, W, 16), (206, 156, 100), (134, 90, 56))
    pygame.draw.line(s, (240, 200, 140), (0, 507), (W, 507))
    pygame.draw.line(s, (90, 58, 38), (0, 515), (W, 515))
    pygame.draw.line(s, (60, 38, 26), (0, 521), (W, 521), 2)
    vgrad(s, pygame.Rect(0, 696, W, 24), (88, 58, 40), (60, 40, 28))
    pygame.draw.line(s, (156, 110, 72), (0, 696), (W, 696), 2)
    # wooden floor with plank variation
    rng = random.Random(3)
    y = 720
    while y < H:
        h = 15
        x = -rng.randint(0, 120)
        while x < W:
            ln = rng.randint(140, 260)
            base = scale((152, 106, 66), rng.uniform(.86, 1.06))
            pr = pygame.Rect(x, y, ln, h)
            vgrad(s, pr, lighten(base, .06), scale(base, .9))
            pygame.draw.line(s, scale(base, .62), (x, y), (x, y + h))
            x += ln
        pygame.draw.line(s, (84, 56, 36), (0, y), (W, y))
        y += h
    pygame.draw.line(s, (40, 28, 22), (0, 720), (W, 720), 3)
    s.blit(grain((W, H - 720), 31, 232, 255), (0, 720), special_flags=pygame.BLEND_RGB_MULT)
    # tiered seats for the audience
    build_seating(s)
    s.blit(build_vignette(), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    s.blit(build_banner(), (0, 0))
    s.blit(build_bunting(), (0, 96))
    return s.convert()


def build_wood_frame():
    pad = 26
    fw, fh = BW + 28, BH + 28
    out = pygame.Surface((fw + pad * 2, fh + pad * 2), pygame.SRCALPHA)
    shadow = pygame.Surface(out.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 150), (pad + 6, pad + 10, fw, fh), border_radius=10)
    out.blit(blur(shadow, 6), (0, 0))
    wood = pygame.Surface((fw, fh), pygame.SRCALPHA)
    wood_fill(wood, pygame.Rect(0, 0, fw, fh), (160, 108, 62), 8, 2.2)
    wood.blit(grain((fw, fh), 12, 226, 255, 64), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    mask = pygame.Surface((fw, fh), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, fw, fh), border_radius=10)
    wood.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # bevels: light from the top left
    for i in range(4):
        pygame.draw.line(wood, lighten((160, 108, 62), .35 - i * .07), (8, 2 + i), (fw - 8, 2 + i))
        pygame.draw.line(wood, lighten((160, 108, 62), .2 - i * .04), (2 + i, 8), (2 + i, fh - 8))
        pygame.draw.line(wood, scale((160, 108, 62), .55 + i * .08), (8, fh - 3 - i), (fw - 8, fh - 3 - i))
        pygame.draw.line(wood, scale((160, 108, 62), .62 + i * .07), (fw - 3 - i, 8), (fw - 3 - i, fh - 8))
    for cx_, cy_, dx, dy in ((0, 0, 1, 1), (fw, 0, -1, 1), (0, fh, 1, -1), (fw, fh, -1, -1)):   # mitred corners
        pygame.draw.line(wood, (92, 60, 34), (cx_ + dx * 3, cy_ + dy * 3), (cx_ + dx * 13, cy_ + dy * 13), 2)
    pygame.draw.rect(wood, (66, 42, 26), (0, 0, fw, fh), 2, border_radius=10)
    pygame.draw.rect(wood, (46, 30, 20), (12, 12, fw - 24, fh - 24), 3)
    pygame.draw.rect(wood, (206, 156, 100), (11, fh - 13, fw - 22, 1))
    # chalk tray: chalk sticks + an eraser
    pygame.draw.rect(wood, (40, 26, 18), (14, fh - 10, fw - 28, 3))
    for x, c in ((fw - 124, (242, 240, 230)), (fw - 92, (250, 168, 182)), (fw - 64, (170, 214, 250))):
        pygame.draw.rect(wood, c, (x, fh - 11, 24, 6), border_radius=3)
        pygame.draw.rect(wood, lighten(c, .5), (x + 2, fh - 11, 18, 2), border_radius=1)
    pygame.draw.rect(wood, (60, 70, 96), (24, fh - 14, 46, 10), border_radius=3)
    pygame.draw.rect(wood, (196, 160, 110), (24, fh - 16, 46, 5), border_radius=2)
    out.blit(wood, (pad, pad))
    return fast_alpha(out), pad


def build_chalkboard(hand, doodles=("V = IR", "P = VI")):
    s = pygame.Surface((BW, BH))
    vgrad(s, pygame.Rect(0, 0, BW, BH), (32, 52, 46), (24, 40, 36))
    rng = random.Random(5)
    for _ in range(26):
        w, h = rng.randint(60, 200), rng.randint(20, 70)
        sm = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(sm, (255, 255, 255, 9), sm.get_rect())
        s.blit(sm, (rng.randint(-30, BW - 40), rng.randint(-10, BH - 20)))
    s.blit(grain((BW, BH), 17, 228, 255, 64), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    grid = (54, 78, 70)
    for gx in range(COLS + 1):
        pygame.draw.line(s, grid, (gx * CELL, 0), (gx * CELL, BH))
    for gy in range(ROWS + 1):
        pygame.draw.line(s, grid, (0, gy * CELL), (BW, gy * CELL))
    for txt, pos, ang in ((doodles[0], (18, 74), 6), (doodles[1], (170, 150), -5), ('1 + 1 = 10', (30, 300), 5),
                          ('F = A xor B', (110, 470), -4), ("A'B + AB'", (40, 560), 6)):
        img = pygame.transform.rotozoom(hand[18].render(txt, True, (74, 108, 98)), ang, 1)
        s.blit(img, (max(8, min(pos[0], BW - img.get_width() - 8)), pos[1]))
    col = (74, 108, 98)           # little AND-gate doodle
    gx0, gy0 = 190, 380
    pygame.draw.line(s, col, (gx0, gy0), (gx0 + 20, gy0), 2)
    pygame.draw.line(s, col, (gx0, gy0 + 28), (gx0 + 20, gy0 + 28), 2)
    pygame.draw.line(s, col, (gx0, gy0), (gx0, gy0 + 28), 2)
    pygame.draw.arc(s, col, (gx0, gy0, 40, 28), -math.pi / 2, math.pi / 2, 2)
    pygame.draw.line(s, col, (gx0 - 14, gy0 + 7), (gx0, gy0 + 7), 2)
    pygame.draw.line(s, col, (gx0 - 14, gy0 + 21), (gx0, gy0 + 21), 2)
    pygame.draw.line(s, col, (gx0 + 40, gy0 + 14), (gx0 + 56, gy0 + 14), 2)
    return s.convert()


def build_stamp(hand, letter):
    s = pygame.Surface((110, 110), pygame.SRCALPHA)
    pygame.draw.circle(s, UTAH_RED, (55, 55), 48, 5)
    pygame.draw.circle(s, UTAH_RED, (55, 55), 39, 2)
    img = hand[54].render(letter, True, UTAH_RED)
    s.blit(img, (55 - img.get_width() // 2, 55 - img.get_height() // 2))
    return fast_alpha(pygame.transform.rotozoom(s, -12, 1))


# ---------------------------------------------------------------------
#  CAMEO STUDENTS: the two of you, in the front row
#  Pixel-art characters (drawn at 40x48, scaled x3) + a reaction state
#  machine.  'me' = the hyper gym guy with glasses, 'junho' = the calm one.
#  Later these can be swapped for real sprite sheets.
# ---------------------------------------------------------------------
ME_NAME = 'DEOKHO'
JUNHO_NAME = 'JUNHO'

ME_TALK = ["LEFT! LEFT!", "ROTATE IT!", "Other way!!", "HOLD IT! HOLD!", "Not like that!",
           "Don't stack so high", "Drop it!! DROP IT!"]
JUNHO_TALK = ["Calm down.", "Mhm.", "Skill issue.", "Saw that coming.", "Breathe.", "...", "Cool.", "It's fine."]
ME_CLEAR = {1: 'YEAH!', 2: "LET'S GO!", 3: 'SHEEESH!', 4: 'ECE IS THE BEST!'}
JUNHO_CLEAR = {1: 'nice.', 2: 'good.', 3: '...impressive.', 4: 'ECE. No contest.'}

# hands (hl, hr) and elbows (el, er) in sprite pixels; 'head' = vertical head offset


# ------------------------------------------------------------------ sprite sheets
# One PNG per character, every motion of that character in the same PNG (a grid of equal cells).
# They are drawn by tools/make_sprites.py; layout.json says which cells belong to which motion.
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
PROF_CAST = [('bellows', 'DR. BELLOWS'), ('benoit', 'DR. BENOIT'), ('bhutta', 'DR. BHUTTA'),
             ('fatemeh', 'DR. FATEMEH'), ('habtamu', 'DR. HABTAMU')]
# (x, feet y, scale) for the five spots of the relay: 0 = next to the laptop ... 4 = the thrower
SLOTS = [(70, 690, .92), (178, 598, .80), (356, 594, .82), (450, 684, .94), (262, 748, 1.16)]
CAMEO_SPOT = (364, 760, 1.06)
ANIM_FPS = {'idle': 3, 'talk': 7, 'hold': 2, 'walk': 8, 'cheer': 8, 'clap': 8, 'panic': 10, 'worried': 4,
            'coffee': 2, 'wave': 5, 'sad': 2, 'throw': 14, 'pass': 9, 'catch': 9, 'faint': 4, 'point': 4,
            'facepalm': 2, 'shrug': 2, 'think': 2, 'sip': 2, 'sleep': 1.5, 'startle': 2, 'flex': 3, 'fist': 2,
            'highfive': 5, 'highfive_l': 5, 'raise': 3, 'card': 2, 'phone': 2, 'selfie': 3, 'laugh': 6,
            'smug': 2, 'argue': 5, 'lean': 2, 'ride': 8, 'listen': 3, 'type': 10, 'write': 5, 'probe': 4}
HOLDING = ('hold', 'pass', 'catch')
THROW_RELEASE_MS = 200
THROW_DURATION_MS = 520
PASS_RELEASE_MS = 105
RELAY_FLIGHT_MS = 160
# how the professors take the final grade: (thrower, the other four), what is said, how the students react
GRADE_MOOD = {
    'A+': ('cheer', ('cheer', 'clap', 'wave', 'clap'), "OUTSTANDING!\nDean's List material.", 'cheer'),
    'A': ('cheer', ('clap', 'cheer', 'clap', 'wave'), 'Excellent work!\nA solid A.', 'cheer'),
    'B': ('clap', ('clap', 'wave', 'talk', 'clap'), 'Good job.\nA respectable B.', 'clap'),
    'C': ('shrug', ('shrug', 'think', 'idle', 'shrug'), 'Average...\nStudy a bit more.', 'clap'),
    'D': ('facepalm', ('worried', 'facepalm', 'shrug', 'worried'), 'Hmm. See me\nin office hours.', 'phone'),
    'F': ('sad', ('facepalm', 'sad', 'worried', 'sad'), '...Please come see me\nafter class.', 'phone'),
}
STUDENT_LINES = {'cheer': ("DEAN'S LIST!!", 'ok... impressive.'), 'clap': ('WE PASSED!', 'Told you.'),
                 'phone': ('BRO...', 'Called it.')}
_LAYOUT = {}


def sheet_layout():
    if not _LAYOUT:
        try:
            with open(os.path.join(ASSET_DIR, 'layout.json')) as f:
                _LAYOUT.update(json.load(f))
        except (OSError, ValueError):
            _LAYOUT['_missing'] = True
    return _LAYOUT


class Sheet:
    """A character sheet: all motions of one character in a single PNG."""

    def __init__(self, name):
        self.ok = False
        self.cache = {}
        meta = sheet_layout().get(name)
        try:
            self.img = pygame.image.load(os.path.join(ASSET_DIR, name + '.png')).convert_alpha()
            self.cw, self.ch = meta['cell']
            self.cols, self.anims, self.anch = meta['cols'], meta['anims'], meta['anchors']
            # Optional packed atlas metadata. Legacy grid sheets keep their original geometry.
            self.rects = meta.get('rects')
            self.pivots = meta.get('pivots')
            self.scales = meta.get('scales')
            self.pixel_art = meta.get('pixel_art', False)
            self.crowd = meta.get('students', 0)
            self.ok = True
        except Exception:
            self.ok = False

    def index(self, anim, f, who=0):
        a = self.anims.get(anim) or self.anims['idle']
        if isinstance(a, dict):
            frames = a['frames']
            return frames[f % len(frames)]
        if self.crowd:
            n = len(a) // self.crowd
            return a[who * n + f % n]
        return a[0] + f % a[1]

    def count(self, anim):
        a = self.anims.get(anim) or self.anims['idle']
        if isinstance(a, dict):
            return len(a['frames'])
        return len(a) // self.crowd if self.crowd else a[1]

    def frame_of(self, anim, t_ms, loop=True, who=0):
        a = self.anims.get(anim) or self.anims['idle']
        if isinstance(a, dict):
            durations = a['durations_ms']
            total = sum(durations)
            t = max(0, t_ms) % total if loop else min(max(0, t_ms), total - .001)
            for frame, duration in zip(a['frames'], durations):
                if t < duration:
                    return frame
                t -= duration
            return a['frames'][-1]
        n = self.count(anim)
        f = int(t_ms / 1000.0 * ANIM_FPS.get(anim, 6))
        return self.index(anim, f if loop else min(n - 1, f), who)

    def surf(self, i, sc):
        q = max(1, int(round(sc * 50)))
        s = self.cache.get((i, q))
        if s is None:
            rect = self.rects[i] if self.rects else ((i % self.cols) * self.cw, (i // self.cols) * self.ch,
                                                     self.cw, self.ch)
            cell = self.img.subsurface(pygame.Rect(rect)).copy()
            sc2 = q / 50.0 * (self.scales[i] if self.scales else 1.0)
            if sc2 != 1.0:
                resize = pygame.transform.scale if self.pixel_art else pygame.transform.smoothscale
                cell = resize(cell, (max(1, int(cell.get_width() * sc2)),
                                     max(1, int(cell.get_height() * sc2))))
            s = self.cache[(i, q)] = cell
        return s

    def draw(self, scene, i, cx, feet, sc, alpha=255):
        """Feet of the character stand on (cx, feet). Returns the hand anchors in scene pixels."""
        s = self.surf(i, sc)
        q = max(1, int(round(sc * 50))) / 50.0
        if self.scales:
            q *= self.scales[i]
        px, py = self.pivots[i] if self.pivots else (88, 186)
        s.set_alpha(alpha)
        scene.blit(s, (int(cx - px * q), int(feet - py * q)))
        return self.world_anchors(i, cx, feet, sc)

    def world_anchors(self, i, cx, feet, sc):
        """Use exactly the same pivot and quantized scale as sprite drawing."""
        q = max(1, int(round(sc * 50))) / 50.0
        if self.scales:
            q *= self.scales[i]
        px, py = self.pivots[i] if self.pivots else (88, 186)
        return tuple((cx + (ax - px) * q, feet + (ay - py) * q)
                     for ax, ay in self.anch[i])


def fallback_figure(scene, cx, feet, sc, color):
    pygame.draw.rect(scene, color, (cx - 24 * sc, feet - 110 * sc, 48 * sc, 80 * sc), border_radius=8)
    pygame.draw.circle(scene, (236, 190, 150), (int(cx), int(feet - 130 * sc)), int(22 * sc))
    pygame.draw.rect(scene, (40, 40, 52), (cx - 20 * sc, feet - 30 * sc, 40 * sc, 30 * sc))


# ------------------------------------------------------------------ stage props (drawn once, at sprite scale)
def _fit(surf, sc):
    """scale a prop drawn at sprite pixels to the scale of the station it belongs to"""
    w, h = surf.get_size()
    return pygame.transform.smoothscale(surf, (max(1, int(round(w * sc))), max(1, int(round(h * sc)))))


def _shadow(s, cx, y, rx, ry, a=90):
    sh = pygame.Surface((rx * 2, ry * 2), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, a), sh.get_rect())
    s.blit(sh, (cx - rx, y - ry))


def _slab(s, r, base, edge=(34, 24, 26), hi=.35):
    vgrad(s, r, lighten(base, hi * .5), scale(base, .86))
    pygame.draw.rect(s, lighten(base, hi), (r.x, r.y, r.w, 2))
    pygame.draw.rect(s, edge, r, 2)


def build_stage_floor():
    W_, H_ = 540, 232
    fl = pygame.Surface((W_, H_))
    vgrad(fl, pygame.Rect(0, 0, W_, H_), (192, 144, 94), (136, 96, 60))
    rng = random.Random(11)
    y, step = 0.0, 9.0
    while y < 214:
        iy = int(y)
        pygame.draw.line(fl, (110, 76, 46), (0, iy), (W_, iy))
        pygame.draw.line(fl, (206, 160, 108), (0, iy + 1), (W_, iy + 1))
        x = -rng.randint(0, 90)
        while x < W_:
            pygame.draw.line(fl, (118, 82, 50), (x, iy), (x, min(213, int(y + step))))
            x += int(rng.randint(96, 150) * (.75 + y / 260.0))
        y += step
        step += .55
    for i in range(16):                                   # the wall casts a soft shadow onto the back of the stage
        c = mix((34, 24, 28), (150, 106, 68), i / 15.0)
        pygame.draw.line(fl, c, (0, i), (W_, i))
    for x in range(48):                                   # the chalkboard frame darkens the right edge
        c = scale((150, 106, 68), 1 - .22 * (1 - x / 47.0) ** 2)
        pygame.draw.line(fl, c, (W_ - 1 - x, 16), (W_ - 1 - x, 212))
    pygame.draw.rect(fl, (226, 182, 124), (0, 212, W_, 3))        # front lip
    vgrad(fl, pygame.Rect(0, 215, W_, 17), (110, 74, 46), (58, 38, 28))
    pygame.draw.line(fl, (24, 16, 18), (0, 231), (W_, 231), 2)
    return fl.convert()


def build_cone():
    """soft warm spotlight cone (additive)"""
    W_, H_ = 300, 420
    s = pygame.Surface((W_, H_))
    s.fill((0, 0, 0))
    for y in range(H_):
        u = y / float(H_)
        half = 18 + 128 * u
        inten = (.2 + .8 * u) * .34
        for k in range(10):
            hw = half * (1 - k * .09)
            c = scale((255, 226, 150), inten * (k + 1) / 10.0 * .5)
            pygame.draw.line(s, c, (W_ / 2 - hw, y), (W_ / 2 + hw, y))
    return s.convert()


# ------------------------------------------------------------------ each professor's own station
# A "rig" is the prop that goes with a professor's research.  It is drawn at the professor's feet
# (back layer behind him, front layer in front) and it follows him from slot to slot.
# Coordinates are in sprite pixels relative to the feet; negative y is up.
PW, PH, PAX, PAY = 260, 232, 130, 214
RIG_DX = {'bellows': -18, 'habtamu': -24}
WORK_FALLBACK = {'tune': 'point'}
PROF_WORK = {'benoit': 'tune', 'bellows': 'listen', 'bhutta': 'type', 'habtamu': 'write', 'fatemeh': 'probe'}


def _layers():
    return pygame.Surface((PW, PH), pygame.SRCALPHA), pygame.Surface((PW, PH), pygame.SRCALPHA)


def _p(x, y):
    return (PAX + x, PAY + y)


def _rect(s, x, y, w, h, c, edge=(30, 24, 30), hi=.35, width=2):
    r = pygame.Rect(PAX + x, PAY + y, w, h)
    _slab(s, r, c, edge, hi)
    return r


def build_rig_antenna():
    back, front = _layers()
    _shadow(back, PAX, PAY, 70, 8)
    # yagi antenna on a mast (left) and a small dish (right), joined by coax to the analyser
    _rect(back, -66, -168, 5, 168, (96, 100, 116), (30, 30, 40), .5)
    _rect(back, -96, -170, 56, 5, (150, 154, 170), (30, 30, 40), .5)
    for ex, ln in ((-92, 26), (-82, 20), (-72, 17), (-62, 14), (-52, 12), (-44, 10)):
        pygame.draw.line(back, (210, 214, 226), _p(ex, -167 - ln // 2), _p(ex, -167 + ln // 2), 3)
        pygame.draw.circle(back, (210, 214, 226), _p(ex, -167 - ln // 2), 2)
        pygame.draw.circle(back, (210, 214, 226), _p(ex, -167 + ln // 2), 2)
    _rect(back, 58, -140, 5, 140, (96, 100, 116), (30, 30, 40), .5)
    pygame.draw.ellipse(back, (170, 176, 194), (PAX + 42, PAY - 170, 38, 34))
    pygame.draw.ellipse(back, (24, 24, 32), (PAX + 42, PAY - 170, 38, 34), 2)
    pygame.draw.ellipse(back, (232, 236, 246), (PAX + 47, PAY - 165, 28, 24))
    pygame.draw.line(back, (60, 64, 80), _p(61, -153), _p(82, -178), 3)
    pygame.draw.circle(back, (206, 40, 56), _p(82, -178), 4)
    pygame.draw.lines(back, (30, 30, 36), False, [_p(60, -120), _p(70, -90), _p(64, -66), _p(54, -60)], 3)
    # instrument cart
    _rect(front, -58, -50, 116, 8, (212, 214, 224), (40, 42, 52), .5)
    _rect(front, -52, -42, 104, 36, (70, 78, 98), (20, 22, 32), .25)
    for x in (-46, 4):
        d = pygame.Rect(PAX + x, PAY - 36, 44, 24)
        vgrad(front, d, (92, 100, 122), (62, 70, 90))
        pygame.draw.rect(front, (30, 34, 46), d, 2)
        pygame.draw.rect(front, (190, 194, 206), (d.centerx - 7, d.centery - 2, 14, 4), border_radius=2)
    for x in (-46, 46):
        pygame.draw.circle(front, (30, 30, 36), _p(x, -3), 5)
    # spectrum analyser
    box = _rect(front, -6, -92, 62, 42, (196, 200, 212), (30, 32, 42), .5)
    pygame.draw.rect(front, (8, 18, 22), (PAX, PAY - 87, 38, 26), border_radius=2)
    for k in range(3):
        pygame.draw.circle(front, (60, 64, 80), _p(48, -82 + k * 10), 3)
    pygame.draw.rect(front, (206, 40, 56), (PAX + 2, PAY - 58, 10, 4))
    return back, front, (-30, -54)


def build_rig_speaker():
    back, front = _layers()
    _shadow(back, PAX + 70, PAY, 40, 7)
    cab = _rect(back, 46, -108, 50, 108, (46, 46, 58), (16, 14, 20), .25)
    pygame.draw.circle(back, (22, 22, 28), _p(71, -40), 21)
    pygame.draw.circle(back, (104, 108, 124), _p(71, -40), 19, 3)
    pygame.draw.circle(back, (22, 22, 28), _p(71, -86), 10)
    pygame.draw.circle(back, (104, 108, 124), _p(71, -86), 9, 2)
    pygame.draw.rect(back, (206, 40, 56), (PAX + 52, PAY - 10, 38, 4))
    for i in range(5):
        pygame.draw.rect(back, (70, 74, 90), (PAX + 52 + i * 8, PAY - 106, 5, 3))
    return back, front, (71, -112)


def build_rig_laptop():
    back, front = _layers()
    _shadow(back, PAX, PAY, 66, 8)
    _rect(front, -60, -52, 120, 9, (212, 214, 224), (40, 42, 52), .5)       # standing desk top
    _rect(front, -54, -43, 108, 43, (56, 64, 88), (20, 22, 32), .2)
    for i in range(6):
        pygame.draw.line(front, (36, 42, 62), _p(-40 + i * 16, -34), _p(-40 + i * 16, -10), 2)
    lid = _rect(front, -34, -100, 68, 48, (186, 190, 202), (30, 32, 42), .5)          # back of the laptop lid
    pygame.draw.circle(front, (255, 255, 255), lid.center, 8)
    pygame.draw.circle(front, (206, 40, 56), lid.center, 6)
    stk = ((-30, -96, (60, 200, 120), '{ }'), (6, -96, (250, 200, 60), '</>'), (-30, -78, (90, 150, 240), '0x'),)
    f = load_font(11)
    for x, y, c, t in stk:
        r = pygame.Rect(PAX + x, PAY + y, 26, 15)
        pygame.draw.rect(front, c, r, border_radius=4)
        pygame.draw.rect(front, (24, 20, 28), r, 1, border_radius=4)
        img = f.render(t, True, (20, 20, 28))
        front.blit(img, (r.centerx - img.get_width() // 2, r.centery - img.get_height() // 2))
    pygame.draw.rect(front, (246, 246, 248), (PAX - 52, PAY - 68, 14, 16), border_radius=3)     # coffee
    pygame.draw.rect(front, (24, 20, 28), (PAX - 52, PAY - 68, 14, 16), 1, border_radius=3)
    pygame.draw.rect(front, (112, 70, 44), (PAX - 51, PAY - 67, 12, 4))
    return back, front, (44, -56)


def build_rig_board():
    back, front = _layers()
    _shadow(back, PAX + 82, PAY, 42, 7)
    for x in (54, 108):
        _rect(back, x, -92, 6, 92, (96, 100, 116), (30, 30, 40), .5)
        pygame.draw.circle(back, (30, 30, 36), _p(x + 3, -3), 5)
    brd = pygame.Rect(PAX + 40, PAY - 172, 84, 70)
    vgrad(back, brd, (252, 252, 250), (226, 230, 232))
    pygame.draw.rect(back, (90, 94, 108), brd, 4)
    _rect(back, 46, -90, 72, 7, (150, 154, 170), (30, 30, 40), .5)           # shelf for the block
    nodes = [(82, -156), (64, -140), (100, -140), (55, -124), (73, -124), (91, -124), (109, -124)]
    for a, b in ((0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)):
        pygame.draw.line(back, (60, 70, 120), _p(*nodes[a]), _p(*nodes[b]), 2)
    f = load_font(10)
    for i, (x, y) in enumerate(nodes):
        pygame.draw.circle(back, (255, 255, 255), _p(x, y), 7)
        pygame.draw.circle(back, (60, 70, 120), _p(x, y), 7, 2)
        img = f.render(str((8, 4, 12, 2, 6, 10, 14)[i]), True, (30, 36, 70))
        back.blit(img, (PAX + x - img.get_width() // 2, PAY + y - img.get_height() // 2))
    pygame.draw.rect(back, (206, 40, 56), (PAX + 52, PAY - 106, 10, 3))
    pygame.draw.rect(back, (60, 110, 220), (PAX + 66, PAY - 106, 10, 3))
    return back, front, (82, -94), nodes


def build_rig_circuit():
    back, front = _layers()
    _shadow(back, PAX, PAY, 78, 8)
    _rect(front, -72, -48, 144, 8, (40, 46, 56), (16, 18, 24), .5)           # epoxy bench top
    _rect(front, -66, -40, 132, 40, (186, 192, 204), (30, 32, 42), .35)
    for x in (-60, 6):
        d = pygame.Rect(PAX + x + 6, PAY - 32, 54, 26)
        vgrad(front, d, (206, 212, 222), (172, 178, 192))
        pygame.draw.rect(front, (90, 96, 112), d, 2)
        pygame.draw.rect(front, (50, 54, 66), (d.centerx - 8, d.centery - 2, 16, 4), border_radius=2)
    bb = pygame.Rect(PAX - 46, PAY - 58, 80, 10)                          # breadboard
    pygame.draw.rect(front, (240, 238, 230), bb, border_radius=2)
    pygame.draw.rect(front, (26, 22, 30), bb, 1, border_radius=2)
    for i in range(14):
        pygame.draw.rect(front, (110, 110, 120), (bb.x + 4 + i * 5, bb.y + 3, 2, 4))
    # battery
    pygame.draw.rect(front, (240, 190, 60), (PAX - 42, PAY - 78, 14, 22), border_radius=2)
    pygame.draw.rect(front, (30, 26, 30), (PAX - 42, PAY - 78, 14, 22), 1, border_radius=2)
    pygame.draw.rect(front, (200, 200, 210), (PAX - 38, PAY - 81, 6, 3))
    # resistor
    pygame.draw.rect(front, (222, 190, 140), (PAX - 14, PAY - 70, 22, 10), border_radius=4)
    pygame.draw.rect(front, (30, 26, 30), (PAX - 14, PAY - 70, 22, 10), 1, border_radius=4)
    for i, c in enumerate(((150, 60, 40), (30, 30, 36), (230, 150, 40))):
        pygame.draw.rect(front, c, (PAX - 10 + i * 5, PAY - 70, 3, 10))
    # switch
    pygame.draw.rect(front, (46, 50, 64), (PAX + 20, PAY - 66, 16, 8), border_radius=2)
    pygame.draw.line(front, (220, 70, 70), _p(28, -64), _p(34, -76), 3)
    # multimeter (left end)
    mm = pygame.Rect(PAX - 66, PAY - 86, 24, 34)
    vgrad(front, mm, (250, 210, 70), (216, 170, 40))
    pygame.draw.rect(front, (30, 26, 30), mm, 2, border_radius=3)
    return back, front, (54, -52)


RIG_BUILD = {'benoit': build_rig_antenna, 'bellows': build_rig_speaker, 'bhutta': build_rig_laptop,
             'habtamu': build_rig_board, 'fatemeh': build_rig_circuit}


def draw_note(surf, x, y, col):
    pygame.draw.ellipse(surf, col, (x - 5, y - 3, 10, 7))
    pygame.draw.line(surf, col, (x + 4, y - 1), (x + 4, y - 15), 2)
    pygame.draw.line(surf, col, (x + 4, y - 15), (x + 10, y - 11), 2)


class LectureRenderer(Renderer):
    """Same events and smoothing as Renderer; completely different stage: five professors, one thrower."""
    # ============================================================ the cast: relay, cameos, crowd
    OUT_T = (360, 300, 240, 180, 200)      # ms after a lock when slot s hands its block on
    ARR_T = (580, 520, 460, 400, 340)      # ms after a lock when slot s has the next block in its hands
    CARD = pygame.Rect(900, 112, 350, 430)
    CAMEO_X = {'me': 1026, 'junho': 1130}
    STU = [(950, 735, .62), (1078, 735, .62), (1204, 735, .62), (920, 775, .72), (1078, 775, .72), (1226, 775, .72)]

    def __init__(self, link_label):
        super().__init__(link_label)
        self.hand = {s: load_hand(s) for s in (15, 18, 22, 28, 34, 42, 48, 54, 66)}
        self.static_bg = build_lecture_bg(self.hand)
        self.chalk_cache = {}
        self.set_week(1)
        self.wood, self.wood_pad = build_wood_frame()
        self.book = build_gradebook(self.hand, self.tiny)
        bs = pygame.Surface((self.CARD.w + 44, self.CARD.h + 44), pygame.SRCALPHA)
        pygame.draw.rect(bs, (0, 0, 0, 150), (24, 26, self.CARD.w, self.CARD.h), border_radius=12)
        self.book_shadow = blur(bs, 6)
        self.clock_r = 46
        self.clock_face, self.clock_glass, self.clock_n = build_clock(self.clock_r)
        self.clock_shadow = fast_alpha(self.make_clock_shadow())
        self.hold_screen = build_hold_screen()
        self.stamps = {}
        self.dean = self.make_dean_stamp()
        self.dean_small = pygame.transform.smoothscale(self.dean, (int(self.dean.get_width() * .85), int(self.dean.get_height() * .85)))
        self.shadow = self.make_shadow()
        self.shadows = {}
        self.dim = pygame.Surface((BW, BH), pygame.SRCALPHA)
        self.dim.fill((8, 14, 12, 175))
        self.dim = fast_alpha(self.dim)
        self.sheets = {'prof_' + k: Sheet('prof_' + k) for k, _ in PROF_CAST}
        for k in ('me', 'junho', 'students'):
            self.sheets[k] = Sheet(k)
        self.bubble = None
        self.idle_t = 2500.0
        self.build_props()
        self.make_cast()

    def make_cast(self):
        order = list(range(5))
        random.shuffle(order)                              # a different thrower every run
        self.order = order
        self.pos = {p: list(SLOTS[s]) for s, p in enumerate(order)}
        self.pst = {p: {'anim': None, 'loop': True, 'left': 0.0, 'delay': 0.0, 't': 0.0} for p in range(5)}
        self.cam_p, self.cam_left = None, 0.0
        self.tm, self.tl, self.prev = 0.0, 9999.0, [None] * 5
        self.over_t = 0.0
        self.hanch = {s: ((0, 0), (0, 0), (0, 0)) for s in range(5)}
        self.relay_paths = {}
        self.throw_serial = 0
        self.throwing_prof = None
        self.cm = {k: {'anim': None, 'left': 0.0, 't': 0.0, 'bubble': None, 'hop': 0.0} for k in ('me', 'junho')}
        self.cm_anch = {'me': None, 'junho': None}
        self.stu = [{'anim': None, 'left': 0.0, 'delay': 0.0, 't': 0.0} for _ in range(6)]
        self.stu_anch = [None] * 6
        self.later = []
        self.hf_t = self.no_clear = 0.0
        self.panic = False
        self.cards = None
        self.ask_t = random.uniform(24000, 36000)
        self.argue_t = random.uniform(34000, 50000)
        self.talk_t = {'me': random.uniform(5000, 9000), 'junho': random.uniform(8000, 14000)}
        self.calls = [0, 0]                                # Deokho's backseat calls: [right, total]
        self.eggs = set()
        self.keybuf = []
        self.cheat_t = None
        self.circuit = None
        self.uac_t = self.led_t = self.bug_t = self.clk_t = None
        self.pause_times = []
        self.no_i = 0
        self.clk_extra = 0.0
        self.circuit_next = getattr(self, 'circuit_next', 0)
        self.questions = random.sample(CLASS_QUESTIONS, len(CLASS_QUESTIONS))
        self.set_week(1)
        self.say("Week 1: welcome to class!\n%s throws first." % PROF_CAST[order[4]][1].title(), 3200)

    def make_shadow(self):
        s = pygame.Surface((140, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 90), s.get_rect())
        return fast_alpha(s)

    def shadow_for(self, sc):
        q = int(sc * 20)
        if q not in self.shadows:
            self.shadows[q] = pygame.transform.smoothscale(self.shadow, (int(140 * q / 20), max(4, int(24 * q / 20))))
        return self.shadows[q]

    def make_clock_shadow(self):
        n = self.clock_n
        sh = pygame.Surface((n, n), pygame.SRCALPHA)
        pygame.draw.circle(sh, (0, 0, 0, 90), (n // 2, n // 2), n // 2 - 2)
        return sh

    def make_dean_stamp(self):
        s = pygame.Surface((170, 44), pygame.SRCALPHA)
        pygame.draw.rect(s, UTAH_RED, (2, 2, 166, 40), 4, border_radius=8)
        img = self.hand[22].render("DEAN'S LIST!", True, UTAH_RED)
        s.blit(img, (85 - img.get_width() // 2, 22 - img.get_height() // 2))
        return fast_alpha(pygame.transform.rotozoom(s, 9, 1))

    # ------------------------------------------------------------ small helpers
    def set_week(self, level):
        i = level - 1
        doodles = WEEK_DOODLES[i] if i < len(WEEK_DOODLES) else GRAD_DOODLES
        if doodles not in self.chalk_cache:
            self.chalk_cache[doodles] = build_chalkboard(self.hand, doodles)
        self.chalk_bg = self.chalk_cache[doodles]

    def say(self, text, ms=2400, who=None):
        font = self.hand[18]
        self.bubble = {'lines': wrap_text(font, text, 330), 't': 0.0, 'dur': ms, 'who': who}
        self.idle_t = random.uniform(6500, 11000)

    def at(self, ms, fn):
        self.later.append([ms, fn])

    def group(self, anim, ms, loop=True, skip=()):
        """all professors react together, one after the other (staggered)"""
        for s, p in enumerate(self.order):
            if p in skip:
                continue
            self.pst[p].update(anim=anim, left=float(ms), loop=loop, delay=s * 70.0 + random.uniform(0, 60), t=0.0)

    def cplay(self, key, anim, ms):
        self.cm[key].update(anim=anim, left=float(ms), t=0.0)

    def cbub(self, key, text, ms=1700):
        self.cm[key]['bubble'] = {'text': text, 't': 0.0, 'dur': ms}

    def crowd(self, anim, ms, stagger=80):
        for i, st in enumerate(self.stu):
            st.update(anim=anim, left=float(ms), delay=i * stagger + random.uniform(0, 50), t=0.0)

    def steady(self, game):
        if getattr(game, 'cheat_ms', 0) > 0:
            return [0] * 5
        b = game.bag
        out = [b[-(4 - s)] if len(b) >= 4 - s else -1 for s in range(4)]
        return out + [game.next_id]

    def shown(self, game):
        """which block is in whose hands right now (None = in the air)"""
        st = self.steady(game)
        out = []
        for s in range(5):
            if self.tl < self.OUT_T[s]:
                out.append(self.prev[s])
            elif self.tl < self.ARR_T[s]:
                out.append(None)
            else:
                out.append(st[s])
        return out

    # ------------------------------------------------------------ events
    def reset(self, game):
        super().reset(game)
        self.make_cast()

    def handle(self, game, events):
        super().handle(game, events)
        for ev in events:
            k = ev[0]
            if k == 'lock' and not game.over:
                self.no_i = 0 if ev[2] == 0 else self.no_i + 1
                if self.no_i == 12:
                    self.prof_say('habtamu', 'Still waiting for the right piece?\nBe patient.')
                # The model has already spawned: shift its queue back one place
                # so the held piece and the outgoing flight have the same color.
                self.prev = self.steady(game)[1:] + [game.kind]
                self.tl = 0.0
                self.relay_paths.clear()
                self.throw_serial += 1
                self.throwing_prof = self.order[4]
                self.fx.append({'type': 'flight', 'kind': game.kind,
                                't': -THROW_RELEASE_MS, 'dur': 300,
                                'prof': self.throwing_prof})
                th = self.pst[self.throwing_prof]
                th.update(anim='throw', loop=False, left=float(THROW_DURATION_MS), delay=0.0,
                          t=0.0, held_kind=game.kind)
            elif k == 'clear':
                self.on_clear_cast(game, ev)
            elif k == 'levelup':
                old = self.order
                self.order = [old[4]] + old[:4]            # the thrower steps back, the next one walks forward
                self.pst[self.order[4]]['left'] = 0.0
                self.set_week(ev[1])
                title, topic = semester_week(ev[1])
                if ev[1] > len(SEMESTER):
                    self.say("You're still here?\nWelcome to grad school.", 3200)
                else:
                    self.say('%s: %s!\n%s' % (title.title(), topic, self.line_for(self.order[4], 'takeover')), 3400)
                if topic == 'MIDTERM':
                    self.at(1800, lambda: (self.cplay('me', 'panic', 1800), self.cbub('me', "I DIDN'T STUDY!!", 1800)))
                    self.at(2600, lambda: self.cbub('junho', 'I did.', 1600))
                self.group('wave', 1300, skip=(self.order[4], self.throwing_prof))
                for key in ('me', 'junho'):
                    self.cplay(key, 'selfie', 1900)
                self.cbub('me', 'SELFIE!', 1500)
                self.cbub('junho', 'click.', 1500)
                self.crowd('cheer', 900)
            elif k == 'hold':
                self.say(random.choice(HOLD_LINES), 1800)
            elif k == 'gameover':
                self.over_t = self.tm
                self.final_grade = grade_for(game.score)
                _, _, line, crowd_anim = GRADE_MOOD[self.final_grade]
                if self.final_grade in ('D', 'F'):
                    line = self.line_for(self.order[4], 'over') or line
                self.say(line, 99999)
                self.crowd(crowd_anim, 99999, 110)
                for key in ('me', 'junho'):
                    self.cplay(key, crowd_anim, 99999)
                me_line, jn_line = STUDENT_LINES[crowd_anim]
                self.cbub('me', me_line, 7000)
                if crowd_anim == 'phone' and self.calls[1]:
                    jn_line = "Your calls: %d for %d." % tuple(self.calls)
                self.cbub('junho', jn_line, 7000)
            elif k == 'cheat':
                if ev[1]:
                    self.cheat_t = 0.0
                    self.say('Wait... why is everyone\nthrowing I-pieces?', 3000)
                    self.cplay('me', 'cheer', 1600)
                    self.cbub('me', 'FREE I-PIECES!!', 1800)
                    self.at(900, lambda: self.cbub('junho', 'This is illegal.', 1800))
                else:
                    self.say('Academic integrity office\nhas been notified.', 3000)
                    self.cbub('junho', 'Busted.', 1800)
                    self.cplay('me', 'facepalm', 1400)
            elif k == 'pause':
                if ev[1]:
                    self.pause_times = [x for x in self.pause_times if self.tm - x < 8000] + [self.tm]
                    if len(self.pause_times) >= 3:
                        self.pause_times = []
                        self.prof_say('bhutta', 'Another break?\nBack to work, please.', 2600)
                    else:
                        self.say('Coffee break!\nBack in five minutes.', 2400)
                else:
                    self.say('Back to work, everyone!', 2400)

    def on_clear_cast(self, game, ev):
        n, combo = int(clamp(ev[2], 1, 4)), ev[5]
        self.no_clear = 0.0
        th = self.order[4]
        self.say(self.line_for(th, 'tetris') if n == 4 else random.choice(CLEAR_LINES[n]), 2400)
        if n == 4:                                         # Tetris: someone steps forward for a cameo
            self.cam_p = random.choice([p for p in range(5) if p != th])
            self.cam_left = 2800.0
            self.pst[self.cam_p].update(anim='cheer', loop=True, left=2800.0, delay=0.0, t=0.0)
            self.group('cheer', 1700, skip=(self.cam_p, th))
            # Replacing this state immediately used to cancel the overhand throw.
            serial = self.throw_serial
            def cheer_after_throw():
                if self.throw_serial == serial:
                    self.pst[th].update(anim='cheer', loop=True, left=1500.0, delay=0.0, t=0.0)
            self.at(900, cheer_after_throw)
        else:
            self.group('clap' if n == 1 else 'cheer', 900 + n * 250, skip=(th,))
        # the two students
        self.cplay('me', 'cheer', 700 + n * 300)
        streak = combo + 1
        self.cbub('me', DEOKHO_STREAK.get(streak, DEOKHO_STREAK_MAX) if streak >= 2 else ME_CLEAR[n], 1600)
        woke = self.cm['junho']['anim'] == 'sleep'
        if woke:
            self.cplay('junho', 'startle', 700)
            self.at(700, lambda: self.cplay('junho', 'clap', 600 + n * 250))
        else:
            self.cplay('junho', 'clap', 700 + n * 250)
        self.cbub('junho', 'I am awake!' if woke else JUNHO_CLEAR[n], 1700)
        if n == 4:
            self.at(1100, lambda: self.cplay('me', 'flex', 1500))
        self.crowd('cheer' if n > 1 else 'clap', 1000 + n * 200)
        # judge score cards
        self.at(1500, lambda: self.show_cards(n))
        if combo >= 1 or n == 4:
            self.hf_t = 3600.0 if n == 4 else 1900.0
        if not any(any(row) for row in game.board):
            self.perfect_clear()

    def show_cards(self, n):
        self.cards = {'t': 0.0, 'dur': 1700.0, 'me': 10 if n >= 3 else 9, 'junho': 10 if n == 4 else 8}
        self.cplay('me', 'card', 1700)
        self.cplay('junho', 'card', 1700)

    # ------------------------------------------------------------ who says what
    def prof_key(self, p):
        return PROF_CAST[p][0]

    def line_for(self, p, kind):
        return PROF_LINES.get(self.prof_key(p), {}).get(kind)

    def prof_say(self, key, text, ms=2600):
        """a specific professor (by research key) says something"""
        for p, (k, _) in enumerate(PROF_CAST):
            if k == key:
                self.say(text, ms, who=p)
                return

    def idle_line(self):
        if random.random() < 1 / 40:
            return self.order[4], random.choice(SECRET_FACTS)
        speakers = [p for p in range(5) if p != self.cam_p]
        p = random.choice(speakers)
        kind = 'worried' if self.danger > .5 else 'idle'
        return p, random.choice(self.line_for(p, kind) or ['Any questions?'])

    # ------------------------------------------------------------ secret keys
    def on_key(self, name, game=None):
        self.keybuf = (self.keybuf + [name])[-12:]
        if self.keybuf[-len(KONAMI):] == KONAMI:
            self.keybuf = []
            if game is not None:
                game.start_cheat()
        elif self.keybuf[-3:] == ['e', 'c', 'e']:
            self.keybuf = []
            self.circuit = {'kind': self.circuit_next % 3, 't': 0.0}
            self.circuit_next += 1
        else:
            self.check_typed()

    # ------------------------------------------------------------ more typed secrets
    def typed(self, word):
        return ''.join(k if len(k) == 1 else '-' for k in self.keybuf).endswith(word)

    def start_uac(self):
        self.uac_t = 0.0
        self.say('Go Utes!\nWelcome to the Utah Asia Campus!', 3200)
        self.group('cheer', 2200)
        self.crowd('cheer', 2000, 90)
        for key in ('me', 'junho'):
            self.cplay(key, 'cheer', 1800)
        self.cbub('me', 'GO UTES!!', 1800)
        self.cbub('junho', 'go utes.', 1800)
        for _ in range(90):
            self.particles.append(Particle(OX + random.random() * BW, OY - 10, random.uniform(-90, 90),
                                           random.uniform(30, 220), random.uniform(1200, 2200),
                                           random.choice((UTAH_RED, (255, 255, 255), UTAH_RED)),
                                           random.uniform(2.4, 4.2), 150))

    def draw_uac(self, layer):
        """U-A-C: a big Utah-red block 'U' stacks itself on the chalkboard"""
        if self.uac_t is None:
            return
        t = self.uac_t
        if t > 6500:
            self.uac_t = None
            return
        U = ['XX....XX', 'XX....XX', 'XX....XX', 'XX....XX', 'XX....XX', 'XX....XX', '.XXXXXX.', '..XXXX..']
        cells = [(x, y) for y, row in enumerate(U) for x, ch in enumerate(row) if ch == 'X']
        cells.sort(key=lambda c: (-c[1], c[0]))               # build it from the bottom up, like Tetris
        sz = 28
        ox, oy = (BW - 8 * sz) // 2, 150
        fade = 1.0 if t < 5600 else 1 - (t - 5600) / 900
        surf = pygame.Surface((BW, BH), pygame.SRCALPHA)
        blk = marker_block(UTAH_RED, sz)
        for i, (x, y) in enumerate(cells):
            appear = t - i * 45
            if appear <= 0:
                break
            drop = (1 - ease_out_cubic(min(1, appear / 260))) * 120
            surf.blit(blk, (ox + x * sz, int(oy + y * sz - drop)))
        if t > len(cells) * 45 + 300:
            img = self.hand[22].render('UTAH ASIA CAMPUS', True, CHALK)
            surf.blit(img, (BW // 2 - img.get_width() // 2, oy + 8 * sz + 16))
            img = self.hand[18].render('Electrical & Computer Eng.', True, (250, 214, 110))
            surf.blit(img, (BW // 2 - img.get_width() // 2, oy + 8 * sz + 46))
        surf.set_alpha(int(255 * fade))
        layer.blit(surf, (0, 0))

    def draw_led(self, layer, game):
        """L-E-D: every block on the board lights up like an LED matrix, with a chase pattern"""
        if self.led_t is None:
            return
        t = self.led_t
        if t > 6000:
            self.led_t = None
            return
        fade = 1.0 if t < 5200 else 1 - (t - 5200) / 800
        v = int(255 - 150 * fade)
        layer.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        step = int(t / 110)
        for y in range(ROWS):
            for x in range(COLS):
                v = game.board[y][x]
                if v:
                    on = (x + y + step) % 4 == 0
                    col = scale(COLORS[v], (.75 if on else .32) * fade)
                    add_glow(layer, x * CELL + CELL / 2, y * CELL + CELL / 2, 26 if on else 18, col)

    def draw_bug(self, scene):
        """B-U-G: a moth flutters across the board (the first computer bug, 1947, was a real moth)"""
        if self.bug_t is None:
            return
        t = self.bug_t
        if t > 4200:
            self.bug_t = None
            self.prof_say('habtamu', 'Who let that in?\nOpen a window, please.')
            return
        u = t / 4200.0
        x = OX - 30 + (BW + 60) * u
        y = OY + 220 + math.sin(u * 9) * 60 + math.sin(u * 23) * 12
        flap = abs(math.sin(t / 45.0))
        moth = pygame.Surface((60, 50), pygame.SRCALPHA)
        X, Y = 30, 30
        body = (90, 74, 60)
        wing = (196, 176, 140)
        for sgn in (-1, 1):
            w = 18 * (.35 + .65 * flap)
            pygame.draw.ellipse(moth, wing, (X - 4 + sgn * 2 - (w if sgn < 0 else 0), Y - 16, w, 18))
            pygame.draw.ellipse(moth, (120, 100, 80), (X - 4 + sgn * 2 - (w if sgn < 0 else 0), Y - 16, w, 18), 1)
            pygame.draw.ellipse(moth, scale(wing, .85), (X - 2 + sgn * 2 - (w * .7 if sgn < 0 else 0), Y - 2, w * .7, 12))
        pygame.draw.ellipse(moth, body, (X - 4, Y - 14, 8, 22))
        pygame.draw.line(moth, body, (X - 1, Y - 14), (X - 6, Y - 24), 1)
        pygame.draw.line(moth, body, (X + 1, Y - 14), (X + 6, Y - 24), 1)
        moth = pygame.transform.rotozoom(moth, math.sin(t / 300.0) * 15, 1.7)
        scene.blit(moth, (int(x - moth.get_width() / 2), int(y - moth.get_height() / 2)))

    CLK_RAMP, CLK_END = 3400.0, 5600.0

    def clk_heat(self):
        """0..1 how hot the overclocked wall clock is"""
        if self.clk_t is None:
            return 0.0
        if self.clk_t < self.CLK_RAMP:
            return (self.clk_t / self.CLK_RAMP) ** 1.5
        return max(0.0, 1 - (self.clk_t - self.CLK_RAMP) / (self.CLK_END - self.CLK_RAMP))

    def update_clk(self, dt):
        if self.clk_t is None:
            return
        t = self.clk_t
        if t < self.CLK_RAMP:
            u = t / self.CLK_RAMP
            self.clk_extra += dt * (4 + 220 * u * u) / 1000.0      # hands spin faster and faster
            self.tm += dt * 1.5 * u                                 # everybody moves in fast-forward
            if random.random() < u * .6:                            # smoke from the clock
                self.particles.append(Particle(362 + random.uniform(-30, 30), 140, random.uniform(-14, 14),
                                               random.uniform(-70, -30), random.uniform(700, 1300),
                                               random.choice(((120, 120, 128), (90, 90, 98))), random.uniform(3, 6), -10))
        elif not self.clk_throttled:
            self.clk_throttled = True
            self.queue_banner({'text': 'THROTTLED!', 'color': (255, 120, 110),
                               'sub': 'thermal limit reached', 'dur': 1700})
            self.prof_say('fatemeh', 'That is enough excitement.\nSettle down, please.', 2600)
            self.cplay('junho', 'facepalm', 1300)
            for _ in range(40):                                     # sparks
                a = random.uniform(0, 6.283)
                sp = random.uniform(60, 220)
                self.particles.append(Particle(362, 186, math.cos(a) * sp, math.sin(a) * sp, random.uniform(300, 700),
                                               random.choice(((255, 210, 90), (255, 140, 60))), 2.6, 200))
        else:                                                       # throttled: the hands rewind to real time
            self.clk_extra *= math.exp(-dt / 260.0)
        if t >= self.CLK_END:
            self.clk_t = None
            self.clk_extra = 0.0

    def draw_clk_wave(self, layer):
        """the CLK signal scrolls across the top of the chalkboard, faster and faster"""
        if self.clk_t is None:
            return
        t = self.clk_t
        u = min(1.0, t / self.CLK_RAMP)
        heat = self.clk_heat()
        hz = 1e6 * (5000.0 ** u) if t < self.CLK_RAMP else 1.2e9
        period = max(6.0, 80 * (1 - u) ** 2 + 6) if t < self.CLK_RAMP else 26.0
        phase = (t * (0.05 + .6 * u)) % (2 * period)
        y_hi, y_lo = 58, 80
        col = mix((140, 230, 255), (255, 110, 90), heat)
        pts = []
        x = -phase
        hi = True
        while x < BW + period:
            y = y_hi if hi else y_lo
            pts += [(x, y), (x + period, y)]
            x += period
            hi = not hi
        flat = []
        for p in pts:
            flat.append((int(clamp(p[0], 0, BW)), p[1]))
        back = pygame.Surface((BW, 60), pygame.SRCALPHA)
        back.fill((8, 16, 14, 185))
        layer.blit(back, (0, 30))
        pygame.draw.lines(layer, col, False, flat, 2)
        label = 'CLK  %s' % ('%.1f GHz' % (hz / 1e9) if hz >= 1e9 else '%d MHz' % (hz / 1e6))
        if t >= self.CLK_RAMP:
            label = 'CLK  throttled'
        img = self.hand[15].render(label, True, col)
        layer.blit(img, (8, 33))

    def check_typed(self):
        if self.typed('uac'):
            self.keybuf = []
            self.start_uac()
        elif self.typed('led'):
            self.keybuf = []
            self.led_t = 0.0
            self.prof_say('fatemeh', 'Lovely lights.\nNow pay attention.')
        elif self.typed('bug'):
            self.keybuf = []
            self.bug_t = 0.0
            self.cbub('me', 'A BUG!! SQUASH IT!', 1600)
        elif self.typed('clk'):
            self.keybuf = []
            if self.clk_t is None:
                self.clk_t = 0.0
                self.clk_throttled = False
                self.prof_say('bhutta', 'Time for a speed round.\nStay focused!', 2800)
                self.cbub('me', 'MORE POWER!!', 1600)

    # ------------------------------------------------------------ ECE easter eggs
    def check_eggs(self, game):
        if game.over:
            return
        eg = self.eggs
        for bits in range(10, 16):
            v = 1 << bits
            if game.score >= v and v not in eg:
                eg.add(v)
                if bits == 10:
                    self.queue_banner({'text': '2^10 POINTS!', 'color': (130, 220, 255),
                                       'sub': 'nice binary score', 'dur': 1600})
                    self.cbub('me', 'BINARY BOSS!', 1500)
                else:
                    self.cbub('junho', '...that was 2^%d.' % bits, 1800)
        if game.lines >= 42 and 'l42' not in eg:
            eg.add('l42')
            self.prof_say('habtamu', 'The answer to everything.\nAlso 101010.')
        if game.lines >= 100 and 'l100' not in eg:
            eg.add('l100')
            self.cbub('junho', '100 lines.\nThat is 0b1100100.', 2200)
        if game.lines >= 60 and 'l60' not in eg:
            eg.add('l60')
            self.prof_say('bhutta', '60 lines... 60 Hz.\nCoincidence?')
        if game.pieces >= 404 and 'p404' not in eg:
            eg.add('p404')
            self.prof_say('benoit', 'Piece 404:\nnot found.')
        if game.play_ms >= 194000 and 'pi' not in eg:
            eg.add('pi')
            self.prof_say('fatemeh', 'Pi minutes!\nTake a pi-break.')

    def queue_banner(self, b):
        """show a banner after the ones already on screen, never on top of them"""
        wait = max([x['dur'] - x['t'] for x in self.banners] + [0])
        b['t'] = -wait
        self.banners.append(b)

    def perfect_clear(self):
        self.queue_banner({'text': 'PERFECT!', 'color': (130, 220, 255),
                           'sub': 'every line cleared', 'dur': 2000})
        self.crowd('cheer', 1400, 160)                       # a stadium wave across the seats
        self.cbub('me', 'THE WAVE!!', 1600)
        self.at(500, lambda: self.cplay('junho', 'cheer', 900))

    def draw_circuit(self, layer):
        """E-C-E: the chalkboard sketches an RC, RL or RLC circuit, stroke by stroke"""
        c = self.circuit
        if not c:
            return
        t = c['t']
        if t > 9000:
            self.circuit = None
            return
        kind = c['kind']
        col = (236, 236, 224)
        alpha = 1.0 if t < 8000 else 1 - (t - 8000) / 1000
        x0, y0, x1, y1 = 40, 210, BW - 40, 360
        strokes = []

        def wire(a, b):
            strokes.append(('line', a, b))
        # source on the left side: a battery (long and short plates)
        my = (y0 + y1) // 2
        wire((x0, y0), (x0, my - 12))
        strokes.append(('plate', (x0 - 14, my - 12), (x0 + 14, my - 12)))
        strokes.append(('plate', (x0 - 8, my + 2), (x0 + 8, my + 2)))
        wire((x0, my + 2), (x0, y1))
        parts = (['R', 'C'], ['R', 'L'], ['R', 'L', 'C'])[kind]
        # components along the top wire, then down the right side
        seg_top = (x1 - x0) / (len(parts) if len(parts) < 3 else 2)
        x = x0
        placed = []
        top_parts = parts[:2]
        for i, part in enumerate(top_parts):
            cx_ = x0 + seg_top * (i + .5)
            wire((x, y0), (cx_ - 22, y0))
            placed.append((part, (cx_ - 22, y0), (cx_ + 22, y0), 'h'))
            x = cx_ + 22
        if len(parts) == 3:
            wire((x, y0), (x1, y0))
            wire((x1, y0), (x1, my - 22))
            placed.append((parts[2], (x1, my - 22), (x1, my + 22), 'v'))
            wire((x1, my + 22), (x1, y1))
        else:
            wire((x, y0), (x1, y0))
            wire((x1, y0), (x1, y1))
        wire((x1, y1), (x0, y1))
        for part, a, b, o in placed:
            strokes.append((part, a, b, o))
        total = len(strokes)
        shown = clamp(t / 2200.0, 0, 1) * total
        surf = pygame.Surface((BW, BH), pygame.SRCALPHA)
        for i, s in enumerate(strokes):
            f = clamp(shown - i, 0, 1)
            if f <= 0:
                break
            if s[0] in ('line', 'plate'):
                a, b = s[1], s[2]
                pygame.draw.line(surf, col, a, (lerp(a[0], b[0], f), lerp(a[1], b[1], f)), 4 if s[0] == 'plate' else 3)
                continue
            part, a, b, o = s
            if o == 'h':
                along = lambda u, v: (lerp(a[0], b[0], u), a[1] + v)
            else:
                along = lambda u, v: (a[0] + v, lerp(a[1], b[1], u))
            if part == 'R':                                   # zig-zag resistor
                pts = [along(0, 0)] + [along((k + .5) / 6, (-9 if k % 2 == 0 else 9)) for k in range(6)] + [along(1, 0)]
                n = max(2, int(len(pts) * f))
                pygame.draw.lines(surf, col, False, pts[:n], 3)
            elif part == 'L':                                 # coil
                pts = []
                for k in range(int(48 * f) + 1):
                    u = k / 48.0
                    ang = u * 4 * math.pi
                    pts.append(along(u, -abs(math.sin(ang / 2)) * 12))
                if len(pts) > 1:
                    pygame.draw.lines(surf, col, False, pts, 3)
            elif part == 'C':                                 # two plates
                pygame.draw.line(surf, col, along(0, 0), along(.4, 0), 3)
                if f > .4:
                    pygame.draw.line(surf, col, along(.4, -14), along(.4, 14), 4)
                if f > .6:
                    pygame.draw.line(surf, col, along(.6, -14), along(.6, 14), 4)
                    pygame.draw.line(surf, col, along(.6, 0), along(1, 0), 3)
            if f >= 1:
                lab = self.hand[18].render(part, True, (250, 214, 110))
                lx, ly = along(.5, -30 if o == 'h' else 34)
                surf.blit(lab, (lx - lab.get_width() / 2, ly - lab.get_height() / 2))
        if shown >= total:
            title, eq = (('RC circuit', 'tau = RC'), ('RL circuit', 'tau = L / R'),
                         ('RLC circuit', 'w0 = 1 / sqrt(LC)'))[kind]
            img = pygame.transform.rotozoom(self.hand[22].render(title, True, (250, 214, 110)), 3, 1)
            surf.blit(img, (BW // 2 - img.get_width() // 2, y0 - 80))
            img = self.hand[18].render(eq, True, col)
            surf.blit(img, (BW // 2 - img.get_width() // 2, y1 + 20))
        surf.set_alpha(int(255 * alpha))
        layer.blit(surf, (0, 0))

    def draw_cheat_timer(self, scene, game):
        ms = getattr(game, 'cheat_ms', 0)
        if ms <= 0 or game.over:
            return
        r = pygame.Rect(OX + BW // 2 - 100, OY + 8, 200, 30)
        pygame.draw.rect(scene, (20, 16, 20), r.move(2, 3), border_radius=15)
        pygame.draw.rect(scene, UTAH_RED, r, border_radius=15)
        fill = r.inflate(-8, -8)
        fill.w = int(fill.w * ms / 10000.0)
        pygame.draw.rect(scene, (255, 150, 160), fill, border_radius=11)
        text_center(scene, self.hand[15], 'I-PIECE CHEAT  %ds' % math.ceil(ms / 1000.0), r.centerx, r.centery + 1, (255, 255, 255))

    def draw_cheat_stamp(self, scene):
        if self.cheat_t is None:
            return
        t = self.cheat_t
        if t > 3200:
            self.cheat_t = None
            return
        if not hasattr(self, 'cheat_img'):
            s = pygame.Surface((290, 96), pygame.SRCALPHA)
            pygame.draw.rect(s, UTAH_RED, (3, 3, 284, 90), 5, border_radius=10)
            for i, txt in enumerate(('CHEAT CODE', 'ACTIVATED')):
                img = self.hand[34].render(txt, True, UTAH_RED)
                s.blit(img, (145 - img.get_width() // 2, 10 + i * 38))
            self.cheat_img = pygame.transform.rotozoom(s, -8, 1)
        z = 1.6 - .6 * ease_out_cubic(min(1, t / 220))
        img = pygame.transform.rotozoom(self.cheat_img, 0, z)
        img.set_alpha(255 if t < 2600 else int(255 * (3200 - t) / 600))
        scene.blit(img, (OX + BW // 2 - img.get_width() // 2, OY + BH // 2 - img.get_height() // 2))

    # ------------------------------------------------------------ update
    def update(self, game, dt):
        super().update(game, dt)
        dt = min(dt, 50)
        self.tm += dt
        self.tl += dt
        if self.bubble:
            self.bubble['t'] += dt
            if self.bubble['t'] >= self.bubble['dur'] and not game.over:
                self.bubble = None
        elif not (game.over or game.paused):
            self.idle_t -= dt
            if self.idle_t <= 0:
                who, line = self.idle_line()
                self.say(line, 2800, who=who)
        for st in list(self.pst.values()) + self.stu:
            if st['delay'] > 0:
                st['delay'] -= dt
            elif st['left'] > 0:
                st['left'] -= dt
                st['t'] += dt
        for c in self.cm.values():
            if c['left'] > 0:
                c['left'] -= dt
                c['t'] += dt
            if c['bubble']:
                c['bubble']['t'] += dt
                if c['bubble']['t'] >= c['bubble']['dur'] and not game.over:
                    c['bubble'] = None
        if self.cards:
            self.cards['t'] += dt
            if self.cards['t'] >= self.cards['dur']:
                self.cards = None
        for item in list(self.later):
            item[0] -= dt
            if item[0] <= 0:
                self.later.remove(item)
                if not game.over:
                    item[1]()
        if self.cam_left > 0:
            self.cam_left -= dt
            if self.cam_left <= 0:
                self.cam_p = None
        k = 1 - math.exp(-dt / 150.0)
        for s, p in enumerate(self.order):
            tx, ty, ts = CAMEO_SPOT if p == self.cam_p else SLOTS[s]
            pos = self.pos[p]
            pos[0] += (tx - pos[0]) * k
            pos[1] += (ty - pos[1]) * k
            pos[2] += (ts - pos[2]) * k
        self.update_gags(game, dt)
        self.check_eggs(game)
        if self.circuit:
            self.circuit['t'] += dt
        if self.cheat_t is not None:
            self.cheat_t += dt
        for name in ('uac_t', 'led_t', 'bug_t', 'clk_t'):
            if getattr(self, name) is not None:
                setattr(self, name, getattr(self, name) + dt)
        self.update_clk(dt)

    def update_gags(self, game, dt):
        if game.over or game.paused:
            return
        self.no_clear += dt
        me, jn = self.cm['me'], self.cm['junho']
        if self.hf_t > 0:
            self.hf_t -= dt
            if self.hf_t <= 0:
                self.cplay('me', 'highfive', 900)
                self.cplay('junho', 'highfive_l', 900)
                self.cbub('me', 'HIGH FIVE!', 1000)
        if self.danger > .55 and not self.panic:
            self.panic = True
            self.cplay('me', 'panic', 2200)
            self.cbub('me', 'NO NO NO!', 1800)
            self.cplay('junho', 'sip', 2200)
            self.cbub('junho', "It's fine.", 1800)
        elif self.danger < .35:
            self.panic = False
        idle = lambda c: c['left'] <= 0
        if self.no_clear > 22000 and self.danger < .3 and idle(jn):
            self.cplay('junho', 'sleep', 6000)             # bored -> nap, startles awake on the next clear
        for key in ('me', 'junho'):                        # backseat gaming, wrong half the time
            self.talk_t[key] -= dt
            if self.talk_t[key] <= 0:
                self.talk_t[key] = random.uniform(7000, 13000)
                c = self.cm[key]
                if idle(c) and not c['bubble']:
                    if key == 'me':
                        self.cplay('me', 'point', 1100)
                        self.cbub('me', random.choice(ME_TALK), 1900)
                        self.calls[1] += 1
                        self.calls[0] += random.random() < .3
                        if self.calls[1] % 4 == 0:
                            self.at(2000, lambda: self.cbub('junho', "Deokho's calls:\n%d for %d." % tuple(self.calls), 1900))
                    else:
                        self.cbub('junho', random.choice(JUNHO_TALK), 1900)
        self.ask_t -= dt
        if self.ask_t <= 0 and idle(me) and not self.bubble:
            self.ask_t = random.uniform(40000, 60000)
            self.cplay('me', 'raise', 2600)
            q, ans = self.questions[0]
            self.questions = self.questions[1:] + self.questions[:1]
            self.cbub('me', q, 2400)
            self.at(2500, lambda: (self.say(ans, 2600), self.cplay('junho', 'facepalm', 1500)))
        self.argue_t -= dt
        if self.argue_t <= 0 and idle(me) and idle(jn):
            self.argue_t = random.uniform(45000, 70000)
            self.cplay('me', 'argue', 2400)
            self.cplay('junho', 'argue', 2400)
            self.cbub('me', 'That was YOUR fault!', 2200)
            self.at(1100, lambda: self.cbub('junho', 'You said LEFT!', 1800))
            self.at(2500, lambda: (self.cplay('junho', 'smug', 1300), self.cplay('me', 'facepalm', 1300)))

    # chalk-themed versions of the particle spawners
    def on_lock(self, cells, kind):
        color = COLORS[kind + 1]
        self.fx.append({'type': 'lock', 'cells': cells, 'color': color, 't': 0, 'dur': 260})
        lowest = {}
        for cx, cy in cells:
            if cx not in lowest or cy > lowest[cx]:
                lowest[cx] = cy
        for cx, cy in lowest.items():
            if cy < 0:
                continue
            sx, sy = self.px(cx + .5, cy + 1)
            for _ in range(4):
                self.particles.append(Particle(sx, sy - 2, random.uniform(-70, 70), random.uniform(-60, -8),
                                               random.uniform(400, 800), CHALK, 2.4, 40))

    def on_drop(self, start_cells, dist, kind):
        color = COLORS[kind + 1]
        xs = sorted(set(cx for cx, _ in start_cells))
        ys = [cy for _, cy in start_cells]
        self.fx.append({'type': 'trail', 'xs': xs, 'y0': min(ys) * CELL, 'y1': (max(ys) + dist + 1) * CELL,
                        'color': color, 't': 0, 'dur': 360})
        bx, by = self.px((xs[0] + xs[-1] + 1) / 2, max(ys) + dist + 1)
        for _ in range(10 + len(xs) * 4):
            self.particles.append(Particle(bx + random.uniform(-len(xs) * 15, len(xs) * 15), by - 2,
                                           random.uniform(-150, 150), random.uniform(-120, -20),
                                           random.uniform(450, 900), CHALK, 2.6, 60))

    def on_clear(self, ev):
        _, rows, count, kind, points, combo = ev
        color = COLORS[kind + 1]
        self.fx.append({'type': 'rows', 'rows': rows, 'color': color, 't': 0, 'dur': 620})
        for row in rows:
            for _ in range(22 + count * 8):
                self.particles.append(Particle(OX + random.random() * BW, OY + row * CELL + CELL / 2,
                                               random.uniform(-60, 60), random.uniform(-50, 30),
                                               random.uniform(500, 1100), random.choice((CHALK, color)),
                                               random.uniform(2.2, 3.6), 20))
        self.floats.append({'text': f'+{points}', 'font': self.hand[28], 'color': (250, 214, 110),
                            'x': OX + BW / 2, 'y': OY + BH / 2 + 30, 'rise': 90, 't': 0, 'dur': 1100})
        names = {2: 'DOUBLE!', 3: 'TRIPLE!', 4: 'TETRIS!'}
        if count in names:
            self.banners.append({'text': names[count], 'color': (250, 214, 110) if count < 4 else (255, 140, 160),
                                 'sub': f'{count} lines erased', 't': 0, 'dur': 1500 if count == 4 else 1100})
        if count == 4:
            for _ in range(60):
                self.particles.append(Particle(OX + random.random() * BW, OY - 10, random.uniform(-80, 80),
                                               random.uniform(20, 200), random.uniform(1000, 1800),
                                               random.choice((UTAH_RED, CHALK, (250, 214, 110))),
                                               random.uniform(2.4, 4), 160))
        if combo >= 1:
            self.floats.append({'text': f'GREAT STREAK x{combo + 1}', 'font': self.hand[18], 'color': (255, 170, 120),
                                'x': OX + BW / 2, 'y': OY + BH / 2 + 66, 'rise': 60, 't': 0, 'dur': 1100})

    def on_levelup(self, level):
        title, topic = semester_week(level)
        self.banners.append({'text': title, 'color': (250, 214, 110), 'sub': topic,
                             't': -300, 'dur': 1600})

    def on_gameover(self):
        for _ in range(50):
            self.particles.append(Particle(OX + random.random() * BW, OY + random.random() * BH * .4,
                                           random.uniform(-30, 30), random.uniform(10, 90),
                                           random.uniform(900, 1700), CHALK, random.uniform(2, 3.4), 90))

    def on_hold(self):
        for _ in range(16):
            a = random.uniform(0, 6.283)
            sp = random.uniform(40, 160)
            self.particles.append(Particle(128, 205, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(300, 600), (255, 235, 120), 2.4, 30))

    # ------------------------------------------------------------ render
    def render(self, screen, game, elapsed):
        t = elapsed / 1000
        scene = self.scene
        scene.blit(self.static_bg, (0, 0))
        add_glow(scene, OX + BW // 2, 60, 280, (26, 22, 12))
        self.draw_link_pill(scene, pygame.Rect(W - 60 - 190, 30, 190, 28), t)
        self.draw_wall(scene, game, t)
        self.draw_stage(scene, game, t)
        self.draw_gradebook(scene, game, t)
        self.draw_students(scene, game, t)
        self.draw_board(scene, game, t)
        self.draw_flights(scene, t)
        self.draw_particles(scene)
        self.draw_overlays(scene, game, t)
        self.draw_cheat_stamp(scene)
        self.draw_cheat_timer(scene, game)
        self.draw_bug(scene)
        self.draw_footer(scene, game)
        if game.flash > 0:
            v = int(26 * game.flash / 210)
            scene.fill((v, v, v), special_flags=pygame.BLEND_RGB_ADD)
        dx = int(math.sin(elapsed * .16) * game.shake * .8)
        dy = int(math.cos(elapsed * .11) * game.shake * .5)
        if dx or dy:
            screen.fill((20, 16, 20))
        screen.blit(scene, (dx, dy))

    # ---- wall: clock + projector screen (HOLD) ----
    def draw_wall(self, scene, game, t):
        # ---- wall clock ----
        cx, cy = 362, 186
        heat = self.clk_heat()
        if heat > 0:
            cx += int(math.sin(t * 90) * 4 * heat)
            cy += int(math.cos(t * 77) * 3 * heat)
            add_glow(scene, cx, cy, int(60 + 50 * heat), scale((255, 70, 40), .55 * heat))
        N = self.clock_n
        scene.blit(self.clock_shadow, (cx - N // 2 + 4, cy - N // 2 + 8))
        scene.blit(self.clock_face, (cx - N // 2, cy - N // 2))
        secs = game.play_ms / 1000 + self.clk_extra
        c = (N / 2.0, N / 2.0)
        r = self.clock_r
        tmp = pygame.Surface((N, N), pygame.SRCALPHA)
        sec_ang = (int(secs) - 1 + ease_out_back(min(1.0, (secs % 1.0) / .14))) * 6 - 90
        hands = ((secs / 3600 * 30 - 90, r * .5, 6.5, 6, (40, 36, 50)), ((secs / 60) * 6 - 90, r * .76, 5, 8, (40, 36, 50)),
                 (sec_ang, r * .84, 2.2, 14, UTAH_RED))
        for ang, ln, wd, tail, col in hands:
            sh = hand_poly((c[0] + 2.5, c[1] + 3.5), ang, ln, wd, tail)
            pygame.draw.polygon(tmp, (0, 0, 0, 70), sh)
        for ang, ln, wd, tail, col in hands:
            pygame.draw.polygon(tmp, col, hand_poly(c, ang, ln, wd, tail))
        pygame.draw.circle(tmp, (200, 160, 90), (int(c[0]), int(c[1])), 5)
        pygame.draw.circle(tmp, UTAH_RED, (int(c[0]), int(c[1])), 3)
        scene.blit(tmp, (cx - N // 2, cy - N // 2))
        scene.blit(self.clock_glass, (cx - N // 2, cy - N // 2))
        if heat > .05:
            hot = pygame.Surface((N, N), pygame.SRCALPHA)
            pygame.draw.circle(hot, (255, 60, 30, int(110 * heat)), (N // 2, N // 2), N // 2 - 6)
            scene.blit(hot, (cx - N // 2, cy - N // 2))
        # ---- HOLD: a pull-down projector screen ----
        shake = math.sin(t * 40) * 4 * self.hold_flash
        sx, sy = 16 + int(shake), 156
        scene.blit(self.hold_screen, (sx, sy))
        fr = pygame.Rect(sx + 14, sy + 22, 224, 176)
        pygame.draw.rect(scene, (26, 46, 62), fr)
        vgrad(scene, pygame.Rect(fr.x, fr.y, fr.w, 46), (40, 70, 90), (26, 46, 62))
        pygame.draw.rect(scene, (110, 200, 230), fr, 2)
        label(scene, self.hand[22], 'HOLD  (SHIFT)', (fr.x + 12, fr.y + 8), (170, 226, 246))
        cx2, cy2 = fr.centerx, fr.y + 106
        if game.hold is None:
            text_center(scene, self.hand[22], 'empty', cx2, cy2, (96, 140, 160))
            pygame.draw.rect(scene, (70, 110, 130), (cx2 - 54, cy2 - 40, 108, 80), 1)
        else:
            kind = game.hold
            color = COLORS[kind + 1]
            if game.hold_used:
                color = mix(color, (90, 100, 110), .7)
            cells = SHAPES[kind]
            xs = [c_[0] for c_ in cells]
            ys = [c_[1] for c_ in cells]
            sz = 36
            ox = cx2 - ((max(xs) - min(xs) + 1) * sz) // 2 - min(xs) * sz
            oy = cy2 - ((max(ys) - min(ys) + 1) * sz) // 2 - min(ys) * sz
            if not game.hold_used:
                add_glow(scene, cx2, cy2, 110, scale(color, .16))
            for dx, dy in cells:
                rr = pygame.Rect(ox + dx * sz, oy + dy * sz, sz, sz)
                scene.blit(marker_block(color, sz), rr)
            if game.hold_used:
                text_center(scene, self.hand[18], 'used this turn', cx2, fr.bottom - 14, (255, 150, 140))
        # projector flicker band
        by = fr.y + int((t * 40) % fr.h)
        add_rect(scene, pygame.Rect(fr.x + 2, by, fr.w - 4, 2), (6, 12, 16))

    def draw_gradebook(self, scene, game, t):
        c = self.CARD
        scene.blit(self.book_shadow, (c.x - 18, c.y - 12))
        scene.blit(self.book, c.topleft)
        ink, red = INK, UTAH_RED
        digits = f'{int(self.disp_score):07d}'
        stripped = digits.lstrip('0')
        nz = len(digits) - len(stripped) if stripped else len(digits) - 1
        f42 = self.hand[42]
        zw = f42.size(digits[:nz])[0] if nz else 0
        if nz:
            scene.blit(f42.render(digits[:nz], True, mix(red, PAPER, .72)), (c.x + 54, c.y + 66))
        scene.blit(f42.render(digits[nz:], True, red), (c.x + 54 + zw, c.y + 66))
        letter = grade_for(game.score)
        if letter not in self.stamps:
            self.stamps[letter] = build_stamp(self.hand, letter)
        st = self.stamps[letter]
        st = pygame.transform.rotozoom(st, 0, (.82 + (.25 * self.score_pulse if self.score_pulse > 0 else 0)))
        scene.blit(st, (c.x + 290 - st.get_width() // 2, c.y + 94 - st.get_height() // 2))
        best = self.hand[28].render(f'{game.best:07d}', True, (48, 82, 150))
        scene.blit(best, (c.x + 54, c.y + 166))
        if letter in ('A', 'A+'):                      # the Dean's List needs an A or better
            scene.blit(self.dean_small, (c.x + 188, c.y + 150))
        scene.blit(self.hand[34].render(f'{game.level:02d}', True, ink), (c.x + 54, c.y + 246))
        scene.blit(self.hand[34].render(f'{game.lines:03d}', True, ink), (c.x + 196, c.y + 246))
        cnt = self.hand[15].render(f'{game.lines % 10}/10', True, (86, 94, 120))
        scene.blit(cnt, (c.x + 322 - cnt.get_width(), c.y + 300))
        bar = pygame.Rect(c.x + 54, c.y + 322, 268, 18)
        pygame.draw.rect(scene, (255, 255, 255), bar, border_radius=9)
        fw = int(bar.w * self.disp_prog)
        if fw > 4:
            pygame.draw.rect(scene, UTAH_RED, (bar.x, bar.y, fw, bar.h), border_radius=9)
        for i in range(1, 10):
            x = bar.x + int(bar.w * i / 10)
            pygame.draw.line(scene, (210, 200, 190), (x, bar.y + 3), (x, bar.bottom - 4))
        pygame.draw.rect(scene, ink, bar, 2, border_radius=9)
        secs = int(game.play_ms // 1000)
        scene.blit(self.hand[22].render(f'{secs // 60:02d}:{secs % 60:02d}', True, ink), (c.x + 54, c.y + 380))
        scene.blit(self.hand[22].render(f'{game.pieces:03d}', True, ink), (c.x + 214, c.y + 380))
        if game.combo > 0:
            note = pygame.Surface((150, 44), pygame.SRCALPHA)
            pygame.draw.rect(note, (255, 232, 118), (0, 0, 150, 44), border_radius=4)
            img = self.hand[18].render(f'STREAK x{game.combo + 1}', True, INK)
            note.blit(img, (75 - img.get_width() // 2, 22 - img.get_height() // 2))
            note = pygame.transform.rotozoom(note, 6 + math.sin(t * 6) * 2, 1)
            scene.blit(note, (c.right - 170, c.bottom - 56))

    # ---- the stage: the five professors ----
    def draw_block_in_hand(self, scene, kind, pos, sc):
        sz = max(11, int(15 * sc))
        if kind == -1:                                     # unknown: a mystery crate
            r = pygame.Rect(0, 0, sz * 2, sz * 2)
            r.center = (int(pos[0]), int(pos[1]) - 4)
            pygame.draw.rect(scene, (120, 90, 56), r, border_radius=3)
            pygame.draw.rect(scene, (70, 50, 30), r, 2, border_radius=3)
            text_center(scene, self.hand[15], '?', r.centerx, r.centery, (250, 230, 170))
            return
        cells = SHAPES[kind]
        xs = [c[0] for c in cells]
        ys = [c[1] for c in cells]
        ox = pos[0] - ((max(xs) - min(xs) + 1) * sz) / 2 - min(xs) * sz
        oy = pos[1] - 6 - ((max(ys) - min(ys) + 1) * sz) / 2 - min(ys) * sz
        col = COLORS[kind + 1]
        for dx, dy in cells:
            r = pygame.Rect(int(ox + dx * sz), int(oy + dy * sz), sz, sz)
            scene.blit(marker_block(col, sz), r)

    # ---- the stage: a serpentine relay across a small lecture-hall stage ----
    STAGE_Y = 548

    def draw_trace(self, scene, t):
        """chalk circuit-trace on the stage floor that the blocks follow from station to station"""
        pts = [(SLOTS[s][0], SLOTS[s][1] + 6) for s in range(5)]
        for a, b in zip(pts, pts[1:]):
            dist = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(2, int(dist / 11))
            for i in range(n):
                u = i / float(n)
                x, y = lerp(a[0], b[0], u), lerp(a[1], b[1], u)
                pygame.draw.circle(scene, (214, 178, 120), (int(x), int(y)), 2)
        # pulse that walks along the trace
        total = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
        L = sum(total)
        for k in range(3):
            d = ((t * 90 + k * L / 3.0) % L)
            for (a, b), seg in zip(zip(pts, pts[1:]), total):
                if d <= seg:
                    u = d / seg
                    add_glow(scene, lerp(a[0], b[0], u), lerp(a[1], b[1], u), 12, (60, 44, 18))
                    break
                d -= seg
        for s, (x, y) in enumerate(pts):
            ring = pygame.Rect(0, 0, int(78 * SLOTS[s][2]), int(22 * SLOTS[s][2]))
            ring.center = (int(x), int(y) - 6)
            pygame.draw.ellipse(scene, (96, 64, 40), ring, 2)

    def draw_mound(self, scene, t):
        th = self.order[4]
        x, y, sc = self.pos[th]
        scene.blit(self.cone, (int(x - 150), int(y - 410)), special_flags=pygame.BLEND_RGB_ADD)
        rx, ry = int(70 * sc), int(22 * sc)
        pygame.draw.ellipse(scene, (40, 26, 20), (x - rx - 6, y - ry + 10, 2 * rx + 12, 2 * ry + 8))
        pygame.draw.ellipse(scene, (122, 80, 52), (x - rx, y - ry + 8, 2 * rx, 2 * ry))
        pygame.draw.rect(scene, (122, 80, 52), (x - rx, y - 6, 2 * rx, 12))
        pygame.draw.ellipse(scene, (214, 172, 110), (x - rx, y - ry - 4, 2 * rx, 2 * ry))
        pygame.draw.ellipse(scene, UTAH_RED, (x - rx, y - ry - 4, 2 * rx, 2 * ry), 4)
        pygame.draw.ellipse(scene, (238, 204, 140), (x - rx + 14, y - ry + 3, 2 * rx - 28, 2 * ry - 14))
        add_glow(scene, int(x), int(y - 4), 120, (30, 22, 8))

    def build_props(self):
        self.stage_floor = build_stage_floor()
        self.cone = build_cone()
        self.rigs = {}
        for k, fn in RIG_BUILD.items():
            r = fn()
            self.rigs[k] = {'back': r[0], 'front': r[1], 'tray': r[2], 'nodes': r[3] if len(r) > 3 else None, 'cache': {}}

    def rig_alpha(self, p, s):
        """a professor's rig is only there while he stands at his station"""
        if s == 4 or p == self.cam_p:
            return 0.0
        tx, ty, _ = SLOTS[s]
        pos = self.pos[p]
        return clamp(1 - math.hypot(pos[0] - tx, pos[1] - ty) / 30.0, 0.0, 1.0)

    def draw_rig(self, scene, key, layer, x, y, sc, alpha, t, active):
        rg = self.rigs[key]
        q = max(1, int(round(sc * 50)))
        surf = rg['cache'].get((layer, q))
        if surf is None:
            surf = rg['cache'][(layer, q)] = _fit(rg[layer], q / 50.0)
        surf.set_alpha(int(255 * alpha))
        sx = RIG_DX.get(key, 0)
        scene.blit(surf, (int(x - PAX * q / 50.0 + sx * sc), int(y - PAY * q / 50.0)))
        if alpha < .5:
            return
        at = lambda dx, dy: (x + (dx + sx) * sc, y + dy * sc)
        if layer == 'back':
            if key == 'benoit':                                   # live spectrum on the analyser
                r0 = at(0, -87)
                w_, h_ = 38 * sc, 26 * sc
                pk = .5 + .3 * math.sin(t * 1.3)
                pts = []
                for i in range(0, 39, 2):
                    u = i / 38.0
                    v = .85 * math.exp(-((u - pk) / .07) ** 2) + .1 * abs(math.sin(i * 1.7 + t * (9 if active else 0)))
                    pts.append((r0[0] + u * w_, r0[1] + h_ - 2 - v * (h_ - 5)))
                pygame.draw.lines(scene, (250, 220, 90), False, pts, max(1, int(2 * sc)))
            if key == 'bellows':                                # woofer pumps to the beat
                c = at(71, -40)
                r = (12 + (3 * math.sin(t * 16) if active else 0)) * sc
                pygame.draw.circle(scene, (74, 76, 94), (int(c[0]), int(c[1])), max(2, int(r)))
                pygame.draw.circle(scene, (36, 36, 46), (int(c[0]), int(c[1])), max(2, int(r * .4)))
            elif key == 'habtamu' and active:                     # a pointer walks the tree (in-order traversal)
                nodes = rg['nodes']
                order = (3, 1, 4, 0, 5, 2, 6)
                nx, ny = nodes[order[int(t * 1.6) % 7]]
                c = at(nx, ny)
                add_glow(scene, c[0], c[1], max(8, int(16 * sc)), (70, 54, 10))
                pygame.draw.circle(scene, (250, 200, 60), (int(c[0]), int(c[1])), max(4, int(9 * sc)), max(2, int(3 * sc)))
        else:
            if not active:
                return
            if key == 'bellows':                                  # sound waves and music notes
                tmp = _rc.scratch('bellows_waves', (240, 240))
                c0 = at(71, -40)
                for k in range(3):
                    f = (t * .9 + k / 3.0) % 1.0
                    r = int((16 + f * 70) * sc)
                    pygame.draw.arc(tmp, (150, 220, 255, int(200 * (1 - f))), (120 - r, 120 - r, 2 * r, 2 * r), -.7, .7, max(2, int(3 * sc)))
                scene.blit(tmp, (int(c0[0] - 120), int(c0[1] - 120)))
                tmp = _rc.scratch('bellows_notes', (160, 120))
                for k in range(3):
                    f = (t * .5 + k / 3.0) % 1.0
                    nx = 80 + (-34 + k * 34 + 8 * math.sin(t * 2 + k)) * sc
                    ny = 110 - f * 90 * sc
                    draw_note(tmp, int(nx), int(ny), (255, 214, 120, int(255 * min(1, 2 * (1 - f)))))
                scene.blit(tmp, (int(x - 80), int(y - 190 * sc - 20)))
            elif key == 'benoit':                                 # radio waves, and an E/B wave travelling over his head
                tmp = _rc.scratch('benoit_waves', (260, 240))
                ox0, oy0 = 130, 222
                for (px_, py_, a0, a1) in ((-44, -167, -.8, .8), (80, -178, .1, 1.3)):
                    for k in range(3):
                        f = (t * .8 + k / 3.0) % 1.0
                        r = int((10 + f * 56) * sc)
                        cxp, cyp = int(ox0 + px_ * sc), int(oy0 + py_ * sc)
                        pygame.draw.arc(tmp, (150, 230, 255, int(210 * (1 - f))), (cxp - r, cyp - r, 2 * r, 2 * r), a0, a1, max(2, int(3 * sc)))
                ptsE, ptsB = [], []
                for xx in range(-62, 63, 3):
                    ph = xx * .13 - t * 6
                    ptsE.append((ox0 + xx * sc, oy0 + (-204 + 10 * math.sin(ph)) * sc))
                    ptsB.append((ox0 + (xx + 8 * math.sin(ph)) * sc, oy0 + (-204 + 5 * math.sin(ph)) * sc))
                pygame.draw.lines(tmp, (255, 96, 96, 235), False, ptsE, max(2, int(3 * sc)))
                pygame.draw.lines(tmp, (96, 170, 255, 235), False, ptsB, max(2, int(3 * sc)))
                scene.blit(tmp, (int(x - ox0), int(y - oy0)))
                text_center(scene, self.micro, 'E', int(x - 72 * sc), int(y - 204 * sc), (255, 130, 130))
                text_center(scene, self.micro, 'B', int(x + 72 * sc), int(y - 204 * sc), (130, 180, 255))
                for (px_, py_) in ((-44, -167), (82, -178)):
                    add_glow(scene, x + px_ * sc, y + py_ * sc, max(8, int(14 * sc)), scale((90, 20, 20), .5 + .5 * math.sin(t * 8)))
            elif key == 'bhutta':                                 # code floats up out of the laptop
                for k in range(6):
                    f = (t * .55 + k / 6.0) % 1.0
                    px, py = at(-26 + k * 10, -104 - f * 54)
                    text_center(scene, self.micro, '01'[(k + int(t * 2)) % 2], int(px), int(py), scale((90, 250, 150), 1 - f * .8))
                lx, ly = at(0, -100)
                add_glow(scene, lx, ly, max(12, int(30 * sc)), (10, 40, 24))
            elif key == 'fatemeh':                                # current flows round the loop, the bulb lights up
                loop = [(-35, -81), (-35, -94), (30, -94), (30, -80), (30, -60), (-35, -60), (-35, -66)]
                pts = [at(*p_) for p_ in loop]
                pygame.draw.lines(scene, (60, 70, 130), False, pts, max(1, int(2 * sc)))
                segs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
                total = sum(segs)
                for k in range(9):
                    d = (t * 70 * sc + k * total / 9.0) % total
                    for (a, b), sg in zip(zip(pts, pts[1:]), segs):
                        if d <= sg:
                            u = d / sg
                            pygame.draw.circle(scene, (250, 220, 90), (int(lerp(a[0], b[0], u)), int(lerp(a[1], b[1], u))), max(2, int(2.5 * sc)))
                            break
                        d -= sg
                bx, by = at(30, -70)
                glow = .6 + .4 * math.sin(t * 5)
                add_glow(scene, bx, by, max(14, int(34 * sc)), scale((90, 80, 20), glow))
                pygame.draw.ellipse(scene, (255, 240, 170), (bx - 7 * sc, by - 9 * sc, 14 * sc, 18 * sc))
                pygame.draw.ellipse(scene, (140, 110, 30), (bx - 7 * sc, by - 9 * sc, 14 * sc, 18 * sc), 1)
                mx, my = at(-64, -82)
                pygame.draw.rect(scene, (14, 40, 26), (mx, my, 20 * sc, 9 * sc))
                text_center(scene, self.micro, '%.2f' % (1.5 + .04 * math.sin(t * 3)), int(mx + 10 * sc), int(my + 5 * sc), (110, 250, 150))

    def prof_pose(self, game, p, s):
        st = self.pst[p]
        # A relay action owns the hands while the block changes professors.
        if st['anim'] == 'throw' and st['delay'] <= 0 and st['left'] > 0:
            return 'throw', False, st['t']
        if not (game.over or game.paused) and p != self.cam_p:
            phase = self.relay_pose(s)
            if phase is not None:
                return phase
        if st['delay'] <= 0 and st['left'] > 0 and st['anim']:
            return st['anim'], st['loop'], st['t']
        tx, ty, _ = CAMEO_SPOT if p == self.cam_p else SLOTS[s]
        pos = self.pos[p]
        if math.hypot(pos[0] - tx, pos[1] - ty) > 5:
            return 'walk', True, self.tm
        if game.over:
            thrower_anim, others, _, _ = GRADE_MOOD[getattr(self, 'final_grade', 'F')]
            return (thrower_anim, True, self.tm) if s == 4 else (others[s], True, self.tm + s * 300)
        if game.paused:
            return 'coffee', True, self.tm + s * 400
        if self.danger > .8:
            return 'panic', True, self.tm + s * 90
        if self.danger > .55:
            return 'worried', True, self.tm + s * 250
        tl = self.tl
        if s == 4 and self.bubble and self.bubble['t'] < self.bubble['dur']:
            return 'talk', True, self.tm
        if s < 4:                                          # at the station: do his own research thing
            key = PROF_CAST[p][0]
            w = PROF_WORK[key]
            sh = self.sheets['prof_' + key]
            if sh.ok and w not in sh.anims:
                w = WORK_FALLBACK.get(w, 'hold')
            if sh.ok and w in sh.anims:
                return w, True, self.tm + s * 130
        return 'hold', True, self.tm + s * 330

    def relay_pose(self, slot):
        """Wind up while holding the block, then release as its arc starts."""
        if slot < 4 and self.prev[slot] is not None:
            start = self.OUT_T[slot] - PASS_RELEASE_MS
            if start <= self.tl < start + RELAY_FLIGHT_MS:
                return 'pass', False, self.tl - start
        if slot > 0 and self.ARR_T[slot] - RELAY_FLIGHT_MS <= self.tl < self.ARR_T[slot]:
            return 'catch', False, self.tl - (self.ARR_T[slot] - RELAY_FLIGHT_MS)
        return None

    def pose_hands(self, professor, anim, ms):
        key = PROF_CAST[professor][0]
        sheet = self.sheets['prof_' + key]
        if not sheet.ok:
            x, y, sc = self.pos[professor]
            return (x - 18 * sc, y - 64 * sc), (x + 18 * sc, y - 64 * sc)
        index = sheet.frame_of(anim, ms, False)
        return sheet.world_anchors(index, *self.pos[professor])[:2]

    def flight_origin(self, flight):
        """Freeze the release point once; later arm movement cannot bend the arc."""
        if 'origin' not in flight:
            professor = flight.get('prof', self.order[4])
            _, right = self.pose_hands(professor, 'throw', THROW_RELEASE_MS)
            flight['origin'] = (right[0], right[1] - 6)
        return flight['origin']

    def relay_endpoints(self, slot):
        if slot not in self.relay_paths:
            a = self.pose_hands(self.order[slot], 'pass', PASS_RELEASE_MS)
            b = self.pose_hands(self.order[slot + 1], 'catch', RELAY_FLIGHT_MS - .01)
            midpoint = lambda hands: ((hands[0][0] + hands[1][0]) / 2,
                                     (hands[0][1] + hands[1][1]) / 2 - 6)
            self.relay_paths[slot] = (midpoint(a), midpoint(b))
        return self.relay_paths[slot]

    def draw_prof(self, scene, game, p, s, kind, t):
        x, y, sc = self.pos[p]
        key = PROF_CAST[p][0]
        sh = self.sheets['prof_' + key]
        anim, loop, tt = self.prof_pose(game, p, s)
        scene.blit(self.shadow_for(sc), (int(x - 70 * sc), int(y - 12 * sc)))
        a = self.rig_alpha(p, s)
        active = anim in (PROF_WORK[key], WORK_FALLBACK.get(PROF_WORK[key]))
        if a > .02:
            self.draw_rig(scene, key, 'back', x, y, sc, a, t, active)
        if not sh.ok:
            fallback_figure(scene, x, y, sc, (90, 90, 120))
        else:
            i = sh.frame_of(anim, tt, loop)
            hl, hr, head = sh.draw(scene, i, x, y, sc)
            if p == self.order[4] and not game.over:
                self.hanch[4] = (hl, hr, head)
            elif s < 4:
                self.hanch[s] = (hl, hr, head)
        if a > .02:
            self.draw_rig(scene, key, 'front', x, y, sc, a, t, active)
        if not sh.ok:
            return
        if anim == 'throw':
            if tt < THROW_RELEASE_MS:
                held = self.pst[p].get('held_kind', kind)
                if held is not None:
                    self.draw_block_in_hand(scene, held, hr, sc)
            elif kind is not None:
                # The next block can arrive during the throwing follow-through.
                self.draw_block_in_hand(scene, kind, hl, sc)
        elif kind is not None and p != self.cam_p:
            if anim in HOLDING:
                self.draw_block_in_hand(scene, kind, ((hl[0] + hr[0]) / 2, (hl[1] + hr[1]) / 2), sc)
            elif s < 4 and a > .5:                             # resting on his own rig
                tx, ty = self.rigs[key]['tray']
                self.draw_block_in_hand(scene, kind, (x + (tx + RIG_DX.get(key, 0)) * sc, y + ty * sc + 6), sc)
        if s < 4 and a > .5:                                   # small name tag at his station
            name = PROF_CAST[p][1].split()[-1]
            w = self.micro.size(name)[0] + 10
            r = pygame.Rect(0, 0, w, 14)
            r.center = (int(x), int(y) + 12)
            pygame.draw.rect(scene, (22, 18, 24), r.move(2, 2), border_radius=3)
            pygame.draw.rect(scene, (236, 222, 190), r, border_radius=3)
            pygame.draw.rect(scene, UTAH_RED, (r.x, r.y, r.w, 2))
            text_center(scene, self.micro, name, r.centerx, r.centery + 1, (60, 44, 20))

    def draw_stage(self, scene, game, t):
        scene.blit(self.stage_floor, (0, self.STAGE_Y))
        self.draw_trace(scene, t)
        self.draw_mound(scene, t)
        shown = self.shown(game)
        for p in sorted(range(5), key=lambda q: self.pos[q][1]):
            s = self.order.index(p)
            self.draw_prof(scene, game, p, s, shown[s], t)
        self.draw_chain(scene, game)
        self.draw_plate(scene)
        self.draw_bubble(scene)

    def hand_mid(self, s):
        l, r, _ = self.hanch[s]
        return ((l[0] + r[0]) / 2, (l[1] + r[1]) / 2 - 6)

    def draw_chain(self, scene, game):
        tl = self.tl
        if tl > 700:
            return
        for s in range(4):
            if self.OUT_T[s] <= tl < self.OUT_T[s] + RELAY_FLIGHT_MS and self.prev[s] is not None:
                u = (tl - self.OUT_T[s]) / RELAY_FLIGHT_MS
                a, b = self.relay_endpoints(s)
                arc = 0.3 * math.hypot(b[0] - a[0], b[1] - a[1]) + 12
                self.draw_block_in_hand(scene, self.prev[s], (lerp(a[0], b[0], u), lerp(a[1], b[1], u) - arc * math.sin(math.pi * u) + 6), 1.0)
        # the first professor gets an idea (a light bulb) and the next block drops out of it
        if 360 <= tl < 580:
            sc0 = self.pos[self.order[0]][2]
            hx, hy = self.hanch[0][2]
            bx, by = hx, hy - 62 * sc0
            u = clamp((tl - 360) / 120.0, 0, 1)
            r = max(4, int(11 * sc0 * ease_out_back(u)))
            add_glow(scene, bx, by, int(46 * sc0 * u) + 6, (60, 52, 12))
            pygame.draw.circle(scene, (255, 238, 150), (int(bx), int(by)), r)
            pygame.draw.circle(scene, (190, 150, 40), (int(bx), int(by)), r, 2)
            pygame.draw.rect(scene, (110, 112, 126), (bx - r * .5, by + r * .8, r, r * .6))
            for k in range(8):
                a = k * math.pi / 4 + tl / 300.0
                pygame.draw.line(scene, (255, 226, 120), (bx + math.cos(a) * (r + 3), by + math.sin(a) * (r + 3)),
                                 (bx + math.cos(a) * (r + 9 * u), by + math.sin(a) * (r + 9 * u)), 2)
            if tl >= 420:
                u2 = (tl - 420) / 160.0
                b2 = self.hand_mid(0)
                self.draw_block_in_hand(scene, self.steady(game)[0], (lerp(bx, b2[0], u2), lerp(by, b2[1], u2) + 8 * math.sin(math.pi * u2)), 1.0)

    def draw_plate(self, scene):
        th = self.order[4]
        x, y, sc = self.pos[th]
        name = PROF_CAST[th][1]
        w = self.hand[15].size(name)[0] + 24
        r = pygame.Rect(0, 0, w, 22)
        r.center = (int(x) - 4, int(y) + 8)
        pygame.draw.rect(scene, (22, 18, 24), r.move(3, 3), border_radius=4)
        pygame.draw.rect(scene, (206, 170, 90), r, border_radius=4)
        pygame.draw.rect(scene, UTAH_RED, (r.x, r.y, r.w, 4), border_radius=3)
        text_center(scene, self.hand[15], name, r.centerx, r.centery + 2, (60, 44, 20))

    def draw_bubble(self, scene):
        b = self.bubble
        if not b:
            return
        font = self.hand[18]
        lines = b['lines']
        w = max(font.size(l)[0] for l in lines) + 40
        h = len(lines) * 24 + 24
        surf = pygame.Surface((w + 10, h + 34), pygame.SRCALPHA)
        r = pygame.Rect(3, 3, w, h)
        pygame.draw.rect(surf, (30, 24, 30, 90), r.move(3, 4), border_radius=14)
        pygame.draw.rect(surf, (252, 250, 242), r, border_radius=14)
        pygame.draw.rect(surf, INK, r, 3, border_radius=14)
        pygame.draw.polygon(surf, (252, 250, 242), [(r.centerx - 8, r.bottom - 2), (r.centerx + 14, r.bottom - 2),
                                                    (r.centerx + 6, r.bottom + 24)])
        pygame.draw.lines(surf, INK, False, [(r.centerx - 8, r.bottom), (r.centerx + 6, r.bottom + 24),
                                             (r.centerx + 14, r.bottom)], 3)
        for i, l in enumerate(lines):
            img = font.render(l, True, INK)
            surf.blit(img, (r.centerx - img.get_width() // 2, r.y + 12 + i * 24))
        pop = ease_out_back(min(1.0, b['t'] / 200))
        life = b['t'] / b['dur']
        a = 255 if life < .88 else int(255 * (1 - life) / .12)
        if pop < .99:
            surf = pygame.transform.smoothscale(surf, (max(1, int(surf.get_width() * pop)),
                                                       max(1, int(surf.get_height() * pop))))
        if a < 255:
            surf.set_alpha(max(0, a))
        who = b.get('who')
        th = self.order[4] if who is None else who
        x, y, sc = self.pos[th]
        shift = 80 if who is None or who == self.order[4] else 0
        scene.blit(surf, (int(clamp(x - surf.get_width() // 2 + shift, 14, OX - 24 - surf.get_width())),
                          int(452 - surf.get_height())))

    # ---- students: the two cameos, the crowd, the front desk ----
    def cm_pose(self, key, game):
        c = self.cm[key]
        if c['left'] > 0 and c['anim']:
            return c['anim'], c['t']
        if game.over:
            return GRADE_MOOD[getattr(self, 'final_grade', 'F')][3], self.tm
        if game.paused:
            return ('sip' if key == 'me' else 'sleep'), self.tm
        return 'idle', self.tm + (0 if key == 'me' else 700)

    def draw_cameo(self, scene, key, game, t):
        x, feet, sc = self.CAMEO_X[key], 781, .8
        anim, tt = self.cm_pose(key, game)
        sh = self.sheets[key]
        hop = 0
        if anim == 'cheer':
            hop = -abs(math.sin(tt / 140.0)) * 20
        if not sh.ok:
            fallback_figure(scene, x, feet + hop, sc, (40, 40, 50))
            return
        i = sh.frame_of(anim, tt, anim not in ('startle', 'faint'))
        self.cm_anch[key] = sh.draw(scene, i, x, feet + hop, sc)
        if anim == 'sleep':
            for k in range(3):
                f = (t * .5 + k / 3) % 1.0
                img = self.hand[22].render('Z', True, (236, 236, 248))
                img.set_alpha(int(255 * (1 - f)))
                scene.blit(img, (int(x + 34 + f * 22), int(650 - f * 40)))

    def draw_cbub(self, scene, key):
        b = self.cm[key]['bubble']
        if not b:
            return
        font = self.hand[15]
        lines = wrap_text(font, b['text'], 180)
        w = max(font.size(l)[0] for l in lines) + 22
        h = len(lines) * 19 + 12
        surf = pygame.Surface((w + 6, h + 18), pygame.SRCALPHA)
        r = pygame.Rect(2, 2, w, h)
        pygame.draw.rect(surf, (252, 250, 242), r, border_radius=10)
        pygame.draw.rect(surf, INK, r, 2, border_radius=10)
        tx = r.centerx + (14 if key == 'me' else -14)
        pygame.draw.polygon(surf, (252, 250, 242), [(tx - 6, r.bottom - 1), (tx + 6, r.bottom - 1), (tx, r.bottom + 12)])
        pygame.draw.lines(surf, INK, False, [(tx - 6, r.bottom), (tx, r.bottom + 12), (tx + 6, r.bottom)], 2)
        for i, l in enumerate(lines):
            img = font.render(l, True, INK)
            surf.blit(img, (r.centerx - img.get_width() // 2, r.y + 6 + i * 19))
        left = b['dur'] - b['t']
        a = 255 if left > 260 else int(255 * max(0, left) / 260)
        if b['t'] < 120:
            a = int(255 * b['t'] / 120)
        surf.set_alpha(clamp(a, 0, 255))
        cx = self.CAMEO_X[key] + (-38 if key == 'me' else 38)
        x = clamp(cx - surf.get_width() // 2, 892, 1250 - surf.get_width())
        scene.blit(surf, (int(x), 636 - surf.get_height()))

    def build_front_desk(self):
        d = pygame.Surface((396, 60), pygame.SRCALPHA)
        sh = pygame.Surface((396, 60), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 140), (16, 14, 368, 34), border_radius=4)
        d.blit(blur(sh, 4), (0, 0))
        body = pygame.Rect(12, 19, 368, 23)
        wood_fill(d, body, (126, 86, 54), 77, 1.4)
        for x in range(body.x + 34, body.right - 10, 68):
            pygame.draw.line(d, (86, 56, 36), (x, body.y + 3), (x, body.bottom - 2))
            pygame.draw.line(d, (160, 116, 74), (x + 1, body.y + 3), (x + 1, body.bottom - 2))
        pygame.draw.line(d, (70, 46, 30), (body.x, body.bottom - 1), (body.right, body.bottom - 1), 2)
        top = pygame.Rect(10, 10, 372, 10)
        vgrad(d, top, (214, 166, 108), (160, 114, 70))
        pygame.draw.line(d, (246, 206, 150), (top.x + 3, top.y), (top.right - 3, top.y))
        pygame.draw.rect(d, (76, 50, 32), top, 1, border_radius=3)
        return d

    def draw_front_desk(self, scene, game, t):
        jn = self.cm['junho']
        if not (jn['left'] > 0 and jn['anim'] in ('sip', 'smug')):
            cx = self.CAMEO_X['junho'] + 72                  # Junho's coffee
            pygame.draw.rect(scene, (244, 244, 244), (cx, 722, 13, 14), border_radius=2)
            pygame.draw.rect(scene, (160, 108, 66), (cx, 727, 13, 5))
            pygame.draw.arc(scene, (244, 244, 244), (cx + 8, 725, 9, 8), -1.57, 1.57, 2)
        if not hasattr(self, 'desk_surf'):
            self.desk_surf = self.build_front_desk()
        scene.blit(self.desk_surf, (872, 726))
        for key, name in (('me', ME_NAME), ('junho', JUNHO_NAME)):
            plate = pygame.Rect(self.CAMEO_X[key] - 34, 748, 68, 16)
            pygame.draw.rect(scene, PAPER, plate, border_radius=3)
            pygame.draw.rect(scene, UTAH_RED, (plate.x, plate.y, plate.w, 3))
            text_center(scene, self.tiny, name, plate.centerx, plate.centery + 2, INK)

    def draw_students(self, scene, game, t):
        scene.set_clip(pygame.Rect(0, 0, W, 765))
        sh = self.sheets['students']
        for i, (x, feet, sc) in enumerate(self.STU):
            st = self.stu[i]
            if st['delay'] <= 0 and st['left'] > 0 and st['anim']:
                anim, tt = st['anim'], st['t']
            elif i == 3 and self.no_clear > 26000 and not game.over:
                anim, tt = 'sleep', 0
            else:
                anim, tt = 'idle', self.tm * .6 + i * 523
            if anim == 'cheer':
                feet -= abs(math.sin(tt / 150.0 + i)) * 12 * (1 if sc > .7 else .6)
            if not sh.ok:
                fallback_figure(scene, x, feet, sc, (70, 90, 120))
                continue
            self.stu_anch[i] = sh.draw(scene, sh.frame_of(anim, tt, True, i), x, feet, sc)
        for key in ('me', 'junho'):
            self.draw_cameo(scene, key, game, t)
        self.draw_front_desk(scene, game, t)
        for key in ('me', 'junho'):
            self.draw_cbub(scene, key)
            a = self.cm_anch.get(key)
            anim, _ = self.cm_pose(key, game)
            if a and anim in ('phone', 'selfie', 'card'):
                px, py = a[1]
                if self.cards and anim == 'card':           # the judge's score card
                    r = pygame.Rect(0, 0, 34, 42)
                    r.midbottom = (int(px), int(py) + 6)
                    pygame.draw.rect(scene, (252, 250, 242), r, border_radius=4)
                    pygame.draw.rect(scene, UTAH_RED, r, 3, border_radius=4)
                    text_center(scene, self.hand[28], str(self.cards[key]), r.centerx, r.centery, UTAH_RED)
                elif anim == 'phone':
                    add_glow(scene, int(px), int(py) - 24, 34, (60, 60, 36))
                elif anim == 'selfie' and int(self.tm / 300) % 4 == 0:
                    add_glow(scene, int(px), int(py) - 14, 40, (70, 70, 70))
        if game.over and GRADE_MOOD[getattr(self, 'final_grade', 'F')][3] == 'phone':   # phone flashlights
            for i, a in enumerate(self.stu_anch):
                if a:
                    add_glow(scene, int(a[1][0]), int(a[1][1]) - 14, 26, (52, 52, 30))
        scene.set_clip(None)


    # ---- the chalkboard playfield ----
    def draw_board(self, scene, game, t):
        scene.blit(self.wood, (OX - 14 - self.wood_pad, OY - 14 - self.wood_pad))
        frame = pygame.Rect(OX - 14, OY - 14, BW + 28, BH + 28)
        layer = self.chalk_bg.copy()
        self.draw_circuit(layer)
        self.draw_uac(layer)
        self.draw_clk_wave(layer)
        color = COLORS[game.kind + 1]
        if not game.over:
            cols = [game.x + dx for dx, _ in game.cells]
            x0, x1 = max(0, min(cols)), min(COLS, max(cols) + 1)
            if x1 > x0:
                add_rect(layer, (x0 * CELL, 0, (x1 - x0) * CELL, BH), (9, 13, 11))
        for y in range(ROWS):
            row = game.board[y]
            for x in range(COLS):
                v = row[x]
                if v:
                    layer.blit(marker_block(COLORS[v], CELL), (x * CELL, y * CELL))
        for f in self.fx:
            p = f['t'] / f['dur']
            if p < 0:
                continue
            if f['type'] == 'lock':
                v = int(120 * (1 - p) ** 2)
                for cx, cy in f['cells']:
                    if cy >= 0:
                        add_rect(layer, (cx * CELL + 1, cy * CELL + 1, CELL - 2, CELL - 2), (v, v, v))
            elif f['type'] == 'trail':
                fade = (1 - p) ** 1.5
                for cx in f['xs']:
                    for k in range(4):
                        xx = cx * CELL + 6 + k * 6
                        add_rect(layer, (xx, int(f['y0']), 2, int(f['y1'] - f['y0'])), scale(CHALK, .30 * fade))
            elif f['type'] == 'rows':
                sweep = ease_out_cubic(min(1, p / .6))
                ex = int(sweep * (BW + 50)) - 46
                fade = 1 - p
                for row in f['rows']:
                    yy = row * CELL
                    if ex > 0:
                        add_rect(layer, (0, yy, min(BW, ex), CELL), scale(CHALK, .55 * fade))
                    er = pygame.Rect(ex, yy + 2, 46, CELL - 4)
                    pygame.draw.rect(layer, (70, 76, 98), er, border_radius=4)
                    pygame.draw.rect(layer, (186, 142, 90), (er.x, er.y, er.w, 8), border_radius=3)
                    pygame.draw.rect(layer, (30, 30, 40), er, 2, border_radius=4)
        if not game.over:
            gy = game.y
            while game.valid(game.cells, game.x, gy + 1):
                gy += 1
            gs = ghost_marker(color)
            for dx, dy in game.cells:
                if gy + dy >= 0:
                    layer.blit(gs, ((game.x + dx) * CELL, (gy + dy) * CELL))
            bs = marker_block(color, CELL)
            for dx, dy in game.cells:
                px = int((self.vx + dx) * CELL)
                py = int((self.vy + dy) * CELL)
                layer.blit(bs, (px, py))
                if self.rot_flash > 0:
                    v = int(90 * self.rot_flash)
                    add_rect(layer, (px + 1, py + 1, CELL - 2, CELL - 2), (v, v, v))
        self.draw_led(layer, game)
        scene.blit(layer, (OX, OY))
        if self.danger > .05:
            warn = pygame.Surface((BW, 26), pygame.SRCALPHA)
            warn.fill((200, 40, 50, int(90 * self.danger * (.6 + .4 * math.sin(t * 7)))))
            scene.blit(warn, (OX, OY))
        for fl in self.floats:
            p = fl['t'] / fl['dur']
            y = fl['y'] - ease_out_cubic(p) * fl['rise']
            img = pygame.transform.rotozoom(fl['font'].render(fl['text'], True, fl['color']), -3, 1)
            img.set_alpha(int(255 * clamp((1 - p) * 2.2, 0, 1)))
            scene.blit(img, (int(fl['x'] - img.get_width() / 2), int(y - img.get_height() / 2)))
        for b in self.banners:
            if b['t'] < 0:
                continue
            p = b['t'] / b['dur']
            z = .4 + .6 * ease_out_back(min(1, p / .22))
            a = 255 if p < .7 else int(255 * (1 - p) / .3)
            cy = OY + BH * .27
            back = pygame.Surface((BW - 30, 104), pygame.SRCALPHA)
            back.fill((8, 16, 14, 150))
            back.set_alpha(a)
            scene.blit(back, (OX + 15, int(cy - 44)))
            img = pygame.transform.rotozoom(self.hand[54].render(b['text'], True, b['color']), -4, z)
            img.set_alpha(a)
            scene.blit(img, (int(OX + BW / 2 - img.get_width() / 2), int(cy - img.get_height() / 2)))
            if b.get('sub'):
                sub = self.hand[18].render(b['sub'], True, CHALK)
                sub.set_alpha(a)
                scene.blit(sub, (int(OX + BW / 2 - sub.get_width() / 2), int(cy + 34)))

    def draw_flights(self, scene, t):
        """The thrower's block flies from his hand to the top of the board."""
        for f in self.fx:
            if f['type'] != 'flight' or f['t'] < 0:
                continue
            p = clamp(f['t'] / f['dur'], 0, 1)
            kind = f['kind']
            color = COLORS[kind + 1]
            p0 = self.flight_origin(f)
            p1 = (p0[0] + 40, p0[1] - 170)
            p2 = (OX + BW / 2, OY + 24)

            def bez(u):
                return ((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
                        (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1])
            for k in range(1, 5):
                u = p - k * .06
                if u > 0:
                    bx, by = bez(u)
                    add_glow(scene, bx, by, 14 - k * 2, scale(lighten(color, .3), .5 - k * .1))
            x, y = bez(ease_out_cubic(p) if p < 1 else 1)
            sz = int(lerp(14, CELL, ease_out_cubic(p)))
            cells = SHAPES[kind]
            xs = [c[0] for c in cells]
            ys = [c[1] for c in cells]
            ox = x - ((max(xs) - min(xs) + 1) * sz) / 2 - min(xs) * sz
            oy = y - ((max(ys) - min(ys) + 1) * sz) / 2 - min(ys) * sz
            spr = marker_block(color, sz)
            for dx, dy in cells:
                scene.blit(spr, (int(ox + dx * sz), int(oy + dy * sz)))

    def draw_particles(self, scene):
        for p in self.particles:
            a = p.life / p.max
            q = max(1, int(a * 5))
            r = max(2, int(p.size * (1 + (1 - a) * .8) * 1.6))
            scene.blit(dust_sprite(r, q, chalkify(p.color)), (int(p.x) - r, int(p.y) - r))

    def draw_overlays(self, scene, game, t):
        if not (game.paused or game.over):
            return
        cx, cy = OX + BW // 2, OY + BH // 2
        scene.blit(self.dim, (OX, OY))
        big, mid = self.hand[42], self.hand[22]
        if game.paused and not game.over:
            text_center(scene, big, 'COCOA BREAK', cx, cy - 40, CHALK)
            for i in range(3):
                off = math.sin(t * 3 + i) * 5
                pygame.draw.lines(scene, (200, 206, 220), False,
                                  [(cx - 26 + i * 26, cy + 10), (cx - 26 + i * 26 + off, cy - 4),
                                   (cx - 26 + i * 26 - off, cy - 18)], 3)
            text_center(scene, mid, 'press P to resume', cx, cy + 50, (250, 214, 110))
            return
        letter = grade_for(game.score)
        head, again = GRADE_HEADLINE[letter]
        rows = head.split('\n')
        hf = big if all(big.size(r)[0] <= BW - 16 for r in rows) else self.hand[34]
        if not all(hf.size(r)[0] <= BW - 16 for r in rows):
            hf = self.hand[28]
        for i, row in enumerate(rows):
            text_center(scene, hf, row, cx, cy - 110 - (len(rows) - 1 - i) * (hf.get_height() - 4), CHALK)
        if letter not in self.stamps:
            self.stamps[letter] = build_stamp(self.hand, letter)
        st = pygame.transform.rotozoom(self.stamps[letter], 0, 1.5)
        scene.blit(st, (cx - st.get_width() // 2, cy - 90))
        text_center(scene, self.hand[18], 'FINAL SCORE', cx, cy + 30, (200, 210, 200))
        text_center(scene, self.hand[34], f'{game.score:07d}', cx, cy + 64, CHALK)
        if letter == 'A+':
            text_center(scene, mid, "DEAN'S LIST!", cx, cy + 104, (250, 214, 110))
        if int(t * 1.6) % 2 == 0:
            text_center(scene, mid, again, cx, cy + 146, (255, 150, 160))

    def build_footer(self, muted):
        w, h = W - 112, 43
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        vgrad(s, pygame.Rect(0, 0, w, h), (248, 243, 228), (222, 212, 188))
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=10)
        s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        pygame.draw.line(s, (255, 255, 250), (10, 2), (w - 10, 2))
        pygame.draw.rect(s, (110, 80, 52), (0, 0, w, h), 2, border_radius=10)
        arrows = ('left', 'right', 'up', 'down')
        items = [(['left', 'right'], 'MOVE'), (['up', 'X'], 'ROTATE'), (['down'], 'SOFT DROP'),
                 (['SPACE'], 'DROP'), (['SHIFT'], 'HOLD'), (['P'], 'PAUSE'), (['R'], 'RESTART'),
                 (['M'], 'SOUND ' + ('OFF' if muted else 'ON'))]
        lab = self.hand[15]

        def key_w(k):
            return 26 if k in arrows else self.tiny.size(k)[0] + 16
        widths = [sum(key_w(k) for k in keys) + 4 * (len(keys) - 1) + 8 + lab.size(txt)[0] for keys, txt in items]
        gap = int(clamp((w - 40 - sum(widths)) // (len(items) - 1), 8, 24))
        x = (w - (sum(widths) + gap * (len(items) - 1))) // 2
        ky = (h - 24) // 2
        for (keys, txt), iw in zip(items, widths):
            for k in keys:
                kw = key_w(k)
                cap = pygame.Rect(x, ky, kw, 24)
                pygame.draw.rect(s, (150, 130, 110), cap.move(0, 2), border_radius=6)
                pygame.draw.rect(s, (255, 253, 246), cap, border_radius=6)
                pygame.draw.rect(s, INK, cap, 2, border_radius=6)
                cx, cy = cap.center
                if k in arrows:
                    pts = {'left': [(cx + 3, cy - 5), (cx + 3, cy + 5), (cx - 4, cy)],
                           'right': [(cx - 3, cy - 5), (cx - 3, cy + 5), (cx + 4, cy)],
                           'up': [(cx - 5, cy + 3), (cx + 5, cy + 3), (cx, cy - 4)],
                           'down': [(cx - 5, cy - 3), (cx + 5, cy - 3), (cx, cy + 4)]}[k]
                    pygame.draw.polygon(s, UTAH_RED, pts)
                else:
                    img = self.tiny.render(k, True, INK)
                    s.blit(img, (cap.centerx - img.get_width() // 2, cap.centery - img.get_height() // 2))
                x += kw + 4
            x += 4
            img = lab.render(txt, True, (70, 52, 44))
            s.blit(img, (x, (h - img.get_height()) // 2))
            x += img.get_width() + gap
        return fast_alpha(s)


# Both games now use common/protocol.py (28-byte CRC-checked status frames).
# Legacy Tetris-only 0xA5+bitmap serial parsing was removed.
class SerialControls:
    def __init__(self, port):
        from common.tetris_serial import TetrisSerial
        self.manager = TetrisSerial(port)

    def poll(self, game, now):
        self.manager.poll(game, now)

    def close(self):
        self.manager.close()


def main():
    from arcade_frontend import run
    run(globals())


from christmas_theme import install as install_christmas
install_christmas(globals())
from winter_effects import install as install_winter_effects
install_winter_effects(globals())
from polish_effects import install as install_polish
install_polish(globals())
from arcade_extras import install as install_extras
install_extras(globals())
from campus_events import install as install_events
install_events(globals())
from polish_pass import install as install_polish_pass
install_polish_pass(globals())

if __name__ == '__main__':
    main()
