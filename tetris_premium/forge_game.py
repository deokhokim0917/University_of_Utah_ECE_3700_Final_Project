"""Santa's Forge 2.0 - the rules. Pure Python (no Pygame), separate from the Tetris rules.

A craft goes through four stations:
  HEAT    pump the bellows to keep the block in the hot zone          0-3 points
  HAMMER  three timed strikes on the anvil                            0-9 points
  QUENCH  dunk the cooling block into the icy barrel at the right glow 0-3 points
  WRAP    press the arrows shown, in order, before time runs out      0-3 points
Total 0-18 -> no star (failed) / bronze (7+) / silver (11+) / gold (15+).
A successful craft raises the set one level (max 3). Fully upgraded sets can still be
"polished" to earn a better star or finish an order.

Besides materials, upgrades use ingredients earned in Tetris:
  coal   every line clear        iron   3+ lines at once     ice    a Tetris
  copper a finished circuit      gold   a right quiz answer  mint   a snow day
Elves can be hired, and three letters on the order board change every day.
"""
import random

STYLES = (('snow', 'Snow Original', "Santa's original soft snow blocks."),
          ('frost', 'Frostglass', 'Icy facets, polished edges and crystal glints.'),
          ('ember', 'Hearthstone', 'Warm metal edging and tiny golden rivets.'),
          ('aurora', 'Aurora', 'Luminous bevels and little northern-light stars.'),
          ('candy', 'Candy Cane', 'Glossy hard candy with peppermint stripes.'),
          ('ginger', 'Gingerbread', 'Fresh-baked cookies with colored icing.'),
          ('ornament', 'Ornament Glass', 'Shiny tree baubles with a golden frame.'),
          ('gift', 'Gift Wrap', 'Little presents, ribbons and bows.'))
STYLE_NAME = {k: n for k, n, _ in STYLES}
COSTS = (4, 8, 12)                       # materials for level 1, 2, 3
POLISH_COST = 6                          # re-forging a masterwork
INGREDIENTS = ('coal', 'iron', 'ice', 'copper', 'gold', 'mint')
ING_NAME = {'coal': 'Coal', 'iron': 'Iron ore', 'ice': 'Ice crystal', 'copper': 'Copper wire',
            'gold': 'Gold nugget', 'mint': 'Peppermint'}
ING_SOURCE = {'coal': 'any line clear', 'iron': '3+ lines at once', 'ice': 'a Tetris',
              'copper': 'a finished circuit', 'gold': 'a right quiz answer', 'mint': 'a snow day'}
RECIPES = ({'coal': 2}, {'coal': 2, 'iron': 2}, {'iron': 2, 'ice': 1, 'gold': 1})
POLISH_RECIPE = {'coal': 1}
ELVES = (('bellows', 'Pip the Bellows Elf', 'Keeps the fire warm: the heat drops 40% slower.', 15, {'copper': 2}),
         ('hammer', 'Bram the Hammer Elf', 'Steadies the anvil: the gold zone is 40% wider.', 20, {'iron': 3}),
         ('polish', 'Tilly the Polish Elf', 'Wraps faster: +2 seconds and one free mistake.', 25, {'mint': 2}))
STATIONS = ('heat', 'hammer', 'quench', 'wrap')
STATION_NAME = {'heat': 'HEAT', 'hammer': 'HAMMER', 'quench': 'QUENCH', 'wrap': 'WRAP'}
STAR_NAMES = ('No star', 'Bronze', 'Silver', 'Gold')
TABS = ('workshop', 'orders', 'elves', 'showcase')
REQUESTERS = (('Dr. Benoit', 'for the antenna lab'), ('Dr. Bellows', 'for the sound studio'),
              ('Dr. Bhutta', 'for the server room'), ('Dr. Fatemeh', 'for the circuits lab'),
              ('Dr. Habtamu', 'for the AI lab'), ('Deokho', 'to impress Junho'), ('Junho', 'to impress nobody'))
INTRO_SCENES = (5500, 3500, 6000, 8000)     # the last scene holds the title and tagline for a few seconds
INTRO_DURATION = sum(INTRO_SCENES)

HEAT_GOAL = 2500                         # ms in the hot zone to finish the heat station
HEAT_LIMIT = 9000
WRAP_STEPS = 5
WRAP_LIMIT = 5500


def safe_int(value, default=0, maximum=999999999):
    if isinstance(value, bool):
        return default
    try:
        return min(maximum, max(0, int(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def load_progress(data=None):
    data = data if isinstance(data, dict) else {}
    levels = data.get('levels', {})
    levels = levels if isinstance(levels, dict) else {}
    levels = {key: safe_int(levels.get(key), maximum=3) for key, _, _ in STYLES[1:]}
    equipped = data.get('equipped', 'snow')
    if equipped != 'snow' and (not isinstance(equipped, str) or not levels.get(equipped, 0)):
        equipped = 'snow'
    first_time = 'inv' not in data
    inv = data.get('inv') if isinstance(data.get('inv'), dict) else {}
    inv = {k: safe_int(inv.get(k), maximum=9999) for k in INGREDIENTS}
    if first_time:                                      # a starter kit so the first craft works right away
        inv.update(coal=max(inv['coal'], 4), iron=max(inv['iron'], 2))
    stars = data.get('stars') if isinstance(data.get('stars'), dict) else {}
    stars = {k: safe_int(stars.get(k), maximum=3) for k, _, _ in STYLES[1:]}
    elves = data.get('elves') if isinstance(data.get('elves'), dict) else {}
    elves = {k: bool(elves.get(k)) for k, *_ in ELVES}
    orders = data.get('orders') if isinstance(data.get('orders'), dict) else {}
    return {'materials': safe_int(data.get('materials', 12), 12), 'levels': levels, 'equipped': equipped,
            'inv': inv, 'stars': stars, 'elves': elves, 'orders': orders,
            'orders_done': safe_int(data.get('orders_done')), 'crafts': safe_int(data.get('crafts'))}


def clear_reward(lines):
    lines = safe_int(lines, maximum=4)
    return 2 * lines + {0: 0, 1: 0, 2: 1, 3: 3, 4: 6}[lines]


def clear_ingredients(lines):
    """ingredients for one line clear in Tetris"""
    out = {}
    if lines >= 1:
        out['coal'] = 1
    if lines >= 3:
        out['iron'] = 1
    if lines >= 4:
        out['ice'] = 1
    return out


def workshop_level(progress):
    total = sum(progress['levels'].values())
    return 3 if total >= 10 else 2 if total >= 4 else 1


def stars_for(total):
    return 3 if total >= 15 else 2 if total >= 11 else 1 if total >= 7 else 0


def daily_orders(progress, day_key):
    """three letters on the board, the same for everyone on the same day"""
    o = progress['orders']
    if o.get('date') == day_key and isinstance(o.get('list'), list) and len(o['list']) == 3:
        return o
    rng = random.Random('orders-' + day_key)
    styles = [k for k, _, _ in STYLES[1:]]
    rng.shuffle(styles)
    people = list(REQUESTERS)
    rng.shuffle(people)
    lst = []
    for i in range(3):
        who, why = people[i]
        want = rng.choice((1, 1, 2, 2, 3)) if i else 1      # the first letter is always an easy one
        reward = {'materials': 6 + 3 * want + rng.randrange(3),
                  'ing': 'gold' if i == 0 else rng.choice(('gold', 'mint', 'copper', 'ice')), 'n': 1 + (want >= 2)}
        lst.append({'who': who, 'why': why, 'style': styles[i], 'stars': want, 'reward': reward})
    progress['orders'] = {'date': day_key, 'list': lst, 'done': [False, False, False]}
    return progress['orders']


class ForgeGame:
    def __init__(self, progress, day_key='today', rng=None):
        self.progress = progress
        self.day_key = day_key
        self.rng = rng or random.Random()
        self.selection = 1
        self.tab = 0
        self.order_sel = 0
        self.elf_sel = 0
        self.shelf_sel = 0
        self.phase = 'select'
        self.events = []
        self.paused = False
        self.message = 'Choose a block set to forge.'
        self.result = None
        self.reset_craft()

    # ------------------------------------------------------------------ helpers
    @property
    def style(self):
        return STYLES[self.selection][0]

    @property
    def level(self):
        return 0 if self.style == 'snow' else self.progress['levels'][self.style]

    def elf(self, key):
        return self.progress['elves'].get(key, False)

    def orders(self):
        return daily_orders(self.progress, self.day_key)

    def price(self, style=None):
        """(materials, ingredients, polish?) for the next craft of a set, or None"""
        style = style or self.style
        if style == 'snow':
            return None
        lv = self.progress['levels'][style]
        if lv >= 3:
            return POLISH_COST, dict(POLISH_RECIPE), True
        return COSTS[lv], dict(RECIPES[lv]), False

    def can_afford(self, style=None):
        p = self.price(style)
        if p is None:
            return False
        mats, ing, _ = p
        inv = self.progress['inv']
        return self.progress['materials'] >= mats and all(inv.get(k, 0) >= n for k, n in ing.items())

    def missing(self, style=None):
        p = self.price(style)
        if p is None:
            return []
        mats, ing, _ = p
        out = []
        if self.progress['materials'] < mats:
            out.append('%d materials' % (mats - self.progress['materials']))
        for k, n in ing.items():
            have = self.progress['inv'].get(k, 0)
            if have < n:
                out.append('%d %s (from %s)' % (n - have, ING_NAME[k].lower(), ING_SOURCE[k]))
        return out

    # ------------------------------------------------------------------ hub
    def switch_tab(self, direction):
        if self.phase == 'select':
            self.tab = (self.tab + direction) % len(TABS)
            self.events.append(('tab', TABS[self.tab]))

    def browse(self, direction):
        if self.phase != 'select':
            return
        tab = TABS[self.tab]
        if tab == 'workshop':
            self.selection = (self.selection + direction) % len(STYLES)
        elif tab == 'orders':
            self.order_sel = (self.order_sel + direction) % 3
        elif tab == 'elves':
            self.elf_sel = (self.elf_sel + direction) % len(ELVES)
        else:
            self.shelf_sel = (self.shelf_sel + direction) % (len(STYLES) - 1)

    def equip(self, style=None):
        if self.phase != 'select':
            return False
        if style:
            self.selection = [k for k, _, _ in STYLES].index(style)
        if self.style == 'snow' or self.level:
            self.progress['equipped'] = self.style
            self.message = STYLE_NAME[self.style] + ' equipped for Tetris.'
            self.events.append(('equip',))
            return True
        self.message = 'Forge this set first.'
        return False

    def activate(self):
        """A in the hub: what it does depends on the tab"""
        tab = TABS[self.tab]
        if tab == 'workshop':
            return self.start()
        if tab == 'orders':
            o = self.orders()
            if o['done'][self.order_sel]:
                self.message = 'That order is already delivered. New letters arrive tomorrow.'
                return False
            self.selection = [k for k, _, _ in STYLES].index(o['list'][self.order_sel]['style'])
            self.tab = 0
            self.message = 'Order picked: forge %s with a %s star or better.' % (
                STYLE_NAME[self.style], STAR_NAMES[o['list'][self.order_sel]['stars']].lower())
            self.events.append(('tab', 'workshop'))
            return True
        if tab == 'elves':
            return self.hire(ELVES[self.elf_sel][0])
        style = STYLES[1 + self.shelf_sel][0]
        return self.equip(style) if self.progress['levels'][style] else False

    def hire(self, key):
        if self.elf(key):
            self.message = 'Already working in your workshop.'
            return False
        _, name, _, mats, ing = next(e for e in ELVES if e[0] == key)
        inv = self.progress['inv']
        if self.progress['materials'] < mats or any(inv.get(k, 0) < n for k, n in ing.items()):
            need = ['%d materials' % mats] + ['%d %s' % (n, ING_NAME[k].lower()) for k, n in ing.items()]
            self.message = 'To hire %s you need %s.' % (name.split(' the ')[0], ' and '.join(need))
            return False
        self.progress['materials'] -= mats
        for k, n in ing.items():
            inv[k] -= n
        self.progress['elves'][key] = True
        self.message = '%s joined the workshop!' % name
        self.events.append(('hire', key))
        return True

    # ------------------------------------------------------------------ crafting
    def reset_craft(self):
        self.station = 0
        self.points = {}
        self.t = 0
        # heat
        self.temp = .2
        self.zone_ms = 0
        self.over_ms = 0
        self.pump_t = 9999
        # hammer
        self.strikes = []
        self.target = .35
        self.position = 0.
        self.swing_ms = 0
        self.pending_quality = None
        self.impact_sent = False
        self.swinging = False
        # quench
        self.glow = 1.0
        self.dunk_ms = None
        self.quench_q = None
        # wrap
        self.seq = []
        self.seq_i = 0
        self.mistakes = 0
        self.wrong_t = 9999
        self.done_ms = None

    def start(self):
        if self.paused or self.phase != 'select':
            return False
        if self.style == 'snow':
            return self.equip()
        if not self.can_afford():
            self.message = 'Still needed: ' + ', '.join(self.missing()) + '.'
            self.events.append(('denied',))
            return False
        self.reset_craft()
        self.polish = self.level >= 3
        self.phase = 'heat'
        self.message = 'Pump the bellows! Keep the block in the hot zone.'
        self.events.append(('station', 'heat'))
        return True

    # heat zone gets narrower for higher levels
    def heat_zone(self):
        lv = min(3, self.level + 1)
        width = .26 - .04 * lv
        lo = .52 + .02 * lv
        return lo, lo + width

    def pump(self):
        if self.paused or self.phase != 'heat' or self.done_ms is not None:
            return False
        self.temp = min(1.05, self.temp + .11)
        self.pump_t = 0
        self.events.append(('pump',))
        return True

    def strike(self):
        if self.paused or self.phase != 'hammer' or self.swinging or self.done_ms is not None:
            return False
        d = abs(self.position - self.target)
        k = 1.4 if self.elf('hammer') else 1.0
        q = 3 if d <= .06 * k else 2 if d <= .16 * k else 1 if d <= .26 * k else 0
        self.pending_quality = q
        self.swing_ms = 0
        self.swinging = True
        self.impact_sent = False
        return True

    def dunk(self):
        if self.paused or self.phase != 'quench' or self.dunk_ms is not None or self.t < 600:
            return False
        d = abs(self.glow - .5)
        self.quench_q = 3 if d <= .05 else 2 if d <= .12 else 1 if d <= .2 else 0
        self.dunk_ms = 0
        self.events.append(('quench', self.quench_q))
        return True

    def press(self, direction):
        if self.paused or self.phase != 'wrap' or self.done_ms is not None or self.t < 500:
            return False
        if direction == self.seq[self.seq_i]:
            self.seq_i += 1
            self.events.append(('wrap', True))
            if self.seq_i >= len(self.seq):
                self.end_station(self.wrap_points())
        else:
            self.mistakes += 1
            self.wrong_t = 0
            self.events.append(('wrap', False))
        return True

    def wrap_limit(self):
        return WRAP_LIMIT + (2000 if self.elf('polish') else 0)

    def wrap_points(self):
        free = 1 if self.elf('polish') else 0
        m = max(0, self.mistakes - free)
        if self.seq_i >= len(self.seq):
            return 3 if m == 0 else 2 if m <= 2 else 1
        return 1 if self.seq_i >= 3 else 0

    def heat_points(self):
        if self.zone_ms >= HEAT_GOAL:
            p = 3 if self.t <= 5500 else 2
        else:
            p = 1 if self.zone_ms >= HEAT_GOAL / 2 else 0
        if self.over_ms > 800:
            p -= 1
        return max(0, p)

    def end_station(self, pts):
        name = STATIONS[self.station]
        self.points[name] = pts
        self.done_ms = 0
        self.events.append(('station_done', name, pts))

    def next_station(self):
        self.station += 1
        self.t = 0
        self.done_ms = None
        if self.station >= len(STATIONS):
            self.finish()
            return
        name = STATIONS[self.station]
        self.phase = name
        if name == 'hammer':
            self.strikes = []
            self.target = .35
            self.message = 'Strike inside the gold zone! Three hits.'
        elif name == 'quench':
            self.glow = 1.0
            self.dunk_ms = None
            self.message = 'Dunk it when the glow reaches the orange mark.'
        elif name == 'wrap':
            self.seq = [self.rng.choice(('up', 'down', 'left', 'right')) for _ in range(WRAP_STEPS)]
            self.seq_i = 0
            self.mistakes = 0
            self.message = 'Wrap it up! Press the arrows in order.'
        self.events.append(('station', name))

    def tick(self, dt):
        if self.paused or self.phase in ('select', 'result'):
            return
        dt = min(100, max(0, float(dt)))
        self.t += dt
        if self.done_ms is not None:                 # short pause to show the station result
            self.done_ms += dt
            if self.done_ms >= 1100:
                self.next_station()
            return
        if self.phase == 'heat':
            self.pump_t += dt
            fall = .00022 * (.6 if self.elf('bellows') else 1.0) * (1 + .15 * self.level)
            self.temp = max(0.0, self.temp - fall * dt)
            lo, hi = self.heat_zone()
            if self.temp > .95:
                self.over_ms += dt
                self.zone_ms = max(0, self.zone_ms - dt * .5)
                if int((self.over_ms - dt) // 400) != int(self.over_ms // 400):
                    self.events.append(('overheat',))
            elif lo <= self.temp <= hi:
                self.zone_ms += dt
            if self.zone_ms >= HEAT_GOAL or self.t >= HEAT_LIMIT:
                self.end_station(self.heat_points())
        elif self.phase == 'hammer':
            if not self.swinging:
                rate = .62 + self.level * .08 + len(self.strikes) * .06
                self.position = 1 - abs((self.t / 1000 * rate) % 2 - 1)
            else:
                self.swing_ms += dt
                if self.swing_ms >= 260 and not self.impact_sent:
                    self.impact_sent = True
                    self.strikes.append(self.pending_quality)
                    self.message = ('Miss!', 'Rough.', 'Good!', 'Perfect!')[self.pending_quality]
                    self.events.append(('impact', self.pending_quality))
                if self.swing_ms >= 700:
                    self.swinging = False
                    self.t = 0
                    if len(self.strikes) == 3:
                        bonus = 1 if self.strikes == [3, 3, 3] else 0
                        self.end_station(min(9, sum(self.strikes) + bonus))
                    else:
                        self.target = (.35, .68, .5)[len(self.strikes)]
        elif self.phase == 'quench':
            if self.dunk_ms is None:
                if self.t >= 600:
                    self.glow = max(0.0, self.glow - dt / (2600 / (1 + .12 * self.level)))
                if self.glow <= 0:
                    self.quench_q = 0
                    self.dunk_ms = 0
                    self.events.append(('quench', 0))
            else:
                self.dunk_ms += dt
                if self.dunk_ms >= 1000:
                    self.end_station(self.quench_q)
        elif self.phase == 'wrap':
            self.wrong_t += dt
            if self.t >= self.wrap_limit():
                self.end_station(self.wrap_points())

    def finish(self):
        total = sum(self.points.values())
        stars = stars_for(total)
        success = stars > 0
        mats, ing, polish = self.price()
        style = self.style
        refund = 0
        if success:
            self.progress['materials'] -= mats
            for k, n in ing.items():
                self.progress['inv'][k] -= n
            if not polish:
                self.progress['levels'][style] = min(3, self.progress['levels'][style] + 1)
            self.progress['equipped'] = style
            self.progress['stars'][style] = max(self.progress['stars'][style], stars)
            if stars == 3:
                refund = mats // 2
                self.progress['materials'] += refund
        else:
            charge = max(1, mats // 2)                      # a failed craft costs half the materials, no ingredients
            self.progress['materials'] = max(0, self.progress['materials'] - charge)
            mats = charge
        self.progress['crafts'] += 1
        delivered = []
        if success:
            o = self.orders()
            for i, order in enumerate(o['list']):
                if not o['done'][i] and order['style'] == style and stars >= order['stars']:
                    o['done'][i] = True
                    r = order['reward']
                    self.progress['materials'] += r['materials']
                    self.progress['inv'][r['ing']] = self.progress['inv'].get(r['ing'], 0) + r['n']
                    self.progress['orders_done'] += 1
                    delivered.append(i)
                    self.events.append(('order', i))
        self.result = {'success': success, 'stars': stars, 'total': total, 'points': dict(self.points),
                       'level': self.progress['levels'][style], 'style': style, 'polish': polish,
                       'cost': mats, 'refund': refund, 'delivered': delivered}
        self.phase = 'result'
        self.events.append(('finished', success, stars))
        if not success:
            self.message = 'The block cracked. Half the materials are lost; ingredients are safe.'
        elif polish:
            self.message = 'Polished to a %s star!' % STAR_NAMES[stars].lower()
        else:
            self.message = '%s is now level %d!' % (STYLE_NAME[style], self.result['level'])

    def acknowledge(self):
        if self.phase == 'result':
            self.phase = 'select'
            self.tab = 0
            return True
        return False

    def cancel(self):
        self.phase = 'select'
        self.paused = False
        self.events = []
        self.result = None
        self.reset_craft()
        self.message = 'Unfinished craft reset. Nothing was used up.'
