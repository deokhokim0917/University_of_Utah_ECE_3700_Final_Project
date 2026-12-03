"""Game-1-only shared physics, reactions and character-configurable cast timing."""
from dataclasses import dataclass
from enum import Enum
from math import sqrt,isfinite
from common.settings import JUMP_SPEED

class CombatState(str,Enum):
    IDLE='idle'
    WALKING='walking'
    JUMPING='jumping'
    ATTACKING='attacking'
    HIT_REACTION='hit'
    KNOCKBACK='fall'
    KNOCKDOWN='down'
    RECOVERY='getup'
    CASTING='casting'
    PROTECTED_CASTING='protected_casting'
    SPECIAL_EXECUTION='special_execution'
    DEFEATED='defeated'

class Reaction(str,Enum):
    NONE='none'
    HIT='hit'
    KNOCKBACK='knockback'
    KNOCKDOWN='knockdown'

@dataclass(frozen=True)
class MovementConfig:
    jump_height_multiplier: float = 1.125

    @property
    def jump_speed(self):
        # Height = v^2 / (2g); increasing speed 12.5% would overshoot the request.
        return JUMP_SPEED*sqrt(self.jump_height_multiplier)

MOVEMENT=MovementConfig()
STANDING_HEIGHT=162
KNOCKDOWN_FLOOR_SECONDS=.45
GET_UP_SECONDS=.30
WAKE_INVULNERABLE_SECONDS=.22
TAKEN_HIT_GAUGE_GAIN=4
SPECIAL_GAUGE_MAX=100

IMPACT_TIERS=('','normal','skill','special')

@dataclass(frozen=True)
class AttackProfile:
    damage: int
    chip: int = 0
    reaction: Reaction = Reaction.HIT
    hit_seconds: float = .18
    push_speed: float = 75
    launch_speed: float = 280
    gauge_gain: int = 0
    # Presentation only: '' derives the tier from the reaction (see impact_fx.impact_tier).
    # 'normal' < 'skill' < 'special'. Never changes damage, reaction or hitboxes.
    impact: str = ''
    # Cosmetic special contact role; never used by damage, guard or physics.
    cinematic: str = ''             # '', 'hit', 'final'

    def __post_init__(self):
        if self.cinematic not in ('', 'hit', 'final'):
            raise ValueError('Unknown cinematic contact role')
        if self.impact not in IMPACT_TIERS:
            raise ValueError(f'Impact tier must be one of {IMPACT_TIERS}')
        if any(not isinstance(v,int) or v<0 or v==1 for v in (self.damage,self.chip)):
            raise ValueError('Damage must be zero or an integer >=2 supported by legacy hardware batching')
        if not isfinite(self.hit_seconds) or self.hit_seconds<=0:
            raise ValueError('Hit duration must be finite and positive')
        if any(not isfinite(v) or v<0 for v in (self.push_speed,self.launch_speed)):
            raise ValueError('Reaction speeds must be finite and nonnegative')
        Reaction(self.reaction)

NORMAL_PROFILES={
    'punch':AttackProfile(8,2,hit_seconds=.17,push_speed=70,gauge_gain=10),
    'kick':AttackProfile(12,3,hit_seconds=.21,push_speed=90,gauge_gain=14),
}
@dataclass(frozen=True)
class NormalAttackSpec:
    startup: float
    active: float
    recovery: float
    reach: float
    profile: AttackProfile
    frames: tuple

    def __post_init__(self):
        if any(not isfinite(v) or v<0 for v in (self.startup,self.active,self.recovery,self.reach)) or self.active<=0:
            raise ValueError('Normal attack timing and reach must be finite and valid')
        if len(self.frames)!=3:raise ValueError('Provide startup, active and recovery frames')

    @property
    def duration(self):return self.startup+self.active+self.recovery

NORMAL_ATTACKS={
    'punch':NormalAttackSpec(.09,.10,.22,80,NORMAL_PROFILES['punch'],(12,13,14)),
    'kick':NormalAttackSpec(.16,.12,.30,110,NORMAL_PROFILES['kick'],(15,16,17)),
}

SKILL_PROFILE=AttackProfile(20,4,Reaction.KNOCKDOWN,push_speed=350,gauge_gain=20)
SPECIAL_PROFILE=AttackProfile(32,8,Reaction.KNOCKDOWN,push_speed=420,impact='special')
DEFAULT_PROFILES={**NORMAL_PROFILES,'skill':SKILL_PROFILE,'code':SKILL_PROFILE,'special':SPECIAL_PROFILE}

@dataclass(frozen=True)
class AbilitySpec:
    name: str
    duration: float
    category: str = 'skill'
    cooldown: float = 0
    gauge_cost: int = 0
    protected_until: float = 0
    execution_start: float = 0
    # Events fire exactly once when their threshold is crossed, including time zero.
    events: tuple = ()
    anchor_body: bool = False

    def __post_init__(self):
        if any(not isfinite(v) for v in (self.duration,self.protected_until,self.execution_start,self.cooldown)):
            raise ValueError('Ability timing must be finite')
        if self.duration<=0 or not 0<=self.protected_until<=self.duration:
            raise ValueError('Protection must fit within a finite positive cast duration')
        if not 0<=self.execution_start<=self.duration or self.cooldown<0 or self.gauge_cost<0:
            raise ValueError('Invalid ability timing/cost')
        if any(not isfinite(time) or not 0<=time<=self.duration for time,_ in self.events):
            raise ValueError('Every event must occur during the cast')

@dataclass(frozen=True)
class DamageEvent:
    """Internal HP amounts for extensible attacks; never a new UART packet format."""
    hp1: int = 0
    hp2: int = 0

    def __iter__(self):
        return iter((self.hp1,self.hp2))
