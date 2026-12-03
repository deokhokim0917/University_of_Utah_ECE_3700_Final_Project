"""Campus events for UAC Tetris (an add-on layer, like arcade_extras; Game itself is untouched).

* Circuit blocks - some falling pieces carry a battery, resistor, capacitor or LED. Clear the
  line it sits in to put the part on the breadboard. All four parts complete the circuit:
  the LED lights up and you get a bonus.
* Snow Day      - a rare event: class is cancelled, gravity slows down for 15 seconds and
  snow piles up on the blocks. Every line cleared in the snow earns extra points.
* Pop Quiz      - (data here, screen in arcade_frontend) a professor stops the class with
  an ECE question in weeks 3, 6 and 12.
* Story         - (data here) Deokho and Junho's semester, four short scenes.
* Cards         - (data here) professor trading cards, dropped as Secret Santa gifts.
"""
import math
import os
import random

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
EVENT_DIR = os.path.join(ROOT, 'assets', 'events')

PARTS = ('battery', 'resistor', 'capacitor', 'led')
PART_NAMES = {'battery': 'Battery', 'resistor': 'Resistor', 'capacitor': 'Capacitor', 'led': 'LED'}
PART_CHANCE = .12                 # share of pieces that carry a part
SNOW_MS = 18000                   # 3 s of sign, then 15 s of snow
SNOW_SIGN_MS = 3200
QUIZ_WEEKS = (2, 4, 7, 12)
EVENT_GAP = 90000                 # ms of play between two interruptions (quiz or story); they queue up
# score steps: (points, speed boost, landing outline shown?, rising row every ms or 0, banner, subtitle)
TIERS = [(1500, .15, True, 0, 'PACE PICKS UP!', 'pieces fall 15% faster'),
         (4000, .35, False, 0, "DEAN'S LIST PACE!", 'faster, and no more landing outline'),
         (8000, .35, False, 30000, 'GRAD SCHOOL MODE!', 'a grey row rises every 30 seconds'),
         (15000, .6, False, 20000, 'THESIS DEFENSE!', 'top speed, rows rise every 20 seconds')]
TIER_LINES = ['Picking up the pace.\nKeep up!', 'No more hints.\nYou know this.',
              'Welcome to grad school.\nThe work piles up.', 'Thesis defense!\nConvince the committee.']
EXAM_WEEKS = (10, 15)

# ----------------------------------------------------------------------------- pop quiz
# (professor, question, [correct answer, wrong, wrong, wrong], why)  - options are shuffled in game
QUESTIONS = [
    ('fatemeh', 'Two 2 kΩ resistors in parallel. Total resistance?', ['1 kΩ', '2 kΩ', '4 kΩ', '0.5 kΩ'],
     'R1·R2 / (R1 + R2) = 4 / 4 = 1 kΩ'),
    ('fatemeh', "Ohm's law: V equals...?", ['I · R', 'I / R', 'R / I', 'I + R'], 'Voltage = current × resistance.'),
    ('fatemeh', 'A 9 V battery pushes 3 mA through a resistor. Its value?', ['3 kΩ', '27 Ω', '3 Ω', '300 Ω'],
     '9 V / 0.003 A = 3000 Ω'),
    ('fatemeh', 'Capacitors in series: the total capacitance gets...?', ['Smaller', 'Larger', 'The same', 'Zero'],
     'Series capacitors add like parallel resistors.'),
    ('fatemeh', 'What is the unit of capacitance?', ['Farad', 'Henry', 'Ohm', 'Tesla'], 'Named after Michael Faraday.'),
    ('fatemeh', 'Power used by 2 A flowing through 5 Ω?', ['20 W', '10 W', '2.5 W', '7 W'], 'P = I² · R = 4 × 5 = 20 W'),
    ('fatemeh', "Kirchhoff's current law: currents into a node...", ['Sum to zero', 'Double', 'Turn into heat', 'Reverse'],
     'What goes in must come out.'),
    ('fatemeh', 'An LED only lights up when it is...', ['Forward biased', 'Reverse biased', 'Very cold', 'Upside down'],
     'Current flows from anode to cathode.'),
    ('fatemeh', 'The time constant of an RC circuit is...', ['R · C', 'R / C', '1 / (R · C)', 'R + C'],
     'τ = R · C, in seconds.'),
    ('benoit', 'Speed of light in vacuum, roughly?', ['300,000 km/s', '300 km/s', '343 m/s', '3,000 km/s'],
     'About 3 × 10^8 m/s.'),
    ('benoit', 'A half-wave dipole for a 1 m wavelength is how long?', ['0.5 m', '1 m', '2 m', '0.25 m'],
     'Half of the wavelength.'),
    ('benoit', 'Wavelength of a 300 MHz radio wave?', ['1 m', '300 m', '1 cm', '3 m'], 'λ = c / f = 3×10^8 / 3×10^8'),
    ('benoit', 'Which equations describe all of electromagnetism?', ["Maxwell's", "Newton's", "Bernoulli's", "Hooke's"],
     'Four equations. Infinite homework.'),
    ('benoit', 'Wi-Fi commonly uses which band?', ['2.4 GHz', '2.4 MHz', '24 kHz', '240 Hz'], 'Also 5 GHz and 6 GHz.'),
    ('benoit', 'Antenna gain is usually measured in...', ['dBi', 'Volts', 'Ohms', 'Hertz'],
     'Decibels compared to an isotropic antenna.'),
    ('bellows', 'Speed of sound in air, roughly?', ['343 m/s', '34 m/s', '3,430 m/s', '300,000 km/s'],
     'At room temperature.'),
    ('bellows', 'Human hearing covers roughly...', ['20 Hz to 20 kHz', '2 Hz to 2 kHz', '200 Hz to 200 kHz', '20 kHz to 20 MHz'],
     'And it shrinks with age (and loud concerts).'),
    ('bellows', 'Nyquist says: sample at least...', ['2× the top frequency', '1× the top frequency', 'Half the top frequency', '10× the lowest'],
     "That's why audio uses 44.1 kHz."),
    ('bellows', 'Doubling the sound power adds about...', ['3 dB', '10 dB', '6 dB', '1 dB'], '10 · log10(2) ≈ 3 dB'),
    ('bellows', 'A Fourier transform turns a signal into...', ['Frequencies', 'Voltages', 'Bits', 'Resistors'],
     'Every sound is a sum of sine waves.'),
    ('bellows', 'A low-pass filter removes...', ['High frequencies', 'Low frequencies', 'The DC part', 'Everything'],
     'It lets the bass pass.'),
    ('bhutta', 'How many bits are in a byte?', ['8', '4', '16', '10'], 'Eight bits = one byte.'),
    ('bhutta', 'Binary 1010 in decimal is...', ['10', '5', '12', '1010'], '8 + 2 = 10'),
    ('bhutta', '0xFF in decimal is...', ['255', '256', '15', '100'], '16 · 15 + 15 = 255'),
    ('bhutta', 'An interrupt makes the CPU...', ['Pause and run a handler', 'Shut down', 'Erase its memory', 'Overclock'],
     'Then it goes back to what it was doing.'),
    ('bhutta', 'Which gate outputs 1 only when both inputs are 1?', ['AND', 'OR', 'XOR', 'NOT'], 'AND: both or nothing.'),
    ('bhutta', 'A stack works...', ['Last in, first out', 'First in, first out', 'At random', 'Sorted'],
     'Like a pile of plates.'),
    ('habtamu', 'Binary search in 1,000 sorted items takes about...', ['10 steps', '100 steps', '500 steps', '1,000 steps'],
     'log2(1000) ≈ 10'),
    ('habtamu', 'Gradient descent moves the weights...', ['Downhill on the loss', 'Uphill on the loss', 'At random', 'Not at all'],
     'Step by step towards a smaller error.'),
    ('habtamu', 'A model that memorizes its training data is...', ['Overfitting', 'Underflowing', 'Overclocking', 'Debugging'],
     'Great on homework, bad on the exam.'),
    ('habtamu', 'A neural-network layer is mostly...', ['Weighted sums + activation', 'Resistors', 'Sound waves', 'Sorting'],
     'Multiply, add, squash.'),
    ('habtamu', 'Big-O of a loop inside a loop over n items?', ['O(n²)', 'O(n)', 'O(log n)', 'O(1)'], 'n times n.'),
    ('habtamu', 'A tree where every parent is bigger than its children?', ['Max-heap', 'Queue', 'Linked list', 'Hash map'],
     'The biggest value sits on top.'),
]
QUIZ_RIGHT = {'fatemeh': 'Correct!\nOhm would be proud.', 'benoit': 'Correct!\nYou are on my wavelength.',
              'bellows': 'Correct!\nMusic to my ears.', 'bhutta': 'Correct!\nNo bugs in that answer.',
              'habtamu': 'Correct!\nMy model predicted that.'}
QUIZ_WRONG = {'fatemeh': 'Not quite.\nCheck your units!', 'benoit': 'Not quite.\nSignal lost.',
              'bellows': 'Not quite.\nThat was off-key.', 'bhutta': 'Not quite.\nSegmentation fault.',
              'habtamu': 'Not quite.\nMore training data needed.'}

# ----------------------------------------------------------------------------- story
# (id, trigger, image, week label, title, [(speaker, line), ...])
STORY = [
    ('first_day', 'start', 'story_1.png', 'WEEK 1', 'The first lecture',
     [('Deokho', 'First lecture of the semester! I bought three new notebooks.'),
      ('Junho', '...wake me up when something is on the exam.'),
      ('Deokho', 'Everything is on the exam, Junho.'),
      ('Junho', 'Then wake me up in week 15.')]),
    ('midterm_panic', 'week3', 'story_2.png', 'WEEK 3', 'The night before the first quiz',
     [('Deokho', 'The quiz is TOMORROW?! I only read chapters 1 and 2... of 12!'),
      ('Junho', 'zzz... it is open-note... probably...'),
      ('Deokho', 'It is NOT open-note!'),
      ('Junho', 'Then my notes are open... on my face. Goodnight.')]),
    ('lab_night', 'week5', 'story_3.png', 'WEEK 5', 'The lab project',
     [('Deokho', 'It lights up! Our circuit actually works!'),
      ('Junho', 'Told you the LED was in backwards.'),
      ('Deokho', 'You said the BATTERY was backwards.'),
      ('Junho', 'Details. We are engineers now.')]),
    ('winter_break', 'midterm', 'story_4.png', 'WEEK 10', 'Winter break',
     [('Junho', 'We survived the midterm! Both of us!'),
      ('Deokho', 'Merry Christmas, ECE! Winter break starts now!'),
      ('Junho', 'After the break... the final exam.'),
      ('Deokho', '...let us enjoy the snow first.')]),
]
STORY_TRIGGER = {s[1]: i for i, s in enumerate(STORY)}

# ----------------------------------------------------------------------------- cards
# key, name, type, HP, rarity, (move, damage, text) x2, flavour
CARDS = [
    ('benoit', 'Dr. Benoit', 'Electromagnetic', 120, 'common',
     ('Antenna Beam', '40', 'Your next piece fits perfectly.'),
     ('Maxwell Wave', '90', 'Hits everything within 300,000 km.'),
     'Can hear your Wi-Fi. Politely ignores it.'),
    ('bellows', 'Dr. Bellows', 'Acoustic', 110, 'common',
     ('Bass Drop', '60', 'Shatters the bottom 2 rows.'),
     ('Fourier Transform', '80', 'Turns any noise into a lecture.'),
     'Hears a resistor burn from three rooms away.'),
    ('bhutta', 'Dr. Bhutta', 'Computing', 100, 'common',
     ('Interrupt', '30', 'Everything stops. Even gravity.'),
     ('Compile', '100', 'Flip a coin. Tails: 1 warning.'),
     'Has never closed a browser tab. Ever.'),
    ('habtamu', 'Dr. Habtamu', 'Machine Learning', 110, 'common',
     ('Prediction', '50', 'Already knows where it goes.'),
     ('Gradient Descent', '70', 'Gets a little better every turn.'),
     'Trained a model to make coffee. Still tuning.'),
    ('fatemeh', 'Dr. Fatemeh', 'Circuits', 120, 'common',
     ('Amplifier', 'x2', 'Doubles every point for 15 seconds.'),
     ("Ohm's Law", '80', 'V = I · R. No exceptions.'),
     'Finds a short circuit just by looking at it.'),
    ('deokho', 'Deokho', 'Student', 90, 'rare',
     ('All-Nighter', '120', 'Skip sleep. Attack twice.'),
     ('Hard Drop', '80', 'Commit. No take-backs.'),
     'Brought three pens to the exam. Used none.'),
    ('junho', 'Junho', 'Student', 90, 'rare',
     ('Smug Grin', '0', 'The opponent loses confidence.'),
     ('Last-Minute Study', '150', 'Only works the night before.'),
     'Studied for 20 minutes. Got a B. Somehow.'),
]
CARD_BY_KEY = {c[0]: c for c in CARDS}
CARD_COLORS = {'benoit': (64, 120, 230), 'bellows': (150, 80, 200), 'bhutta': (60, 160, 80), 'habtamu': (240, 140, 40),
               'fatemeh': (210, 50, 50), 'deokho': (240, 196, 90), 'junho': (200, 205, 215)}
REGIONS = {'name': (.09, .065, .73, .12), 'badge': (.82, .055, .93, .13), 'move1': (.09, .655, .91, .735),
           'move2': (.09, .745, .91, .815), 'flavour': (.09, .83, .91, .885), 'footer': (.09, .925, .91, .953)}


def default_event_records():
    return {'cards': {}, 'story_seen': [], 'quiz': {'right': 0, 'total': 0, 'seen': []},
            'circuits': 0, 'snow_days': 0}


def load_event_records(records):
    base = default_event_records()
    ev = records.get('events') if isinstance(records.get('events'), dict) else {}
    for k, v in base.items():
        if not isinstance(ev.get(k), type(v)):
            ev[k] = v
    ev['cards'] = {k: int(v) for k, v in ev['cards'].items() if k in CARD_BY_KEY and isinstance(v, int) and v > 0}
    ev['story_seen'] = [s for s in ev['story_seen'] if s in [x[0] for x in STORY]]
    q = ev['quiz']
    for k in ('right', 'total'):
        q[k] = int(q.get(k, 0)) if isinstance(q.get(k, 0), int) else 0
    if not isinstance(q.get('seen'), list):
        q['seen'] = []
    records['events'] = ev
    return ev


def pick_card(rng, owned):
    """Secret Santa: professors are common, the two students are rare.
    Missing cards get a gentle boost so a collection always finishes."""
    weights = []
    for key, *_rest in CARDS:
        w = .35 if CARD_BY_KEY[key][4] == 'rare' else 1.0
        if key not in owned:
            w *= 1.8
        weights.append(w)
    return rng.choices([c[0] for c in CARDS], weights)[0]


# ----------------------------------------------------------------------------- art
_ART = {}


def art(name):
    """assets/events/<name>.png, loaded once (None if missing)"""
    if name not in _ART:
        path = os.path.join(EVENT_DIR, name + '.png')
        try:
            img = pygame.image.load(path)
            try:
                img = img.convert_alpha()
            except Exception:           # no window yet (tools/tests): keep the plain image
                pass
            _ART[name] = img
        except (pygame.error, FileNotFoundError, OSError):
            _ART[name] = None
    return _ART[name]


_SCALED = {}


def art_scaled(name, width):
    key = (name, width)
    if key not in _SCALED:
        src = art(name)
        _SCALED[key] = None if src is None else pygame.transform.smoothscale(
            src, (width, max(1, round(src.get_height() * width / src.get_width()))))
    return _SCALED[key]


# ----------------------------------------------------------------------------- game layer
def install(g):
    AG, LR = g['ArcadeGame'], g['LectureRenderer']
    COLS, ROWS = g['COLS'], g['ROWS']
    if len(g['COLORS']) == 8:
        g['COLORS'].append((122, 126, 136))      # 8 = grey rising row (same list object the game draws from)

    old_restart, old_spawn, old_lock, old_tick, old_fire = AG.restart, AG.spawn, AG.lock, AG.tick, AG.fire_power

    def restart(self):
        self.event_rng = None
        old_restart(self)
        seed = getattr(self, 'seed', None)
        self.event_rng = random.Random(seed * 31 + 7 if seed else None)
        self.parts = []                 # [row object, column, part] - rows move with the board
        self.tray = set()
        self.piece_part = None
        self.snow_ms = 0
        self.snow_done = False
        self.snow_t = 0
        self.circuits = 0
        self.tier = 0
        self.rise_ms = 0
        self.roll_part()
    AG.restart = restart

    def check_tier(self):
        """harder as the score climbs (short games reach the first steps within a few minutes)"""
        if getattr(self, 'is_demo', False):
            return
        while self.tier < len(TIERS) and self.score >= TIERS[self.tier][0]:
            self.tier += 1
            self.rise_ms = 0
            self.events.append(('tier', self.tier))
    AG.check_tier = check_tier

    def roll_part(self):
        self.piece_part = None
        rng = getattr(self, 'event_rng', None)
        if rng is None or getattr(self, 'is_demo', False) or self.over:
            return
        if rng.random() < PART_CHANCE:
            missing = [p for p in PARTS if p not in self.tray]
            part = rng.choice(missing) if missing and rng.random() < .75 else rng.choice(PARTS)
            self.piece_part = (rng.randrange(len(self.cells)), part)
    AG.roll_part = roll_part

    def spawn(self, kind=None):
        old_spawn(self, kind)
        if kind is None:
            self.roll_part()
        else:
            self.piece_part = None          # the piece coming out of HOLD never carries a part
    AG.spawn = spawn

    def collect(self):
        """parts whose row has left the board were cleared: they go onto the breadboard"""
        alive = set(map(id, self.board))
        keep = []
        for entry in self.parts:
            if id(entry[0]) in alive:
                keep.append(entry)
                continue
            part = entry[2]
            self.events.append(('part', part))
            self.tray.add(part)
            if all(p in self.tray for p in PARTS):
                bonus = 500 * self.level
                self.score += bonus
                self.best = max(self.best, self.score)
                self.circuits += 1
                self.tray = set()
                self.events.append(('circuit', bonus))
        self.parts = keep
    AG.collect_parts = collect

    def lock(self):
        pp = getattr(self, 'piece_part', None)
        if pp and not self.over and pp[0] < len(self.cells):
            dx, dy = self.cells[pp[0]]
            x, y = self.x + dx, self.y + dy
            if 0 <= y < ROWS:
                self.parts.append([self.board[y], x, pp[1]])
        self.piece_part = None
        level0, lines0 = self.level, self.lines
        old_lock(self)
        if hasattr(self, 'parts'):
            self.collect_parts()
        if getattr(self, 'snow_ms', 0) > 0 and self.lines > lines0:
            bonus = 50 * (self.lines - lines0) * self.level
            self.score += bonus
            self.best = max(self.best, self.score)
            self.events.append(('snow_bonus', bonus))
        if self.level > level0 and not self.over:
            maybe_snow(self)
        if not self.over:
            self.check_tier()
    AG.lock = lock

    def maybe_snow(self):
        rng = getattr(self, 'event_rng', None)
        if rng is None or self.snow_done or getattr(self, 'is_demo', False):
            return
        w = self.level
        if w < 4 or w in EXAM_WEEKS or w in QUIZ_WEEKS or getattr(self, 'exam', None):
            return
        if rng.random() < .3 or getattr(self, 'force_snow', False):
            self.snow_done = True
            self.snow_ms = SNOW_MS
            self.snow_t = 0
            self.events.append(('snow_day',))
    AG.maybe_snow = maybe_snow

    def tick(self, dt):
        tier = getattr(self, 'tier', 0)
        if tier and not self.paused and not self.over:
            _, boost, _, rise, _, _ = TIERS[tier - 1]
            interval = max(75, int(780 * (0.83 ** (self.level - 1))))
            used = .5 if getattr(self, 'exam', None) else 0.0
            boost = max(0.0, min(boost, interval / 62.0 - 1 - used))   # hard, but never faster than ~62 ms a row
            self.fall_ms += dt * boost                  # faster gravity
            if rise:
                self.rise_ms += dt
                if self.rise_ms >= rise:
                    self.rise_ms = 0
                    g['add_garbage'](self, 1)
                    if hasattr(self, 'parts'):
                        self.collect_parts()
                    self.events.append(('rise',))
        if getattr(self, 'snow_ms', 0) > 0 and not self.paused and not self.over:
            self.snow_ms -= dt
            self.snow_t += dt
            if self.snow_ms < SNOW_MS - SNOW_SIGN_MS:
                self.fall_ms -= dt * .5          # gravity at half speed while it snows
            if self.snow_ms <= 0:
                self.snow_ms = 0
                self.events.append(('snow_end',))
        old_tick(self, dt)
    AG.tick = tick

    def fire_power(self, key):
        old_fire(self, key)
        if hasattr(self, 'parts'):
            self.collect_parts()                 # Bellows' shockwave also clears parts
    AG.fire_power = fire_power

    # ---------------------------------------------------------------- drawing
    old_board, old_render, old_handle, old_update = LR.draw_board, LR.render, LR.handle, LR.update
    OX, OY, CELL = g['OX'], g['OY'], g['CELL']

    def icon(part, size):
        return art_scaled('icon_' + part, size)

    def draw_part(scene, part, x, y, size=None):
        size = size or CELL - 6
        img = icon(part, size)
        if img is None:
            return
        back = pygame.Rect(0, 0, size + 2, size + 2)
        back.center = (int(x), int(y))
        s = pygame.Surface(back.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (12, 18, 16, 150), s.get_rect(), border_radius=6)
        scene.blit(s, back)
        scene.blit(img, img.get_rect(center=(int(x), int(y))))

    BLANK = {}

    def no_ghost(color):
        if 'img' not in BLANK:
            BLANK['img'] = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        return BLANK['img']

    def draw_board(self, scene, game, t):
        tier = getattr(game, 'tier', 0)
        if tier and not TIERS[tier - 1][2]:
            real = g['ghost_marker']
            g['ghost_marker'] = no_ghost
            try:
                old_board(self, scene, game, t)
            finally:
                g['ghost_marker'] = real
        else:
            old_board(self, scene, game, t)
        if tier and TIERS[tier - 1][3]:
            draw_rise_meter(self, scene, game, TIERS[tier - 1][3])
        if getattr(game, 'snow_ms', 0) > 0 or getattr(self, 'snow_left', 0) > 0:
            draw_snow_caps(self, scene, game)
        if not hasattr(game, 'parts'):
            return
        index = {id(row): y for y, row in enumerate(game.board)}
        for row, x, part in game.parts:
            y = index.get(id(row))
            if y is not None and row[x]:
                draw_part(scene, part, OX + x * CELL + CELL / 2, OY + y * CELL + CELL / 2)
        pp = getattr(game, 'piece_part', None)
        if pp and not game.over and pp[0] < len(game.cells):
            vx = self.vx if getattr(self, 'vx', None) is not None else game.x
            vy = self.vy if getattr(self, 'vy', None) is not None else game.y
            dx, dy = game.cells[pp[0]]
            if vy + dy >= 0:
                pulse = 1 + .08 * math.sin(t * 8)
                draw_part(scene, pp[1], OX + (vx + dx) * CELL + CELL / 2, OY + (vy + dy) * CELL + CELL / 2,
                          int((CELL - 6) * pulse))
    LR.draw_board = draw_board

    def draw_rise_meter(self, scene, game, rise):
        """thin red bar under the board: fills up until the next grey row rises"""
        u = min(1.0, game.rise_ms / float(rise))
        r = pygame.Rect(OX, OY + g['BH'] + 4, g['BW'], 6)
        pygame.draw.rect(scene, (40, 20, 20), r, border_radius=3)
        pygame.draw.rect(scene, (230, 80, 70) if u > .8 else (200, 120, 90), (r.x, r.y, int(r.w * u), r.h), border_radius=3)

    def draw_snow_caps(self, scene, game):
        depth = min(7.0, getattr(game, 'snow_t', 0) / 1800.0 * 7) if game.snow_ms > 0 else getattr(self, 'snow_left', 0)
        if depth < .5:
            return
        for x in range(COLS):
            for y in range(ROWS):
                if game.board[y][x]:
                    px, py = OX + x * CELL, OY + y * CELL
                    h = int(depth)
                    pygame.draw.rect(scene, (236, 244, 255), (px, py - h + 2, CELL, h), border_radius=3)
                    pygame.draw.circle(scene, (250, 252, 255), (px + CELL // 3, py - h + 3), max(2, h // 2 + 1))
                    pygame.draw.line(scene, (186, 206, 230), (px + 1, py + 2), (px + CELL - 2, py + 2))
                    break

    def update(self, game, dt):
        old_update(self, game, dt)
        self.circuit_flash = max(0.0, getattr(self, 'circuit_flash', 0.0) - dt / 1500)
        if getattr(game, 'snow_ms', 0) > 0:
            self.snow_left = min(7.0, game.snow_t / 1800.0 * 7)
            flakes = self.__dict__.setdefault('snowstorm', [])
            while len(flakes) < 160:
                flakes.append([random.uniform(0, g['W']), random.uniform(-g['H'], 0), random.uniform(60, 160),
                               random.uniform(-30, 30), random.choice((2, 2, 3, 4))])
        else:
            self.snow_left = max(0.0, getattr(self, 'snow_left', 0.0) - dt / 900)
        flakes = self.__dict__.get('snowstorm', [])
        for f in flakes:
            f[1] += f[2] * dt / 1000
            f[0] += (f[3] + 25 * math.sin(f[1] / 60)) * dt / 1000
        if getattr(game, 'snow_ms', 0) <= 0:
            flakes[:] = [f for f in flakes if f[1] < g['H']]
        else:
            for f in flakes:
                if f[1] > g['H']:
                    f[0], f[1] = random.uniform(0, g['W']), random.uniform(-40, 0)
    LR.update = update

    def render(self, screen, game, elapsed):
        old_render(self, screen, game, elapsed)
        if getattr(game, 'is_demo', False) or not hasattr(game, 'tray'):
            return
        draw_breadboard(self, screen, game, elapsed / 1000.0)
        for x, y, *_rest in self.__dict__.get('snowstorm', []):
            s = _rest[2]
            pygame.draw.rect(screen, (240, 246, 255), (int(x), int(y), s, s))
        if getattr(game, 'snow_ms', 0) > SNOW_MS - SNOW_SIGN_MS:
            draw_snow_sign(self, screen, game)
    LR.render = render

    def font(size):
        f = _ART.get(('font', size))
        if f is None:
            path = os.path.join(ROOT, 'assets', 'fonts', 'UACPixel-Regular.ttf')
            f = _ART[('font', size)] = pygame.font.Font(path, size) if os.path.isfile(path) else pygame.font.SysFont('arial', size, True)
        return f
    g['event_font'] = font

    def draw_breadboard(self, screen, game, t):
        """the four parts of the circuit, top left under the title"""
        r = pygame.Rect(30, 92, 216, 60)
        flash = getattr(self, 'circuit_flash', 0.0)
        panel = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (230, 226, 206, 235), panel.get_rect(), border_radius=8)
        for i in range(10):                                   # breadboard holes
            for j in (0, 1):
                pygame.draw.rect(panel, (190, 186, 168, 255), (8 + i * 20, 6 + j * 44, 4, 4))
        pygame.draw.rect(panel, (120, 96, 60, 255), panel.get_rect(), 2, border_radius=8)
        screen.blit(panel, r)
        f = font(14)
        label = f.render('CIRCUIT', True, (90, 70, 40))
        screen.blit(label, (r.x + 8, r.y + 20))
        got = game.tray if flash <= 0 else set(PARTS)
        for i, part in enumerate(PARTS):
            cx, cy = r.x + 90 + i * 36, r.centery
            name = 'led_on' if part == 'led' and flash > 0 else part
            img = icon(name, 30)
            if img is None:
                continue
            if part in got:
                screen.blit(img, img.get_rect(center=(cx, cy)))
            else:
                ghost = img.copy()
                ghost.set_alpha(60)
                screen.blit(ghost, ghost.get_rect(center=(cx, cy)))
            if i < 3:
                pygame.draw.line(screen, (60, 60, 60) if part in got else (180, 176, 160), (cx + 15, cy), (cx + 21, cy), 2)
        if flash > 0:
            spark = icon('spark', 44)
            if spark is not None:
                k = int(6 * math.sin(t * 30))
                screen.blit(spark, spark.get_rect(center=(r.right - 6 + k, r.y + 6)))

    def draw_snow_sign(self, screen, game):
        u = (SNOW_MS - game.snow_ms) / SNOW_SIGN_MS          # 0..1 over the sign time
        sign = art_scaled('snow_sign', 560)
        cx = OX + g['BW'] // 2
        drop = min(1.0, u / .18)
        bounce = 1 - (1 - drop) ** 3
        y = int(-420 + bounce * (OY + 150 + 420))
        if u > .85:
            y -= int((u - .85) / .15 * 600)
        if sign is not None:
            rect = sign.get_rect(midtop=(cx, y))
            screen.blit(sign, rect)
            board = pygame.Rect(rect.x + rect.w * .16, rect.y + rect.h * .32, rect.w * .66, rect.h * .38)
        else:
            board = pygame.Rect(cx - 220, y + 60, 440, 120)
            pygame.draw.rect(screen, (120, 74, 40), board, border_radius=10)
        a = font(42).render('SNOW DAY!', True, (255, 250, 240))
        sh = font(42).render('SNOW DAY!', True, (70, 36, 20))
        screen.blit(sh, sh.get_rect(center=(board.centerx + 3, board.centery - 14)))
        screen.blit(a, a.get_rect(center=(board.centerx, board.centery - 17)))
        b = font(14).render('CLASS CANCELLED - GRAVITY SLOWS DOWN', True, (255, 236, 200))
        screen.blit(b, b.get_rect(center=(board.centerx, board.centery + 22)))

    def handle(self, game, events):
        old_handle(self, game, events)
        if getattr(game, 'is_demo', False):
            return
        for ev in events:
            k = ev[0]
            if k == 'part':
                self.cbub('me', 'Got a %s!' % PART_NAMES[ev[1]].lower(), 1100)
            elif k == 'circuit':
                self.circuit_flash = 1.0
                self.queue_banner({'text': 'CIRCUIT COMPLETE!', 'color': (255, 120, 110),
                                   'sub': 'the LED lights up  +%d points' % ev[1], 'dur': 2400})
                self.prof_say('fatemeh', 'It works!\nKirchhoff would be proud.', 2800)
                self.group('cheer', 1400)
            elif k == 'snow_day':
                for b in self.banners:                  # the snow sign gets the stage to itself
                    if b['t'] >= 0:
                        b['t'] = b['dur']
                    else:
                        b['t'] -= SNOW_SIGN_MS
                self.prof_say('bhutta', 'Snow day!\nClass is cancelled!', 2600)
                self.crowd('cheer', 1600, 90)
                self.cbub('junho', 'Best day ever.', 1600)
            elif k == 'tier':
                _, _, _, _, title, sub = TIERS[ev[1] - 1]
                self.queue_banner({'text': title, 'color': (255, 150, 110), 'sub': sub, 'dur': 2400})
                self.prof_say(g['PROF_CAST'][self.order[4]][0], TIER_LINES[ev[1] - 1], 2600)
                self.crowd('worried', 1400, 80)
                self.cbub('me', ('Faster?!', 'Where is the outline?!', 'The floor is rising!', 'I need a coffee.')[ev[1] - 1], 1500)
            elif k == 'rise':
                self.cbub('junho', 'Incoming!', 900)
            elif k == 'snow_end':
                self.say('The snow stopped.\nBack to class!', 2400)
            elif k == 'snow_bonus':
                self.floats.append({'x': OX + g['BW'] / 2, 'y': OY + g['BH'] / 2, 'text': '+%d snowball bonus' % ev[1],
                                    'color': (220, 240, 255), 'font': self.hand[18] if hasattr(self, 'hand') else font(14),
                                    't': 0, 'dur': 1200, 'rise': 50})
    LR.handle = handle
