"""Professor Bhutta: three-hit combo, SYNTAX ERROR skill and independent SHADOW CLONES.

Gameplay only (rendering: bhutta_visuals.py with game1/assets/bhutta/character|clones|vfx).

Basic attack - LEFT PUNCH -> RIGHT PUNCH -> KICK
    PUNCH starts a left punch; KICK alone is an ordinary standing kick.  The combo advances
    only when the previous attack *hits* (not blocked, not a miss) and the next press comes
    within COMBO_WINDOW (0.5 s) of that hit.  A press made after the hit, while the current
    punch is still animating, is buffered and cancels the punch's recovery.  A miss, a block
    or being interrupted resets the combo.  Single punches never knock down; only the third
    hit of a completed combo (kick_finisher) knocks the opponent backward and down.

SYNTAX ERROR (skill, 7 s cooldown)
    Typing cast (protected until the command is sent), a holographic terminal, code, a red
    SYNTAX ERROR warning that locks onto the opponent's position, a glitch, then a digital
    explosion at the locked point.  The opponent can walk out of the marked area, jump or block;
    damage only happens if the blast actually overlaps it at the hit instant, and only once.

SHADOW CLONES (ultimate, full gauge)
    The shared cut-in pauses the opponent, then Bhutta's protected activation summons
    CLONE_COUNT independent ShadowClone entities.  Each clone owns its position, velocity,
    facing, target, animation state/timer, attack timing, one-hit latch and dissolution; each
    chases the opponent, attacks once and disappears.  Bhutta moves freely once his 1 s cast
    ends while surviving clones keep fighting.  An opponent can destroy a clone with one hit.
"""
import random
from dataclasses import dataclass
from common.settings import FLOOR, WIDTH, BODY_W, BODY_H
from common.fighter import overlaps
from .combat_rules import AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction
from .professor import ProfessorFighter

CHARACTER_ID = 'professor_bhutta'

# ---- Legacy names still referenced by the arena's (unchanged) damage table ---------------
BHUTTA_SKILL_COOLDOWN_MS = 7000              # balance 2026-12-02: 5.0 -> 7.0 s (it reaches almost the whole screen)
BHUTTA_CODE_DAMAGE = 20                      # legacy code-word projectile (no longer spawned)
BHUTTA_CODE_WIDTH, BHUTTA_CODE_HEIGHT = 112, 32
BHUTTA_CODE_SPEED = 520.0
BHUTTA_CODE_LIFETIME = 2.5
BHUTTA_CLONE_DAMAGE_MULTIPLIER = .20          # legacy echo damage codes (no longer used)
BHUTTA_CLONE_HIT_INTERVAL = .12
BHUTTA_SPECIAL_NAME = 'SHADOW CLONES'

# ---- Three-hit combo -------------------------------------------------------------------------
# A fighter in a hit reaction cannot be struck again (shared rule), so each punch's hit-stun
# (.20 s) ends exactly when a buffered follow-up becomes active: the combo links, while a late
# press inside the 0.5 s window gives the opponent time to block (which resets the combo).
COMBO_WINDOW = .5
COMBO = ('lpunch', 'rpunch', 'kick_finisher')
# Frames: (startup, active, recovery) indexes into the named animations (see visuals).
# Balance 2026-12-02: every fighter's opening punch reaches 72 px and the second 74 (they were 58-72).
BHUTTA_ATTACKS = {
    **NORMAL_ATTACKS,
    'lpunch': NormalAttackSpec(.09, .08, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8), (1, 3, 4)),
    'rpunch': NormalAttackSpec(.09, .08, .19, 74, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.20, push_speed=55, gauge_gain=8), (1, 3, 4)),
    'kick_single': NormalAttackSpec(.15, .13, .24, 86, AttackProfile(10, 2, Reaction.HIT, hit_seconds=.26, push_speed=110, gauge_gain=10), (1, 2, 4)),
    'kick_finisher': NormalAttackSpec(.15, .13, .24, 86, AttackProfile(11, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=330, launch_speed=300, gauge_gain=12), (1, 2, 4)),
}

# ---- SYNTAX ERROR ---------------------------------------------------------------------------
SYNTAX_SECONDS = 1.0
SYNTAX_PROTECTED = .833                     # typing + command; the guard recovery is open
SYNTAX_TIMES = {'terminal': .15, 'code': .333, 'warning': .45, 'glitch': .70, 'explosion': .833,
                'hit': .895, 'particles': .875, 'residual': 1.083, 'end': 1.35}
SYNTAX_RANGE = 720                          # the warning never locks further away than this
SYNTAX_BLAST_WIDTH = 120
SYNTAX_BLAST_TOP = 160                      # floor up to this height
SYNTAX_PROFILE = AttackProfile(16, 4, Reaction.KNOCKDOWN, hit_seconds=.32, push_speed=300, launch_speed=240,
                               gauge_gain=18, impact='skill')

# ---- SHADOW CLONES ----------------------------------------------------------------------------
SHADOW_SECONDS = 1.0
SHADOW_SPAWN = .2                           # ultimate_activation frame 2
CLONE_COUNT = 4
CLONE_SETUP = (  # (offset behind/beside Bhutta in facing units, start delay, run speed, stop range, wait)
    (-110, .00, 430, 78, .06),
    (95, .10, 470, 86, .16),
    (-200, .20, 400, 72, .10),
    (175, .30, 500, 92, .22))
CLONE_TIMES = {'summon': 4 / 12, 'startup': 4 / 14, 'attack': 4 / 14, 'recovery': 4 / 14, 'disappear': 4 / 12}
CLONE_ACTIVE = (2 / 14, 3 / 14)              # clones/attack frame 2: the full-extension punch
# Brief materialization and wind-up keep the four strikes flowing without a run-up.
CLONE_TIMES.update(summon=.08, startup=.10, attack=.16, recovery=.12, disappear=.16)
CLONE_ACTIVE = (.06, .13)
CLONE_PREVIEW_SECONDS = .32
CLONE_RUN_LIMIT = 2.4                        # Task 13: then SHADOW-STEP beside the target (no dissolve)
CLONE_REACH = 80
# Task 13 guaranteed targeting.  Measured misses came from (1) a clone's active frame landing
# while the target was still in the previous clone's hit reaction (not hittable -> whiff),
# (2) the target walking / jumping out of the fixed box after the clone stopped, and (3) the
# run limit dissolving the clone.  Now each clone stays locked on the opponent, glides into
# striking distance (and up to an airborne target's height) during its wind-up, waits for its
# turn while the target cannot legally be hit (reaction / invulnerable / protected cinematic),
# and strikes the locked target through arena.combo_strike - the same immunity, guard-direction
# and damage gates as every other attack, one damage event per clone (unique hit id).
CLONE_STRIKE_GAP = 88                       # body-centre distance of the punch (+8 px per slot, no stacking)
CLONE_HOME_SPEED = 900.0                    # wind-up glide toward the striking spot (px/s)
CLONE_RISE_SPEED = 1400.0                   # shadow leap toward an airborne target (px/s)
CLONE_FALL_SPEED = 900.0                    # back to the floor after the punch
CLONE_LOCK_RANGE = 190.0                    # lunge distance: wind-up (committed) starts here
CLONE_WAIT_LIMIT = 4.0                      # longest wait for a legal opening (then dissolve, no damage)
# Task 17 balance: the four clone punches dealt 4 x 6 = 24 (200-unit ledger, 12 displayed HP).
# Raised by 33% to 32 (16 displayed HP).  Edit BHUTTA_ULTIMATE_TOTAL_DAMAGE to tune; each clone
# deals an equal share (kept even and >= 2 so every DamageEvent stays a legal amount).
BHUTTA_ULTIMATE_TOTAL_DAMAGE = 32
BHUTTA_ULTIMATE_BLOCKED_TOTAL = 12             # chip through a guard (was 4 x 2 = 8)
CLONE_DAMAGE = max(2, BHUTTA_ULTIMATE_TOTAL_DAMAGE // CLONE_COUNT)
CLONE_CHIP = max(2, BHUTTA_ULTIMATE_BLOCKED_TOTAL // CLONE_COUNT)
# Task 17: the shadow clones are invulnerable - attacks pass through them (no HP, no dissolve on
# hit, never a shield for Bhutta).  They leave only at the end of their own sequence or when the
# round / Bhutta ends.  The real Bhutta is unaffected and stays fully hittable.
BHUTTA_CLONES_INVULNERABLE = True
CLONE_PROFILE = AttackProfile(CLONE_DAMAGE, CLONE_CHIP, Reaction.HIT, hit_seconds=.3, push_speed=90, gauge_gain=0,
                              impact='skill', cinematic='hit')
CLONE_FINISH_PROFILE = AttackProfile(CLONE_DAMAGE, CLONE_CHIP, Reaction.KNOCKDOWN,
                                     hit_seconds=.4, push_speed=330, launch_speed=300,
                                     gauge_gain=0, impact='special', cinematic='final')
CLONE_COLOR = (150, 92, 255)
CLONE_COLORS = (CLONE_COLOR,) * CLONE_COUNT
SHADOW_MAX_DAMAGE = CLONE_COUNT * CLONE_PROFILE.damage


@dataclass
class CodeWord:
    """Legacy projectile type still understood by the arena (Bhutta no longer spawns it)."""
    owner: int
    x: float
    y: float
    direction: int
    attack_id: tuple
    term: str
    clone: bool = False
    age: float = 0
    consumed: bool = False

    @property
    def body(self):
        return (self.x - BHUTTA_CODE_WIDTH / 2, self.y - BHUTTA_CODE_HEIGHT / 2, BHUTTA_CODE_WIDTH, BHUTTA_CODE_HEIGHT)

    @property
    def expired(self):
        return self.consumed or self.age >= BHUTTA_CODE_LIFETIME or self.x < -150 or self.x > WIDTH + 150

    def advance(self, dt):
        self.age += dt; self.x += self.direction * BHUTTA_CODE_SPEED * dt


# ---- SYNTAX ERROR effect -------------------------------------------------------------------
class SyntaxErrorBlast:
    """Terminal -> code -> warning (locks the target point) -> glitch -> blast (one hit)."""

    def __init__(self, caster, owner, cast_id):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.direction = caster.ability_direction
        self.age = 0.0
        self.expired = False
        self.lock_x = None                    # world x of the warning / blast
        self.hit_id = (owner, 'syntax', cast_id)
        self.result = None                    # 'hit', 'blocked' or None
        self.fired = set()
        self.terminal_x = caster.x + self.direction * 65

    def detonating(self):
        return self.age + 1e-9 >= SYNTAX_TIMES['explosion']

    def blast_box(self):
        x = self.lock_x
        return (x - SYNTAX_BLAST_WIDTH / 2, FLOOR - SYNTAX_BLAST_TOP, SYNTAX_BLAST_WIDTH, SYNTAX_BLAST_TOP - 10)

    def cast_alive(self):
        c = self.caster
        return bool(c.alive and c.ability == 'syntax' and c.attack_id == self.cast_id)

    def update(self, arena, dt):
        if self.expired:
            return
        # Before the command is sent the skill belongs to the cast (KO / reset cancels it);
        # once the blast starts it finishes on its own.
        if not self.detonating() and not self.cast_alive():
            self.expired = True
            return
        self.age += dt
        T = SYNTAX_TIMES
        target = arena.fighters[1 - self.owner]
        if self.lock_x is None and self.age >= T['warning']:
            reach = max(-SYNTAX_RANGE, min(SYNTAX_RANGE, target.x - self.caster.x))
            self.lock_x = max(60, min(WIDTH - 60, self.caster.x + reach))
            arena.sounds.append('syntax_alarm')
        for key, sound in (('code', 'typing'), ('glitch', 'glitch'), ('explosion', 'digital_blast')):
            if key not in self.fired and self.age >= T[key]:
                self.fired.add(key)
                arena.sounds.append(sound)
                if key == 'explosion':
                    fx = getattr(arena, 'fx', None)
                    if fx is not None:
                        fx.add_shake(7, .2)
        if 'hit' not in self.fired and self.age >= T['hit']:
            self.fired.add('hit')
            self.resolve(arena, target)
        if self.age >= T['end']:
            self.expired = True

    def resolve(self, arena, target):
        direction = 1 if target.x >= self.lock_x else -1
        if abs(target.x - self.lock_x) < 8:
            direction = self.direction
        contact = target.x - direction * 20
        was = getattr(target, 'reaction', '')
        if arena.strike(self.owner, self.blast_box(), SYNTAX_PROFILE, contact, direction, self.hit_id):
            self.result = 'hit' if getattr(target, 'reaction', '') == 'fall' and was != 'fall' else 'blocked'


# ---- SHADOW CLONES ---------------------------------------------------------------------------
class ShadowClone:
    """One independent clone: its own state machine, motion, target, timing and hit latch."""

    def __init__(self, owner, slot, x, facing, delay, speed, stop_range, wait, target):
        self.owner, self.slot = owner, slot
        self.x, self.y = float(x), float(FLOOR)
        self.vx = 0.0
        self.facing = facing
        self.target = target                     # index of the fighter this clone hunts
        self.delay, self.speed, self.stop_range, self.wait = delay, speed, stop_range, wait
        self.state = 'pending'
        self.state_time = 0.0
        self.age = 0.0
        self.attack_id = None
        self.attempted = False                   # one attack per clone
        self.hit_result = None
        self.hits = 0                            # times the opponent struck it (1 = dissolve)
        self.received = set()
        self.color = CLONE_COLOR
        self.spawn_x = self.x
        self.waited = 0.0                        # time spent waiting for a legal opening
        self.side = 0                            # side of the target the clone strikes from
        self.stepped = False                     # shadow-stepped beside the target (run limit)

    @property
    def alive(self):
        """Materialised and not dissolving: can attack and can be struck."""
        return self.state in ('summon', 'idle', 'run', 'startup', 'attack', 'recovery')

    @property
    def committed(self):
        """Task 13: locked on and winding up / punching - its one strike can no longer be stopped
        by destroying it (attacks pass through until the punch resolves)."""
        return self.state in ('startup', 'attack')

    @property
    def gone(self):
        return self.state == 'gone'

    @property
    def body(self):
        return (self.x - BODY_W / 2, self.y - BODY_H, BODY_W, BODY_H)

    def attack_box(self):
        x = self.x + BODY_W / 2 if self.facing > 0 else self.x - BODY_W / 2 - CLONE_REACH
        return (x, self.y - 113, CLONE_REACH, 55)

    def enter(self, state):
        self.state, self.state_time = state, 0.0
        if state != 'run':
            self.vx = 0.0

    def take_hit(self, attack_id):
        if BHUTTA_CLONES_INVULNERABLE:
            return False                         # Task 17: nothing destroys a clone early
        if not self.alive or self.committed or attack_id in self.received:
            return False
        self.received.add(attack_id)
        self.hits += 1
        self.enter('disappear')
        return True

    def update(self, arena, manager, dt):
        if self.gone:
            return
        self.age += dt
        self.state_time += dt
        target = arena.fighters[self.target]
        done = getattr(target, 'defeated', False) or not getattr(target, 'alive', True)
        t, T = self.state_time, CLONE_TIMES
        if self.state == 'pending':
            if t >= self.delay:
                # Spawn in front of the target for the blockable opening; alternate sides later.
                side = (getattr(target, 'facing', -1) or -1) * (-1 if self.slot % 2 else 1)
                self.side = -side
                self.x, self.facing = self.strike_spot(target)
                self.y = min(float(FLOOR), float(target.y))
                self.spawn_x = self.x
                self.enter('summon')
                arena.sounds.append('clone_summon')
            return
        if done and self.state in ('idle', 'run', 'startup'):
            self.enter('disappear')               # nothing left to attack
            return
        if self.state == 'summon':
            self.home(target, dt)                     # 2026-12-02: follow a moving target from the start
            if t >= T['summon']:
                self.begin_windup(manager, target)
        elif self.state == 'idle':
            self.facing = 1 if target.x >= self.x else -1
            if t >= self.wait:
                self.enter('run')
        elif self.state == 'run':
            dx = target.x - self.x
            self.facing = 1 if dx >= 0 else -1
            if abs(dx) <= max(self.stop_range + BODY_W / 2, CLONE_LOCK_RANGE):
                self.begin_windup(manager, target)            # in range: lock and lunge in
            elif t >= CLONE_RUN_LIMIT:
                glitches = getattr(arena, 'clone_glitches', None)
                if glitches is not None:                      # dissolve-and-reappear flicker
                    glitches.append((self.x, self.y, self.color, .2))
                self.x, _ = self.strike_spot(target)          # never outrun: shadow-step beside it
                self.stepped = True
                if glitches is not None:
                    glitches.append((self.x, self.y, self.color, .2))
                self.begin_windup(manager, target)
            else:
                self.vx = self.facing * self.speed
                self.x = max(40, min(WIDTH - 40, self.x + self.vx * dt))
        elif self.state == 'startup':
            # 2026-12-02: every clone (the opening one too) glides to its striking spot, so walking
            # away or jumping no longer dodges the cast; only a timed PARRY stops a strike.
            self.home(target, dt)
            if t >= T['startup']:
                if self.can_strike(manager, target):
                    self.enter('attack')
                else:
                    self.waited += dt
                    if self.waited >= CLONE_WAIT_LIMIT:
                        self.enter('disappear')               # never forced through protection
        elif self.state == 'attack':
            self.home(target, dt)
            if not self.attempted and t >= CLONE_ACTIVE[0]:
                self.try_hit(arena, target, manager)
            if not self.attempted and t >= CLONE_ACTIVE[1]:
                # The opening closed in the last frame (e.g. a protected cinematic began):
                # back to the wind-up hold; the one attack is still owed, never doubled.
                self.enter('startup'); self.state_time = T['startup']
            elif t >= T['attack']:
                self.enter('recovery')
        elif self.state == 'recovery':
            self.fall(dt)
            if t >= T['recovery']:
                self.enter('disappear')
                arena.sounds.append('clone_vanish')
        elif self.state == 'disappear':
            self.fall(dt)
            if t >= T['disappear']:
                self.enter('gone')

    # ---- Task 13 targeting helpers -------------------------------------------------------------
    def begin_windup(self, manager, target):
        self.side = 1 if self.x <= target.x else -1           # strike from the side it arrived on
        self.facing = self.side
        self.attack_id = (self.owner, 'shadow', manager.cast_id, self.slot)
        self.enter('startup')

    def strike_spot(self, target):
        """(x, side) where the punch connects, on the clone's side unless that is off-stage."""
        side = self.side or (1 if self.x <= target.x else -1)
        gap = CLONE_STRIKE_GAP + 8 * self.slot
        x = target.x - side * gap
        if not 40 <= x <= WIDTH - 40:
            side = -side
            x = target.x - side * gap
        return max(40.0, min(WIDTH - 40.0, x)), side

    def home(self, target, dt):
        """Glide to the striking spot and match an airborne target's height (shadow leap)."""
        spot, self.side = self.strike_spot(target)
        step = CLONE_HOME_SPEED * dt
        self.x += max(-step, min(step, spot - self.x))
        self.facing = 1 if target.x >= self.x else -1
        rise = CLONE_RISE_SPEED * dt
        self.y += max(-rise, min(rise, min(FLOOR, target.y) - self.y))

    def fall(self, dt):
        self.y = min(float(FLOOR), self.y + CLONE_FALL_SPEED * dt)

    def can_strike(self, manager, target):
        """Legal opening: target hittable (blocking is fine: it blocks) and no other clone mid-punch."""
        if not getattr(target, 'hittable', True) and not getattr(target, 'can_follow_up', lambda token:False)(manager.lock_token):
            return False
        return not any(c is not self and c.state == 'attack' and not c.attempted for c in manager.clones)

    def try_hit(self, arena, target, manager):
        if self.slot == 0 and not overlaps(self.attack_box(), target.body):
            self.attempted = True
            self.hit_result = 'miss'
            manager.cancelled = True
            return False
        contact = self.x
        profile = CLONE_FINISH_PROFILE if self.slot == CLONE_COUNT - 1 else CLONE_PROFILE
        follow = manager.lock_token if self.slot > 0 and manager.confirmed else None
        result = arena.combo_strike(self.owner, target, profile, contact, self.facing, self.attack_id, follow_up=follow)
        if result is None:
            return False
        self.attempted = True
        self.hit_result = result
        manager.record_hit(self, target, result)
        fx = getattr(arena, 'fx', None)
        if fx is not None and result == 'hit':
            fx.sprite_event('clone_impact', contact, target.y - 88, self.facing, CHARACTER_ID).life = .25
        arena.sounds.append('clone_hit')
        return True


class CloneManager:
    """The independent shadow clones of one cast (the arena's clone-manager interface)."""
    replays_attacks = False                       # clones act on their own, never mirror Bhutta
    invulnerable = BHUTTA_CLONES_INVULNERABLE     # Task 17: attacks pass through every clone

    def __init__(self, owner, cast_id, fighter, target=None, seed=None):
        self.owner, self.cast_id = owner, cast_id
        self.age = 0.0
        self.lock_token = (owner, 'shadow_combo', cast_id)
        self.lock_target = None
        self.confirmed = False
        self.cancelled = False
        self.next_slot = 0
        facing = fighter.facing if fighter.facing else 1
        target = 1 - owner if target is None else target
        if target == owner or target not in (0, 1):
            target = 1 - owner                    # Task 13: never Bhutta himself / an invalid index
        rng = random.Random(seed if seed is not None else cast_id)
        self.clones = []
        for slot, (offset, delay, speed, stop, wait) in enumerate(CLONE_SETUP[:CLONE_COUNT]):
            x = fighter.x + offset * facing + rng.uniform(-8, 8)
            if x < 60 or x > WIDTH - 60:
                x = fighter.x - offset * facing           # no room on that side: mirror the slot
            x = max(60, min(WIDTH - 60, x))
            clone = ShadowClone(owner, slot, x, facing, 0, speed * rng.uniform(.95, 1.05), stop, wait, target)
            self.clones.append(clone)
        self.glitches = []

    @property
    def living(self):
        return [c for c in self.clones if c.alive and not c.committed]       # strikeable clones

    @property
    def active(self):
        return any(not c.gone for c in self.clones)

    @property
    def busy(self):
        """Clones still on screen (KO settling waits for their last attacks / dissolution)."""
        return self.active

    @property
    def remaining(self):
        return sum(1 for c in self.clones if not c.gone)

    def update(self, arena, dt):
        self.age += dt
        # A short visual reveal shows all four silhouettes before the first strike.
        if self.age < CLONE_PREVIEW_SECONDS:
            return
        target = self.lock_target
        if target is not None:
            if not target.alive or getattr(target, 'defeated', False):
                self.release_lock()
                self.cancelled = True
            elif getattr(target, 'combo_lock', None) == self.lock_token and target.reaction == 'hit':
                target.reaction_duration = max(target.reaction_duration, target.reaction_age + .25)
                target.stun = max(target.stun, .25)
                target.blocking = False
        for clone in self.clones:
            if self.cancelled and clone.state == 'pending':
                clone.enter('gone')
                continue
            if clone.state == 'pending' and clone.slot > self.next_slot:
                continue
            clone.update(arena, self, dt)
        if self.clones[0].gone and not self.confirmed:
            self.cancelled = True
        if not self.active:
            self.release_lock()

    def record_hit(self, clone, target, result):
        if clone.slot == 0:
            if result != 'hit':
                self.cancelled = True
                return
            self.confirmed = True
            if hasattr(target, 'combo_lock'):
                self.lock_target = target
                target.combo_lock = self.lock_token
        if result == 'hit':
            self.next_slot = clone.slot + 1
        if clone.slot == CLONE_COUNT - 1:
            self.release_lock()

    def release_lock(self):
        target, self.lock_target = self.lock_target, None
        if target is not None and getattr(target, 'combo_lock', None) == self.lock_token:
            target.combo_lock = None

    def advance(self, dt, fighter):
        """Old interface: time only (positions are never copied from the original)."""
        self.age += dt

    def hit(self, clone, attack_id):
        return clone.take_hit(attack_id)


class Bhutta(ProfessorFighter):
    character_id = CHARACTER_ID
    skill_label = 'SYNTAX ERROR'
    getup_frames = (0, 0)
    normal_attacks = BHUTTA_ATTACKS
    cpu_skill_distance = (160, 700)
    skill_spec = AbilitySpec('syntax', SYNTAX_SECONDS, cooldown=BHUTTA_SKILL_COOLDOWN_MS / 1000,
                             protected_until=SYNTAX_PROTECTED, events=((0, 'syntax_cast'),))
    special_spec = AbilitySpec('shadow', SHADOW_SECONDS, category='special', gauge_cost=100,
                               protected_until=SHADOW_SECONDS, execution_start=SHADOW_SPAWN,
                               events=((0, 'shadow_entry'), (SHADOW_SPAWN, 'shadow_spawn')), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.special_locked = False
        self.clones_spawned = False
        self.combo_stage = 0                  # consecutive successful hits in the current combo
        self.combo_timer = 0.0                # time left to input the next combo attack
        self.combo_buffer = False             # next attack requested after a hit
        self.last_result = None               # 'hit' / 'blocked' / 'none' for the current attack
        self.combo_completed = 0              # completed three-hit combos (stats / tests)

    # ---- three-hit combo -------------------------------------------------------------------
    def reset_combo(self):
        self.combo_stage = 0; self.combo_timer = 0.0; self.combo_buffer = False

    def note_normal_result(self, result):
        """Called by the arena when this fighter's normal attack resolves (hit / blocked / none)."""
        self.last_result = result
        if result != 'hit':
            self.reset_combo()
            return
        if self.attack == 'lpunch':
            self.combo_stage, self.combo_timer = 1, COMBO_WINDOW
        elif self.attack == 'rpunch' and self.combo_stage == 1:
            self.combo_stage, self.combo_timer = 2, COMBO_WINDOW
        elif self.attack == 'kick_finisher':
            self.combo_completed += 1
            self.reset_combo()
        else:
            self.reset_combo()

    def advance_reaction(self, dt):
        reacting = super().advance_reaction(dt)
        if reacting:
            self.reset_combo()                    # interrupted: a hit reaction ends the combo
        return reacting

    def next_combo_attack(self):
        return COMBO[self.combo_stage] if 0 < self.combo_stage < len(COMBO) else None

    def _movement(self, dt, control, opponent):
        pressed = bool(control.punch or control.kick)
        self.combo_timer = max(0.0, self.combo_timer - dt)
        if self.reaction or (self.stun and not self.attack):
            self.reset_combo()                    # interrupted (hit / guard stun)
        if self.combo_stage and self.combo_timer <= 0 and not self.combo_buffer:
            self.reset_combo()                    # the 0.5 s window expired
        consumed = False
        if self.attack in ('lpunch', 'rpunch') and self.last_result == 'hit' and self.combo_stage:
            spec = self.normal_attacks[self.attack]
            if pressed and self.combo_timer > 0:
                self.combo_buffer = True; consumed = True
            if self.combo_buffer and self.age + 1e-9 >= spec.startup + spec.active:
                self.start_attack(self.next_combo_attack())   # cancels the recovery frame
                consumed = True
        previous, ended = self.attack_id, self.attack
        super()._movement(dt, type(control)(control.mask) if consumed else control, opponent)
        if ended and not self.attack and ended in BHUTTA_ATTACKS and self.last_result != 'hit':
            self.reset_combo()                    # the attack ended without landing: a miss
        if self.attack_id != previous and self.attack in ('punch', 'kick'):
            nxt = self.next_combo_attack() if self.combo_timer > 0 else None
            if nxt:
                self.attack = nxt
            else:
                self.reset_combo()
                self.attack = 'lpunch' if self.attack == 'punch' else 'kick_single'
            self.last_result = None; self.combo_buffer = False

    def start_attack(self, name):
        self.attack = name
        self.age = 0.0; self.struck = False; self.attack_id += 1
        self.last_result = None; self.combo_buffer = False

    # ---- abilities -------------------------------------------------------------------------
    def ability_available(self, spec):
        return spec.name != 'shadow' or not self.special_locked

    def on_ability_begin(self, spec):
        self.reset_combo()
        if spec.name == 'shadow':
            self.special_locked = True; self.clones_spawned = False

    def on_ability_end(self, spec, cancelled):
        if spec.name == 'shadow' and cancelled and not self.clones_spawned:
            self.special_locked = False

    def clear_round_effects(self):
        super().clear_round_effects()
        self.special_locked = False; self.clones_spawned = False
        self.reset_combo(); self.last_result = None

    def ability_frame(self):
        return 0

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'syntax_cast':
            effect = SyntaxErrorBlast(self, owner, uid)
            arena.add_effect(effect)
        elif event == 'shadow_entry':
            arena.sounds.append('shadow_gather')
        elif event == 'shadow_spawn':
            if owner not in arena.clone_managers:
                manager = CloneManager(owner, uid, self)
                arena.clone_managers[owner] = manager
                self.clones_spawned = True
                arena.sounds.append('clone_summon')
                # Task 13: the 1x4 DEMUX routing the cast into four clone outputs (drawn by
                # bhutta_visuals; the arena ages entries out after ~1 s and clears them on reset).
                demux = getattr(arena, 'demux_effects', None)
                if demux is not None and not any(o == owner for o, *_ in demux):
                    demux.append((owner, self.x, self.facing or 1, 0.0))
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)
