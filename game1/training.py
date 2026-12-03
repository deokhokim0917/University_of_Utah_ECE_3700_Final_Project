"""Training Mode simulation: an anchored straw dummy inside the shared combat arena.

The dummy is a ``ProfessorFighter`` so every existing collision path (melee,
projectiles, laser, clone echoes, generic ``strike``) reaches it through the very same
``apply_impact``/``receive_hit`` gate.  It overrides only what makes it a practice
target: it never moves, never attacks, never blocks, is never knocked down and never
loses HP.  Damage events produced against it are measured for the HUD and then
discarded -- Training Mode never talks to the match authority, so it can never award
a round, a victory or a defeat, and no HITS packet is ever queued for the FPGA.
"""
from dataclasses import dataclass
import math
from common import settings as S
from common.input_manager import Controls
from common.protocol import Snapshot
from .actions import ActionControls
from .combat import AbilityArena, DAMAGE
from .combat_rules import DEFAULT_PROFILES, CombatState, DamageEvent, Reaction
from .impact_fx import impact_tier, NORMAL, SKILL, SPECIAL, BLOCK
from .professor import ProfessorFighter
from .health import MAX_HP

DUMMY_X = S.WIDTH * 2 / 3          # ~2/3 of the screen from the left
PLAYER_X = 360
COMBO_WINDOW = 1.0                 # seconds between hits that keep a combo alive
PAUSE_HOLD_SECONDS = .6            # hardware: hold BLOCK + UP to open the training menu
# Local-only snapshot: an untimed, permanent FIGHT state with full HP. Never sent anywhere.
TRAINING_SNAPSHOT = Snapshot(round_id=1, state=S.FIGHT, seconds=0, hp1=MAX_HP, hp2=MAX_HP, linked=True)

# Reaction animation per tier: (max lean in degrees, duration, wobble frequency)
SWAY = {BLOCK: (2.5, .25, 22.0), NORMAL: (5.5, .38, 20.0), SKILL: (15.0, .70, 11.0), SPECIAL: (22.0, .95, 9.0)}


class TrainingDummy(ProfessorFighter):
    character_id = 'training_dummy'
    skill_spec = None
    special_spec = None
    skill_label = 'DUMMY'

    def __init__(self, x=DUMMY_X, facing=-1):
        super().__init__(x, facing)
        self.anchor_x = x
        self.sway_tier = ''
        self.sway_age = 99.0
        self.sway_dir = 1
        self.hits_taken = 0
        self.last_tier = ''
        self.hop_age = 99.0          # visual spring for launch-type hits (stays anchored)

    # --- a practice target, not a combatant --------------------------------
    @property
    def hittable(self):
        return self.alive          # always available for further practice

    @property
    def body_anchored(self):
        return True                # body contact pushes the player, never the dummy

    @property
    def can_act(self):
        return False

    @property
    def active(self):
        return False               # it never has an attack window

    @property
    def state(self):
        return CombatState.HIT_REACTION if self.reacting else CombatState.IDLE

    @property
    def reacting(self):
        return bool(self.sway_tier) and self.sway_age < SWAY[self.sway_tier][1]

    @property
    def hop(self):
        """Vertical stretch 0..1 of the straw body after a launch hit; purely visual."""
        t = self.hop_age
        return math.sin(math.pi * t / .45) * (1 - t / .45) if t < .45 else 0.0

    @property
    def sway_angle(self):
        """Lean in degrees (positive = pushed in the hit direction); purely visual."""
        if not self.reacting:
            return 0.0
        peak, duration, freq = SWAY[self.sway_tier]
        t = self.sway_age
        envelope = math.exp(-4.2 * t / duration) * (1 - t / duration)
        attack = min(1.0, t / .045)           # snap back quickly, then a damped wobble
        return self.sway_dir * peak * attack * envelope * math.cos(freq * max(0.0, t - .045))

    def receive_hit(self, direction, kind='punch', blocked=False, clone=False, profile=None, follow_up=None):
        profile = profile or DEFAULT_PROFILES.get(kind, DEFAULT_PROFILES['punch'])
        if profile.reaction == Reaction.KNOCKDOWN and profile.launch_speed >= 700:
            self.hop_age = 0.0       # an upward launch: the dummy springs up and settles
        tier = impact_tier(kind, profile, False, clone)
        self.sway_tier = tier
        self.sway_age = 0.0
        self.sway_dir = 1 if direction >= 0 else -1
        self.hits_taken += 1
        self.last_tier = tier
        return True                # accepted: same contact/damage bookkeeping as a fighter

    def update(self, dt, control, opponent):
        self.anim_time += dt
        self.sway_age += dt
        self.hop_age += dt
        # Anchored: the dummy can never drift, jump, attack, block or cast.
        self.x, self.y, self.vy = self.anchor_x, S.FLOOR, 0
        self.attack = ''; self.moving = 0; self.blocking = False; self.stun = 0
        self.reaction = ''; self.guard_stun = 0
        self.facing = 1 if opponent.x >= self.x else -1
        self.spawn_requests.clear()

    def clear_round_effects(self):
        super().clear_round_effects()
        self.sway_tier = ''; self.sway_age = 99.0


@dataclass
class TrainingStats:
    last_damage: int = 0
    last_tier: str = ''
    combo: int = 0
    best_combo: int = 0
    total: int = 0
    hits: int = 0
    since_hit: float = 99.0
    combo_damage: int = 0

    def record(self, amount, count, tier):
        if self.since_hit > COMBO_WINDOW:
            self.combo = 0
            self.combo_damage = 0
        self.combo += count
        self.combo_damage += amount
        self.best_combo = max(self.best_combo, self.combo)
        self.last_damage = amount
        self.last_tier = tier
        self.total += amount
        self.hits += count
        self.since_hit = 0.0

    def advance(self, dt):
        self.since_hit += dt

    @property
    def combo_live(self):
        return self.combo >= 2 and self.since_hit <= COMBO_WINDOW


def damage_to_target(hits, extra_hits, target_index=1):
    """Sum the HP the shared combat code *would* have removed from the dummy."""
    amount = DAMAGE[hits[target_index]] if hits[target_index] else 0
    for event in extra_hits:
        if isinstance(event, DamageEvent):
            amount += tuple(event)[target_index]
        else:
            amount += DAMAGE[event[target_index]] if event[target_index] else 0
    return amount


class TrainingArena(AbilityArena):
    """The existing ability arena with the selected professor versus the dummy."""

    def __init__(self, character):
        self.character = character
        self.characters = (character,)
        super().__init__()
        self.round_id = TRAINING_SNAPSHOT.round_id   # no surprise reset on the first step

    def reset(self):
        super().reset()
        self.fighters = [self.character.factory(PLAYER_X, 1), TrainingDummy()]
        self.effects = []
        self.stats = TrainingStats()
        self.entrance_done = True         # no round-start entrance in Training Mode

    @property
    def dummy(self):
        return self.fighters[1]

    def step(self, dt, controls, snapshot=TRAINING_SNAPSHOT):
        dummy = self.fighters[1]
        before = dummy.hits_taken
        # The dummy never receives input; it cannot attack or move independently.
        hits = super().step(dt, [controls[0], ActionControls()], snapshot)
        self.stats.advance(dt)
        taken = dummy.hits_taken - before
        if taken:
            self.stats.record(damage_to_target(hits, self.extra_hits), taken, dummy.last_tier)
        return hits


class HoldChord:
    """Hardware-friendly menu request: hold BLOCK + UP (a no-op in combat) briefly."""

    def __init__(self, bits=S.BLOCK | S.UP, seconds=PAUSE_HOLD_SECONDS):
        self.bits = bits
        self.seconds = seconds
        self.held = 0.0
        self.armed = True

    def reset(self):
        self.held = 0.0
        self.armed = False          # must be released before it can fire again

    @property
    def progress(self):
        return min(1.0, self.held / self.seconds) if self.armed else 0.0

    def update(self, mask, dt):
        if mask & self.bits == self.bits:
            self.held += dt
            if self.armed and self.held >= self.seconds:
                self.armed = False
                return True
        else:
            self.held = 0.0
            self.armed = True
        return False


class MaskEdges:
    """FPGA rising edges from the held bitmap while the board is idle (READY).

    The board only reports tap counters during its own FIGHT state; Training Mode
    never starts a board match, so edges are derived from the unchanged bitmap here.
    """

    def __init__(self):
        self.previous = 0

    def reset(self, mask=0):
        self.previous = mask

    def apply(self, control):
        rising = control.mask & ~self.previous
        self.previous = control.mask
        return Controls(control.mask, control.jump or bool(rising & S.UP),
                        control.punch or bool(rising & S.PUNCH), control.kick or bool(rising & S.KICK))
