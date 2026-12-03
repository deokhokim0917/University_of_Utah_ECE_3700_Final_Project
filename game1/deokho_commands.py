"""Deokho Kim's drill-instructor commands: ATTENTION! (skill) and WRONG ANSWER! (ultimate).

Gameplay only (rendering: deokho_command_visuals.py).  Both commands are ordinary arena effects
(``AbilityArena.add_effect``) spawned by a cast event at time 0 and removed with the cast
(``requires_cast_id``).  They use the shared damage path (``AbilityArena.combo_strike``), so HP,
gauge, impact feedback and the hardware DamageEvent bookkeeping are the existing ones.

Command hold
    A confirmed command holds its target through ``ProfessorFighter.command_hold``: while set,
    the held fighter's own update is replaced by ``hold(fighter, dt)`` (no walking, jumping,
    guarding, attacking or casting).  The hold validates itself every step and is released on the
    finishing strike, on cast end / KO / round reset (``clear_round_effects``), so a fighter can
    never stay frozen.

ATTENTION!  (skill, 5 s cooldown)
    The opponent's defence is read ONCE, from the arena's pre-update guard snapshot of the step in
    which the input was accepted (``AbilityArena.guard_snapshot``; independent of player slot).
      * already defending -> whistle only: zero damage, no movement, short recovery, cooldown;
      * otherwise -> confirmed: the opponent is held, Deokho takes off and flies (visibly) to the
        held opponent's current position, and the kick connects exactly once (follow-up token,
        never re-checked for guard).  The flight always ends at the target, so it cannot miss at
        the arena edge.
    An opponent inside its own protected cast is not commandable (whistle only).

WRONG ANSWER!  (ultimate, full gauge)
    question -> 3.0 s YES/NO answer window for the DEFENDER (LEFT = YES, RIGHT = NO, PUNCH confirms)
    -> branch (YES "WEAK!", NO "THEN DO 100 PUSH-UPS!" + push-ups, timeout "ANSWER ME!", all the
    same length) -> judgment -> the stamp lands: one 16-damage knockdown for every branch.
"""
import random
from common.settings import FLOOR, WIDTH, LEFT, RIGHT, BODY_W
from .actions import ActionControls
from .combat_rules import AttackProfile, Reaction
from .junho import PRISON_CAPTURE_BEHIND, PRISON_CAPTURE_RANGE

# ---- ATTENTION! ------------------------------------------------------------------------------
ATTENTION_TIMES = {'prepare': .12, 'raise': .26, 'blow_end': .54}     # cast seconds (cumulative)
ATTENTION_BLOCKED_TOTAL = .78     # whistle + lowering it again when the opponent resisted
TAKEOFF = .12
TRAVEL_SPEED = 1100.0             # px/s nominal; the flight time is clamped below
TRAVEL_MIN, TRAVEL_MAX = .30, .90
LANDING = .22
RECOVERY = .28
ATTENTION_MAX = ATTENTION_TIMES['blow_end'] + TAKEOFF + TRAVEL_MAX + LANDING + RECOVERY
ATTENTION_COOLDOWN = 9.0            # 7.0 -> 9.0 (2026-12-02)
ATTENTION_RANGE = 720             # 2026-12-02: pinned (was 2 x Junho range 360); Junho went to 480, Deokho unchanged
ATTENTION_BEHIND = PRISON_CAPTURE_BEHIND * 2
CONTACT_GAP = 86                  # Deokho's anchor stops this far from the target's centre
KICK_HEIGHT = 56                  # feet above the target's feet while flying (foot meets the chest)
TAKEOFF_HEIGHT = 70
ATTENTION_PROFILE = AttackProfile(16, 0, Reaction.KNOCKDOWN, hit_seconds=.32, push_speed=300, launch_speed=300,
                                  gauge_gain=0, impact='skill')        # 16 damage; no gauge since 2026-12-02 (nearly unavoidable)

# ---- WRONG ANSWER! ---------------------------------------------------------------------------
QUESTION = 2.0                    # show the question before presenting the choices
ANSWER_WINDOW = 3.0               # exact, simulation time
BRANCH_REACT = .25                # standing reaction to the shout (every branch)
PUSHUP_GET_DOWN = .30
PUSHUP_STEP = .12                 # one loop frame
PUSHUP_LOOP = (1, 2, 3, 2, 1)     # top -> mid -> bottom -> mid -> top
PUSHUP_REPS = 3
PUSHUP_FINAL_HOLD = .45           # held at the bottom while the stamp comes
PUSHUP_SECONDS = PUSHUP_GET_DOWN + PUSHUP_STEP * len(PUSHUP_LOOP) * PUSHUP_REPS + PUSHUP_FINAL_HOLD
BRANCH = BRANCH_REACT + PUSHUP_SECONDS      # identical for YES / NO / timeout (2.80 s)
JUDGMENT = .24
STAMP_DROP = .30
IMPACT_RECOVERY = .70
WRONG_ANSWER_MAX = QUESTION + ANSWER_WINDOW + BRANCH + JUDGMENT + STAMP_DROP + IMPACT_RECOVERY
# Balance 2026-12-02: 16 -> 28.  Every other ultimate does 32-36; this one stays a little lower
# because it cannot be walked out of or guarded, only parried.
STAMP_PROFILE = AttackProfile(28, 0, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=160, launch_speed=240,
                              gauge_gain=0, impact='special', cinematic='final')
CAPTIONS = {'yes': 'WEAK!', 'no': 'THEN DO 100 PUSH-UPS!', 'timeout': 'ANSWER ME!'}
CPU_SELECT_AT, CPU_CONFIRM_AT = .7, 1.25    # seconds into the answer window


def commandable(target):
    """A target inside its own protected cast (another ultimate) cannot be commanded."""
    return bool(getattr(target, 'alive', True) and not getattr(target, 'protected_casting', False))


def pushup_frame(t):
    """Push-up frame index (0 kneel, 1 top, 2 mid, 3 bottom) at t seconds after the get-down starts."""
    if t < PUSHUP_GET_DOWN:
        return 0
    t -= PUSHUP_GET_DOWN
    loop = PUSHUP_STEP * len(PUSHUP_LOOP)
    if t < loop * PUSHUP_REPS:
        return PUSHUP_LOOP[min(len(PUSHUP_LOOP) - 1, int((t % loop) / PUSHUP_STEP))]
    return 3


class _Command:
    """Shared cast bookkeeping and the hold contract."""
    kind = ''

    def __init__(self, caster, owner, cast_id):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id
        self.expired = False
        self.hit_id = (owner, self.kind, cast_id)
        self.token = (self.kind, owner, cast_id)
        self.target = None
        self.held = False
        self.damage_events = 0
        self.fired = set()

    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == self.kind and c.attack_id == self.cast_id)

    @property
    def time(self):
        return self.caster.ability_age if self.source_active() else 1e9

    def sound(self, arena, name):
        if name not in self.fired:
            self.fired.add(name)
            arena.sounds.append(name)

    # ---- hold --------------------------------------------------------------------------------
    def engage(self, target):
        """Hold the target: its current move / unprotected cast stops, it stands at attention."""
        self.target = target
        if not hasattr(target, 'command_hold'):
            return                                  # not a ProfessorFighter: nothing to hold
        self.held = True
        target.command_hold = self
        target.combo_lock = self.token
        if getattr(target, 'ability', ''):
            target.cancel_ability()
        target.attack = ''; target.moving = 0; target.blocking = False; target.crouching = False
        target.carry = None; target.juggle_token = None; target.knock_vx = 0.0; target.guard_stun = 0
        if target.reaction in ('down', 'getup'):
            target.y = FLOOR                         # snapped up to attention by the command
        if target.reaction in ('fall', 'down', 'getup'):
            target.reaction = ''
        target.vy = 0.0
        self.pose(target, 'startled')

    @staticmethod
    def pose(target, name):
        """Which of the target's OWN frames is shown: 'startled' (hit reaction) or 'stand' (idle)."""
        if name == 'startled':
            target.reaction = 'hit'; target.reaction_age = 0.0; target.reaction_duration = .3
            target.stun = .3
        else:
            target.reaction = ''; target.reaction_age = 0.0; target.stun = 0.0

    def holding(self, target):
        return self.held and target is self.target and self.source_active() and target.alive

    def hold(self, f, dt):
        """Called by ProfessorFighter.update instead of the fighter's own update (True = held)."""
        if not self.holding(f):
            self.release(f)
            return False
        f.attack = ''; f.moving = 0; f.blocking = False; f.crouching = False
        f.invulnerable = max(0.0, f.invulnerable - dt)
        if not f.reaction:
            f.anim_time += dt
        self.hold_position(f, dt)
        return True

    def hold_position(self, f, dt):
        f.vy = 0.0

    def release(self, f=None):
        f = f or self.target
        self.held = False
        if f is None:
            return
        if getattr(f, 'command_hold', None) is self:
            f.command_hold = None
        if getattr(f, 'combo_lock', None) == self.token:
            f.combo_lock = None
        if f.reaction == 'hit':                     # a short, ordinary recovery
            f.reaction_duration = min(f.reaction_duration, f.reaction_age + .12)
            f.stun = min(f.stun, .12)

    def strike(self, arena, profile, x, direction, tag):
        """The single scripted strike on the held target (guard never re-checked)."""
        target = self.target
        if self.held and target.reaction == '':
            self.pose(target, 'startled')           # follow-ups need an ongoing reaction
        result = arena.combo_strike(self.owner, target, profile, x, direction, self.hit_id + (tag,),
                                    follow_up=self.token if self.held else None)
        if result is not None:
            self.damage_events += 1
        self.release(target)
        return result


class AttentionCommand(_Command):
    """ATTENTION!: whistle; resisted -> nothing else; confirmed -> visible flight + one kick."""
    kind = 'attention'

    def __init__(self, caster, owner, cast_id):
        super().__init__(caster, owner, cast_id)
        self.outcome = None                         # 'blocked' or 'confirmed' (decided once)
        self.start_x = caster.x
        self.direction = caster.ability_direction
        self.travel_time = TRAVEL_MIN
        self.hit_at = None                          # cast time of the kick contact
        self.result = None                          # combo_strike result of the kick
        self.land_from = None                       # (x, y) where the landing starts

    @property
    def takeoff_at(self):
        return ATTENTION_TIMES['blow_end']

    @property
    def travel_at(self):
        return self.takeoff_at + TAKEOFF

    def decide(self, arena):
        """Read the opponent's defence once (pre-update snapshot of this very step)."""
        target = arena.fighters[1 - self.owner]
        self.target = target
        snapshot = getattr(arena, 'guard_snapshot', None)
        if snapshot is not None:
            defending = bool(snapshot[1 - self.owner])
        else:
            defending = bool(getattr(target, 'blocking', False) or getattr(target, 'guard_stun', 0) > 0)
        front = (target.x - self.start_x) * self.direction
        if not -ATTENTION_BEHIND <= front <= ATTENTION_RANGE:
            self.outcome = 'out_of_range'
            self.caster.end_cast_at(ATTENTION_BLOCKED_TOTAL, 0.0)
            return
        if defending or not commandable(target):
            self.outcome = 'blocked'
            self.caster.end_cast_at(ATTENTION_BLOCKED_TOTAL, 0.0)
            return
        self.outcome = 'confirmed'
        self.engage(target)

    def hold_position(self, f, dt):
        f.vy = 0.0                                  # frozen where it stood (or hung in the air)
        f.reaction_age = 0.0                        # keeps the startled pose

    def contact_x(self):
        t = self.target
        side = 1 if t.x >= self.start_x else -1
        if abs(t.x - self.start_x) < 1:
            side = self.direction
        return max(48, min(WIDTH - 48, t.x - side * CONTACT_GAP)), side

    def flight_y(self):
        return min(FLOOR - TAKEOFF_HEIGHT, self.target.y - KICK_HEIGHT)

    def update(self, arena, dt):
        t = self.time
        if t >= 1e8:
            self.expired = True
            if self.held:
                self.release()
            return
        if self.outcome is None:
            self.decide(arena)
            self.sound(arena, 'whistle_raise')
        if t >= ATTENTION_TIMES['raise']:
            self.sound(arena, 'whistle')
        if self.outcome != 'confirmed':
            return
        c = self.caster
        if self.hit_at is None:
            if t < self.takeoff_at:
                return
            cx, side = self.contact_x()
            if 'takeoff' not in self.fired:
                self.fired.add('takeoff')
                arena.sounds.append('kick_whoosh')
                c.ability_direction = side
                self.direction = side
                self.travel_time = max(TRAVEL_MIN, min(TRAVEL_MAX, abs(cx - self.start_x) / TRAVEL_SPEED))
            fy = self.flight_y()
            if t < self.travel_at:                   # takeoff: rise in place
                k = (t - self.takeoff_at) / TAKEOFF
                c.x, c.y = self.start_x, FLOOR - (FLOOR - fy) * (1 - (1 - k) ** 2)
            else:                                    # flight: always ends on the held target
                k = min(1.0, (t - self.travel_at) / self.travel_time)
                e = k * k * (3 - 2 * k) * .35 + k * .65
                c.x = self.start_x + (cx - self.start_x) * e
                c.y = fy - 14 * (4 * k * (1 - k))
                if k >= 1.0:
                    c.x, c.y = cx, fy
                    self.impact(arena, side)
            c.vy = 0.0
            return
        after = t - self.hit_at                      # landing straight after the hit
        if after < LANDING:
            k = after / LANDING
            x0, y0 = self.land_from
            c.x = max(48, min(WIDTH - 48, x0 - self.direction * 34 * k))
            c.y = y0 + (FLOOR - y0) * k * k
        else:
            c.y = FLOOR
            self.sound(arena, 'landing')
        c.vy = 0.0

    def impact(self, arena, side):
        self.hit_at = self.time
        self.land_from = (self.caster.x, self.caster.y)
        target = self.target
        x = target.x - side * BODY_W / 2
        self.result = self.strike(arena, ATTENTION_PROFILE, x, side, 'kick')
        arena.sounds.append('kick_hit')
        fx = getattr(arena, 'fx', None)
        if fx is not None:
            fx.add_shake(12, .3)
            fx.hitstop = max(fx.hitstop, .07)
            if 120 >= fx.flash:
                fx.flash, fx.flash_left, fx.flash_tier = 120, .08, 'skill'
            fx.sprite_event('attention_kick', x, target.y - 100, side, 'deokho_kim').life = .4
        self.caster.end_cast_at(self.hit_at + LANDING + RECOVERY, self.hit_at)


class WrongAnswerCommand(_Command):
    """WRONG ANSWER!: question -> defender's answer (3.0 s) -> branch -> judgment -> stamp."""
    kind = 'wrong_answer'

    def __init__(self, caster, owner, cast_id):
        super().__init__(caster, owner, cast_id)
        self.selected = None                        # highlighted 'yes' / 'no' (not an answer)
        self.answer = None                          # 'yes' / 'no' / 'timeout'
        self.answered_at = None                     # cast time the answer was registered
        self.cpu_choice = None                      # forced CPU answer (tests); None = random
        self.impact_at = None
        self.result = None
        self.stamp_x = None

    # ---- timeline (cast seconds) ----------------------------------------------------------------
    @property
    def answer_start(self):
        return QUESTION

    @property
    def deadline(self):
        return QUESTION + ANSWER_WINDOW

    @property
    def branch_start(self):
        return self.answered_at

    @property
    def judgment_at(self):
        return None if self.answered_at is None else self.answered_at + BRANCH

    @property
    def stamp_at(self):
        return None if self.answered_at is None else self.judgment_at + JUDGMENT

    @property
    def landing_at(self):
        return None if self.answered_at is None else self.stamp_at + STAMP_DROP

    def phase(self, t=None):
        t = self.time if t is None else t
        if t + 1e-9 < self.answer_start:
            return 'question'
        if self.answered_at is None:
            return 'answer'
        if t < self.judgment_at:
            return 'branch'
        if t < self.stamp_at:
            return 'judgment'
        if self.impact_at is None:
            return 'stamp'
        return 'recovery'

    @property
    def interactive(self):
        return self.answered_at is None and self.answer_start <= self.time + 1e-9 < self.deadline

    @property
    def remaining(self):
        return max(0.0, min(ANSWER_WINDOW, self.deadline - self.time))

    @property
    def pushing_up(self):
        """NO branch: the target is in the push-up animation (from the get-down to the stamp)."""
        if self.answer != 'no' or self.impact_at is not None or self.answered_at is None:
            return False
        return self.time >= self.answered_at + BRANCH_REACT

    def pushup_time(self):
        return self.time - self.answered_at - BRANCH_REACT

    # ---- gameplay ------------------------------------------------------------------------------
    def setup(self, arena):
        target = arena.fighters[1 - self.owner]
        self.target = target
        self.engage(target)
        self.sound(arena, 'question')

    def hold_position(self, f, dt):
        if f.y < FLOOR:                              # an airborne target drops to the floor
            f.y = min(FLOOR, f.y + 900 * dt)
        f.vy = 0.0
        phase = self.phase()
        if phase == 'question':
            f.reaction_age = 0.0
        elif phase == 'answer':
            if f.reaction:
                self.pose(f, 'stand')
        elif phase == 'branch':
            stand = self.answer == 'timeout'         # hesitating, confused (upright, '?' marks)
            if stand and f.reaction:
                self.pose(f, 'stand')
            elif not stand and not f.reaction:
                self.pose(f, 'startled')             # YES: fear / embarrassment
            if f.reaction:
                f.reaction_age = 0.0
        else:
            if not f.reaction:
                self.pose(f, 'startled')
            f.reaction_age = 0.0

    def register(self, answer, at):
        if self.answered_at is not None:
            return
        self.answer, self.answered_at = answer, at
        self.caster.end_cast_at(at + BRANCH + JUDGMENT + STAMP_DROP + IMPACT_RECOVERY,
                                at + BRANCH + JUDGMENT + STAMP_DROP + .3)

    def read_answer(self, arena):
        """Only the DEFENDER's controls are read (the caster cannot answer for them)."""
        controls = getattr(arena, 'command_controls', None)
        control = controls[1 - self.owner] if controls else None
        if control is None:
            return
        left, right = bool(control.mask & LEFT), bool(control.mask & RIGHT)
        if left != right:
            choice = 'yes' if left else 'no'
            if choice != self.selected:
                self.selected = choice
                arena.sounds.append('answer_select')
        if control.punch and self.selected is not None:     # a highlight alone is not an answer
            self.register(self.selected, self.time)
            arena.sounds.append('answer_confirm')

    def cpu_controls(self, arena):
        """The computer defender answers through the very same controls a human would use."""
        if not self.interactive:
            return ActionControls()
        choice = self.cpu_choice
        if choice is None:
            choice = random.Random(self.cast_id * 7919 + self.owner * 31 + 7).choice(('yes', 'no', 'timeout'))
            self.cpu_choice = choice
        if choice == 'timeout':
            return ActionControls()
        age = self.time - self.answer_start
        if age < CPU_SELECT_AT:
            return ActionControls()
        mask = LEFT if choice == 'yes' else RIGHT
        return ActionControls(mask, punch=age >= CPU_CONFIRM_AT)

    def update(self, arena, dt):
        t = self.time
        if t >= 1e8:
            self.expired = True
            if self.held:
                self.release()
            return
        if self.target is None:
            self.setup(arena)
        if self.answered_at is None:
            if self.answer_start <= t + 1e-9 < self.deadline:
                self.read_answer(arena)
            elif t + 1e-9 >= self.deadline:
                self.register('timeout', self.deadline)      # exactly 3.0 s after it opened
                self.selected = None
            if self.answered_at is not None:
                self.sound(arena, 'shout')
            return
        if self.pushing_up:                          # one grunt at the bottom of each push-up
            pt = self.pushup_time()
            for i in range(PUSHUP_REPS):
                key = ('pushup', i)
                if key not in self.fired and pt >= PUSHUP_GET_DOWN + (i * len(PUSHUP_LOOP) + 2) * PUSHUP_STEP:
                    self.fired.add(key)
                    arena.sounds.append('pushup')
        if t >= self.judgment_at:
            self.sound(arena, 'deokho_wrong')
        if t >= self.stamp_at:
            self.sound(arena, 'stamp_drop')
        if self.impact_at is None and t + 1e-9 >= self.landing_at:
            self.impact(arena)

    def impact(self, arena):
        self.impact_at = self.time
        target = self.target
        self.stamp_x = target.x
        direction = 1 if target.x >= self.caster.x else -1
        self.result = self.strike(arena, STAMP_PROFILE, target.x, direction, 'stamp')
        arena.sounds.append('stamp_slam')
        fx = getattr(arena, 'fx', None)
        if fx is not None:
            fx.add_shake(20, .5)
            fx.hitstop = max(fx.hitstop, .12)
            if 230 >= fx.flash:
                fx.flash, fx.flash_left, fx.flash_tier = 230, .1, 'special'
            fx.sprite_event('stamp_impact', target.x, FLOOR, direction, 'deokho_kim').life = IMPACT_RECOVERY
            for i in range(16):
                fx.add_debris(target.x + (i - 8) * 12, FLOOR - 6, (i - 8) * 60, -220 - 35 * (i % 4),
                              (210, 20, 30) if i % 2 else (245, 235, 225), 4, life=.8)
