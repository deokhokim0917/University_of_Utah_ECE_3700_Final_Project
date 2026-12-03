"""Junho (V2) - close-range fighter with an enormous translucent water bottle.

Gameplay only.  Rendering: junho_pack_visuals.py with the supplied Junho V2 pack in
game1/assets/junho/.  Everything is built on the shared systems every character uses:
``ProfessorFighter`` movement / guard / reactions / normal-attack data, ``AbilitySpec`` casts,
``AbilityArena.strike`` / ``combo_strike`` / ``hit_clone`` / ``add_effect`` and the shared
``carry`` hook (scripted position of a hit fighter).  Every balance value is a module constant.

Basic attack - THREE-HIT WATER BOTTLE COMBO (shared hit-confirmed combo convention)
    HORIZONTAL SWING -> OVERHEAD HEAD SMASH -> RISING UPPERCUT.  PUNCH (and KICK - Junho has no
    kick animation, so both attack buttons swing the bottle; the four-button mapping is unchanged)
    starts the horizontal swing.  The next swing needs the previous one to HIT and a press within
    COMBO_WINDOW (0.5 s); a press during a swing is buffered.  Miss / block / interruption / expiry
    / round end / KO reset it.  The uppercut launches: the shared KNOCKDOWN reaction with a real
    upward velocity (launch_speed), so the opponent rises, falls with gravity and lands into the
    shared knockdown -> get-up.  One hit event per swing (one active window per attack id).

Basic skill - MOBILE HYDRO CYCLONE (standard 5 s cooldown)
    Starts on the press.  While spinning, LEFT / RIGHT (joystick or keyboard) move Junho at
    CYCLONE_MOVE_SCALE (70 %) of his walk speed; world x comes from this code, never from the art.
    The circular hitbox (radius CYCLONE_RADIUS = 130 px since Task 17, was 92) follows him.  Five
    contacts (2 dmg, one hit id each, per-target interval 0.18 s) and a stronger final strike
    (6 dmg, knockdown + knockback): 16 total.  Task 17: ordinary punches / kicks / basic combos
    (BASIC_MELEE) still damage him but do not stop the spin; skill hits (projectiles, long-range
    and other skills) and ultimates interrupt it as before.

Defense - HYDRO GUARD
    The shared guard (DOWN / BLOCK bit) is active on the first held step and ends on release; the
    enlarged-bottle raise / hold / impact / release is presentation only.  Shared chip rules.  The
    enlarged bottle never changes the collision box.

Separate special - none.  Junho's ``special_spec`` IS the ultimate (one skill + one gauge
    ultimate is the convention for every character).  Nothing was invented.

Ultimate - HYDRO PRISON (full gauge; replaces Maximum Hydro Overdrive completely)
    Portrait cut-in (the shared PAUSE cut-in: the opponent is paused only then).  Task 17 rules:
    the capture is DECIDED ONCE, on the frame the ultimate is accepted: an opponent whose centre is
    in front of Junho within PRISON_CAPTURE_RANGE (360 px, ~6 fighter widths beyond his body),
    in ANY state (standing, crouching, guarding, jumping, falling, hitstun, knocked down, lying,
    getting up; not KO'd, not in its own protected ultimate) is captured - guaranteed.  It is
    pinned at once (pending capture: no attack, movement or escape), Junho performs ONE two-handed
    ground slam and the giant bottle expands in front of him around the opponent (136-360 px
    ahead, clamped to the arena, never over Junho); one controlled .15 s pull puts the opponent
    inside.  Water fills (darker, saturated blue), damage ticks, then the opponent is thrown out
    into the shared KNOCKDOWN (fall -> down -> get-up).  Out of range at activation: the empty
    bottle plays, no damage, no knockdown.  Junho is protected (uninterruptible) for the whole
    cast.  32 damage total on a capture.  Cancelled cleanly by KO / reset / restart / training reset.

ENTRANCE - presentation only, inside the existing countdown: Junho walks in.
"""
from common.fighter import overlaps
from common.settings import FLOOR, WIDTH, SPEED, LEFT, RIGHT
from .actions import ActionControls
from .combat_rules import (AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction,
                           KNOCKDOWN_FLOOR_SECONDS, GET_UP_SECONDS)
from .professor import ProfessorFighter, TAKEN_HIT_GAUGE_GAIN

CHARACTER_ID = 'junho'
SPEED_SCALE = 1.12               # slightly faster walk than everyone else (unchanged)

# ---- entrance (seconds into the countdown) ------------------------------------------------
ENTRANCE_SECONDS = 1.2
ENTRANCE_TIMES = {'stop': .70}
ENTRANCE_WALK = 200              # he walks in this far from behind his start position

# ---- THREE-HIT WATER BOTTLE COMBO ----------------------------------------------------------
COMBO_WINDOW = .5
COMBO = ('swing1', 'head_smash', 'uppercut')
COMBO_LABELS = {'swing1': 'HORIZONTAL SWING', 'head_smash': 'HEAD SMASH', 'uppercut': 'RISING UPPERCUT'}
# Basic-attack impact effects stay on the shared NORMAL tier (the uppercut would otherwise get
# the larger knockdown tier): the attacks must stay readable.
# Contact frame of each 6-frame pack animation (metadata contact_frame_indices); the active
# window is drawn on exactly that frame.
CONTACT_FRAME = {'swing1': 3, 'head_smash': 3, 'uppercut': 2}
UPPERCUT_LAUNCH = 760            # upward velocity px/s (apex ~137 px with the shared gravity)
JUNHO_ATTACKS = {
    **NORMAL_ATTACKS,
    'swing1': NormalAttackSpec(.09, .08, .18, 78,
                               AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8),
                               (1, 3, 5)),
    'head_smash': NormalAttackSpec(.14, .08, .20, 80,
                                   AttackProfile(8, 2, Reaction.HIT, hit_seconds=.28, push_speed=60, gauge_gain=9),
                                   (1, 3, 5)),
    'uppercut': NormalAttackSpec(.12, .08, .24, 76,
                                 AttackProfile(10, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=140,
                                               launch_speed=UPPERCUT_LAUNCH, gauge_gain=12, impact='normal'),
                                 (1, 2, 5)),
}
BOTTLE_ATTACKS = COMBO
COMBO_DAMAGE = sum(JUNHO_ATTACKS[n].profile.damage for n in COMBO)          # 24

# ---- MOBILE HYDRO CYCLONE (skill) -------------------------------------------------------------
CYCLONE_SECONDS = 1.45
CYCLONE_COOLDOWN = 5.0           # same as the other characters
CYCLONE_TIMES = {'acceleration': .08, 'spin': .16, 'final': 1.12, 'recovery': 1.30}
CYCLONE_HITS = (.22, .40, .58, .76, .94)      # spaced 0.18 s: the per-target hit interval
CYCLONE_FINAL = 1.20
CYCLONE_WINDOW = .09             # each contact retries this long (a target leaving hit-stun is caught)
CYCLONE_MOVE_SCALE = .70         # fraction of Junho's walk speed while spinning (configurable)
# Task 17 reach: his basic swing reaches 78 px beyond his body edge (138 px centre to centre);
# the spin now reaches 100 px beyond it (+28%; was 62 px, i.e. a 160 px centre-to-centre reach,
# was 122).  Hitbox only - Junho's hurtbox (body) is unchanged; the vortex art is scaled to match.
CYCLONE_RADIUS = 130             # circular area: Junho's current x +/- radius (was 92)
CYCLONE_VFX_SCALE = 1.55          # spin VFX enlarged with the reach (vortex ~210 px wide, was ~135)
# Task 17 interruption classes (game1.combat.BASIC_MELEE): ordinary punches / kicks / basic combos
# still deal their damage to a spinning Junho but do not stop the Cyclone (no hitstun, no knock-
# back).  Skill hits (projectiles such as Fatemeh's Thunder Arrow, long-range and other skills)
# and ultimates keep the existing rule: a hit cancels the spin, its hitbox and VFX end at once,
# Junho plays the normal hit reaction and the cooldown already spent stays spent.
CYCLONE_ARMOR_CLASSES = ('basic_melee',)
CYCLONE_HEIGHT = (150, 20)       # from FLOOR-150 to FLOOR-20
CYCLONE_HIT_PROFILE = AttackProfile(2, 0, Reaction.HIT, hit_seconds=.13, push_speed=30, gauge_gain=3, impact='skill')
CYCLONE_FINAL_PROFILE = AttackProfile(8, 3, Reaction.KNOCKDOWN, hit_seconds=.36, push_speed=380, launch_speed=260,
                                      gauge_gain=8, impact='skill')
CYCLONE_DAMAGE = CYCLONE_HIT_PROFILE.damage * len(CYCLONE_HITS) + CYCLONE_FINAL_PROFILE.damage      # 18

# ---- HYDRO PRISON (ultimate) -----------------------------------------------------------------
# World phase after the cut-in (pack animations): activation 0-.28 (4 frames), two_hand_slam
# .28-.50 (4 frames, floor contact .40), bottle expansion .50-.70 (4 frames, back + front),
# single capture check at .70.
PRISON_TIMES = {'slam': .28, 'contact': .40, 'expand': .50, 'capture': .70}
# After a capture (seconds after the capture check).  The whole hold + release stays under the
# project's 2.5 s continuous-reaction limit (test_training: nobody is ever held longer).
HOLD_TIMES = {'pull': .15, 'fill': 0.0, 'current': .50, 'drain': 1.25, 'release': 1.70, 'shrink': 1.70,
              'floor_water': 1.98, 'recovery': 1.98, 'end': 2.30}
TICKS = (.20, .38, .56, .74, .92, 1.10)      # underwater damage ticks (explicit, one hit id each)
# After a miss: the empty bottle holds briefly, shrinks, Junho recovers.
EMPTY_TIMES = {'hold': 0.0, 'shrink': .35, 'recovery': .63, 'end': .90}
# Task 17 capture rule: decided ONCE, at activation (the frame the ULTIMATE input is accepted).
# The opponent is captured when its body centre is in front of Junho, from overlapping him
# (-PRISON_CAPTURE_BEHIND) up to PRISON_CAPTURE_RANGE px from his centre - i.e. up to 6
# fighter widths (BODY_W = 60) beyond his own body, any height (standing, crouching, jumping,
# falling, in hitstun, knocked down, lying, getting up).  Basic attacks reach ~140 px and the
# Hydro Cyclone 125 px centre to centre; 360 px gives the ultimate a reliable mid-range lock-on
# while still keeping it well short of a full-screen attack. A confirmed target is pinned on the
# same frame, so movement, jumps and attacks cannot carry it out before the bottle closes.
PRISON_CAPTURE_RANGE = 480          # 2026-12-02: was 360 (longer ultimate reach; parry decides it now)
PRISON_CAPTURE_BEHIND = 20
PRISON_NEAR = 136                # wider bottle stays clear of Junho's body
PRISON_FAR = PRISON_CAPTURE_RANGE   # was 185: the bottle stands where the captured opponent is
CAPTURE_HALF_WIDTH = 64          # capture zone = bottle root +/- this (the bottle's interior ~ +/-60)
CAPTURE_TOP = 250                # the opponent's feet must be below FLOOR-250 (inside the bottle)
PRISON_FLOAT = 20                # captured fighter floats this high inside the water
BOTTLE_SCALE = 291.6 / 1416      # pack: Bellows-speaker height 1.8 x 162 px
BOTTLE_WIDTH_MULT = 1.35         # presentation: 35% wider, same height
BOTTLE_SCALE_X = BOTTLE_SCALE * BOTTLE_WIDTH_MULT
BOTTLE_EXTENT = ((184 - 515) * BOTTLE_SCALE_X, (1015 - 515) * BOTTLE_SCALE_X)
PRISON_MAX = PRISON_TIMES['capture'] + HOLD_TIMES['end'] + .05
CAPTURE_PROFILE = AttackProfile(4, 8, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0, launch_speed=0,
                                gauge_gain=0, impact='special', cinematic='hit')
TICK_PROFILE = AttackProfile(3, 0, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0, launch_speed=0,
                             gauge_gain=0, impact='normal', cinematic='hit')
# Task 17: a successful prison ends in the shared KNOCKDOWN (thrown out of the bottle -> lands ->
# lies .45 s -> gets up .30 s), never a standing stagger.  Same 10 damage as before.
RELEASE_PROFILE = AttackProfile(10, 0, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=300, launch_speed=380,
                                gauge_gain=0, impact='special', cinematic='final')
CPU_PRISON_RANGE = (0, PRISON_CAPTURE_RANGE - 18)   # leave a small edge buffer for CPU lock-on
PRISON_DAMAGE = CAPTURE_PROFILE.damage + TICK_PROFILE.damage * len(TICKS) + RELEASE_PROFILE.damage   # 32


def bottle_root(caster_x, direction, target_x=None):
    """Root x of the giant bottle: in front of Junho, toward the opponent, inside the arena.

    The offset follows the opponent's distance within [PRISON_NEAR, PRISON_FAR] (the pack's
    close / medium placements); the bottle is then kept inside the arena if that does not push
    it back over Junho (never over Junho beats fitting the screen).
    """
    front = PRISON_FAR if target_x is None else (target_x - caster_x) * direction
    offset = max(PRISON_NEAR, min(PRISON_FAR, front))
    x = caster_x + direction * offset
    left, right = BOTTLE_EXTENT if direction > 0 else (-BOTTLE_EXTENT[1], -BOTTLE_EXTENT[0])
    x = max(-left + 2, min(WIDTH - right - 2, x))
    if (x - caster_x) * direction < PRISON_NEAR:
        x = caster_x + direction * PRISON_NEAR
    return x


class HydroCyclone:
    """The skill's spin: a circular area that follows Junho, 5 contacts + a final strike."""

    def __init__(self, caster, owner, cast_id):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id
        self.expired = False
        self.results = {}                        # contact index (0-4, 'final') -> 'hit' / 'blocked'
        self.fired = set()

    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == 'cyclone' and c.attack_id == self.cast_id)

    @property
    def center(self):
        return self.caster.x

    def box(self):
        top, bottom = CYCLONE_HEIGHT
        return (self.center - CYCLONE_RADIUS, FLOOR - top, 2 * CYCLONE_RADIUS, top - bottom)

    def contacts(self):
        return [(at, CYCLONE_HIT_PROFILE, i) for i, at in enumerate(CYCLONE_HITS)] + \
               [(CYCLONE_FINAL, CYCLONE_FINAL_PROFILE, 'final')]

    def update(self, arena, dt):
        if self.expired:
            return
        if not self.source_active():
            self.expired = True                  # cancelled (hit while vulnerable, KO, reset)
            return
        t = self.caster.ability_age
        target = arena.fighters[1 - self.owner]
        fx = getattr(arena, 'fx', None)
        box = self.box()
        manager = arena.clone_managers.get(1 - self.owner)
        for at, profile, tag in self.contacts():
            if tag in self.results or not at <= t + 1e-9 < at + CYCLONE_WINDOW:
                continue
            if tag not in self.fired:
                self.fired.add(tag)
                arena.sounds.append('bottle_swing' if tag != 'final' else 'bottle_smash')
                if manager:                                   # destructible echoes in the spin
                    for clone in manager.living:
                        if overlaps(box, clone.body):
                            arena.hit_clone(clone, manager, (self.owner, 'cyclone', self.cast_id, tag))
            direction = 1 if target.x >= self.center else -1
            was = getattr(target, 'reaction', '')
            # Contact on Junho's side of the target: a guard facing Junho blocks from either side.
            contact = target.x - direction * 26
            if arena.strike(self.owner, box, profile, contact, direction,
                            (self.owner, 'cyclone', self.cast_id, tag)):
                hit = getattr(target, 'reaction', '') in ('hit', 'fall') and was != getattr(target, 'reaction', '')
                self.results[tag] = 'hit' if hit else 'blocked'
                if fx is not None:
                    kind = 'cyclone_final' if tag == 'final' else 'cyclone_hit'
                    event = fx.sprite_event(kind, contact, target.y - 88, direction, CHARACTER_ID)
                    event.life = .45 if tag == 'final' else .22
                    fx.add_shake(9 if tag == 'final' else 3, .2 if tag == 'final' else .08)
        if t >= CYCLONE_SECONDS - 1e-9:
            self.expired = True


def prison_capturable(caster, target, direction):
    """Task 17 activation test (deterministic, evaluated once): in front and within range."""
    if target is None or not getattr(target, 'alive', True) or getattr(target, 'defeated', False):
        return False                                   # KO / round over: never captured
    if getattr(target, 'protected_casting', False):
        return False                                   # an opponent's own protected ultimate
    front = (target.x - caster.x) * direction
    return -PRISON_CAPTURE_BEHIND <= front <= PRISON_CAPTURE_RANGE


class PrisonCarry:
    """Carry hook: holds the captured fighter inside the bottle (no movement / actions)."""

    def __init__(self, prison):
        self.prison = prison
        self.done = False
        self.start_x = None
        self.start_y = None

    def advance(self, f, dt):
        p = self.prison
        if self.done or not p.source_active() or not f.alive or p.captured_at is None:
            self.done = True
            return True
        if self.start_x is None:
            self.start_x, self.start_y = f.x, f.y
        k = min(1.0, (p.time - p.captured_at) / HOLD_TIMES['pull'])
        k = k * (2 - k)                                   # ease out: a short pull, never a teleport
        f.x = self.start_x + (p.bottle_x - self.start_x) * k
        f.y = self.start_y + (FLOOR - PRISON_FLOAT - self.start_y) * k
        f.vy = 0
        f.knock_vx = 0
        return False


class HydroPrison:
    """Activation (capture decided) -> one slam -> giant bottle in front -> capture / empty bottle.

    Task 17: whether the opponent is captured is decided when the ultimate is accepted
    (Junho.begin_ability) and never re-evaluated.  A doomed opponent is pinned at once (pending
    capture: no attacks, no movement, no escape, its current reaction frozen) until the bottle
    closes over it at PRISON_TIMES['capture'].
    """

    def __init__(self, caster, owner, cast_id):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id
        self.direction = caster.ability_direction
        self.origin = caster.x
        self.expired = False
        self.bottle_x = None                        # shown from the slam contact
        self.captured_at = None                     # cast time of a successful capture
        self.missed_at = None                       # cast time of a miss
        self.result = None                          # 'hit', 'miss'
        self.hit_id = (owner, 'prison', cast_id)
        self.token = ('prison', owner, cast_id)
        self.carry = PrisonCarry(self)
        self.fired = set()
        self.target_ref = None
        decision = getattr(caster, 'prison_decision', None) or {}
        if decision.get('cast_id') not in (None, cast_id):
            decision = {}
        self.capture_planned = bool(decision.get('capture'))
        self.planned_x = bottle_root(self.origin, self.direction, decision.get('target_x'))
        self.pending = None                         # (fighter, x, y, reaction, age) while pinned
        self.pinned_ref = None

    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == 'prison' and c.attack_id == self.cast_id)

    @property
    def time(self):
        return self.caster.ability_age if self.source_active() else 1e9

    def preview_x(self, arena=None):
        """Where the bottle will stand (fixed at activation)."""
        return self.bottle_x if self.bottle_x is not None else self.planned_x

    def capture_box(self, x=None):
        x = self.preview_x() if x is None else x
        return (x - CAPTURE_HALF_WIDTH, FLOOR - CAPTURE_TOP, 2 * CAPTURE_HALF_WIDTH, CAPTURE_TOP)

    def in_zone(self, target):
        """Task 17: the activation decision (kept for callers/tests; never re-evaluated)."""
        return self.capture_planned

    @property
    def holding(self):
        """True while a captured fighter is inside (pull -> release)."""
        if self.captured_at is None or self.time > 1e8:
            return False
        return self.time - self.captured_at < HOLD_TIMES['release']

    # ---- pending capture (activation -> bottle closes) ----------------------------------------
    @staticmethod
    def pinnable(target):
        return hasattr(target, 'combo_lock') and not getattr(target, 'body_anchored', False)

    def pin(self, target):
        """Pin the doomed opponent where it is: its attack / ability stop, it cannot act or move."""
        self.pinned_ref = target
        if not self.pinnable(target):
            return
        if not target.reaction:
            if getattr(target, 'ability', '') and not getattr(target, 'protected_casting', False):
                target.cancel_ability()
            target.attack = ''; target.moving = 0; target.blocking = False; target.guard_stun = 0
            target.reaction, target.reaction_age, target.reaction_duration = 'hit', 0.0, .3
            target.stun = max(target.stun, .3)
        target.carry = None                          # nothing else scripts it while pinned
        target.knock_vx = 0.0
        target.vy = 0.0
        target.combo_lock = self.token
        self.pending = [target, target.x, target.y, target.reaction, self.frozen_age(target)]

    @staticmethod
    def frozen_age(target):
        age = target.reaction_age
        if target.reaction == 'down':
            return min(age, KNOCKDOWN_FLOOR_SECONDS - .05)
        if target.reaction == 'getup':
            return min(age, GET_UP_SECONDS - .05)
        return age

    def hold_pending(self):
        if self.pending is None:
            return
        target, x, y, reaction, age = self.pending
        if not target.alive or getattr(target, 'defeated', False):
            self.unpin()
            return
        if target.reaction != reaction:              # e.g. landed during the pin: freeze the new state
            if not target.reaction:
                target.reaction, target.reaction_duration = 'hit', .3
            reaction, age = target.reaction, self.frozen_age(target)
            self.pending[3], self.pending[4] = reaction, age
        target.x, target.y, target.vy, target.knock_vx = x, y, 0.0, 0.0
        target.reaction_age = age
        if target.reaction == 'hit':
            target.reaction_duration = max(target.reaction_duration, age + .25)
        target.stun = max(target.stun, .25)
        target.attack = ''; target.moving = 0; target.blocking = False

    def unpin(self):
        if self.pending is None:
            return
        target = self.pending[0]
        self.pending = None
        if getattr(target, 'combo_lock', None) == self.token:
            target.combo_lock = None
            if target.reaction == 'hit':             # cancelled cast: a short, ordinary recovery
                target.reaction_duration = min(target.reaction_duration, target.reaction_age + .12)

    def update(self, arena, dt):
        t = self.time
        target = arena.fighters[1 - self.owner]
        if t >= 1e8:
            self.expired = True
            self.carry.done = True
            self.unpin()
            if self.target_ref is not None:
                self.drop_carry(self.target_ref)       # cancelled (KO / reset): nobody stays held
            return
        c = self.caster
        c.vy = 0
        fx = getattr(arena, 'fx', None)
        if 'activation' not in self.fired:
            self.fired.add('activation')
            if self.capture_planned:
                self.pin(target)
        if self.captured_at is None and self.missed_at is None:
            self.hold_pending()
        if 'contact' not in self.fired and t >= PRISON_TIMES['contact']:
            self.fired.add('contact')
            self.bottle_x = self.planned_x            # fixed at activation, revealed by the slam
            arena.sounds.append('bottle_smash')
            if fx is not None:
                fx.add_shake(14, .3)
                fx.sprite_event('prison_slam', self.origin + self.direction * 40, FLOOR, self.direction,
                                CHARACTER_ID).life = .45
        if 'expand' not in self.fired and t >= PRISON_TIMES['expand']:
            self.fired.add('expand')
            arena.sounds.append('junho_bubbles')
        if 'capture' not in self.fired and t >= PRISON_TIMES['capture']:
            self.fired.add('capture')                 # applies the activation decision once
            self.capture(arena, target, t)
        if self.captured_at is not None:
            self.hold(arena, target, t - self.captured_at)
        elif self.missed_at is not None:
            a = t - self.missed_at
            if 'shrink' not in self.fired and a >= EMPTY_TIMES['shrink']:
                self.fired.add('shrink')
                arena.sounds.append('bottle_open')

    def capture(self, arena, target, t):
        if self.bottle_x is None:
            self.bottle_x = self.planned_x
        result = None
        if self.capture_planned and target is self.pinned_ref and target.alive \
                and not getattr(target, 'defeated', False):
            contact = target.x - self.direction * 24
            if self.pinnable(target):
                result = arena.combo_strike(self.owner, target, CAPTURE_PROFILE, contact, self.direction,
                                            self.hit_id, follow_up=self.token, launch_token=self.token,
                                            carry=self.carry)
            else:                                     # anchored training dummy: the plain gates
                result = arena.combo_strike(self.owner, target, CAPTURE_PROFILE, contact, self.direction,
                                            self.hit_id, launch_token=self.token, carry=self.carry)
        self.unpin()
        if result == 'hit':
            self.result = 'hit'
            self.captured_at = t
            self.target_ref = target
            self.caster.end_cast_at(t + HOLD_TIMES['end'], None)
            arena.sounds.append('rush_start')
        else:
            self.result = 'miss'
            self.missed_at = t
            self.carry.done = True
            self.caster.end_cast_at(t + EMPTY_TIMES['end'], None)

    def hold(self, arena, target, a):
        fx = getattr(arena, 'fx', None)
        for i, at in enumerate(TICKS):
            tag = ('tick', i)
            if tag not in self.fired and a >= at:
                self.fired.add(tag)
                if self.follow(arena, target, TICK_PROFILE, tag) and fx is not None:
                    event = fx.sprite_event('prison_tick', self.bottle_x, FLOOR - 120 - (i % 3) * 22,
                                            self.direction, CHARACTER_ID)
                    event.life = .3
                    fx.add_shake(4, .1)
                arena.sounds.append('rush_hit')
        if 'release' not in self.fired and a >= HOLD_TIMES['release']:
            self.fired.add('release')
            self.carry.done = True                    # released: the shared knockdown takes over
            target.carry = None if getattr(target, 'carry', None) is self.carry else target.carry
            self.follow(arena, target, RELEASE_PROFILE, 'release')
            self.drop_carry(target)
            if fx is not None:
                fx.add_shake(14, .35)
                fx.sprite_event('prison_release', self.bottle_x, FLOOR, self.direction, CHARACTER_ID).life = .6
            arena.sounds.append('junho_blast')

    def drop_carry(self, target):
        """Never leave this prison's carry hook on a fighter once it no longer holds it."""
        if getattr(target, 'carry', None) is self.carry:
            target.carry = None
        if getattr(target, 'juggle_token', None) == self.token and getattr(target, 'reaction', '') != 'fall':
            target.juggle_token = None
        if getattr(target, 'combo_lock', None) == self.token:
            target.combo_lock = None

    def follow(self, arena, target, profile, tag):
        hit_id = self.hit_id + (tag,)
        contact = target.x - self.direction * 24
        if getattr(target, 'body_anchored', False):
            return arena.combo_strike(self.owner, target, profile, contact, self.direction, hit_id)
        return arena.combo_strike(self.owner, target, profile, contact, self.direction, hit_id,
                                  follow_up=self.token, launch_token=self.token)


class Junho(ProfessorFighter):
    character_id = CHARACTER_ID
    accepts_hit_category = True                    # Task 17: told which attack class hit him
    skill_label = 'HYDRO CYCLONE'
    getup_frames = (0, 3)
    normal_attacks = JUNHO_ATTACKS
    speed_scale = SPEED_SCALE
    cpu_skill_distance = (0, 120)
    entrance_seconds = ENTRANCE_SECONDS
    entrance_cues = ((0.0, 'footsteps'),)
    skill_spec = AbilitySpec('cyclone', CYCLONE_SECONDS, cooldown=CYCLONE_COOLDOWN, events=((0, 'cyclone'),))
    special_spec = AbilitySpec('prison', PRISON_MAX, category='special', gauge_cost=100,
                               protected_until=PRISON_MAX, execution_start=0, events=((0, 'prison_setup'),))

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.combo_stage = 0
        self.combo_timer = 0.0
        self.combo_buffer = False
        self.last_result = None
        self.combo_completed = 0
        self.cyclone_travel = 0                    # -1 / 0 / +1 while spinning (presentation)
        self._cast_end = None
        self._vulnerable_from = None
        self.prison_decision = None                # Task 17: capture decided at activation
        self.cyclone_armor_hits = 0                # basic-melee hits absorbed while spinning

    # ---- three-hit water bottle combo (shared convention: Bhutta / Benoit / Fatemeh ...) -------
    def reset_combo(self):
        self.combo_stage = 0; self.combo_timer = 0.0; self.combo_buffer = False

    def note_normal_result(self, result):
        self.last_result = result
        if result != 'hit':
            self.reset_combo()
            return
        if self.attack == 'swing1':
            self.combo_stage, self.combo_timer = 1, COMBO_WINDOW
        elif self.attack == 'head_smash' and self.combo_stage == 1:
            self.combo_stage, self.combo_timer = 2, COMBO_WINDOW
        elif self.attack == 'uppercut':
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
        pressed = bool(control.punch or control.kick)
        self.combo_timer = max(0.0, self.combo_timer - dt)
        if self.reaction or (self.stun and not self.attack):
            self.reset_combo()
        if self.combo_stage and self.combo_timer <= 0 and not self.combo_buffer:
            self.reset_combo()
        consumed = False
        if self.attack in ('swing1', 'head_smash') and self.last_result == 'hit' and self.combo_stage:
            spec = self.normal_attacks[self.attack]
            if pressed and self.combo_timer > 0:
                self.combo_buffer = True; consumed = True
            if self.combo_buffer and self.age + 1e-9 >= spec.startup + spec.active:
                self.start_attack(self.next_combo_attack())
                consumed = True
        previous, ended = self.attack_id, self.attack
        super()._movement(dt, type(control)(control.mask) if consumed else control, opponent)
        if ended and not self.attack and ended in BOTTLE_ATTACKS and self.last_result != 'hit':
            self.reset_combo()
        if self.attack_id != previous and self.attack in ('punch', 'kick'):
            nxt = self.next_combo_attack() if self.combo_timer > 0 else None
            if nxt:
                self.attack = nxt
            else:
                self.reset_combo()
                self.attack = 'swing1'               # PUNCH or KICK: both swing the bottle
            self.last_result = None; self.combo_buffer = False

    def start_attack(self, name):
        self.attack = name
        self.age = 0.0; self.struck = False; self.attack_id += 1
        self.last_result = None; self.combo_buffer = False

    # ---- abilities -----------------------------------------------------------------------------
    def receive_hit(self, direction, kind='punch', blocked=False, clone=False, profile=None, follow_up=None,
                    category=None):
        if (self.ability == 'cyclone' and category in CYCLONE_ARMOR_CLASSES and not blocked
                and self.hittable and self.alive):
            # Task 17: basic melee lands (damage, gauge, impact effect) but the spin continues.
            if not clone:
                self.gain_gauge(TAKEN_HIT_GAUGE_GAIN)
            self.cyclone_armor_hits += 1
            return True
        return super().receive_hit(direction, kind, blocked, clone, profile, follow_up)

    def begin_ability(self, spec, opponent):
        started = super().begin_ability(spec, opponent)
        if started and spec is self.special_spec:
            # Task 17: the ONE capture decision, made on the frame the ULTIMATE is accepted.
            self.prison_decision = {'cast_id': self.attack_id,
                                    'capture': prison_capturable(self, opponent, self.ability_direction),
                                    'target_x': float(opponent.x)}
        return started

    def on_ability_begin(self, spec):
        self.reset_combo()
        self.cyclone_travel = 0
        self._cast_end = None
        self._vulnerable_from = None

    def on_ability_end(self, spec, cancelled):
        self.cyclone_travel = 0
        self._cast_end = None
        self._vulnerable_from = None
        if spec is self.special_spec:
            self.y = FLOOR
            self.vy = 0

    def end_cast_at(self, end, vulnerable_from=None):
        """The ultimate ends after the empty bottle / after the release + recovery.

        Task 17: Junho stays protected for the WHOLE cast (capture or miss); vulnerable_from is
        kept only for compatibility and None means "protected until the cast ends"."""
        self._cast_end = min(end, self.special_spec.duration)
        self._vulnerable_from = vulnerable_from

    @property
    def protected_casting(self):
        if self.ability == 'prison' and self._vulnerable_from is not None \
                and self.ability_age + 1e-9 >= self._vulnerable_from:
            return False
        return super().protected_casting

    def update_cast(self, dt, control, opponent):
        if self.ability == 'cyclone':
            # Mobile spin: LEFT / RIGHT move him at a reduced speed; the art never moves him.
            moving = self.ability_age < CYCLONE_TIMES['final']
            mask = getattr(control, 'mask', 0)
            direction = (int(bool(mask & RIGHT)) - int(bool(mask & LEFT))) if moving else 0
            self.cyclone_travel = direction
            if direction:
                self.x = max(48, min(WIDTH - 48, self.x + direction * SPEED * self.speed_scale
                                     * CYCLONE_MOVE_SCALE * dt))
            if opponent is not None and opponent.x != self.x:
                self.ability_direction = 1 if opponent.x > self.x else -1
        if self._cast_end is not None and self.ability_age + 1e-9 >= self._cast_end:
            self.ability_age = self.ability_spec.duration

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'cyclone':
            arena.add_effect(HydroCyclone(self, owner, uid))
            arena.sounds.append('bottle_swing')
        elif event == 'prison_setup':
            arena.add_effect(HydroPrison(self, owner, uid))
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)

    def cpu_strategy(self, arena, owner, opponent):
        """CPU positioning for Hydro Prison: it only captures at medium range, so walk in first."""
        spec = self.special_spec
        if self.special_gauge < spec.gauge_cost or not self.ability_available(spec):
            return None
        if not getattr(opponent, 'alive', True) or getattr(opponent, 'protected_casting', False):
            return None
        distance = abs(opponent.x - self.x)
        if CPU_PRISON_RANGE[0] <= distance < CPU_PRISON_RANGE[1]:
            return ActionControls(special=True)
        if distance >= CPU_PRISON_RANGE[1]:
            return ActionControls(RIGHT if opponent.x > self.x else LEFT)
        return None

    def clear_round_effects(self):
        super().clear_round_effects()
        self.reset_combo(); self.last_result = None
        self.cyclone_travel = 0
        self._cast_end = None; self._vulnerable_from = None
        self.prison_decision = None
