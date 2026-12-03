import json
import os
"""UAC Tetris extras: records, achievements, secrets, daily challenge, professor powers,
exam rounds, the demo bot, two-player versus and the graduation theme.

Everything here is an add-on layer. The original Game class is never modified: the extra rules
(powers, exams, daily seed, versus garbage) live in small wrappers around ArcadeGame.
"""
import datetime
import math
import random

import pygame
import render_cache as _rc

# ------------------------------------------------------------------ shared settings
POWER_LINES = 8                 # lines cleared to fill the professor power meter
EXAMS = {10: ('MIDTERM', 30000, 5000), 15: ('FINAL EXAM', 30000, 10000)}   # level: (name, ms, bonus)
LEADERBOARD_SIZE = 10
GARBAGE = {1: 0, 2: 1, 3: 2, 4: 4}  # versus: lines cleared -> rows sent

POWERS = {
    'benoit': ('ANTENNA BEAM', 'The next 3 pieces are beamed in: the best fit for your stack.'),
    'bellows': ('SHOCKWAVE', 'A bass drop shatters the bottom 2 rows.'),
    'bhutta': ('INTERRUPT', 'Gravity is paused for 8 seconds.'),
    'habtamu': ('PREDICTION', 'A gold outline shows the best spot for the next 6 pieces.'),
    'fatemeh': ('AMPLIFIER', 'Line points are doubled for 15 seconds.'),
}
POWER_LINES_SAID = {
    'benoit': 'Antenna beam!\nIncoming: the perfect piece.',
    'bellows': 'Feel that bass?\nSHOCKWAVE!',
    'bhutta': 'Interrupt request granted.\nGravity: paused.',
    'habtamu': 'Let me run my model...\nPrediction ready.',
    'fatemeh': 'Gain of two!\nAmplifier on.',
}

SECRETS = [('cheat', 'Cheat code'), ('uac', 'U-A-C'), ('led', 'L-E-D'), ('bug', 'B-U-G'), ('clk', 'C-L-K'),
           ('ece', 'E-C-E'), ('irq', 'Interrupt storm'), ('drought', 'I-piece drought'),
           ('perfect', 'Perfect clear'), ('grad', 'Grad school')]
SECRET_HINTS = {'cheat': 'An old arcade code, with arrows only', 'uac': 'Type your campus',
                'led': 'Light it up', 'bug': 'The very first one was a moth', 'clk': 'Every circuit needs a heartbeat',
                'ece': 'Type your department', 'irq': 'Pause too often', 'drought': 'Wait a long time for a line piece',
                'perfect': 'Leave nothing on the board', 'grad': 'Keep studying after the final'}

# (id, title, description, reward materials)
ACHIEVEMENTS = [
    ('first_clear', 'First Steps', 'Clear your first line.', 2),
    ('first_tetris', 'Tetris!', 'Clear four lines at once.', 5),
    ('combo_4', 'Positive Feedback', 'Clear lines four drops in a row.', 6),
    ('score_2500', 'Honor Roll', 'Score 2,500 in one run.', 4),
    ('score_10000', 'Summa Cum Laude', 'Score 10,000 in one run.', 10),
    ('score_30000', 'Valedictorian', 'Score 30,000 in one run.', 20),
    ('grade_a', 'Straight A', 'Finish a run with an A or A+.', 8),
    ('lines_100', 'Centurion', 'Clear 100 lines in total.', 8),
    ('lines_1000', 'Line Lord', 'Clear 1,000 lines in total.', 20),
    ('midterm', 'Midterm Survivor', 'Pass the midterm exam (week 10).', 8),
    ('final', 'Final Boss', 'Pass the final exam (week 15).', 15),
    ('power_5', 'Power User', 'Use 5 professor powers.', 5),
    ('secrets_3', 'Curious Engineer', 'Find 3 secrets.', 5),
    ('secrets_all', 'Reverse Engineer', 'Find every secret.', 20),
    ('daily', 'Daily Grind', 'Finish a daily challenge.', 4),
    ('versus', 'Rivalry', 'Finish a two-player match.', 4),
    ('forge_master', 'Masterwork', 'Fully upgrade a block set in the forge.', 10),
    ('games_25', 'Regular', 'Play 25 games.', 6),
    ('quiz_5', "Teacher's Pet", 'Answer 5 pop quizzes correctly.', 6),
    ('circuit_1', 'It Lights Up!', 'Complete a circuit on the breadboard.', 5),
    ('snow_day', 'Snow Day!', 'Make it through a snow day.', 4),
    ('cards_all', "Gotta Grade 'Em All", 'Collect all 7 cards.', 12),
    ('story_all', 'The Whole Semester', 'See all four Deokho & Junho scenes.', 8),
    ('gold_star', 'Gold Standard', 'Earn a gold star in the forge.', 6),
    ('elves_all', 'Elf Union', 'Hire all three forge elves.', 8),
    ('orders_5', 'Special Delivery', 'Deliver 5 forge orders.', 8),
]
ACH_BY_ID = {a[0]: a for a in ACHIEVEMENTS}


def today():
    return datetime.date.today()


def class_year():
    d = today()
    return d.year + 1 if d.month >= 7 else d.year


# ------------------------------------------------------------------ save data
def default_stats():
    return {'games': 0, 'lines': 0, 'tetrises': 0, 'pieces': 0, 'play_ms': 0, 'best_combo': 0, 'powers': 0,
            'exams': 0, 'versus': 0, 'daily': 0, 'throws': {}, 'secrets': []}


def load_records(saved, records):
    """fill the new keys of the save file, tolerating missing or damaged data"""
    def as_int(v, d=0):
        try:
            return max(0, int(v))
        except (TypeError, ValueError, OverflowError):
            return d
    board = []
    for e in saved.get('leaderboard', []) if isinstance(saved.get('leaderboard'), list) else []:
        if isinstance(e, dict):
            board.append({'name': str(e.get('name', '???'))[:3].upper(), 'score': as_int(e.get('score')),
                          'lines': as_int(e.get('lines')), 'grade': str(e.get('grade', 'F'))[:2],
                          'mode': 'daily' if e.get('mode') == 'daily' else 'normal'})
    records['leaderboard'] = sorted(board, key=lambda e: -e['score'])[:LEADERBOARD_SIZE]
    stats = default_stats()
    raw = saved.get('stats') if isinstance(saved.get('stats'), dict) else {}
    for k, v in stats.items():
        if isinstance(v, int):
            stats[k] = as_int(raw.get(k, v))
    stats['throws'] = {str(k): as_int(v) for k, v in (raw.get('throws') or {}).items()} if isinstance(raw.get('throws'), dict) else {}
    valid = {s for s, _ in SECRETS}
    stats['secrets'] = [s for s in raw.get('secrets', []) if s in valid] if isinstance(raw.get('secrets'), list) else []
    records['stats'] = stats
    ach = saved.get('achievements')
    records['achievements'] = [a for a in ach if a in ACH_BY_ID] if isinstance(ach, list) else []
    daily = saved.get('daily') if isinstance(saved.get('daily'), dict) else {}
    records['daily'] = {'date': str(daily.get('date', '')), 'best': as_int(daily.get('best')),
                        'name': str(daily.get('name', ''))[:3]}
    records['intro_seen'] = bool(saved.get('intro_seen', False))
    records['theme'] = 'graduation' if saved.get('theme') == 'graduation' else 'christmas'
    records['last_name'] = str(saved.get('last_name', 'UAC'))[:3].upper() or 'UAC'
    return records


def qualifies(board, score):
    if score <= 0:
        return False
    return len(board) < LEADERBOARD_SIZE or score > board[-1]['score']


def insert_score(board, entry):
    board.append(entry)
    board.sort(key=lambda e: -e['score'])
    del board[LEADERBOARD_SIZE:]
    return board.index(entry) + 1 if entry in board else None


# ------------------------------------------------------------------ the bot (demo play and hints)
def rotations(shapes, kind):
    out, cells = [], list(shapes[kind])
    for _ in range(1 if kind == 1 else 4):
        norm = sorted(cells)
        if norm not in [sorted(c) for c in out]:
            out.append(list(cells))
        cells = [(2 - y, x) for x, y in cells]
    return out


def _fits(board, cells, x, y, cols, rows):
    for dx, dy in cells:
        cx, cy = x + dx, y + dy
        if cx < 0 or cx >= cols or cy >= rows:
            return False
        if cy >= 0 and board[cy][cx]:
            return False
    return True


def evaluate(board, cols, rows):
    heights = []
    holes = 0
    for x in range(cols):
        h = 0
        seen = False
        for y in range(rows):
            if board[y][x]:
                if not seen:
                    h = rows - y
                    seen = True
            elif seen:
                holes += 1
        heights.append(h)
    bump = sum(abs(heights[i] - heights[i + 1]) for i in range(cols - 1))
    return -0.51 * sum(heights) - 0.36 * holes * 2.0 - 0.18 * bump - 0.3 * max(heights)


def best_move(board, kind, shapes, cols, rows):
    """returns (rotation index, x, y, cells, score) of the best place for this piece"""
    best = None
    for r, cells in enumerate(rotations(shapes, kind)):
        for x in range(-3, cols + 1):
            y = -2
            if not _fits(board, cells, x, y, cols, rows):
                continue
            while _fits(board, cells, x, y + 1, cols, rows):
                y += 1
            if any(y + dy < 0 for _, dy in cells):
                continue
            b = [row[:] for row in board]
            for dx, dy in cells:
                b[y + dy][x + dx] = 9
            full = [i for i, row in enumerate(b) if all(row)]
            if full:
                b = [[0] * cols for _ in full] + [row for row in b if not all(row)]
            score = evaluate(b, cols, rows) + 0.9 * len(full) + (2.5 if len(full) == 4 else 0)
            if best is None or score > best[4]:
                best = (r, x, y, cells, score)
    return best


def best_kind(board, shapes, cols, rows):
    scored = []
    for k in range(7):
        m = best_move(board, k, shapes, cols, rows)
        if m:
            scored.append((m[4], k))
    return max(scored)[1] if scored else 0


class Bot:
    """drives an ArcadeGame through its normal actions, one action every few frames"""

    def __init__(self, g, speed_ms=110):
        self.g, self.speed = g, speed_ms
        self.plan, self.key, self.wait = None, None, 400

    def update(self, game, dt):
        if game.over or game.paused:
            return
        self.wait -= dt
        if self.wait > 0:
            return
        self.wait = self.speed * random.uniform(.7, 1.3)
        key = (game.pieces, game.kind)
        if key != self.key:
            self.key = key
            m = best_move(game.board, game.kind, self.g['SHAPES'], self.g['COLS'], self.g['ROWS'])
            self.plan = {'rot': m[0] if m else 0, 'x': m[1] if m else game.x, 'done': 0}
        p = self.plan
        if p['done'] < p['rot']:
            p['done'] += 1
            game.action('rotate')
        elif game.x < p['x']:
            before = game.x
            game.action('right')
            if game.x == before:
                game.action('drop')
        elif game.x > p['x']:
            before = game.x
            game.action('left')
            if game.x == before:
                game.action('drop')
        else:
            game.action('drop')
            self.wait += 260


# ------------------------------------------------------------------ hooks so the app hears about secrets
HOOK = {'secret': None}


def found(name, who=None):
    if who is not None and getattr(who, 'is_demo', False):
        return
    if HOOK['secret']:
        HOOK['secret'](name)


# ------------------------------------------------------------------ install: game rules + renderer additions
def install(g):
    AG = g['ArcadeGame']
    LR = g['LectureRenderer']
    g['THEME'] = 'christmas'
    COLS, ROWS, SHAPES = g['COLS'], g['ROWS'], g['SHAPES']

    # ---------- game: daily seed, powers, exams, garbage
    old_restart, old_draw_id, old_tick, old_lock, old_cheat = AG.restart, AG.draw_id, AG.tick, AG.lock, AG.start_cheat
    AG.seed = None
    AG.is_demo = False
    AG.powers_on = True

    def restart(self):
        self.rng = random.Random(self.seed) if self.seed else None
        self.power_charge, self.freeze_ms, self.amp_ms, self.predict_n, self.beam_n = 0, 0, 0, 0, 0
        self.exam, self.exams_done, self.pending_garbage = None, set(), 0
        old_restart(self)
    AG.restart = restart

    def draw_id(self):
        if getattr(self, 'cheat_ms', 0) > 0:
            return old_draw_id(self)
        if getattr(self, 'beam_n', 0) > 0:
            self.beam_n -= 1
            return best_kind(self.board, SHAPES, COLS, ROWS)
        rng = getattr(self, 'rng', None)
        if rng is None:
            return old_draw_id(self)
        if not self.bag:
            self.bag = list(range(7))
            rng.shuffle(self.bag)
        return self.bag.pop()
    AG.draw_id = draw_id

    def start_cheat(self, ms=10000):
        if getattr(self, 'rng', None) is not None:      # no cheating in the daily challenge or versus
            return False
        ok = old_cheat(self, ms)
        if ok:
            found('cheat', self)
        return ok
    AG.start_cheat = start_cheat

    def tick(self, dt):
        active = not (self.paused or self.over)
        if active and self.freeze_ms > 0:
            self.freeze_ms = max(0, self.freeze_ms - dt)
            self.fall_ms = -dt                               # Bhutta's interrupt: no gravity
        elif active and self.exam:
            interval = max(75, int(780 * (0.83 ** (self.level - 1))))
            self.fall_ms += dt * max(0.0, min(0.5, interval / 62.0 - 1))   # exams: up to 1.5x, never faster than ~62 ms a row
        if active and self.amp_ms > 0:
            self.amp_ms = max(0, self.amp_ms - dt)
        old_tick(self, dt)
        if active and self.exam and not self.over:
            self.exam['ms'] -= dt
            if self.exam['ms'] <= 0:
                name, bonus = self.exam['name'], self.exam['bonus']
                self.exam = None
                self.score += bonus
                self.best = max(self.best, self.score)
                self.events.append(('exam_pass', name, bonus))
    AG.tick = tick

    def lock(self):
        score0, lines0, level0 = self.score, self.lines, self.level
        old_lock(self)
        gained = self.score - score0
        if self.amp_ms > 0 and gained > 0:
            self.score += gained
            self.best = max(self.best, self.score)
            self.events.append(('amp_bonus', gained))
        cleared = self.lines - lines0
        if cleared and self.powers_on:
            self.power_charge += cleared
            if self.power_charge >= POWER_LINES:
                self.power_charge = 0
                self.events.append(('power_ready',))
        if self.predict_n > 0:
            self.predict_n -= 1
        if self.level != level0 and self.powers_on:
            for lvl in range(level0 + 1, self.level + 1):
                if lvl in EXAMS and lvl not in self.exams_done:
                    self.exams_done.add(lvl)
                    name, ms, bonus = EXAMS[lvl]
                    self.exam = {'name': name, 'ms': ms, 'total': ms, 'bonus': bonus}
                    self.events.append(('exam_start', name))
        if self.pending_garbage and not self.over:
            add_garbage(self, self.pending_garbage)
            self.pending_garbage = 0
    AG.lock = lock

    def fire_power(self, key):
        if key == 'bhutta':
            self.freeze_ms = 8000
        elif key == 'fatemeh':
            self.amp_ms = 15000
        elif key == 'habtamu':
            self.predict_n = 6
        elif key == 'benoit':
            self.next_id = best_kind(self.board, SHAPES, COLS, ROWS)
            self.beam_n = 2
        elif key == 'bellows':
            self.board = [[0] * COLS for _ in range(2)] + self.board[:-2]
        self.events.append(('power', key))
    AG.fire_power = fire_power

    def add_garbage(game, n):
        """versus: push n grey rows with one shared gap up from the bottom"""
        hole = random.randrange(COLS)
        top = game.board[:n]
        rows = [[8 if x != hole else 0 for x in range(COLS)] for _ in range(n)]
        game.board = game.board[n:] + rows
        if any(any(r) for r in top):
            game.over = True
            game.events.append(('gameover',))
            return
        while not game.valid(game.cells, game.x, game.y) and game.y > -4:
            game.y -= 1
        if not game.valid(game.cells, game.x, game.y):
            game.over = True
            game.events.append(('gameover',))
        game.events.append(('garbage', n))
    g['add_garbage'] = add_garbage

    # ---------- renderer: reactions, secrets, power meter, exam timer, hints, graduation decor
    old_handle, old_update, old_board, old_gradebook = LR.handle, LR.update, LR.draw_board, LR.draw_gradebook
    old_uac, old_typed, old_onkey, old_say, old_perfect = LR.start_uac, LR.check_typed, LR.on_key, LR.prof_say, LR.perfect_clear
    old_render = LR.render

    def start_uac(self):
        old_uac(self)
        found('uac', self)
    LR.start_uac = start_uac

    def check_typed(self):
        before = (self.led_t, self.bug_t, self.clk_t)
        old_typed(self)
        for name, b, a in zip(('led', 'bug', 'clk'), before, (self.led_t, self.bug_t, self.clk_t)):
            if b is None and a is not None:
                found(name, self)
    LR.check_typed = check_typed

    def on_key(self, name, game=None):
        before = self.circuit
        old_onkey(self, name, game)
        if self.circuit is not None and self.circuit is not before:
            found('ece', self)
    LR.on_key = on_key

    def prof_say(self, key, text, ms=2600):
        old_say(self, key, text, ms)
        if 'IRQ' in text:
            found('irq', self)
        elif 'No I-piece' in text:
            found('drought', self)
    LR.prof_say = prof_say

    def perfect_clear(self):
        old_perfect(self)
        found('perfect', self)
    LR.perfect_clear = perfect_clear

    def handle(self, game, events):
        old_handle(self, game, events)
        cast = g['PROF_CAST']
        for ev in events:
            k = ev[0]
            if k == 'power_ready' and not game.over:
                key = cast[self.order[4]][0]
                game.fire_power(key)
            elif k == 'power':
                key = ev[1]
                name, desc = POWERS[key]
                self.queue_banner({'text': name + '!', 'color': (255, 214, 110), 'sub': desc, 'dur': 2200})
                self.prof_say(key, POWER_LINES_SAID[key], 2800)
                self.group('cheer', 1200)
                self.power_flash = 1.0
                if key == 'bellows':
                    for _ in range(70):
                        self.particles.append(g['Particle'](g['OX'] + random.random() * g['BW'], g['OY'] + g['BH'] - 30,
                                                            random.uniform(-160, 160), random.uniform(-260, -60),
                                                            random.uniform(500, 1000), (150, 220, 255), 3, 300))
            elif k == 'exam_start':
                self.queue_banner({'text': ev[1] + '!', 'color': (255, 120, 110),
                                   'sub': 'survive 30 seconds at 1.5x speed', 'dur': 2200})
                self.group('worried', 2400)
                self.cplay('me', 'panic', 2000)
                self.cbub('me', "I DIDN'T STUDY!!", 1800)
                self.at(1500, lambda: self.cbub('junho', 'I did.', 1500))
            elif k == 'exam_pass':
                self.queue_banner({'text': 'EXAM PASSED!', 'color': (130, 230, 140),
                                   'sub': '+%d bonus points' % ev[2], 'dur': 2200})
                self.group('cheer', 2000)
                self.crowd('cheer', 1600, 90)
                self.say('Well done!\nYou passed the %s.' % ev[1].lower(), 3000)
                if g.get('THEME') == 'graduation' and ev[1] == 'FINAL EXAM':
                    self.cap_toss = 0.0
            elif k == 'garbage':
                self.cbub('junho', 'Incoming!', 1000)
            elif k == 'levelup' and ev[1] > 15:
                found('grad', self)
    LR.handle = handle

    def update(self, game, dt):
        old_update(self, game, dt)
        self.power_flash = max(0.0, getattr(self, 'power_flash', 0.0) - dt / 600)
        if getattr(self, 'cap_toss', None) is not None:
            self.cap_toss += dt
            if self.cap_toss > 3500:
                self.cap_toss = None
        if g.get('THEME') == 'graduation':
            conf = self.__dict__.setdefault('confetti', [])
            if len(conf) < 70 and random.random() < .6:
                conf.append([random.uniform(0, g['W']), -10, random.uniform(-20, 20), random.uniform(40, 90),
                             random.uniform(0, 6.28), random.choice(((200, 30, 45), (250, 250, 250), (240, 196, 90)))])
            for c in conf:
                c[0] += c[2] * dt / 1000 + math.sin(c[4]) * .3
                c[1] += c[3] * dt / 1000
                c[4] += dt / 300
            self.confetti = [c for c in conf if c[1] < g['H'] + 10]
    LR.update = update

    def draw_board(self, scene, game, t):
        old_board(self, scene, game, t)
        if getattr(game, 'predict_n', 0) > 0 and not game.over:
            key = (game.pieces, game.kind, tuple(game.cells))
            if getattr(self, 'hint_key', None) != key:
                self.hint_key = key
                self.hint = best_move(game.board, game.kind, SHAPES, COLS, ROWS)
            if self.hint:
                _, x, y, cells, _ = self.hint
                pulse = 160 + int(80 * math.sin(t * 6))
                for dx, dy in cells:
                    r = pygame.Rect(g['OX'] + (x + dx) * g['CELL'] + 2, g['OY'] + (y + dy) * g['CELL'] + 2, g['CELL'] - 4, g['CELL'] - 4)
                    pygame.draw.rect(scene, (255, 214, pulse // 2), r, 3, border_radius=4)
        if getattr(game, 'freeze_ms', 0) > 0:
            s = pygame.Surface((g['BW'], g['BH']), pygame.SRCALPHA)
            s.fill((120, 200, 255, 26))
            scene.blit(s, (g['OX'], g['OY']))
        if getattr(game, 'exam', None):
            draw_exam_timer(self, scene, game, t)
    LR.draw_board = draw_board

    def draw_exam_timer(self, scene, game, t):
        e = game.exam
        y = g['OY'] + (44 if getattr(game, 'cheat_ms', 0) > 0 else 8)
        r = pygame.Rect(g['OX'] + g['BW'] // 2 - 110, y, 220, 30)
        pygame.draw.rect(scene, (20, 16, 20), r.move(2, 3), border_radius=15)
        pygame.draw.rect(scene, (150, 30, 40), r, border_radius=15)
        fill = r.inflate(-8, -8)
        fill.w = max(0, int(fill.w * e['ms'] / e['total']))
        pygame.draw.rect(scene, (255, 120, 110), fill, border_radius=11)
        g['text_center'](scene, self.hand[15], '%s  %ds' % (e['name'], math.ceil(e['ms'] / 1000)), r.centerx, r.centery + 1, (255, 255, 255))

    def draw_gradebook(self, scene, game, t):
        old_gradebook(self, scene, game, t)
        if getattr(game, 'is_demo', False) or not getattr(game, 'powers_on', True):
            return
        draw_power_meter(self, scene, game, t)
    LR.draw_gradebook = draw_gradebook

    def draw_power_meter(self, scene, game, t):
        """professor power: fills with cleared lines, fires the thrower's power automatically"""
        cast = g['PROF_CAST']
        key = cast[self.order[4]][0]
        name, _ = POWERS[key]
        r = pygame.Rect(900, 552, 350, 62)
        pygame.draw.rect(scene, (12, 18, 15), r.move(3, 4), border_radius=8)
        pygame.draw.rect(scene, (24, 44, 35), r, border_radius=8)
        pygame.draw.rect(scene, (192, 154, 88), r, 2, border_radius=8)
        f = getattr(self, 'meter_font', None)
        if f is None:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'fonts', 'UACSnowRound-Bold.ttf')
            f = self.meter_font = pygame.font.Font(path, 14) if os.path.isfile(path) else g['load_font'](13)
        img = _rc.text(f, 'PROFESSOR POWER', (243, 231, 201))
        scene.blit(img, (r.x + 12, r.y + 7))
        img = _rc.text(f, name, (255, 214, 110))
        scene.blit(img, (r.right - img.get_width() - 12, r.y + 7))
        bar = pygame.Rect(r.x + 12, r.y + 32, r.w - 24, 18)
        pygame.draw.rect(scene, (8, 20, 16), bar, border_radius=9)
        active = max(game.freeze_ms / 8000.0, game.amp_ms / 15000.0, game.predict_n / 6.0, game.beam_n / 2.0 if game.beam_n else 0)
        if active > 0:
            fw = int(bar.w * active)
            col = (120, 210, 255)
            label = 'ACTIVE'
        else:
            fw = int(bar.w * game.power_charge / POWER_LINES)
            col = (255, 196, 90)
            label = '%d / %d lines' % (game.power_charge, POWER_LINES)
        if fw > 4:
            pygame.draw.rect(scene, col, (bar.x, bar.y, fw, bar.h), border_radius=9)
        for i in range(1, POWER_LINES):
            x = bar.x + bar.w * i // POWER_LINES
            pygame.draw.line(scene, (40, 60, 50), (x, bar.y + 3), (x, bar.bottom - 4))
        pygame.draw.rect(scene, (192, 154, 88), bar, 1, border_radius=9)
        img = _rc.text(f, label, (20, 24, 20) if fw > bar.w // 2 + 40 else (243, 231, 201))
        scene.blit(img, (bar.centerx - img.get_width() // 2, bar.centery - img.get_height() // 2))
        fl = getattr(self, 'power_flash', 0)
        if fl > 0:
            g['add_glow'](scene, r.centerx, r.centery, int(120 * fl), (60, 50, 10))

    def render(self, screen, game, elapsed):
        CROWN_LOG['list'] = []
        try:
            old_render(self, screen, game, elapsed)
        finally:
            self.crowns_drawn, CROWN_LOG['list'] = CROWN_LOG['list'], None
        if g.get('THEME') == 'graduation':
            draw_graduation(self, screen, game, elapsed / 1000.0)
        else:
            draw_xmas_hats(self, screen)
    LR.render = render

    def mortarboard(surf, x, y, size, tilt=0.0):
        s = size
        top = [(x - s, y), (x, y - s * .45), (x + s, y), (x, y + s * .45)]
        if tilt:
            c, sn = math.cos(tilt), math.sin(tilt)
            top = [(x + (px - x) * c - (py - y) * sn, y + (px - x) * sn + (py - y) * c) for px, py in top]
        pygame.draw.rect(surf, (24, 24, 30), (x - s * .5, y, s, s * .42))
        pygame.draw.polygon(surf, (30, 30, 38), top)
        pygame.draw.polygon(surf, (70, 70, 84), top, 1)
        pygame.draw.circle(surf, (240, 196, 90), (int(x), int(y)), max(2, int(s * .1)))
        pygame.draw.line(surf, (240, 196, 90), (x, y), (x + s * .75, y + s * .5), max(1, int(s * .08)))
        pygame.draw.rect(surf, (240, 196, 90), (x + s * .68, y + s * .5, max(2, s * .14), s * .35))
    g['mortarboard'] = mortarboard

    HATS = {}

    def hat_sprites():
        """santa_hats.png: Santa hat, elf hat, antler headband, scarf in four equal cells"""
        if 'list' not in HATS:
            HATS['list'] = []
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'ui', 'santa_hats.png')
            if os.path.isfile(path):
                try:
                    sheet = pygame.image.load(path).convert_alpha()
                    cw = sheet.get_width() // 4
                    for i in range(4):
                        cell = sheet.subsurface((i * cw, 0, cw, sheet.get_height())).copy()
                        HATS['list'].append(cell.subsurface(cell.get_bounding_rect(min_alpha=16)).copy())
                except Exception as exc:
                    print('santa_hats.png skipped:', exc)
        return HATS['list']

    # ---- where is the top of each head? measured from the sprite pixels, once per frame
    Sheet = g['Sheet']
    old_sheet_draw = Sheet.draw
    CROWN_LOG = {'list': None}

    def crown_of(sheet, i):
        """(x, y, head width) of the top of the head in source-frame pixels"""
        cache = sheet.__dict__.setdefault('crowns', {})
        if i not in cache:
            try:
                rect = sheet.rects[i] if sheet.rects else ((i % sheet.cols) * sheet.cw, (i // sheet.cols) * sheet.ch, sheet.cw, sheet.ch)
                cell = sheet.img.subsurface(pygame.Rect(rect))
                box = cell.get_bounding_rect(min_alpha=40)
                top, h = box.y, box.h

                def span(row):
                    xs = [x for x in range(box.x, box.right) if cell.get_at((x, row))[3] > 40]
                    return (xs[0], xs[-1]) if xs else None
                upper = span(min(box.bottom - 1, top + max(2, int(h * .05))))
                mid = span(min(box.bottom - 1, top + max(3, int(h * .11))))
                l, r = mid or upper or (box.x, box.right - 1)
                if upper:
                    cx = (upper[0] + upper[1]) / 2.0
                    l, r = max(l, cx - h * .16), min(r, cx + h * .16)   # ignore raised arms next to the head
                cache[i] = ((l + r) / 2.0, top, max(4, r - l))
            except Exception:
                cache[i] = None
        return cache[i]

    def logged_draw(self, scene, i, cx, feet, sc, alpha=255):
        out = old_sheet_draw(self, scene, i, cx, feet, sc, alpha)
        log = CROWN_LOG['list']
        if log is not None and self.ok:
            c = crown_of(self, i)
            if c:
                q = max(1, int(round(sc * 50))) / 50.0
                if self.scales:
                    q *= self.scales[i]
                px, py = self.pivots[i] if self.pivots else (88, 186)
                log.append((self, cx + (c[0] - px) * q, feet + (c[1] - py) * q, c[2] * q))
        return out
    Sheet.draw = logged_draw
    old_sheet_init = Sheet.__init__

    # theme -> folder in assets/ with redrawn sheets (hats or gowns drawn in) and their layout.json
    THEME_FOLDER = {'christmas': 'xmas', 'graduation': 'graduation'}
    THEME_LAYOUT = {}

    def theme_layout(folder):
        if folder not in THEME_LAYOUT:
            try:
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', folder, 'layout.json')) as f:
                    THEME_LAYOUT[folder] = json.load(f)
            except (OSError, ValueError):
                THEME_LAYOUT[folder] = {}
        return THEME_LAYOUT[folder]

    def named_init(self, name, *a, **k):
        old_sheet_init(self, name, *a, **k)
        self.name = name
        self.xmas = False
        # use the theme's redrawn sheet of this character, when it exists
        theme = g.get('THEME', 'christmas')
        folder = THEME_FOLDER.get(theme, '')
        meta = theme_layout(folder).get(name) if folder else None
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', folder, name + '.png')
        if self.ok and meta and os.path.isfile(path):
            try:
                self.img = pygame.image.load(path).convert_alpha()
                if 'anims' in meta:                         # a sheet with its own frame order
                    self.cw, self.ch = meta['cell']
                    self.cols, self.anims, self.pixel_art = meta['cols'], meta['anims'], meta['pixel_art']
                self.rects, self.pivots, self.scales = meta['rects'], meta['pivots'], meta['scales']
                self.anch = meta['anchors']
                self.cache = {}
                self.xmas = theme == 'christmas'
            except Exception as exc:
                print(theme, 'sheet skipped for', name, ':', exc)
    Sheet.__init__ = named_init

    def put_hat(screen, kind, x, top, head_w):
        """the brim hugs the crown: hat width follows the measured head width"""
        hats = hat_sprites()
        if not hats or kind >= len(hats):
            return
        src = hats[kind]
        fit = HAT_FIT.get(kind, (1.15, .62))
        w = max(8, int(head_w * fit[0]))
        key = (kind, w)
        img = HATS.get(key)
        if img is None:
            img = HATS[key] = pygame.transform.smoothscale(src, (w, max(4, round(src.get_height() * w / src.get_width()))))
        # the lower part of the hat (fit[1] of its height) sits above the hairline, the rest covers the crown
        screen.blit(img, (int(x - w / 2), int(top + head_w * .42 - img.get_height())))
    HAT_FIT = {0: (1.28, .62), 1: (1.25, .62), 2: (1.4, .62), 3: (1.0, .62)}
    g['put_hat'] = put_hat

    def draw_xmas_hats(self, screen):
        """Christmas theme: Santa hats on the professors, an elf hat and antlers for the cameos"""
        log = getattr(self, 'crowns_drawn', None)
        if not log or not hat_sprites():
            return
        n = 0
        for sheet, x, top, w in log:
            if getattr(sheet, 'xmas', False):
                continue                                    # this character already wears a drawn hat
            name = getattr(sheet, 'name', '')
            if name.startswith('prof_'):
                kind = 0
            elif name == 'me':
                kind = 1
            elif name == 'junho':
                kind = 2
            else:
                kind = (0, 2, 1)[n % 3]
                n += 1
            put_hat(screen, kind, x, top, w)

    def draw_graduation(self, screen, game, t):
        """graduation theme: confetti, a class-of banner, flying caps after the final exam.

        The professors wear their own gowns and tams (assets/graduation); the students wear no caps."""
        for c in getattr(self, 'confetti', []):
            w = 3 + 3 * abs(math.sin(c[4]))
            pygame.draw.rect(screen, c[5], (int(c[0]), int(c[1]), int(w), 6))
        banner = getattr(self, 'grad_banner', None)
        if banner is None:
            f = g['load_font'](20)
            text = 'CLASS OF %d' % class_year()
            img = f.render(text, True, (255, 244, 220))
            banner = pygame.Surface((img.get_width() + 60, 36), pygame.SRCALPHA)
            pygame.draw.polygon(banner, (120, 14, 26), [(0, 4), (24, 4), (24, 34), (12, 26), (0, 34)])
            pygame.draw.polygon(banner, (120, 14, 26), [(banner.get_width(), 4), (banner.get_width() - 24, 4),
                                                        (banner.get_width() - 24, 34), (banner.get_width() - 12, 26), (banner.get_width(), 34)])
            pygame.draw.rect(banner, (190, 30, 45), (12, 0, banner.get_width() - 24, 30), border_radius=3)
            pygame.draw.rect(banner, (240, 196, 90), (12, 0, banner.get_width() - 24, 30), 2, border_radius=3)
            banner.blit(img, (30, 15 - img.get_height() // 2))
            self.grad_banner = banner
        screen.blit(banner, (g['OX'] + g['BW'] // 2 - banner.get_width() // 2, 78))
        ct = getattr(self, 'cap_toss', None)
        if ct is not None:
            for i in range(18):
                u = ct / 3500.0
                x = 120 + i * 62 + math.sin(i * 1.7) * 30
                y = 720 - math.sin(min(1, u) * math.pi) * (420 + (i % 5) * 50)
                mortarboard(screen, x, y, 18, tilt=u * 9 + i)
    return g
