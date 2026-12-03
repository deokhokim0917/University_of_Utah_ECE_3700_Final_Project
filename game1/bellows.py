"""Professor Bellows: three-hit combo, Foam Wedge guard, logic-gate turrets (two charge slots)
and the GIANT SPEAKER CONSTRUCTION sonic ultimate.

Task 10: rendered from the named animation pack in game1/assets/bellows/ (bellows_visuals.py).

Basic attack - LEFT PUNCH -> RIGHT PUNCH -> KICK
    PUNCH starts a left punch; KICK alone is an ordinary standing kick.  The combo advances only
    when the previous attack *hits* (not blocked, not a miss) and the next press comes within
    COMBO_WINDOW (0.5 s) of that hit (a press made while the punch is still animating is buffered
    and cancels its recovery).  A miss, a block or an interruption resets the combo.  Single
    punches never knock down; only the third hit (kick_finisher) knocks back and down.
    Same rules and timings as Professor Bhutta's Task 9 combo (shared arena hook
    ``note_normal_result``).

Foam Wedge guard
    Blocking is the shared guard (joystick/keyboard DOWN or the existing BLOCK button) with the
    shared damage reduction.  The physical foam wedge is purely presentation (bellows_visuals.py):
    activation -> hold -> compression on each blocked hit -> recovery on release.

Gameplay only (rendering lives in bellows_visuals.py).  Built on the shared systems:
``ProfessorFighter`` movement/guard/reactions, ``AbilitySpec`` casts and protection,
``AbilityArena.add_effect``/``strike``/``combo_strike`` and the shared ``carry`` hook.

Turret resource
---------------
Each of the two slots cycles READY -> RESERVED -> DEPLOYED -> RECHARGING -> READY.
A slot is reserved when the (instant) deployment is accepted, deployed when the turret appears
in the same step (refunded if that request is dropped first), and only starts its 5 s recharge when
its turret disappears (second shot released, or consumed by the ultimate).  The scalar
``skill_cooldown`` is never used for this resource.
"""
from dataclasses import dataclass
from common.fighter import overlaps
from common.input_manager import Controls
from common.settings import FLOOR, WIDTH, LEFT, RIGHT
from .actions import ActionControls
from .combat_rules import AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction, DamageEvent
from dataclasses import replace
from .professor import ProfessorFighter

CHARACTER_ID = 'professor_bellows'

# ---- three-hit combo (Task 10; same timing model as Bhutta's) ------------------------------
# A fighter in a hit reaction cannot be struck again (shared rule), so each punch's .20 s hit-stun
# ends exactly when a buffered follow-up becomes active: the combo links, while a late press
# inside the 0.5 s window gives the opponent time to block (which resets the combo).
COMBO_WINDOW = .5
COMBO = ('lpunch', 'rpunch', 'kick_finisher')
# frames = (startup, impact, recovery) indexes of the named attack animations (4 / 4 / 5 frames)
# Balance 2026-12-02: every fighter's opening punch reaches 72 px and the second 74 (they were 58-72).
BELLOWS_ATTACKS = {
    **NORMAL_ATTACKS,
    'lpunch': NormalAttackSpec(.09, .08, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8), (0, 2, 3)),
    'rpunch': NormalAttackSpec(.09, .08, .19, 74, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.20, push_speed=55, gauge_gain=8), (0, 2, 3)),
    'kick_single': NormalAttackSpec(.15, .13, .24, 88, AttackProfile(10, 2, Reaction.HIT, hit_seconds=.26, push_speed=110, gauge_gain=10), (0, 2, 4)),
    'kick_finisher': NormalAttackSpec(.15, .13, .24, 88, AttackProfile(11, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=330, launch_speed=300, gauge_gain=12), (0, 2, 4)),
}

# ---- turret resource (required behaviour) -------------------------------------------
TURRET_SLOTS = 2
TURRET_RECHARGE_SECONDS = 5.0
READY, RESERVED, DEPLOYED, RECHARGING = 'ready', 'reserved', 'deployed', 'recharging'

# ---- placement cast (body frames 18-21) -------------------------------------------------
# Deployment is instant (no cast, no lock): the slot is reserved on the press and the turret
# appears in the same simulation step.  DEPLOY_POSE is a purely visual flourish.
DEPLOY_POSE = .16
TURRET_OFFSET = 72               # placed this far in front of Bellows
TURRET_EDGE = 40                 # clamp inside the arena

# ---- turret firing (provisional tuning) -----------------------------------------------
TURRET_FIRST_SHOT = .35          # telegraph, then first shot (was .45)
TURRET_SHOT_INTERVAL = .80       # second shot after this interval, then the turret vanishes
TURRET_SHOT_TIMES = (TURRET_FIRST_SHOT, TURRET_FIRST_SHOT + TURRET_SHOT_INTERVAL)
MUZZLE_DX = 61                   # muzzle relative to turret base (display px, facing right)
MUZZLE_HEIGHT = 69
SHELL_SPEED = 560.0              # was 450: harder to walk through, still jumpable
SHELL_W, SHELL_H = 26, 20        # compact: jumpable, no oversized hidden box
SHELL_MAX_AGE = 4.0
SHELL_PROFILE = AttackProfile(12, 6, Reaction.HIT, hit_seconds=.26, push_speed=150, gauge_gain=10)   # was 10, guarded 2

# ---- ultimate eligibility ----------------------------------------------------------------
ULTIMATE_RADIUS = 190.0          # Bellows must be this close to one of his active turrets (was 140)
BUILD_OFFSET = 95                # Bellows works from the rear side of the device
STEP_BACK = 60                   # Task 10: ... then steps back before the blast (fires from here)
FEEDBACK_SECONDS = 1.2
FEEDBACK_GAUGE, FEEDBACK_TURRET, FEEDBACK_CLOSER, FEEDBACK_CHARGE = (
    'FULL GAUGE REQUIRED', 'DEPLOY A TURRET', 'MOVE CLOSER TO TURRET', 'NO TURRET CHARGE')

# ---- construction (presentation time, world frozen) -------------------------------------
# Task 10: a .5 s activation (portrait cut-in over ultimate_activation, the turret opening into a
# frame) followed by a 1.5 s hammer/wrench build (requested 1.5-2.0 s).  Presentation only: no
# combat lock, fire deadline or sonic timing changed.  Times are seconds into the sequence.
CONSTRUCTION_SECONDS = 2.0       # see roster CinematicProfile(kind='sequence'); shared max is 2.0
ACTIVATION_END = .50             # = the shared portrait cut-in length used inside the sequence
BUILD_PHASES = (                 # construction_timeline.json, mapped onto ACTIVATION_END..CONSTRUCTION_SECONDS
    ('draw_hammer', 0.0, .15), ('hammer', .15, .38), ('draw_wrench', .38, .50),
    ('tighten', .50, .74), ('complete', .74, .88), ('step_back', .88, 1.0))
HAMMER_SWINGS = 2                # visible strokes during the 'hammer' phase


def build_time(fraction):
    """Normalised construction-timeline fraction -> seconds into the presentation."""
    return ACTIVATION_END + fraction * (CONSTRUCTION_SECONDS - ACTIVATION_END)


def build_phase(age):
    """(phase name, local 0..1 progress) at a presentation age (activation first)."""
    if age < ACTIVATION_END:
        return 'activation', max(0.0, age) / ACTIVATION_END
    k = min(1.0, (age - ACTIVATION_END) / (CONSTRUCTION_SECONDS - ACTIVATION_END))
    for name, a, b in BUILD_PHASES:
        if k < b or name == 'step_back':
            return name, min(1.0, max(0.0, (k - a) / (b - a)))


# Hammer contact instants (the swing's impact frame) and wrench turns, for sound cues and sparks.
_HAMMER = BUILD_PHASES[1]
HAMMER_STRIKES = tuple(round(build_time(_HAMMER[1] + (_HAMMER[2] - _HAMMER[1]) * (i + .75) / HAMMER_SWINGS), 3)
                       for i in range(HAMMER_SWINGS))
WRENCH_TURNS = tuple(round(build_time(.50 + .24 * k), 3) for k in (.1, .55))
CONSTRUCTION_CUES = (((0.0, 'construct'),) + tuple((t, 'hammer_hit') for t in HAMMER_STRIKES)
                     + tuple((t, 'wrench_ratchet') for t in WRENCH_TURNS) + ((round(build_time(.70), 3), 'cable'),)
                     + ((round(build_time(.74), 3), 'construct'), (round(build_time(.90), 3), 'speaker_charge')))

# ---- sonic discharge (combat time, after construction) ------------------------------------
WAVE_START = .15                 # speaker charge, then the wave leaves the baffle
WAVE_SPEED = 2600.0              # leading front speed (px/s)
PRESSURE_END = 2.10              # sustained pressure ends; pins release by now
SONIC_SECONDS = 2.35             # whole protected discharge cast
SPEAKER_FACE = 78                # emission point in front of the speaker base
EMIT_HEIGHT = 121
WAVE_TOP = 270                   # gameplay hit band: FLOOR-270 .. FLOOR
SONIC_PROFILE = AttackProfile(32, 8, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0,
                              launch_speed=300, gauge_gain=0, impact='special', cinematic='final')
SONIC_TICK_PROFILE = replace(SONIC_PROFILE, damage=8, chip=2)
SONIC_TICKS = 4
PIN_SPEED = 1650.0               # transport toward the wall
PIN_LIFT = 95                    # suspended this high above the floor
PIN_RISE_SPEED = 700.0
PIN_HOLD = .70                   # suspended against the wall, measured from arrival
PIN_MAX_TRAVEL = 1.0
DUST_INTERVAL = .10


@dataclass
class ChargeSlot:
    index: int
    state: str = READY
    remaining: float = 0.0
    turret: object = None

    @property
    def progress(self):
        if self.state != RECHARGING:
            return 1.0 if self.state == READY else 0.0
        return 1 - self.remaining / TURRET_RECHARGE_SECONDS

    def tick(self, dt):
        if self.state == RECHARGING:
            self.remaining = max(0.0, self.remaining - dt)
            if self.remaining < 1e-9:
                self.state, self.remaining = READY, 0.0

    def begin_recharge(self, turret):
        """Exactly once per turret: only the slot's own deployed turret can start it."""
        if self.state == DEPLOYED and self.turret is turret:
            self.state, self.remaining, self.turret = RECHARGING, TURRET_RECHARGE_SECONDS, None
            return True
        return False


class TurretShell:
    """A finite-speed, fixed-direction cannon shot; lives on after its turret vanishes."""

    def __init__(self, owner, x, y, direction, hit_id):
        self.owner, self.x, self.y, self.direction, self.hit_id = owner, x, y, direction, hit_id
        self.age = 0.0
        self.expired = False

    @property
    def body(self):
        return (self.x - SHELL_W / 2, self.y - SHELL_H / 2, SHELL_W, SHELL_H)

    def update(self, arena, dt):
        if self.expired:
            return
        self.age += dt
        self.x += self.direction * SHELL_SPEED * dt
        if self.x < -40 or self.x > WIDTH + 40 or self.age >= SHELL_MAX_AGE:
            self.expired = True
            return
        # Shared path: friendly-fire exclusion, protection, guard direction, clone
        # interception and one-hit-per-ID all live in AbilityArena.strike().
        if arena.strike(self.owner, self.body, SHELL_PROFILE, self.x, self.direction, self.hit_id):
            self.expired = True
            fx = getattr(arena, 'fx', None)
            if fx is not None:
                fx.sprite_event('turret_impact', self.x, self.y, self.direction, CHARACTER_ID)


class LogicGateTurret:
    """Untargetable ground turret: no body/hurtbox, never in candidates(), no collision."""

    def __init__(self, fighter, owner, x, direction, slot, serial):
        self.fighter, self.owner = fighter, owner
        self.x, self.y, self.direction = x, FLOOR, direction     # direction locked here
        self.slot, self.serial = slot, serial
        self.age = 0.0
        self.shots = 0
        self.expired = False
        self.reserved = False      # selected by an accepted ultimate: frozen, cannot fire/vanish
        self.consumed = False

    @property
    def muzzle(self):
        return (self.x + self.direction * MUZZLE_DX, FLOOR - MUZZLE_HEIGHT)

    @property
    def next_shot_time(self):
        return TURRET_SHOT_TIMES[self.shots] if self.shots < 2 else None

    def update(self, arena, dt):
        if self.expired or self.reserved:
            return
        self.age += dt
        # A large step may cross both thresholds; still exactly two shots.
        while self.shots < 2 and self.age + 1e-9 >= TURRET_SHOT_TIMES[self.shots]:
            self.fire(arena)
        if self.shots >= 2:
            self.vanish()
            fx = getattr(arena, 'fx', None)
            if fx is not None:          # cosmetic exit only: the turret is already gone/recharging
                fx.sprite_event('turret_gone', self.x, FLOOR, self.direction, CHARACTER_ID)

    def fire(self, arena):
        self.shots += 1
        mx, my = self.muzzle
        arena.add_effect(TurretShell(self.owner, mx, my, self.direction,
                                     (self.owner, 'turret', self.serial, self.shots)))
        arena.sounds.append('turret_shot')
        fx = getattr(arena, 'fx', None)
        if fx is not None:
            fx.sprite_event('muzzle', mx, my, self.direction, CHARACTER_ID)

    def vanish(self):
        if not self.expired:
            self.expired = True
            self.fighter.turret_gone(self)

    def consume(self):
        if not self.expired:
            self.consumed = True
            self.expired = True
            self.fighter.turret_gone(self)


class SonicPin:
    """Carry the hit fighter to the wall, hold it suspended there, then release to gravity.

    Used through the shared ``ProfessorFighter.carry`` hook.  Tied to one cast: it releases
    as soon as the pressure ends, the cast is cancelled, or either fighter falls.
    """

    def __init__(self, caster, cast_id, direction):
        self.caster, self.cast_id, self.direction = caster, cast_id, direction
        self.phase = 'travel'
        self.age = 0.0
        self.hold_age = 0.0
        self.arrived = False
        self.released = False

    @property
    def wall_x(self):
        return WIDTH - 48 if self.direction > 0 else 48

    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == 'sonic' and c.attack_id == self.cast_id
                    and c.ability_age < PRESSURE_END)

    def _lift(self, f, dt):
        target = FLOOR - PIN_LIFT
        step = PIN_RISE_SPEED * dt
        f.y = max(target, f.y - step) if f.y > target else min(target, f.y + step)
        f.vy = 0

    def advance(self, f, dt):
        if not self.source_active() or not f.alive:
            return self.release(f)
        self.age += dt
        wall = self.wall_x
        if self.phase == 'travel':
            f.x += self.direction * PIN_SPEED * dt
            f.knock_vx = self.direction * PIN_SPEED
            self._lift(f, dt)
            if (self.direction > 0 and f.x >= wall) or (self.direction < 0 and f.x <= wall):
                f.x = wall
                self.arrived = True
                self.phase = 'hold'
                f.reaction_events.append(('wall_impact', WIDTH if self.direction > 0 else 0, f.y - 70,
                                           self.direction, CHARACTER_ID, True))
            elif self.age >= PIN_MAX_TRAVEL:
                self.phase = 'hold'
            return False
        # Suspended against the wall: the pressure overcomes gravity.
        f.x = wall if self.arrived else f.x
        f.knock_vx = 0
        self._lift(f, dt)
        self.hold_age += dt
        return False

    def release(self, f):
        self.released = True
        f.vy = 0
        f.knock_vx = -self.direction * 60
        return True        # shared fall -> down -> get-up resumes


class GiantSpeaker:
    """The consumed turret's speaker; exists only for its own sonic cast (requires_cast_id)."""

    def __init__(self, caster, owner, x, direction, cast_id):
        self.caster, self.owner = caster, owner
        self.x, self.direction, self.cast_id = x, direction, cast_id
        self.requires_cast_id = cast_id
        self.emit_x = x + direction * SPEAKER_FACE
        self.front_x = self.emit_x
        self.expired = False
        self.hit_result = None           # 'hit' / 'blocked' once the original is confirmed
        self.pin = None
        self.started = False
        self.dissipated = False
        self._dust = 0.0
        self.tick_count = 0
        self.tick_start = 0.0
        self.tick_interval = 0.0

    @property
    def wall_edge(self):
        return WIDTH if self.direction > 0 else 0

    @property
    def time(self):
        return self.caster.ability_age if self.caster.ability == 'sonic' else SONIC_SECONDS

    @property
    def pressure(self):
        return WAVE_START <= self.time < PRESSURE_END

    def wave_box(self):
        """Gameplay hit region, aligned with the drawn wave (decoration is not a hitbox)."""
        if not self.pressure:
            return None
        x0, x1 = sorted((self.emit_x, self.front_x))
        if x1 - x0 < 1:
            return None
        return (x0, FLOOR - WAVE_TOP, x1 - x0, WAVE_TOP)

    def update(self, arena, dt):
        t = self.time
        if t >= WAVE_START:
            reach = self.emit_x + self.direction * WAVE_SPEED * (t - WAVE_START)
            self.front_x = min(reach, self.wall_edge) if self.direction > 0 else max(reach, self.wall_edge)
        fx = getattr(arena, 'fx', None)
        if not self.pressure:
            if self.started and not self.dissipated and t >= PRESSURE_END and fx is not None:
                self.dissipated = True          # visual: the pressure column breaks up
                fx.sprite_event('sonic_dissipation', (self.emit_x + self.front_x) / 2, FLOOR - EMIT_HEIGHT,
                                self.direction, CHARACTER_ID)
            return
        if not self.started:
            self.started = True
            arena.sounds.append('sonic')
            if fx is not None:
                fx.add_shake(12, .35)                 # strong initial shake
        elif fx is not None:
            fx.add_shake(3.5, .1)                     # sustained, bounded vibration
        arena.loops.add('pressure')
        box = self.wave_box()
        if box is None:
            return
        hit_id = (self.owner, 'sonic', self.cast_id)
        manager = arena.clone_managers.get(1 - self.owner)
        if manager:
            for clone in manager.living:              # clones are struck, never pinned
                if overlaps(box, clone.body):
                    arena.hit_clone(clone, manager, hit_id)
        target = arena.fighters[1 - self.owner]
        if self.hit_result is None and overlaps(box, target.body):
            pin = SonicPin(self.caster, self.cast_id, self.direction)
            contact = target.x - self.direction * 28     # pressure-front contact on the near side
            result = arena.combo_strike(self.owner, target, SONIC_TICK_PROFILE, contact, self.direction,
                                        hit_id, carry=pin)
            if result:
                self.hit_result = result
                if (self.owner, hit_id) in getattr(arena, 'parried_ids', ()):
                    self.hit_result = 'parried'          # 2026-12-02: a parried wave deals nothing
                    if target.carry is pin:
                        target.carry = None
                    pin = None
                if fx is not None:
                    fx.sprite_event('sonic_impact', contact, target.y - 85, self.direction, CHARACTER_ID)
                self.pin = pin if target.carry is pin else None
                self.tick_count = 1
                self.tick_start = t
                duration = PRESSURE_END - t
                self.tick_interval = max(0.0, duration * .98 / (SONIC_TICKS - 1))
        if self.hit_result in ('hit', 'blocked') and self.tick_count < SONIC_TICKS and target.alive:
            while self.tick_count < SONIC_TICKS and t + 1e-9 >= self.tick_start + self.tick_interval * self.tick_count:
                damage = SONIC_TICK_PROFILE.chip if self.hit_result == 'blocked' else SONIC_TICK_PROFILE.damage
                # 2026-12-02: every pressure tick is a hit of its own and can be parried.
                parry = getattr(arena, 'parried', None)
                if parry is not None and parry(self.owner, target, target.x - self.direction * 28):
                    self.tick_count += 1
                    continue
                if hasattr(target, 'hits_taken'):
                    target.receive_hit(self.direction, profile=SONIC_TICK_PROFILE)
                arena.extra_hits.append(DamageEvent(0, damage) if self.owner == 0 else DamageEvent(damage, 0))
                self.tick_count += 1
        if fx is not None:
            self._dust -= dt
            if self._dust <= 0:
                self._dust = DUST_INTERVAL
                x0, _, w, _ = box
                k = (self.cast_id * 7 + int(t * 50)) % 10 / 10
                fx.sprite_event('dust', x0 + w * (.2 + .7 * k), FLOOR, self.direction, CHARACTER_ID)


class Bellows(ProfessorFighter):
    character_id = CHARACTER_ID
    skill_label = 'TURRET'
    getup_frames = (29, 31)
    normal_attacks = BELLOWS_ATTACKS
    # Kept for the shared HUD/CPU (it names the skill); deployment never starts this cast.
    skill_spec = AbilitySpec('turret', DEPLOY_POSE, cooldown=0.0, events=((0, 'turret_place'),))
    special_spec = AbilitySpec('sonic', SONIC_SECONDS, category='special', gauge_cost=100,
                               protected_until=SONIC_SECONDS, execution_start=0,
                               events=((0, 'sonic_setup'),), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.slots = [ChargeSlot(i) for i in range(TURRET_SLOTS)]
        self.placing_slot = None
        self.turret_serial = 0
        self.selected_turret = None
        self.speaker_x = None
        self.work_x = None
        self.feedback = ''
        self.feedback_time = 0.0
        self.deploy_pose = 0.0
        self._opponent = None
        self.combo_stage = 0                  # consecutive successful hits in the current combo
        self.combo_timer = 0.0                # time left to input the next combo attack
        self.combo_buffer = False             # next attack requested after a hit
        self.last_result = None               # 'hit' / 'blocked' / 'none' for the current attack
        self.combo_completed = 0              # completed three-hit combos (stats / tests)

    # ---- three-hit combo (identical rules to Bhutta's Task 9 combo) ----------------------------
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
        if ended and not self.attack and ended in BELLOWS_ATTACKS and self.last_result != 'hit':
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

    # ---- resource ----------------------------------------------------------------------
    @property
    def turrets(self):
        return [s.turret for s in self.slots if s.state == DEPLOYED and s.turret is not None and not s.turret.expired]

    @property
    def ready_charges(self):
        return sum(s.state == READY for s in self.slots)

    def turret_gone(self, turret):
        for slot in self.slots:
            if slot.begin_recharge(turret):
                return True
        return False

    def skill_status(self):
        """Shared-HUD hook: (text, ready)."""
        ready = self.ready_charges
        return f'TURRET {ready}/{TURRET_SLOTS}', ready > 0 and len(self.turrets) < TURRET_SLOTS

    # ---- ultimate eligibility --------------------------------------------------------------
    def eligible_turret(self):
        """Nearest active, unreserved own turret within the radius (ties: oldest serial)."""
        near = [t for t in self.turrets if not t.reserved and abs(t.x - self.x) <= ULTIMATE_RADIUS]
        return min(near, key=lambda t: (abs(t.x - self.x), t.serial)) if near else None

    def ultimate_block_reason(self):
        if self.special_gauge < self.special_spec.gauge_cost:
            return FEEDBACK_GAUGE
        if not any(not t.reserved for t in self.turrets):
            return FEEDBACK_TURRET
        if self.eligible_turret() is None:
            return FEEDBACK_CLOSER
        return ''

    def ability_available(self, spec):
        if spec.name == 'turret':
            return self.ready_charges > 0 and len(self.turrets) < TURRET_SLOTS
        if spec.name == 'sonic':
            return self.ultimate_block_reason() == ''
        return True

    def say(self, text):
        self.feedback, self.feedback_time = text, FEEDBACK_SECONDS

    def begin_ability(self, spec, opponent):
        if spec is not None and self.can_act:
            if spec is self.special_spec and self.ultimate_block_reason():
                self.say(self.ultimate_block_reason())      # no gauge/charge/turret consumed
                return False
            if spec is self.skill_spec:
                if not self.ability_available(spec):
                    self.say(FEEDBACK_CHARGE)
                else:
                    self.deploy_now(opponent)
                return False          # never a cast: movement continues this very frame
        self._opponent = opponent
        return super().begin_ability(spec, opponent)

    def deploy_now(self, opponent):
        """Instant deployment: reserve a READY slot and spawn the turret this step."""
        slot = next(s for s in self.slots if s.state == READY)
        slot.state = RESERVED
        self.placing_slot = slot
        self.facing = 1 if opponent.x >= self.x else -1
        self.attack_id += 1
        self.spawn_requests.append(('turret_place', self.attack_id, self.x, self.facing))
        self.deploy_pose = DEPLOY_POSE

    def on_ability_begin(self, spec):
        self.reset_combo()
        if spec.name == 'sonic':
            # Revalidate and reserve atomically with activation: the turret cannot fire,
            # vanish or be selected again before it is consumed at the setup event.
            turret = self.eligible_turret()
            turret.reserved = True
            self.selected_turret = turret
            opponent = self._opponent
            direction = (1 if opponent.x >= turret.x else -1) if opponent is not None else self.facing
            self.ability_direction = self.facing = direction
            # Bellows builds at BUILD_OFFSET behind the device (presentation, world frozen) and has
            # stepped back by the end of the construction: the discharge is cast from there.
            self.work_x = max(48, min(WIDTH - 48, turret.x - direction * BUILD_OFFSET))
            self.x = max(48, min(WIDTH - 48, turret.x - direction * (BUILD_OFFSET + STEP_BACK)))
            self.ability_origin = self.x
            self.speaker_x = turret.x
            self.feedback_time = 0.0

    def on_ability_end(self, spec, cancelled):
        if spec.name == 'sonic':
            turret = self.selected_turret
            if turret is not None and not turret.consumed:
                turret.reserved = False                     # never consumed: give it back
            self.selected_turret = None

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'turret_place':
            slot = self.placing_slot
            if slot is None or slot.state != RESERVED:
                return
            self.turret_serial += 1
            tx = max(TURRET_EDGE, min(WIDTH - TURRET_EDGE, x + direction * TURRET_OFFSET))
            turret = LogicGateTurret(self, owner, tx, direction, slot.index, self.turret_serial)
            slot.state, slot.turret = DEPLOYED, turret
            self.placing_slot = None
            arena.add_effect(turret)
            arena.sounds.append('turret_deploy')
            fx = getattr(arena, 'fx', None)
            if fx is not None:
                fx.sprite_event('deploy', tx, FLOOR, direction, CHARACTER_ID)
        elif event == 'sonic_setup':
            turret = self.selected_turret
            if turret is None or turret.expired:
                return
            turret.consume()                               # slot recharge starts exactly once
            # Its charge sound is the construction sequence's final cue (no duplicate here).
            arena.add_effect(GiantSpeaker(self, owner, turret.x, self.ability_direction, uid))
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)

    # ---- per-step ---------------------------------------------------------------------------
    def update(self, dt, control, opponent):
        slot = self.placing_slot
        if slot is not None and slot.state == RESERVED and not any(r[0] == 'turret_place' for r in self.spawn_requests):
            slot.state = READY                             # request dropped (hit/KO same step): refund
            self.placing_slot = None
        for slot in self.slots:
            slot.tick(dt)                                  # gameplay time only (frozen when paused)
        self.feedback_time = max(0.0, self.feedback_time - dt)
        self.deploy_pose = max(0.0, self.deploy_pose - dt)
        super().update(dt, control, opponent)

    def clear_round_effects(self):
        super().clear_round_effects()
        # Fresh resource state; arena.clear_abilities() has already dropped every turret.
        self.slots = [ChargeSlot(i) for i in range(TURRET_SLOTS)]
        self.placing_slot = None
        self.selected_turret = None
        self.feedback_time = 0.0
        self.deploy_pose = 0.0
        self.reset_combo()
        self.last_result = None

    # ---- CPU positioning hook ----------------------------------------------------------------
    def cpu_strategy(self, arena, owner, opponent):
        if self.special_gauge < self.special_spec.gauge_cost or not self.turrets:
            return None
        if self.ability_available(self.special_spec):
            return ActionControls(special=True)            # still validated by begin_ability
        nearest = min((t for t in self.turrets if not t.reserved), key=lambda t: abs(t.x - self.x), default=None)
        if nearest is None or abs(nearest.x - self.x) > 520:
            return None
        return ActionControls(RIGHT if nearest.x > self.x else LEFT)
