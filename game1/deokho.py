"""Deokho Kim - BLACK DRAGON COMMANDO.

Gameplay only (rendering: deokho_visuals.py), built on the shared systems:
``ProfessorFighter`` movement/guard/reactions/normal-attack data, ``AbilitySpec`` casts,
``AbilityArena.strike``/``combo_strike``/``hit_clone``/``add_effect`` and the ``carry`` hook.

Special Forces combat (existing PUNCH / KICK inputs, no new buttons)
    PUNCH starts a jab, KICK starts a roundhouse.  After an attack *connects* (hit or
    block), pressing either button during its recovery - or within CHAIN_GRACE after it -
    continues the chain: jab -> straight -> roundhouse -> elbow.  A miss never chains, the
    chain never turns him toward the opponent mid-string, and only the elbow has real
    knockback; no basic attack knocks down.

Current abilities: ATTENTION! (skill) and WRONG ANSWER! (ultimate), see deokho_commands.py.
The EMP grenade and Black Dragon below are LEGACY: their classes remain (imports, artwork) but
no input starts them (Deokho.LEGACY_SKILL_SPEC / LEGACY_SPECIAL_SPEC).

EMP grenade (legacy skill, standard 5 s cooldown, one active at a time)
    Fixed forward arc, one bounce, landed warning, then a radial pulse with a gameplay
    radius (the ring art is decoration).  Skill knockdown on a hit.  Gameplay only.

Black Dragon (legacy ultimate, full gauge)
    Frozen activation sequence (portrait band, salute, red eyes, emergence, command), then
    a 0.6 s red warning lane while the opponent moves freely, then a fixed-direction charge
    whose head is a real moving hitbox.  Only a confirmed hit plays the capture: carried up,
    coiled (3 impacts), driven into the floor (slam).  A miss / block skips the capture.

Airborne insertion entrance
    Presentation only, played on each round's COUNTDOWN (the board's / keyboard authority's
    existing 3 s countdown), so round initialisation and timing are untouched; see
    ``ENTRANCE_SECONDS`` and AbilityArena.entrance_time.
"""
from common.fighter import overlaps
from common.settings import FLOOR, WIDTH
from .combat_rules import AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction
from .professor import ProfessorFighter
from .deokho_commands import (AttentionCommand, WrongAnswerCommand, ATTENTION_MAX, ATTENTION_COOLDOWN,
                              WRONG_ANSWER_MAX, commandable)

CHARACTER_ID = 'deokho_kim'
TITLE = 'BLACK DRAGON COMMANDO'
ENTRANCE_SECONDS = 2.5          # fits inside the existing 3 s countdown
ENTRANCE_TIMES = {'touchdown': 1.30, 'detach': 1.55, 'ready': 1.85, 'title': (1.30, 2.45)}

# ---- Special Forces combat ---------------------------------------------------------------
CHAIN = ('jab', 'straight', 'roundhouse', 'elbow')
CHAIN_GRACE = .12               # after a connected attack ends, the next press still chains
# Balance 2026-12-02: the chain now always links (see _movement), so its speed matches the other fighters:
# jab startup .05 -> .09, kick startup .09 -> .15, jab / straight recovery .13 / .15 -> .19.
DEOKHO_ATTACKS = {
    **NORMAL_ATTACKS,
    'jab': NormalAttackSpec(.09, .07, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=7), (12, 13, 14)),
    'straight': NormalAttackSpec(.06, .08, .19, 78, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.21, push_speed=60, gauge_gain=8), (15, 16, 17)),
    'roundhouse': NormalAttackSpec(.15, .09, .22, 98, AttackProfile(10, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=300, launch_speed=260, gauge_gain=10), (18, 19, 20)),
    'elbow': NormalAttackSpec(.07, .08, .28, 76, AttackProfile(9, 2, Reaction.HIT, hit_seconds=.30, push_speed=320, gauge_gain=10), (21, 22, 23)),
}

# ---- EMP grenade -------------------------------------------------------------------------
EMP_SECONDS = .56
EMP_RELEASE = .30               # ability frame 9: the gadget leaves the hand
EMP_COOLDOWN = 5.0              # same as the other characters
EMP_SPEED = (420.0, -380.0)     # fixed forward arc (no tracking)
EMP_GRAVITY = 1500.0
EMP_BOUNCE = (.5, .35)          # (horizontal keep, vertical restitution) for the single bounce
EMP_RELEASE_HEIGHT = 120
EMP_WARNING = .45               # landed + flashing before it fires
EMP_PULSE = .22                 # shockwave grows to EMP_RADIUS over this time (one hit max)
EMP_LINGER = .45                # residual arcs / particles after the pulse
EMP_RADIUS = 130                # gameplay radius around the landed gadget
EMP_CENTER_HEIGHT = 40
EMP_MAX_FLIGHT = 3.0
EMP_PROFILE = AttackProfile(16, 4, Reaction.KNOCKDOWN, hit_seconds=.32, push_speed=260, launch_speed=260,
                            gauge_gain=18, impact='skill')

# ---- Black Dragon ------------------------------------------------------------------------
ACTIVATION_SECONDS = 2.0        # frozen sequence (shared SEQUENCE_MAX); presentation time
# Activation sequence beats (presentation seconds).  The portrait band covers 0-0.85.
SEQUENCE_TIMES = {'eyes': .80, 'outline': 1.10, 'title': 1.05, 'roar': 1.40, 'command': 1.75}
DRAGON_WARNING = .6             # dodge window once the opponent regains control
CHARGE_SPEED = 2100.0
DRAGON_START_BEHIND = 60        # the head starts this far behind Deokho
HEAD_LENGTH = 200               # moving head hitbox (horizontal)
LANE_TOP = 160                  # lane: floor up to this height (a well-timed jump clears it)
LANE_BOTTOM = 10
CAPTURE_TIMES = {'catch': .30, 'coil': .95, 'dive': 1.15, 'rise': 1.45, 'gone': 1.80}
COIL_HITS = (.40, .60, .80)     # after the catch
CAPTURE_HEIGHT = 170
FINISH_POSE = .5                # vulnerable military finishing pose that ends the cast
MISS_FADE = .45
DRAGON_MAX = DRAGON_WARNING + 1.2 + CAPTURE_TIMES['gone'] + FINISH_POSE
CONTACT_PROFILE = AttackProfile(6, 8, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0, launch_speed=300,
                                gauge_gain=0, impact='special')
COIL_PROFILE = AttackProfile(4, 0, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0, launch_speed=0,
                             gauge_gain=0, impact='skill')
SLAM_PROFILE = AttackProfile(14, 0, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=260, launch_speed=240,
                             gauge_gain=0, impact='special')


class EMPGrenade:
    """Thrown gadget: arc -> one bounce -> landed warning -> radial pulse (one hit)."""

    def __init__(self, owner, x, direction, cast_id):
        self.owner, self.direction = owner, direction
        self.x, self.y = x, FLOOR - EMP_RELEASE_HEIGHT
        self.vx, self.vy = direction * EMP_SPEED[0], EMP_SPEED[1]
        self.bounced = False
        self.landed_at = None           # age when it came to rest
        self.age = 0.0
        self.expired = False
        self.hit_id = (owner, 'emp', cast_id)
        self.result = None              # 'hit' / 'blocked' / None
        self.fired = False              # pulse feedback emitted

    @property
    def phase(self):
        if self.landed_at is None:
            return 'flight'
        t = self.age - self.landed_at
        if t < EMP_WARNING:
            return 'warning'
        if t < EMP_WARNING + EMP_PULSE:
            return 'pulse'
        return 'linger'

    @property
    def pulse_time(self):
        return 0.0 if self.landed_at is None else self.age - self.landed_at - EMP_WARNING

    @property
    def radius(self):
        t = self.pulse_time
        return 0.0 if t < 0 else EMP_RADIUS * min(1.0, t / EMP_PULSE)

    @property
    def center(self):
        return (self.x, FLOOR - EMP_CENTER_HEIGHT)

    def touches(self, body):
        cx, cy = self.center
        x, y, w, h = body
        nx, ny = max(x, min(cx, x + w)), max(y, min(cy, y + h))
        return (nx - cx) ** 2 + (ny - cy) ** 2 <= self.radius ** 2

    def update(self, arena, dt):
        if self.expired:
            return
        self.age += dt
        if self.landed_at is None:
            self.vy += EMP_GRAVITY * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.x < 24 or self.x > WIDTH - 24:          # stops against the arena edge
                self.x = max(24, min(WIDTH - 24, self.x)); self.vx = 0
            if self.y >= FLOOR:
                self.y = FLOOR
                if not self.bounced:
                    self.bounced = True
                    self.vx *= EMP_BOUNCE[0]
                    self.vy = -abs(self.vy) * EMP_BOUNCE[1]
                    arena.sounds.append('emp_bounce')
                else:
                    self.vx = self.vy = 0
                    self.landed_at = self.age
                    arena.sounds.append('emp_arm')
            if self.age > EMP_MAX_FLIGHT and self.landed_at is None:
                self.landed_at = self.age
            return
        phase = self.phase
        if phase == 'pulse':
            if not self.fired:
                self.fired = True
                fx = getattr(arena, 'fx', None)
                if fx is not None:
                    fx.add_shake(8, .24)
                    if 80 >= fx.flash:
                        fx.flash, fx.flash_left, fx.flash_tier = 80, .08, 'skill'
                    fx.sprite_event('emp', self.x, FLOOR, self.direction, CHARACTER_ID).life = EMP_PULSE + EMP_LINGER
                arena.sounds.append('emp_pulse')
            self.resolve(arena)
        elif phase == 'linger' and self.age - self.landed_at >= EMP_WARNING + EMP_PULSE + EMP_LINGER:
            self.expired = True

    def resolve(self, arena):
        manager = arena.clone_managers.get(1 - self.owner)
        if manager:
            for clone in manager.living:
                if self.touches(clone.body):
                    arena.hit_clone(clone, manager, self.hit_id)
        if self.result is not None:
            return                                       # the opponent is hit at most once
        target = arena.fighters[1 - self.owner]
        if not self.touches(target.body):
            return
        direction = 1 if target.x >= self.x else -1
        contact = target.x - direction * 20              # guard faces the gadget
        was = getattr(target, 'reaction', '')
        if arena.strike(self.owner, target.body, EMP_PROFILE, contact, direction, self.hit_id):
            self.result = 'blocked' if getattr(target, 'reaction', '') != 'fall' else 'hit'
            fx = getattr(arena, 'fx', None)
            if fx is not None and self.result == 'hit' and was != 'fall':
                shock = fx.sprite_event('emp_shock', target.x, target.y - 80, direction, CHARACTER_ID)
                shock.life, shock.target = .4, 1 - self.owner


class DragonCarry:
    """Carry hook: the dragon lifts the caught opponent, holds it in the coil, drives it down."""

    def __init__(self, dragon):
        self.dragon = dragon
        self.done = False

    def advance(self, f, dt):
        d = self.dragon
        if self.done or not d.source_active() or not f.alive or d.hit_at is None:
            self.done = True
            return True
        t = d.time - d.hit_at
        if t >= CAPTURE_TIMES['dive'] + .1:
            self.done = True                          # safety: the slam normally releases first
            return True
        if t < CAPTURE_TIMES['catch']:
            goal = FLOOR - CAPTURE_HEIGHT * (t / CAPTURE_TIMES['catch'])
        elif t < CAPTURE_TIMES['coil']:
            goal = FLOOR - CAPTURE_HEIGHT
        else:
            k = min(1.0, (t - CAPTURE_TIMES['coil']) / (CAPTURE_TIMES['dive'] - CAPTURE_TIMES['coil']))
            goal = FLOOR - CAPTURE_HEIGHT * (1 - k * k)
        f.y = min(FLOOR, goal)
        f.x = max(48, min(WIDTH - 48, d.hold_x))
        f.vy = 0
        f.knock_vx = 0
        return False


class BlackDragon:
    """Warning lane -> fixed-direction charge -> capture/slam on a confirmed hit, else exit."""

    def __init__(self, caster, owner, cast_id):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id            # removed with the cast (KO, round end, cancel)
        self.direction = caster.ability_direction
        self.origin = caster.x
        self.start_x = caster.x - self.direction * DRAGON_START_BEHIND
        self.head_x = self.start_x
        self.expired = False
        self.hit_at = None                          # cast time of the confirmed hit
        self.hit_id = (owner, 'dragon', cast_id)
        self.result = None                          # 'hit', 'blocked' or None
        self.token = ('dragon', owner, cast_id)
        self.carry = DragonCarry(self)
        self.hold_x = None
        self.fired = set()
        self.miss_at = None                         # cast time when the charge left the arena
        self.slam_x = None

    # ---- timeline ----------------------------------------------------------------------------
    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == 'dragon' and c.attack_id == self.cast_id)

    @property
    def time(self):
        c = self.caster
        return c.ability_age if self.source_active() else 1e9

    @property
    def warning(self):
        return self.time < DRAGON_WARNING

    @property
    def charging(self):
        return self.time >= DRAGON_WARNING and self.hit_at is None and self.miss_at is None

    def lane_box(self):
        """The full warning lane (start -> far wall), floor up to LANE_TOP: never full-screen height."""
        end = WIDTH + HEAD_LENGTH if self.direction > 0 else -HEAD_LENGTH
        x0, x1 = sorted((self.start_x, end))
        return (x0, FLOOR - LANE_TOP, x1 - x0, LANE_TOP - LANE_BOTTOM)

    def head_box(self):
        x = self.head_x - HEAD_LENGTH if self.direction > 0 else self.head_x
        return (x, FLOOR - LANE_TOP, HEAD_LENGTH, LANE_TOP - LANE_BOTTOM)

    def update(self, arena, dt):
        t = self.time
        if t >= 1e8:
            self.expired = True
            return
        if t < DRAGON_WARNING:
            return
        if self.charging:
            if 'charge' not in self.fired:
                self.fired.add('charge')
                arena.sounds.append('dragon_charge')
                fx = getattr(arena, 'fx', None)
                if fx is not None:
                    fx.add_shake(12, .3)
            self.head_x = self.start_x + self.direction * CHARGE_SPEED * (t - DRAGON_WARNING)
            self.contact(arena)
            far = self.head_x - HEAD_LENGTH > WIDTH + 40 if self.direction > 0 else self.head_x + HEAD_LENGTH < -40
            if self.hit_at is None and far:
                self.miss_at = t
                self.caster.end_cast_at(t + MISS_FADE + FINISH_POSE, t + MISS_FADE)
            return
        if self.hit_at is not None:
            self.capture(arena, t - self.hit_at)

    def contact(self, arena):
        box = self.head_box()
        manager = arena.clone_managers.get(1 - self.owner)
        if manager:
            for clone in manager.living:
                if overlaps(box, clone.body):
                    arena.hit_clone(clone, manager, self.hit_id)
        if self.result is not None:
            return
        target = arena.fighters[1 - self.owner]
        if not overlaps(box, target.body):
            return
        contact = target.x - self.direction * 24
        result = arena.combo_strike(self.owner, target, CONTACT_PROFILE, contact, self.direction, self.hit_id,
                                    launch_token=self.token, carry=self.carry)
        if result == 'blocked':
            self.result = 'blocked'                     # chip only: the charge continues, no capture
        elif result == 'hit':
            self.result = 'hit'
            self.hit_at = self.time
            self.hold_x = target.x
            anchored = getattr(target, 'body_anchored', False)
            self.caster.end_cast_at(self.hit_at + CAPTURE_TIMES['gone'] + FINISH_POSE,
                                    self.hit_at + CAPTURE_TIMES['gone'])
            arena.sounds.append('dragon_roar')
            if anchored:
                self.hold_x = target.x                  # training dummy: capture plays in place

    def capture(self, arena, t):
        target = arena.fighters[1 - self.owner]
        fx = getattr(arena, 'fx', None)
        for i, at in enumerate(COIL_HITS):
            key = ('coil', i)
            if key not in self.fired and t >= at:
                self.fired.add(key)
                self.follow(arena, target, COIL_PROFILE, ('coil', i))
                if fx is not None:
                    fx.add_shake(9, .18)
                    fx.sprite_event('coil_hit', self.hold_x, FLOOR - CAPTURE_HEIGHT - 40, self.direction, CHARACTER_ID).life = .3
                arena.sounds.append('dragon_hit')
        if 'slam' not in self.fired and t >= CAPTURE_TIMES['dive']:
            self.fired.add('slam')
            self.slam_x = self.hold_x
            self.follow(arena, target, SLAM_PROFILE, 'slam')
            self.carry.done = True                    # released: the shared knockdown takes over
            if fx is not None:
                fx.add_shake(18, .45)
                if 230 >= fx.flash:
                    fx.flash, fx.flash_left, fx.flash_tier = 230, .1, 'special'
                fx.sprite_event('dragon_slam', self.slam_x, FLOOR, self.direction, CHARACTER_ID).life = .75
                for i in range(14):
                    fx.add_debris(self.slam_x + (i - 7) * 10, FLOOR - 6, (i - 7) * 55, -240 - 30 * (i % 4),
                                  (60, 20, 24) if i % 2 else (150, 30, 36), 4, life=.9)
            arena.sounds.append('dragon_slam')

    def follow(self, arena, target, profile, tag):
        hit_id = self.hit_id + (tag,)
        contact = target.x - self.direction * 24
        if getattr(target, 'body_anchored', False):
            arena.combo_strike(self.owner, target, profile, contact, self.direction, hit_id)
        else:
            arena.combo_strike(self.owner, target, profile, contact, self.direction, hit_id,
                               follow_up=self.token, launch_token=self.token)


class Deokho(ProfessorFighter):
    character_id = CHARACTER_ID
    skill_label = 'ATTENTION!'
    getup_frames = (29, 31)
    normal_attacks = DEOKHO_ATTACKS
    cpu_skill_distance = (110, 480)
    entrance_seconds = ENTRANCE_SECONDS
    entrance_cues = ((0.0, 'chute'), (ENTRANCE_TIMES['touchdown'], 'landing'),
                     (ENTRANCE_TIMES['detach'], 'chute_release'))
    # Drill-instructor commands (deokho_commands.py).  The previous EMP / Black Dragon specs are
    # kept below as LEGACY_* (their effect classes stay for existing imports); inputs no longer
    # start them.
    skill_spec = AbilitySpec('attention', ATTENTION_MAX, cooldown=ATTENTION_COOLDOWN,
                             protected_until=ATTENTION_MAX, events=((0, 'attention_setup'),))
    special_spec = AbilitySpec('wrong_answer', WRONG_ANSWER_MAX, category='special', gauge_cost=100,
                               protected_until=WRONG_ANSWER_MAX, execution_start=0,
                               events=((0, 'wrong_answer_setup'),), anchor_body=True)
    LEGACY_SKILL_SPEC = AbilitySpec('emp', EMP_SECONDS, cooldown=EMP_COOLDOWN, events=((EMP_RELEASE, 'emp_throw'),))
    LEGACY_SPECIAL_SPEC = AbilitySpec('dragon', DRAGON_MAX, category='special', gauge_cost=100,
                                      protected_until=DRAGON_MAX, execution_start=0,
                                      events=((0, 'dragon_setup'),), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.chain_next = None          # next CHAIN index allowed
        self.chain_timer = 0.0
        self.chain_buffer = False       # next link requested, waiting for the hitstun to end
        self.chain_wait = 0.0           # hitstun the last link left on the opponent
        self._cast_end = None
        self._vulnerable_from = None
        self._arena_emp = []            # live grenades owned by this fighter (one at a time)

    # ---- Special Forces chain ----------------------------------------------------------------
    def _movement(self, dt, control, opponent):
        pressed = bool(control.punch or control.kick)
        previous = self.attack_id
        self.chain_timer = max(0.0, self.chain_timer - dt)
        if self.attack in CHAIN and self.struck and not self.reaction:
            spec = self.normal_attacks[self.attack]
            index = CHAIN.index(self.attack)
            if index + 1 < len(CHAIN):
                self.chain_next = index + 1
                self.chain_timer = max(self.chain_timer, spec.duration - self.age + CHAIN_GRACE)
                # A connected link (hit or blocked) cancels into the next one; a whiff never does.
                # 2026-12-02: a fighter in hitstun cannot be struck, so a fast press used to swing
                # straight through the opponent.  It is now buffered until the next link becomes
                # active exactly as the hitstun ends (the other fighters' combos already did this).
                self.chain_buffer |= pressed
                self.chain_wait = max(0.0, self.chain_wait - dt)
                if pressed:
                    control = type(control)(control.mask)       # this press is consumed
                if self.chain_buffer and not self.stun                         and self.chain_wait <= self.normal_attacks[CHAIN[index + 1]].startup + 1e-9:
                    self.attack = CHAIN[index + 1]
                    self.age = 0.0; self.struck = False; self.attack_id += 1
                    self.chain_next = None; self.chain_timer = 0.0
                    self.chain_buffer = False
        super()._movement(dt, control, opponent)
        if self.attack_id != previous and self.attack in ('punch', 'kick'):
            if self.chain_timer > 0 and self.chain_next is not None:
                self.attack = CHAIN[self.chain_next]        # grace-window link
            else:
                self.attack = 'jab' if self.attack == 'punch' else 'roundhouse'
            self.chain_next = None; self.chain_timer = 0.0
        if self.attack == 'elbow' or self.reaction:
            self.chain_next = None
        if not self.attack or self.reaction:
            self.chain_buffer = False

    def note_normal_result(self, result):
        """Called by the arena when a link connects: how long the opponent stays in hitstun."""
        profile = self.normal_hit_profile if self.attack else None
        linkable = result == 'hit' and profile is not None and profile.reaction == Reaction.HIT
        self.chain_wait = profile.hit_seconds if linkable else 0.0

    # ---- abilities -----------------------------------------------------------------------
    def ability_available(self, spec):
        if spec is self.LEGACY_SKILL_SPEC:
            self._arena_emp = [g for g in self._arena_emp if not g.expired]
            return not self._arena_emp                      # one active EMP at a time
        return True

    def begin_ability(self, spec, opponent):
        # WRONG ANSWER needs a commandable opponent: never wasted into another protected ultimate.
        if spec is not None and spec is self.special_spec and not commandable(opponent):
            return False
        return super().begin_ability(spec, opponent)

    def on_ability_begin(self, spec):
        self._cast_end = None
        self._vulnerable_from = None

    def on_ability_end(self, spec, cancelled):
        self._cast_end = None
        self._vulnerable_from = None

    def end_cast_at(self, end, vulnerable_from):
        """A cast ends early once its outcome is known (miss / resisted / finished)."""
        spec = self.ability_spec or self.special_spec
        self._cast_end = min(end, spec.duration)
        self._vulnerable_from = vulnerable_from

    @property
    def protected_casting(self):
        if self.ability and self._vulnerable_from is not None \
                and self.ability_age + 1e-9 >= self._vulnerable_from:
            return False                                    # finishing pose: open to a counter
        return super().protected_casting

    def update_cast(self, dt, control, opponent):
        if self._cast_end is not None and self.ability_age + 1e-9 >= self._cast_end:
            self.ability_age = self.ability_spec.duration    # finish now

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'attention_setup':
            arena.add_effect(AttentionCommand(self, owner, uid))
        elif event == 'wrong_answer_setup':
            arena.add_effect(WrongAnswerCommand(self, owner, uid))
        elif event == 'emp_throw':
            grenade = EMPGrenade(owner, x + direction * 45, direction, uid)
            self._arena_emp.append(grenade)
            arena.add_effect(grenade)
            arena.sounds.append('emp_throw')
        elif event == 'dragon_setup':
            arena.add_effect(BlackDragon(self, owner, uid))
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)

    def clear_round_effects(self):
        super().clear_round_effects()
        self.chain_next = None; self.chain_timer = 0.0
        self.chain_buffer = False; self.chain_wait = 0.0
        self._arena_emp = []
