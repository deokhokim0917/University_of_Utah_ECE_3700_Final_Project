"""Professor Benoit: three-hit combo, orange bicycle (shield + riding skill), TRIPLE ORBITAL STRIKE.

Gameplay only, independent of rendering and transport (drawing: benoit_pack_visuals.py with the
supplied named animation pack in game1/assets/benoit/).

Basic attack - LEFT PUNCH -> RIGHT PUNCH -> KICK  (the shared hit-confirmed combo)
    PUNCH starts a left punch; KICK alone is an ordinary kick.  The combo advances only when the
    previous attack HITS and the next press comes within COMBO_WINDOW (0.5 s); a press during the
    punch is buffered.  A miss, a block, an interruption or the window expiring resets it.  Single
    punches never knock down; only the third hit of a completed combo does.  Same rules, timings
    and damage as Bhutta, Bellows, Fatemeh and Habtamu.

Defense - ORANGE BICYCLE SHIELD
    The shared guard (joystick / keyboard DOWN, or the BLOCK bit) is active on the very first step
    the input is held; the bicycle raise / hold / impact / release is presentation only
    (benoit_pack_visuals.py) and never delays or extends protection.  Releasing DOWN ends the guard
    on the same step.  Shared chip-damage rules, no invulnerability.

Basic skill - BICYCLE RUSH (5 s cooldown, 20 total damage)
    Benoit mounts a bicycle, rides across a route locked to the opponent's activation
    position three times (6 + 6 + 8), then returns to the original position without
    attacking. The last clean hit knocks down. Every pass checks guard, range and
    immunity separately. The rider remains vulnerable; interruption ends the ride at
    his current position. Helmet, cycling glasses and tire-skid sounds are cosmetic.

Ultimate - TRIPLE ORBITAL STRIKE (full gauge; the K / BLOCK+KICK "special" input, unchanged)
    The shared portrait cut-in pauses both fighters; Benoit's activation is protected and locks
    him in place (like every professor's ultimate).  ONE satellite then fires EXACTLY THREE strikes:
      1  AUTO-LOCK STRIKE I   - locks the opponent's CURRENT x, 0.25 s warning, narrow beam
      2  AUTO-LOCK STRIKE II  - re-reads the opponent's NEW current x (never Strike 1's, never a
                                prediction), 0.25 s warning, narrow beam
      3  WIDE-AREA FINISHER   - maximum charge, locks the current x, 0.6 s large warning zone,
                                giant beam, ground burst, shockwave, knockdown
    Acquire -> Lock -> Warn -> Fire -> Resolve: a locked x never changes and never follows the
    opponent.  The opponent is NOT frozen during any warning and can walk out (jumping does not
    clear a full-height column).  Damage happens only if the opponent's body overlaps the beam
    column during its short active window, once per strike (separate hit ids), through the shared
    immunity / guard gates (blocking takes chip, invulnerability takes nothing).  Damage budget
    36 = 9 + 11 + 16 (25 / 30 / 45 %): a full-health opponent cannot be defeated by it alone.
"""
import math
from dataclasses import dataclass, field
from common.fighter import overlaps
from common.settings import FLOOR, WIDTH, BODY_W
from .professor import ProfessorFighter
from .actions import ActionControls
from .combat_rules import AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction
from .benoit_cycling import BicycleRide, MAX_DURATION as RIDE_DURATION

CHARACTER_ID = 'professor_benoit'

# ---- three-hit combo (shared convention) ------------------------------------------------------
COMBO_WINDOW = .5
COMBO = ('lpunch', 'rpunch', 'kick_finisher')
# Frames: (startup, active, recovery) indexes into the 5-frame named attack animations
# (0 ready, 1 windup, 2 contact, 3 retract, 4 recovery).
# Balance 2026-12-02: every fighter's opening punch reaches 72 px and the second 74 (they were 58-72).
BENOIT_ATTACKS = {
    **NORMAL_ATTACKS,
    'lpunch': NormalAttackSpec(.09, .08, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8), (1, 2, 4)),
    'rpunch': NormalAttackSpec(.09, .08, .19, 74, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.20, push_speed=55, gauge_gain=8), (1, 2, 4)),
    'kick_single': NormalAttackSpec(.15, .13, .24, 88, AttackProfile(10, 2, Reaction.HIT, hit_seconds=.26, push_speed=110, gauge_gain=10), (1, 2, 4)),
    'kick_finisher': NormalAttackSpec(.15, .13, .24, 88, AttackProfile(11, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=330, launch_speed=300, gauge_gain=12), (1, 2, 4)),
}
PHYSICAL = ('lpunch', 'rpunch', 'kick_single', 'kick_finisher', 'punch', 'kick')

# ---- rolling bicycle (skill) ------------------------------------------------------------------
BENOIT_SKILL_COOLDOWN_MS = 5000
BICYCLE_SKILL_SECONDS = RIDE_DURATION  # safety cap; completes when the locked ride route returns home
BICYCLE_SUMMON_SECONDS = .20         # short materialisation (skill_spawn, 4 frames) then it rolls
BICYCLE_SPAWN_OFFSET = 98            # behind Benoit (unchanged)
BICYCLE_SPEED = 430.0
BICYCLE_ACCELERATION = 180.0
BICYCLE_MAX_SPEED = 700.0
BICYCLE_LIFETIME = 6.0               # safety only: a bicycle normally leaves through an arena edge
BICYCLE_DAMAGE = 20                  # SKILL_HIT code 5 in combat.DAMAGE (unchanged)
BICYCLE_WIDTH, BICYCLE_HEIGHT = 132, 82            # collision footprint (unchanged for balance)
BICYCLE_DRAW_SCALE = 1.6
BICYCLE_DRAW_WIDTH = round(BICYCLE_WIDTH * BICYCLE_DRAW_SCALE)       # 211 = the pack's visible width
BICYCLE_DRAW_HEIGHT = round(BICYCLE_HEIGHT * BICYCLE_DRAW_SCALE)
BICYCLE_WHEEL_RADIUS = 154.505 * 162 / 550   # measured wheel radius of the pack's bike (world px)
SPECIAL_GAUGE_MAX = 100
PUNCH_GAUGE_GAIN, KICK_GAUGE_GAIN, SKILL_GAUGE_GAIN = 10, 14, 20
SPECIAL_GAUGE_COST = 100

# ---- legacy single orbital (kept only because combat.DAMAGE index 6 / the hardware damage table
# and the shared legacy renderer refer to these values; the ability itself is replaced) ----------
BENOIT_LASER_LOCK_DELAY_MS = 800
BENOIT_LASER_WARNING_MS = 700
BENOIT_LASER_CHARGE_MS = 250
BENOIT_LASER_BEAM_DURATION_MS = 500
BENOIT_LASER_RECOVERY_MS = 450
BENOIT_LASER_WIDTH = 96
BENOIT_LASER_DAMAGE = 32
LASER_TOP = 240                      # the beam column runs from here down to the floor

# ---- TRIPLE ORBITAL STRIKE --------------------------------------------------------------------
ORBITAL_INTRO = .45                  # activation pose + satellite appearance (protected)
STRIKE_1_WARNING = .25               # configurable (0.2-0.3 s acceptable)
STRIKE_2_WARNING = .25
STRIKE_3_CHARGE = .40                # maximum charge before the finisher's warning
STRIKE_3_WARNING = .60               # large zone: a standing opponent can walk out in ~0.48 s
BEAM_ACTIVE = .12                    # damaging window of each beam
STRIKE_RECOVERY = .35                # beam breakup / impact before the next acquisition
FINISHER_AFTERMATH = .50             # impact, shockwave, smoke, dissipation
SATELLITE_EXIT = .30
# Task 17: Strike I widened 72 -> 92 px (+28%).  Lock to fire stays .25 s, so a fighter standing
# still at the lock is caught (it needs 46 + 30 = 76 px of travel = .245 s of walking), while one
# already moving / dashing away at the lock instant, or guarding, can still avoid the confirm.
STRIKE_WIDTHS = (92, 80, 240)        # damaging column widths == drawn warning widths
# Task 17 confirm: a clean (unblocked) Strike I hit puts the target in a combo-lock - hitstun held
# with no movement, jump, guard or knockback escape - so Strikes II and III always connect (each
# still locks the target's current x; nothing teleports).  The lock ends at the finisher's
# knockdown, on KO / round end, or if the cast ends early.  A missed / blocked Strike I gives no
# guarantee: II and III behave exactly as before.
ORBITAL_CONFIRM_LOCK = True
STRIKE_NAMES = ('AUTO-LOCK STRIKE I', 'AUTO-LOCK STRIKE II', 'WIDE-AREA FINISHER')
STRIKE_PROFILES = (
    AttackProfile(9, 2, Reaction.HIT, hit_seconds=.28, push_speed=60, gauge_gain=0, impact='special', cinematic='hit'),
    AttackProfile(11, 2, Reaction.HIT, hit_seconds=.30, push_speed=80, gauge_gain=0, impact='special', cinematic='hit'),
    AttackProfile(16, 4, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=360, launch_speed=320,
                  gauge_gain=0, impact='special', cinematic='final'),
)
ULTIMATE_DAMAGE = sum(p.damage for p in STRIKE_PROFILES)      # 36


def _schedule():
    """(lock, fire) times of the three strikes from the ability start."""
    s1_lock = ORBITAL_INTRO
    s1_fire = s1_lock + STRIKE_1_WARNING
    s2_lock = s1_fire + BEAM_ACTIVE + STRIKE_RECOVERY
    s2_fire = s2_lock + STRIKE_2_WARNING
    s3_lock = s2_fire + BEAM_ACTIVE + STRIKE_RECOVERY + STRIKE_3_CHARGE
    s3_fire = s3_lock + STRIKE_3_WARNING
    return ((s1_lock, s1_fire), (s2_lock, s2_fire), (s3_lock, s3_fire))


STRIKE_TIMES = _schedule()
STRIKE_3_CHARGE_START = STRIKE_TIMES[2][0] - STRIKE_3_CHARGE
# Whole ultimate (~3.82 s), rounded up to the fixed 1/120 s simulation step.
ORBITAL_SECONDS = math.ceil((STRIKE_TIMES[2][1] + BEAM_ACTIVE + FINISHER_AFTERMATH + SATELLITE_EXIT) * 120 - 1e-6) / 120
BENOIT_LASER_TOTAL_SECONDS = ORBITAL_SECONDS     # compatibility name: Benoit's whole ultimate


@dataclass
class Bicycle:
    owner: int
    x: float
    direction: int
    attack_id: int
    age: float = 0
    distance: float = 0
    speed: float = BICYCLE_SPEED
    consumed: bool = False          # removed early (caster defeated / round cleanup)
    hit_fighter: bool = False       # the opponent was already damaged by this bicycle

    @property
    def body(self):
        return (self.x - BICYCLE_WIDTH / 2, FLOOR - BICYCLE_HEIGHT, BICYCLE_WIDTH, BICYCLE_HEIGHT)

    @property
    def active(self):
        return self.age >= BICYCLE_SUMMON_SECONDS and not self.consumed

    @property
    def outside(self):
        """True once the whole displayed bicycle has left the arena."""
        half = BICYCLE_DRAW_WIDTH / 2
        return self.x + half < 0 or self.x - half > WIDTH

    @property
    def expired(self):
        # It keeps rolling after a hit and passes through; it ends at the arena edge.
        return self.consumed or self.age >= BICYCLE_LIFETIME or (self.age >= BICYCLE_SUMMON_SECONDS and self.outside)

    @property
    def wheel_angle(self):
        # Positive screen-space angle rotates clockwise while moving right.
        return self.direction * self.distance / BICYCLE_WHEEL_RADIUS

    def advance(self, dt):
        old_age = self.age
        self.age += dt
        rolling = max(0, self.age - max(old_age, BICYCLE_SUMMON_SECONDS))
        if rolling:
            self.speed = min(BICYCLE_MAX_SPEED, self.speed + BICYCLE_ACCELERATION * rolling)
            travel = self.speed * rolling
            self.distance += travel
            self.x += self.direction * travel


@dataclass
class Strike:
    index: int                       # 0, 1, 2
    lock_time: float
    fire_time: float
    width: float
    profile: AttackProfile
    locked_x: float | None = None    # set ONCE at lock_time, never updated
    result: str | None = None        # 'hit' / 'blocked' after a connection, else None
    fired: bool = False

    @property
    def half(self):
        return self.width / 2

    @property
    def zone(self):
        return (self.locked_x - self.half, self.locked_x + self.half)

    @property
    def body(self):
        return (self.locked_x - self.half, LASER_TOP, self.width, FLOOR - LASER_TOP)


@dataclass
class TripleOrbitalStrike:
    """The single satellite of one Triple Orbital Strike cast (an arena.orbitals entry)."""
    owner: int
    cast_id: int
    origin_x: float
    age: float = 0.0
    strikes: list = field(default_factory=list)
    satellite_x: float = WIDTH / 2
    stopped: bool = False            # the target was defeated: no further acquisitions
    end_time: float = ORBITAL_SECONDS
    done: bool = False
    confirmed: bool = False          # Task 17: Strike I landed cleanly -> II and III guaranteed
    lock_target: object = None       # the fighter currently held by this cast's combo-lock

    def __post_init__(self):
        if not self.strikes:
            self.strikes = [Strike(i, lock, fire, STRIKE_WIDTHS[i], STRIKE_PROFILES[i])
                            for i, (lock, fire) in enumerate(STRIKE_TIMES)]

    @property
    def expired(self):
        return self.done

    @property
    def fired_count(self):
        return sum(s.fired for s in self.strikes)

    def current(self):
        """The strike being acquired / warned / fired now (or None)."""
        for s in self.strikes:
            if s.locked_x is not None and self.age < s.fire_time + BEAM_ACTIVE:
                return s
        return None

    def threat(self):
        """(x0, x1) of a locked, not yet resolved warning zone (CPU dodging / tests)."""
        s = self.current()
        if s is not None and s.result is None and self.age < s.fire_time + BEAM_ACTIVE:
            return s.zone
        return None

    def caster_ok(self, arena):
        caster = arena.fighters[self.owner]
        return caster.alive and caster.ability == 'orbital' and caster.attack_id == self.cast_id

    @property
    def lock_token(self):
        return (self.owner, 'orbital_lock', self.cast_id)

    def engage_lock(self, target):
        if hasattr(target, 'combo_lock'):
            target.combo_lock = self.lock_token
            self.lock_target = target

    def release_lock(self):
        t, self.lock_target = self.lock_target, None
        if t is None or getattr(t, 'combo_lock', None) != self.lock_token:
            return
        t.combo_lock = None
        if t.reaction == 'hit':                               # a short, ordinary recovery
            t.reaction_duration = min(t.reaction_duration, t.reaction_age + .12)

    def hold_lock(self, target):
        """Keep the confirmed target in hitstun: no walking, jumping, guarding or escape."""
        if self.lock_target is not target or getattr(target, 'combo_lock', None) != self.lock_token:
            return
        if not target.alive or getattr(target, 'defeated', False) or target.reaction not in ('hit', 'fall'):
            self.release_lock()
            return
        if target.reaction == 'hit':
            target.reaction_duration = max(target.reaction_duration, target.reaction_age + .25)
            target.stun = max(target.stun, .25)
            target.blocking = False

    def update(self, arena, dt):
        if self.done:
            self.release_lock()
            return
        if not self.caster_ok(arena):
            self.done = True                                  # KO / round cleanup / cancelled
            self.release_lock()
            return
        before, self.age = self.age, self.age + dt
        target = arena.fighters[1 - self.owner]
        for s in self.strikes:
            # Acquire -> Lock: read the opponent's CURRENT position once, at the lock instant.
            if s.locked_x is None and not self.stopped and self.age + 1e-9 >= s.lock_time:
                s.locked_x = float(target.x)
                arena.sounds.append('orbital' if s.index == 2 else 'summon')
                arena.sounds.append('cinematic_lock')
            if s.locked_x is None:
                continue
            # Fire: the beam is dangerous for BEAM_ACTIVE from fire_time (one hit per strike).
            if not s.fired and self.age + 1e-9 >= s.fire_time:
                s.fired = True
                arena.sounds.append('benoit_laser')
                fx = getattr(arena, 'fx', None)
                if fx is not None:
                    fx.add_shake(12 if s.index == 2 else 5, .3 if s.index == 2 else .14)
            if s.fired and s.result is None and self.age < s.fire_time + BEAM_ACTIVE + 1e-9:
                follow = self.lock_token if self.confirmed and s.index > 0 else None
                result = arena.zone_strike(self.owner, s.body, s.profile, s.locked_x,
                                           (self.owner, 'orbital', self.cast_id, s.index), follow_up=follow)
                if result:
                    s.result = result
                    if result == 'hit':
                        arena.sounds.append('benoit_blast')
                    if s.index == 0 and result == 'hit' and ORBITAL_CONFIRM_LOCK and target.alive:
                        self.confirmed = True                 # Strike I confirmed the whole cast
                        self.engage_lock(target)
                    if s.index == 2:
                        self.release_lock()                   # the finisher's knockdown takes over
        if self.confirmed:
            self.hold_lock(target)
        cur = self.current()
        if cur is not None:                                   # one satellite glides over its lock
            step = 2400 * dt
            self.satellite_x += max(-step, min(step, cur.locked_x - self.satellite_x))
        if getattr(target, 'defeated', False) or not getattr(target, 'alive', True):
            if not self.stopped:
                self.stopped = True
                last = max((s.fire_time for s in self.strikes if s.fired), default=self.age)
                self.end_time = min(self.end_time, max(self.age, last + BEAM_ACTIVE) + .45)
        if self.age + 1e-9 >= self.end_time:
            self.done = True
            self.release_lock()
            caster = arena.fighters[self.owner]
            if self.end_time < ORBITAL_SECONDS and caster.ability == 'orbital':
                caster.finish_ability()                       # early, clean exit after a KO


class Benoit(ProfessorFighter):
    character_id = CHARACTER_ID
    skill_label = 'BICYCLE RUSH'
    getup_frames = (0, 0)
    normal_attacks = BENOIT_ATTACKS
    skill_spec = AbilitySpec('bicycle', BICYCLE_SKILL_SECONDS, cooldown=BENOIT_SKILL_COOLDOWN_MS / 1000,
                             protected_until=BICYCLE_SKILL_SECONDS, events=((0, 'bicycle'),))
    special_spec = AbilitySpec('orbital', ORBITAL_SECONDS, category='special', gauge_cost=SPECIAL_GAUGE_COST,
                               protected_until=ORBITAL_SECONDS, execution_start=ORBITAL_INTRO,
                               events=((0, 'orbital'),), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.combo_stage = 0
        self.combo_timer = 0.0
        self.combo_buffer = False
        self.last_result = None
        self.combo_completed = 0
        self.ride = None

    # ---- three-hit combo (same rules as Bhutta / Bellows / Fatemeh / Habtamu) ----------------
    def reset_combo(self):
        self.combo_stage = 0; self.combo_timer = 0.0; self.combo_buffer = False

    def note_normal_result(self, result):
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
            self.reset_combo()
        return reacting

    def next_combo_attack(self):
        return COMBO[self.combo_stage] if 0 < self.combo_stage < len(COMBO) else None

    def _movement(self, dt, control, opponent):
        if self.ability == 'bicycle':
            # Position is sampled by the ride; no walking, guard or extra attacks while riding.
            self.anim_time += dt
            self.moving = 0
            self.y = FLOOR
            self.vy = 0
            return
        pressed = bool(control.punch or control.kick)
        self.combo_timer = max(0.0, self.combo_timer - dt)
        if self.reaction or (self.stun and not self.attack):
            self.reset_combo()
        if self.combo_stage and self.combo_timer <= 0 and not self.combo_buffer:
            self.reset_combo()
        consumed = False
        if self.attack in ('lpunch', 'rpunch') and self.last_result == 'hit' and self.combo_stage:
            spec = self.normal_attacks[self.attack]
            if pressed and self.combo_timer > 0:
                self.combo_buffer = True; consumed = True
            if self.combo_buffer and self.age + 1e-9 >= spec.startup + spec.active:
                self.start_attack(self.next_combo_attack())
                consumed = True
        previous, ended = self.attack_id, self.attack
        super()._movement(dt, type(control)(control.mask) if consumed else control, opponent)
        if ended and not self.attack and ended in BENOIT_ATTACKS and self.last_result != 'hit':
            self.reset_combo()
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

    # ---- abilities --------------------------------------------------------------------------
    def on_ability_begin(self, spec):
        self.reset_combo()

    @property
    def ignores_body_collision(self):
        return self.ability == 'bicycle'

    def update_cast(self, dt, control, opponent):
        if self.ability == 'bicycle' and self.ride is not None:
            self.ride.pose(self.ability_age)
            if self.ability_age + 1e-9 >= self.ride.end:
                self.x = self.ride.origin
                self.ability_age = self.ability_spec.duration

    def on_ability_end(self, spec, cancelled):
        if spec.name == 'bicycle':
            # An interrupted rider falls at the current location, never teleports home.
            self.ride = None

    def clear_round_effects(self):
        super().clear_round_effects()
        self.reset_combo(); self.last_result = None

    def ability_frame(self):
        return 0

    def cast_controls(self, arena, owner, opponent):
        return ActionControls()                       # no manual aiming in any phase

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'bicycle':
            self.ride = BicycleRide(self, owner, uid, arena.fighters[1-owner].x)
            arena.add_effect(self.ride)
            arena.sounds.append('benoit_pedal_start')
        elif event == 'orbital':
            if not any(o.owner == owner and not o.expired for o in arena.orbitals):   # one satellite
                opponent = arena.fighters[1 - owner]
                arena.orbitals.append(TripleOrbitalStrike(owner, uid, x, satellite_x=float(opponent.x)))
                arena.sounds.append('orbital')
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)
