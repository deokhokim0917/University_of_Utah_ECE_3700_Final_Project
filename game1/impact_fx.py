"""Presentation-only hit feedback requested by *confirmed* collisions.

This module has no pygame dependency and never touches HP, hitboxes, reactions,
cooldowns or ability timers.  `AbilityArena` asks it for an impact only after the
shared protection/guard gate (`apply_impact`) accepted a hit, so a rejected,
duplicate or invulnerable contact can never create an effect.

Visual hierarchy (enforced by tests):  BLOCK < NORMAL < SKILL < SPECIAL.

Hit-stop is only *requested* here (``hitstop`` seconds).  The application loop in
``game1/app.py`` honours it by skipping whole fixed simulation steps, so every
combat timer stays consistent; nothing in this module advances combat time.
"""
from dataclasses import dataclass, field
import math
import random
from .combat_rules import Reaction

BLOCK, NORMAL, SKILL, SPECIAL = 'block', 'normal', 'skill', 'special'
TIER_ORDER = (BLOCK, NORMAL, SKILL, SPECIAL)
MAX_SHAKE = 12.0          # px; "strong but controlled"
MAX_HITSTOP = .12         # s; never longer than this, even for overlapping hits
MAX_BURSTS = 24           # bounded memory / draw cost


@dataclass
class SpecialContact:
    """Confirmed special contact, including a short character-themed residue."""
    x: float
    y: float
    character_id: str
    damage: int
    final: bool = False
    direction: int = 1
    age: float = 0.0
    life: float = .72

    @property
    def expired(self):
        return self.age >= self.life


@dataclass(frozen=True)
class ImpactStyle:
    life: float            # seconds a burst is visible
    radius: float          # final shock-ring radius (px)
    sparks: int            # bright radial spark streaks
    particles: int         # energy particles that fly out and fall
    particle_speed: float  # px/s
    core: float            # radius of the white-hot core flash
    shake: float           # screen shake amplitude (px)
    shake_time: float      # seconds
    hitstop: float         # seconds of frozen simulation
    screen_flash: int      # alpha of the brief playfield flash (0..255)
    landing_dust: int      # dust puffs when the knocked target lands


STYLES = {
    BLOCK:   ImpactStyle(.18, 24, 5, 0, 0, 9, 0, 0, 0, 0, 0),
    NORMAL:  ImpactStyle(.22, 30, 7, 5, 170, 15, 0, 0, 0, 0, 0),
    SKILL:   ImpactStyle(.42, 76, 12, 16, 330, 32, 6, .20, .055, 44, 10),
    SPECIAL: ImpactStyle(.62, 128, 18, 30, 470, 54, 11, .32, .09, 96, 18),
}


def impact_tier(kind, profile=None, blocked=False, clone=False):
    """Map an attack to an effect tier without duplicating any rendering logic.

    A profile may request a tier explicitly with ``AttackProfile.impact``; when it
    is empty, knockdown profiles are skills and everything else is a normal hit.
    Reduced-damage clone echoes are drawn one tier lower than the original.
    """
    if blocked:
        return BLOCK
    requested = getattr(profile, 'impact', '') if profile is not None else ''
    if requested:
        tier = requested
    elif kind == 'special':
        tier = SPECIAL
    elif profile is not None and profile.reaction == Reaction.KNOCKDOWN:
        tier = SKILL
    else:
        tier = NORMAL
    if clone:
        tier = {SPECIAL: SKILL, SKILL: NORMAL}.get(tier, tier)
    return tier


@dataclass
class ImpactBurst:
    x: float
    y: float
    tier: str
    direction: int = 1
    source: str = ''
    character_id: str = ''
    seed: int = 0
    age: float = 0.0
    particles: list = field(default_factory=list)

    def __post_init__(self):
        style = STYLES[self.tier]
        rng = random.Random(self.seed * 7919 + 17)
        # Sparks/particles are precomputed once; drawing is a pure function of age.
        self.particles = []
        for i in range(style.particles):
            # Bias the spray backwards along the hit direction (away from the attacker).
            spread = rng.uniform(-1.25, 1.25)
            angle = (0 if self.direction > 0 else math.pi) + spread - .35
            speed = style.particle_speed * rng.uniform(.45, 1.0)
            self.particles.append((angle, speed, rng.uniform(2, 4.5), rng.random()))
        self.sparks = [(i * math.tau / max(1, style.sparks) + rng.uniform(-.18, .18),
                        rng.uniform(.65, 1.0)) for i in range(style.sparks)]

    @property
    def style(self):
        return STYLES[self.tier]

    @property
    def progress(self):
        return min(1.0, self.age / self.style.life)

    @property
    def expired(self):
        return self.age >= self.style.life


@dataclass
class SpriteEvent:
    """A character-drawn effect (sprite sheet animation) anchored in the world."""
    kind: str
    x: float
    y: float
    direction: int = 1
    character_id: str = ''
    enhanced: bool = False
    age: float = 0.0
    life: float = .4

    @property
    def progress(self):
        return min(1.0, self.age / self.life)

    @property
    def expired(self):
        return self.age >= self.life


SPRITE_EVENT_LIFE = {'launch': .34, 'spike': .38, 'wall': .55, 'slam': .6, 'transform': .55,
                     'muzzle': .16, 'sparks': .3, 'dust': .5}
MAX_DEBRIS = 72
DEBRIS_GRAVITY = 1500.0


@dataclass
class Debris:
    """Presentation-only scenery chip: never touches HP, collision or stage geometry."""
    x: float
    y: float
    vx: float
    vy: float
    color: tuple
    size: int = 4
    floor: float = 0.0
    spin: float = 0.0
    age: float = 0.0
    life: float = 1.6
    resting: bool = False

    @property
    def expired(self):
        return self.age >= self.life


@dataclass
class GroundDust:
    x: float
    y: float
    tier: str
    seed: int = 0
    age: float = 0.0
    life: float = .55

    @property
    def expired(self):
        return self.age >= self.life


class ImpactFeedback:
    """Owned by one arena; cleared with its round/abilities."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.special_contacts = []
        self.bursts = []
        self.dust = []
        self.shake = 0.0
        self.shake_time = 0.0
        self.shake_left = 0.0
        self.hitstop = 0.0
        self.flash = 0
        self.flash_left = 0.0
        self.flash_tier = ''
        self.landing = {}
        self.sprite_events = []
        self.debris = []
        self.clock = 0.0
        self.serial = 0

    # ---- requests -------------------------------------------------------
    def special_contact(self, x, y, character_id, damage, final=False, direction=1):
        event = SpecialContact(x, y, character_id, damage, final, direction,
                               life=1.05 if final else .62)
        self.special_contacts.append(event)
        del self.special_contacts[:-MAX_BURSTS]
        if final:
            self.add_shake(MAX_SHAKE, .38)
            self.hitstop = max(self.hitstop, MAX_HITSTOP)
            self.flash = max(self.flash, 112)
            self.flash_left, self.flash_tier = .09, SPECIAL
        return event

    def impact(self, x, y, tier, direction=1, source='', character_id='', target=None):
        style = STYLES[tier]
        self.serial += 1
        self.bursts.append(ImpactBurst(x, y, tier, 1 if direction >= 0 else -1, source,
                                       character_id, self.serial))
        if len(self.bursts) > MAX_BURSTS:
            del self.bursts[:len(self.bursts) - MAX_BURSTS]
        if style.shake:
            self.add_shake(style.shake, style.shake_time)
        if style.hitstop:
            # Overlapping hits never stack into a longer freeze.
            self.hitstop = min(MAX_HITSTOP, max(self.hitstop, style.hitstop))
        if style.screen_flash >= self.flash:
            self.flash, self.flash_left, self.flash_tier = style.screen_flash, .09, tier
        if target is not None and style.landing_dust:
            self.landing[target] = tier
        return self.bursts[-1]

    def add_shake(self, amplitude, seconds):
        current = self.current_shake
        if amplitude >= current:
            self.shake = min(MAX_SHAKE, amplitude)
            self.shake_time = self.shake_left = seconds

    def landed(self, target, x, y):
        """Called when a knocked-back target touches the floor (fall -> down)."""
        tier = self.landing.pop(target, None)
        if not tier:
            return None
        self.serial += 1
        self.dust.append(GroundDust(x, y, tier, self.serial, life=.5 if tier == SKILL else .7))
        self.add_shake(STYLES[tier].shake * .55, .14)
        return tier

    def sprite_event(self, kind, x, y, direction=1, character_id='', enhanced=False):
        """Visual only: the owning character's visual class draws it from its effect sheet."""
        event = SpriteEvent(kind, x, y, 1 if direction >= 0 else -1, character_id, enhanced,
                            life=SPRITE_EVENT_LIFE.get(kind, .4) * (1.15 if enhanced else 1))
        self.sprite_events.append(event)
        if len(self.sprite_events) > MAX_BURSTS:
            del self.sprite_events[:len(self.sprite_events) - MAX_BURSTS]
        return event

    def add_debris(self, x, y, vx, vy, color, size=4, floor=None, life=1.6):
        if len(self.debris) >= MAX_DEBRIS:
            self.debris.pop(0)                      # bounded count
        from common.settings import FLOOR
        self.serial += 1
        self.debris.append(Debris(x, y, vx, vy, tuple(color[:3]), size,
                                  FLOOR + (self.serial * 13) % 40 if floor is None else floor,
                                  (self.serial % 7 - 3) * 2.0, life=life))

    def burst_only(self, x, y, tier, direction=1, source='', character_id=''):
        """A visual burst with no shake, flash or hit-stop (e.g. clone materialising)."""
        self.serial += 1
        self.bursts.append(ImpactBurst(x, y, tier, direction, source, character_id, self.serial))
        if len(self.bursts) > MAX_BURSTS:
            del self.bursts[:len(self.bursts) - MAX_BURSTS]

    # ---- time -----------------------------------------------------------
    @property
    def current_shake(self):
        if self.shake_left <= 0 or self.shake_time <= 0:
            return 0.0
        return self.shake * (self.shake_left / self.shake_time)

    def shake_offset(self):
        amp = self.current_shake
        if amp < .5:
            return (0, 0)
        return (round(amp * math.sin(self.clock * 97.0)), round(amp * .55 * math.cos(self.clock * 71.0)))

    @property
    def flash_alpha(self):
        return int(self.flash * max(0.0, self.flash_left / .09)) if self.flash_left > 0 else 0

    def advance(self, dt):
        self.clock += dt
        for event in self.special_contacts:
            event.age += dt
        self.special_contacts = [e for e in self.special_contacts if not e.expired]
        for burst in self.bursts:
            burst.age += dt
        self.bursts = [b for b in self.bursts if not b.expired]
        for d in self.debris:
            d.age += dt
            if not d.resting:
                d.vy += DEBRIS_GRAVITY * dt
                d.x += d.vx * dt
                d.y += d.vy * dt
                d.vx *= max(0.0, 1 - 1.2 * dt)
                if d.y >= d.floor:
                    d.y = d.floor
                    if abs(d.vy) < 160:
                        d.resting, d.vx, d.vy = True, 0.0, 0.0     # settle, then fade
                    else:
                        d.vy *= -.35
                        d.vx *= .6
        self.debris = [d for d in self.debris if not d.expired]
        for event in self.sprite_events:
            event.age += dt
        self.sprite_events = [e for e in self.sprite_events if not e.expired]
        for dust in self.dust:
            dust.age += dt
        self.dust = [d for d in self.dust if not d.expired]
        self.shake_left = max(0.0, self.shake_left - dt)
        if self.shake_left <= 0:
            self.shake = self.shake_time = 0.0
        self.flash_left = max(0.0, self.flash_left - dt)
        if self.flash_left <= 0:
            self.flash = 0
            self.flash_tier = ''
        self.hitstop = max(0.0, self.hitstop - dt)
        if self.hitstop < 1e-9:
            self.hitstop = 0.0
