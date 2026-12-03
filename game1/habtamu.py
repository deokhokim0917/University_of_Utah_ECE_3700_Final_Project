"""Professor Habtamu: three-hit combo, Volleyball Spike, Muscle Transformation, Ground Slam,
Human (student) Shield.

Task 12: rendered from the named animation pack in game1/assets/habtamu/ (habtamu_visuals.py)
with per-frame anti-jitter corrections (game1/stabilization.py).  Gameplay changes:
  * LEFT PUNCH -> RIGHT PUNCH -> KICK, hit-confirmed, 0.5 s window (same rules and timings as
    Bhutta / Bellows / Fatemeh). Muscular damage is latched when an attack starts.
  * The muscular form now lasts 15 s (was 10 s), still counted after the protected cast.
  * When the form expires during an attack or the spike, the stats revert at once but the
    deflate visual waits until that action has finished (``deflate_pending``).

Task 17:
  * Volleyball Spike: activation range 135 -> 185 px (centre to centre), front-only launch box
    185 px x 240 px re-checked every frame for 0.12 s, startup protected until the first active
    frame, a clean launch commits (protected) until the spike lands; a whiff or guarded launch
    ends with a short normal recovery (no jump, no damage, cooldown still spent).
  * Junho / Deokho companions walk with him (distance-driven stride, facing their movement).
  * The shield student snaps straight back behind him the moment the guard ends.

Built entirely on the shared Task 1 architecture: ``ProfessorFighter`` movement,
reactions, recovery and protected casting; ``AbilitySpec`` timing and the shared skill
cooldown; ``AttackProfile`` damage; ``AbilityArena.combo_strike``/``strike`` collision.
No rendering here (see habtamu_visuals.py).
"""
import random
from dataclasses import dataclass, replace
from common.settings import WIDTH, FLOOR
from .professor import ProfessorFighter
from .combat_rules import (AbilitySpec, AttackProfile, Reaction, MovementConfig, MOVEMENT, NormalAttackSpec,
                           NORMAL_ATTACKS)

# ---- shared conventions -------------------------------------------------------
# Task 13 balance patch (before -> after): spike cooldown 5.0 -> 7.0 s, spike damage 20 -> 16
# (8+12 -> 6+10), muscular damage bonus x1.5 -> none (punches 6/7/10/11 in both forms, spike 30
# -> 16 while muscular), landing shockwave 12 -> 8 HP, push 300 -> 200 px/s, radius 120 -> 100.
# Balance 2026-12-02 (he won only ~30 % of simulated rounds; most of the Task 13 cut is given
# back): spike cooldown 7.0 -> 6.0 s, spike 16 -> 20 (8+12), muscular damage x1.25 -> x1.4.
# Balance 2026-12-03 (still felt weak): cooldown 5.0 s, spike 24 (10+14), muscular x1.5, slam 10.
HABTAMU_SKILL_COOLDOWN = 5.0          # 5.0 -> 7.0 (Task 13) -> 6.0 -> 5.0
SPECIAL_GAUGE_COST = 100

# ---- Volleyball Spike -----------------------------------------------------------
# Task 17 reach: activation range 135 -> 185 px body-centre distance (+37%, a 125 px gap between
# the bodies).  For comparison his longest normal (the kick) connects up to 146 px centre to
# centre, so the spike now reaches farther than every punch / kick but stays close-to-medium.
SPIKE_RANGE = 185                     # max |dx| (body centres) for a valid activation (was 135)
SPIKE_HEIGHT_RANGE = 130              # max |dy| for a valid activation (was 90: jumping targets)
SPIKE_BOX_REACH = SPIKE_RANGE         # launch hitbox: from his centre forward only (was 155)
SPIKE_BOX_HEIGHT = 240                # floor up to here, catches a reasonable jump (was 175)
SPIKE_ACTIVE = .12                    # forgiving launch window: re-checked every frame (was 1 frame)
SPIKE_SEEK_POSE_T = .19               # the animation holds the launch pose while the window is open
SPIKE_MISS_RECOVERY = .28             # normal recovery after a whiffed / guarded launch (no jump)
SPIKE_LAUNCH_T = .14                  # upward strike contact (first active frame)
SPIKE_JUMP_T = .20                    # Habtamu leaves the floor to chase
SPIKE_HIT_T = .52                     # downward spike contact
SPIKE_DURATION = 1.15                 # whole automatic combo (lands ~1.10 s)
SPIKE_JUMP_SPEED = 960.0              # chase jump; apex lines up with the launched target
SPIKE_CHASE_SPEED = 520.0             # horizontal tracking while airborne (px/s)
SPIKE_CARRY_SPEED = 1500.0            # spiked opponent's flight toward the wall (px/s)
SPIKE_CARRY_MAX = 1.1                 # safety cap on the scripted flight (s)
# 24 damage over the two contacts.
LAUNCH_PROFILE = AttackProfile(10, 2, Reaction.KNOCKDOWN, hit_seconds=.2, push_speed=40,
                               launch_speed=980, gauge_gain=10, impact='skill')
SPIKE_PROFILE = AttackProfile(14, 3, Reaction.KNOCKDOWN, hit_seconds=.2, push_speed=0,
                              launch_speed=0, gauge_gain=10, impact='skill')

# ---- Muscle Transformation ------------------------------------------------------
MUSCLE_CAST = 1.30                    # protected transformation animation (8 frames)
MUSCLE_TEAR_T = .65                   # shirt rips apart (transformation frame 4)
MUSCLE_SECONDS = 15.0                 # active muscular time, counted after the animation (Task 12: 15 s)
DAMAGE_MULTIPLIER = 1.5               # 50% stronger while transformed
SPEED_MULTIPLIER = 1.4               # 40% faster than normal
JUMP_HEIGHT_MULTIPLIER = 1.2
MUSCLE_MOVEMENT = MovementConfig(MOVEMENT.jump_height_multiplier * JUMP_HEIGHT_MULTIPLIER)
DEFLATE_SECONDS = .45                 # visual transition back to normal form

# ---- three-hit combo (Task 12; identical rules to Bhutta / Bellows / Fatemeh) ------------------
# Hit timing follows the animations: startup = frames 0-2, contact frame 003 = active, recovery 4.
COMBO_WINDOW = .5
COMBO = ('lpunch', 'rpunch', 'kick_finisher')
# Balance 2026-12-02: every fighter's opening punch reaches 72 px and the second 74 (they were 58-72).
HABTAMU_ATTACKS = {
    **NORMAL_ATTACKS,
    'lpunch': NormalAttackSpec(.09, .08, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8), (0, 3, 4)),
    'rpunch': NormalAttackSpec(.09, .08, .19, 74, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.20, push_speed=55, gauge_gain=8), (0, 3, 4)),
    'kick_single': NormalAttackSpec(.15, .13, .24, 86, AttackProfile(10, 2, Reaction.HIT, hit_seconds=.26, push_speed=110, gauge_gain=10), (0, 3, 4)),
    'kick_finisher': NormalAttackSpec(.15, .13, .24, 86, AttackProfile(11, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=330, launch_speed=300, gauge_gain=12), (0, 3, 4)),
}
PHYSICAL = ('lpunch', 'rpunch', 'kick_single', 'kick_finisher')

# ---- Ground Slam (passive while muscular) ---------------------------------------
SLAM_PROFILE = AttackProfile(10, 2, Reaction.KNOCKBACK, hit_seconds=.24, push_speed=200,
                             gauge_gain=0, impact='skill')     # push 300 -> 200 (Task 13)
SLAM_RADIUS = 100                     # horizontal reach either side of the landing point (was 120)
SLAM_HEIGHT = 70                      # only grounded/low targets are struck
SLAM_MIN_AIR = .12                    # a genuine jump, not a position correction
LAND_POSE_SECONDS = .14

# ---- Human Shield (presentation only) -------------------------------------------
STUDENTS = ('junho', 'deokho')
SHIELD_PULL = .08                     # fast enough to match normal blocking
SHIELD_RELEASE = .16
STUDENT_SLOTS = {'junho': 74, 'deokho': 118}      # distance behind Habtamu (px)
STUDENT_FOLLOW_SPEED = 520.0
# Task 17 companion walk: the students' return_to_waiting frames 0-1-2 are a walking stride; the
# cycle advances with the distance actually travelled, so the steps match the follow speed.
STUDENT_WALK_CYCLE = (0, 1, 2, 1)
STUDENT_WALK_STEP_PX = 24.0           # travel per walk frame
STUDENT_WALK_HOLD = .08               # keep walking this long after stopping (no 1-frame flicker)
# Task 12: where the held student stands in front (world px, measured from the pack's
# shield_attachments; habtamu_visuals.SHIELD_HOLD uses the same values) and how long the
# released student shows relief before walking back to its waiting slot.
SHIELD_FRONT = {False: 86, True: 94}
RECOVER_SECONDS = .30


def scale_amount(value, k):
    """Integer damage the existing FPGA codes can express (0 or >= 2)."""
    if not value or k == 1:
        return value
    return max(2, int(value * k + .5))


def scaled(profile, k, impact=None):
    if k == 1 and impact is None:
        return profile
    return replace(profile, damage=scale_amount(profile.damage, k), chip=scale_amount(profile.chip, k),
                   impact=impact if impact is not None else profile.impact)


@dataclass
class WallCarry:
    """Scripted flight of a spiked opponent: straight to the stage wall, then normal fall."""
    direction: int
    speed: float = SPIKE_CARRY_SPEED
    attacker: str = 'professor_habtamu'
    enhanced: bool = False
    age: float = 0.0
    hit_wall: bool = False

    def advance(self, fighter, dt):
        self.age += dt
        wall = WIDTH - 48 if self.direction > 0 else 48
        fighter.x += self.direction * self.speed * dt
        fighter.y = min(FLOOR - 20, fighter.y + 90 * dt)      # shallow descent, stays airborne
        fighter.vy = 0
        fighter.knock_vx = self.direction * self.speed
        if (self.direction > 0 and fighter.x >= wall) or (self.direction < 0 and fighter.x <= wall):
            fighter.x = wall
            fighter.knock_vx = -self.direction * 80                # small bounce off the wall
            fighter.vy = -150
            self.hit_wall = True
            fighter.reaction_events.append(('wall_impact', WIDTH if self.direction > 0 else 0,
                                             fighter.y - 70, self.direction, self.attacker, self.enhanced))
            return True
        if self.age >= SPIKE_CARRY_MAX:
            fighter.knock_vx = 0
            return True
        return False


class HumanShield:
    """Which student is pulled in front while the shared block state is active.

    Purely visual: the students are never fighters, have no body/hit box and no HP.
    One random choice per continuous blocking sequence (equal probability).
    """

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.selected = None
        self.phase = 'idle'             # idle / pull / hold / release
        self.t = 0.0
        self.struck = 0.0
        self.sequences = 0
        self.positions = {}
        self.recovering = {}            # student -> seconds of relief left after a release
        self.hits = 0                   # blocked hits absorbed in the current sequence
        self._guard = 0.0
        self.walk_phase = {}            # Task 17: distance-driven walk cycle per student
        self.walk_dir = {}
        self.walk_hold = {}

    @property
    def progress(self):
        if self.phase == 'pull':
            return min(1.0, self.t / SHIELD_PULL)
        if self.phase == 'hold':
            return 1.0
        if self.phase == 'release':
            return max(0.0, 1 - self.t / SHIELD_RELEASE)
        return 0.0

    @property
    def active(self):
        return self.phase in ('pull', 'hold', 'release') and self.selected is not None

    def slot_x(self, fighter, name):
        extra = 14 if getattr(fighter, 'muscular', False) else 0
        return max(30, min(WIDTH - 30, fighter.x - fighter.facing * (STUDENT_SLOTS[name] + extra)))

    def walking(self, name):
        """(walking?, cycle frame, facing) of a waiting student (presentation only)."""
        if self.walk_hold.get(name, 0) <= 0:
            return False, 0, 0
        phase = int(self.walk_phase.get(name, 0.0) / STUDENT_WALK_STEP_PX)
        return True, STUDENT_WALK_CYCLE[phase % len(STUDENT_WALK_CYCLE)], self.walk_dir.get(name, 1)

    def update(self, dt, fighter):
        for name in STUDENTS:
            target = self.slot_x(fighter, name)
            x = self.positions.get(name, target)
            if self.recovering.get(name, 0) > 0:          # (legacy relief pose; unused since Task 17)
                self.recovering[name] = max(0.0, self.recovering[name] - dt)
                continue
            step = STUDENT_FOLLOW_SPEED * dt
            new = target if abs(target - x) <= step else x + step * (1 if target > x else -1)
            self.positions[name] = new
            moved = new - x
            if abs(moved) > 1e-6 and not (self.active and self.selected == name):
                self.walk_phase[name] = self.walk_phase.get(name, 0.0) + abs(moved)
                self.walk_dir[name] = 1 if moved > 0 else -1
                self.walk_hold[name] = STUDENT_WALK_HOLD
            else:
                self.walk_hold[name] = max(0.0, self.walk_hold.get(name, 0.0) - dt)
                if self.walk_hold[name] <= 0:
                    self.walk_phase[name] = 0.0           # next walk starts on the first stride
        guarding = bool(fighter.alive and not fighter.reaction and fighter.grounded and
                        (fighter.blocking or fighter.guard_stun > 0))
        self.t += dt
        self.struck = max(0.0, self.struck - dt)
        if guarding:
            if self.phase in ('idle', 'release'):
                if self.phase == 'release' and self.selected is not None:
                    self._released(fighter)                  # re-block during the release
                self.selected = self.rng.choice(STUDENTS)     # new sequence: new random student
                self.phase, self.t = 'pull', 0.0
                self.sequences += 1
                self.hits = 0
                self.recovering.pop(self.selected, None)
            elif self.phase == 'pull' and self.t >= SHIELD_PULL:
                self.phase, self.t = 'hold', 0.0
            if fighter.guard_stun > self._guard + 1e-9:
                self.struck = .32                            # the shield takes the blocked hit
                self.hits += 1
        elif self.phase != 'idle':
            # Task 17: guard released (button up, hit, knockdown, jump, KO...): the student snaps
            # straight back to its waiting slot behind Habtamu and the shield state is cleared.
            self._released(fighter)
            self.phase, self.selected, self.t = 'idle', None, 0.0
            self.struck = 0.0
            self.hits = 0
        self._guard = fighter.guard_stun

    def _released(self, fighter):
        """The let-go student is back at its waiting slot at once (no walk-back, no relief pose)."""
        name = self.selected
        if name is None:
            return
        self.positions[name] = self.slot_x(fighter, name)
        self.recovering.pop(name, None)
        self.walk_hold[name] = 0.0
        self.walk_phase[name] = 0.0

    def reset(self):
        self.selected = None
        self.phase = 'idle'
        self.t = self.struck = 0.0
        self.hits = 0
        self.positions.clear()                               # back to the waiting slots
        self.recovering.clear()
        self.walk_phase.clear(); self.walk_dir.clear(); self.walk_hold.clear()


class Habtamu(ProfessorFighter):
    character_id = 'professor_habtamu'
    skill_label = 'SPIKE'
    normal_attacks = HABTAMU_ATTACKS
    getup_frames = (29, 29)
    cpu_skill_distance = (0, SPIKE_RANGE - 15)
    # Task 17: protected only until the first active frame (a press is never stopped by a jab
    # during the .14 s wind-up); after a clean launch he stays protected until the spike lands.
    skill_spec = AbilitySpec('spike', SPIKE_DURATION, cooldown=HABTAMU_SKILL_COOLDOWN,
                             protected_until=SPIKE_LAUNCH_T,
                             events=((SPIKE_LAUNCH_T, 'spike_launch'), (SPIKE_HIT_T, 'spike_hit')))
    special_spec = AbilitySpec('muscle', MUSCLE_CAST, category='special', gauge_cost=SPECIAL_GAUGE_COST,
                               protected_until=MUSCLE_CAST, execution_start=MUSCLE_TEAR_T,
                               events=((0, 'muscle_start'), (MUSCLE_TEAR_T, 'shirt_tear'),
                                       (MUSCLE_CAST, 'muscle_complete')), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.muscle_time = 0.0
        self.deflate = 0.0
        self._attack_power = 1.0
        self.spike_power = 1.0
        self.spike_enhanced = False       # muscular-form spike visuals
        self.spike_launched = False
        self.spike_jumped = False
        self.spike_connected = False
        self.spike_resolved = False       # Task 17: launch window closed (hit / guarded / whiff)
        self.spike_missed = False
        self.spike_window = 0.0
        self.spike_spiked = False         # the spike contact has been resolved
        self.slam_armed = False
        self.slam_power = 1.0
        self.air_time = 0.0
        self.slam_count = 0
        self.land_pose = 0.0
        self.transformations = 0
        self.deflate_pending = False
        self.spike_landed = False
        self.combo_stage = 0
        self.combo_timer = 0.0
        self.combo_buffer = False
        self.last_result = None
        self.combo_completed = 0
        # Unseeded: each new block picks Junho or Deokho at random (equal odds).
        self.shield = HumanShield()

    # ---- three-hit combo ---------------------------------------------------------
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
            self.reset_combo()
        return reacting

    def next_combo_attack(self):
        return COMBO[self.combo_stage] if 0 < self.combo_stage < len(COMBO) else None

    def start_attack(self, name):
        self.attack = name
        self.age = 0.0; self.struck = False; self.attack_id += 1
        self.last_result = None; self.combo_buffer = False
        self._attack_power = self.power

    # ---- form-dependent stats (applied once, at the point each action starts) ----
    @property
    def protected_casting(self):
        if super().protected_casting:
            return True
        # Task 17: a confirmed launch commits the automatic combo - nothing breaks it before the
        # spike contact (the opponent is already in a launch reaction and cannot escape).
        return bool(self.alive and self.ability == 'spike' and self.spike_launched and not self.spike_spiked)

    @property
    def muscular(self):
        return self.muscle_time > 0

    @property
    def power(self):
        return DAMAGE_MULTIPLIER if self.muscular else 1.0

    @property
    def speed_scale(self):
        return SPEED_MULTIPLIER if self.muscular else 1.0

    @property
    def movement(self):
        return MUSCLE_MOVEMENT if self.muscular else MOVEMENT

    @property
    def normal_hit_profile(self):
        # Multiplier latched when the attack started, so an expiry mid-attack is safe.
        return scaled(self.normal_attacks[self.attack].profile, self._attack_power)

    # ---- activation rules ------------------------------------------------------
    def spike_target_ok(self, opponent):
        return bool(getattr(opponent, 'alive', True) and getattr(opponent, 'hittable', True) and
                    abs(opponent.x - self.x) <= SPIKE_RANGE and abs(opponent.y - self.y) <= SPIKE_HEIGHT_RANGE)

    def begin_ability(self, spec, opponent):
        # Out of range: no animation, no pull, no cooldown, no damage -- just try again later.
        if spec is not None and spec is self.skill_spec and not self.spike_target_ok(opponent):
            return False
        return super().begin_ability(spec, opponent)

    def ability_available(self, spec):
        return not (spec.name == 'muscle' and self.muscular)     # never stack / extend

    def on_ability_begin(self, spec):
        self.reset_combo()
        if spec.name == 'spike':
            self.spike_landed = False
            self.spike_power = self.power
            self.spike_enhanced = self.muscular
            self.spike_launched = self.spike_jumped = self.spike_connected = False
            self.spike_resolved = self.spike_missed = self.spike_spiked = False
            self.spike_window = 0.0
        self.slam_armed = False

    def on_ability_end(self, spec, cancelled):
        if spec.name == 'spike':
            if self.spike_missed and not cancelled:
                self.stun = max(self.stun, SPIKE_MISS_RECOVERY)      # ordinary recovery, no jump
            self.spike_launched = self.spike_jumped = False
            self.spike_spiked = True
        elif spec.name == 'muscle' and not cancelled:
            # The 10 s start only now: cut-in and protected animation time never count.
            self.muscle_time = MUSCLE_SECONDS
            self.transformations += 1

    def update_cast(self, dt, control, opponent):
        if self.ability != 'spike':
            return
        if not self.spike_resolved and 0 in self._cast_events:
            # Task 17 forgiving launch window: the first check ran on the SPIKE_LAUNCH_T event;
            # keep re-checking the same single-hit launch every frame for SPIKE_ACTIVE seconds
            # while holding the launch pose (the rest of the combo stays aligned to contact).
            self.spike_window += dt
            if self.spike_window > SPIKE_ACTIVE + 1e-9:
                self.spike_resolved = self.spike_missed = True        # whiff: no jump, no damage
                self.ability_age = self.ability_spec.duration         # ends this frame
                return
            self.ability_age = min(self.ability_age, SPIKE_SEEK_POSE_T)
            self.spawn_requests.append(('spike_launch', self.attack_id, self.x, self.ability_direction))
        if self.spike_resolved and not self.spike_launched:
            if not self.spike_missed:                                 # guarded: same recovery
                self.spike_missed = True
                self.ability_age = self.ability_spec.duration
            return
        if not self.spike_launched:
            return
        if not self.spike_jumped and self.ability_age + 1e-9 >= SPIKE_JUMP_T:
            self.spike_jumped = True
            self.vy = -SPIKE_JUMP_SPEED
        if self.spike_jumped and self.spike_launched and self.ability_age < SPIKE_HIT_T + .04:
            target = opponent.x - self.ability_direction * 62
            step = SPIKE_CHASE_SPEED * dt
            dx = max(-step, min(step, target - self.x))
            self.x = max(48, min(WIDTH - 48, self.x + dx))

    def _movement(self, dt, control, opponent):
        was_grounded = self.grounded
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
                self.start_attack(self.next_combo_attack())   # cancels the punch's recovery
                consumed = True
        attack_id, ended = self.attack_id, self.attack
        super()._movement(dt, type(control)(control.mask) if consumed else control, opponent)
        if ended and not self.attack and ended in PHYSICAL and self.last_result != 'hit':
            self.reset_combo()                    # the attack ended without landing
        if self.attack_id != attack_id and self.attack in ('punch', 'kick'):
            nxt = self.next_combo_attack() if self.combo_timer > 0 else None
            if nxt:
                self.attack = nxt
            else:
                self.reset_combo()
                self.attack = 'lpunch' if self.attack == 'punch' else 'kick_single'
            self.last_result = None; self.combo_buffer = False
        if self.attack and self.attack_id != attack_id:
            self._attack_power = self.power
        if was_grounded and self.vy < 0 and getattr(control, 'jump', False) and not self.ability:
            # Only a genuine jump started by the player can end in a Ground Slam.
            self.slam_armed = self.muscular
            self.slam_power = self.power
            self.air_time = 0.0

    def update(self, dt, control, opponent):
        if self.muscle_time > 0:
            self.muscle_time = max(0.0, self.muscle_time - dt)
            if self.muscle_time < 1e-9:
                self.muscle_time = 0.0
                self.slam_armed = False
                # Stats revert now; a committed attack / spike finishes before the deflate visual.
                if self.attack or self.ability:
                    self.deflate_pending = True
                else:
                    self.deflate = DEFLATE_SECONDS
        if self.deflate_pending and not self.attack and not self.ability:
            self.deflate_pending = False
            self.deflate = DEFLATE_SECONDS
        self.deflate = max(0.0, self.deflate - dt)
        self.land_pose = max(0.0, self.land_pose - dt)
        airborne = not self.grounded
        super().update(dt, control, opponent)
        if airborne and self.grounded and not self.reaction and self.alive:
            self.land_pose = LAND_POSE_SECONDS
            if self.ability == 'spike' and self.spike_jumped and not self.spike_landed:
                self.spike_landed = True            # cosmetic: volleyball landing dust
                self.spawn_requests.append(('spike_land', ('spike_land', self.attack_id, self.ability_age), self.x, self.facing))
        if self.slam_armed:
            if self.reaction or not self.alive or self.ability:
                self.slam_armed = False
            elif not self.grounded:
                self.air_time += dt
            else:
                if self.air_time >= SLAM_MIN_AIR:
                    self.slam_count += 1
                    self.spawn_requests.append(('ground_slam', ('slam', self.slam_count), self.x, self.facing))
                    self.land_pose = LAND_POSE_SECONDS * 1.6
                self.slam_armed = False
        self.shield.update(dt, self)

    def clear_round_effects(self):
        super().clear_round_effects()
        self.muscle_time = self.deflate = 0.0
        self.deflate_pending = False
        self.slam_armed = False
        self.land_pose = 0.0
        self.spike_landed = False
        self.reset_combo()
        self.last_result = None
        self.shield.reset()

    # ---- effects through the shared arena ----------------------------------------
    def spawn_effect(self, arena, owner, event, uid, x, direction):
        fx = getattr(arena, 'fx', None)
        opponent = arena.fighters[1 - owner]
        if event == 'spike_launch':
            if self.ability != 'spike' or self.spike_resolved or uid != self.attack_id:
                return
            first = self.spike_window == 0.0
            # Task 17: front-only box from his centre, SPIKE_BOX_REACH long, floor to
            # SPIKE_BOX_HEIGHT; the facing direction is the cast's (both sides mirror exactly).
            reach = SPIKE_BOX_REACH
            left = self.x if direction > 0 else self.x - reach
            box = (left, self.ability_floor - SPIKE_BOX_HEIGHT, reach, SPIKE_BOX_HEIGHT)
            from common.fighter import overlaps
            if overlaps(box, opponent.body):
                contact = opponent.x - direction * 34                 # on Habtamu's side of the target
                result = arena.combo_strike(owner, opponent, scaled(LAUNCH_PROFILE, self.spike_power), contact,
                                            direction, (owner, 'spike_launch', uid), launch_token=(owner, 'spike', uid))
                if result:
                    self.spike_resolved = True
                    self.spike_launched = result == 'hit'
                    if self.spike_launched:
                        self.ability_age = min(self.ability_age, SPIKE_LAUNCH_T)   # combo times from contact
                        arena.sounds.append('spike_launch')
                    if fx is not None:
                        fx.sprite_event('launch', contact, opponent.y - 10, direction, self.character_id,
                                        self.spike_enhanced)
            if first:
                arena.sounds.append('spike_launch')
        elif event == 'spike_hit':
            if not self.spike_launched or self.spike_spiked:
                return
            self.spike_spiked = True
            away = 1 if opponent.x >= self.x else -1
            enhanced = self.spike_enhanced
            profile = scaled(SPIKE_PROFILE, self.spike_power, 'special' if enhanced else None)
            carry = WallCarry(away, SPIKE_CARRY_SPEED * (1.15 if enhanced else 1), self.character_id, enhanced)
            result = arena.combo_strike(owner, opponent, profile, opponent.x, away, (owner, 'spike_hit', uid),
                                        follow_up=(owner, 'spike', uid), carry=carry)
            self.spike_connected = result == 'hit'
            if result and fx is not None:
                fx.sprite_event('spike', opponent.x, opponent.y - 80, away, self.character_id, enhanced)
            arena.sounds.append('spike')
        elif event == 'muscle_start':
            arena.sounds.append('flex')
        elif event == 'shirt_tear':
            if fx is not None:
                fx.sprite_event('transform', self.x, self.y - 90, self.facing, self.character_id, True)
                fx.add_shake(6, .2)
                fx.flash, fx.flash_left, fx.flash_tier = 85, .09, 'special'
            arena.sounds.append('habtamu_tear')
            arena.sounds.append('cinematic_power')
        elif event == 'muscle_complete':
            if fx is not None:
                fx.burst_only(self.x, self.y - 100, 'special', self.facing, 'muscle', self.character_id)
                fx.special_contact(self.x, self.y - 100, self.character_id, 0, True, self.facing)
            arena.sounds.append('cinematic_finish')
            arena.sounds.append('demux')
        elif event == 'ground_slam':
            self.ground_slam(arena, owner, uid, x)
        elif event == 'spike_land':
            if fx is not None:
                fx.sprite_event('spike_land', x, FLOOR, direction, self.character_id, self.spike_enhanced)
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)

    def ground_slam(self, arena, owner, uid, x):
        """One damage check per genuine landing; cracks/dust/shake are visual only."""
        fx = getattr(arena, 'fx', None)
        if fx is not None:
            fx.sprite_event('slam', x, FLOOR, self.facing, self.character_id, True)
            fx.add_shake(7, .22)
        arena.sounds.append('slam')
        box = (x - SLAM_RADIUS, FLOOR - SLAM_HEIGHT, SLAM_RADIUS * 2, SLAM_HEIGHT)
        choices = arena.candidates(owner, box, x)
        if not choices:
            return None
        category, target, manager = choices[0]
        if category == 'clone':
            arena.hit_clone(target, manager, (owner, 'slam', uid))
            return 'clone'
        away = 1 if target.x >= x else -1
        contact = target.x - away * 24          # impact drawn on the target, guard side preserved
        return arena.combo_strike(owner, target, scaled(SLAM_PROFILE, self.slam_power), contact, away,
                                  (owner, 'slam', uid))
