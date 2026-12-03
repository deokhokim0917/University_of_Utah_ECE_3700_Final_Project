"""Professor Fatemeh (the prompt's "Professor Fatima"): physical combo / red wire, Thunder Arrow,
breadboard guard and the CIRCUIT DOMINATION ultimate (ability key 'overload').

Task 11 (rendered from the named animation pack in game1/assets/fatemeh/, fatemeh_visuals.py):
  * Close range: LEFT PUNCH -> RIGHT PUNCH -> KICK, hit-confirmed with a 0.5 s window (the same
    rules and timings as Bhutta/Bellows; shared arena hook ``note_normal_result``).  A miss, a
    block or an interruption resets the combo; only the third hit knocks down.
  * Long range: the RED WIRE (unchanged reach/timing/damage).  A wire hit never counts as a
    combo hit, and a combo already in progress keeps going even if the opponent was pushed out
    of close range (range never switches mid-combo or mid-attack).
  * Thunder Arrow starts on the accepted press (no casting timer).  The bow is summoned, drawn
    and charged as the attack's own .16 s startup (the shared kick's startup) and the single
    arrow leaves on the release frame; the total lock is still .30 s, as before.

Gameplay only; rendering lives in fatemeh_visuals.py.  Built on the shared systems:
``ProfessorFighter`` movement/guard/reactions and normal-attack data, ``AbilitySpec`` casts
and protection, ``AbilityArena.strike``/``combo_strike``/``add_effect`` and the ``carry`` hook.

Dual basic attack
-----------------
The existing PUNCH input is kept.  When it is pressed, Fatemeh uses the *wire whip* if the
opponent is at mid range and *boxing* if the opponent is close.  The choice is made only when
an attack starts (never mid-attack), with a hysteresis band so it cannot flicker.  An attack
always plays to the end of its recovery, so wire recovery cannot be cancelled into boxing.
KICK stays the shared baseline kick.

Ranges are centre-to-centre distances at which an attack connects (reach + both half-bodies):
a normal punch connects up to 140 px; the wire reaches 30 % further (182 px), boxing 80 % (112 px).
"""
from dataclasses import dataclass
from common.fighter import overlaps
from common.settings import BODY_W, FLOOR, WIDTH, LEFT, RIGHT
from .actions import ActionControls
from .combat_rules import AbilitySpec, AttackProfile, NormalAttackSpec, NORMAL_ATTACKS, Reaction
from .professor import ProfessorFighter

CHARACTER_ID = 'professor_fatemeh'

# ---- dual basic attack -----------------------------------------------------------------
NORMAL_RANGE = BODY_W + NORMAL_ATTACKS['punch'].reach            # 140: a normal punch connects
WIRE_RANGE = round(NORMAL_RANGE * 1.30)                          # 182 (+30 %)
BOX_RANGE = round(NORMAL_RANGE * .80)                            # 112 (80 %)
# Balance 2026-12-02 (she won only ~10 % of simulated rounds): wire 6 -> 10 damage, startup .13 -> .10,
# recovery .35 -> .22; arrow release .16 -> .12 s, charge 3.0 -> 2.5 s,
# arrow damage 14 / 22 / 30 -> 18 / 24 / 30.
WIRE_PROFILE = AttackProfile(10, 2, Reaction.HIT, hit_seconds=.14, push_speed=35, gauge_gain=8)
BOX_PROFILE = AttackProfile(7, 2, Reaction.HIT, hit_seconds=.17, push_speed=70, gauge_gain=9)     # 85 % of 8
WIRE_ATTACK = NormalAttackSpec(.10, .10, .22, WIRE_RANGE - BODY_W, WIRE_PROFILE, (18, 20, 21))
BOX_ATTACK = NormalAttackSpec(.06, .08, .15, BOX_RANGE - BODY_W, BOX_PROFILE, (12, 13, 14))
# Hysteresis: switch to boxing inside CLOSE_ENTER, back to the wire beyond CLOSE_EXIT.
# 2026-12-02: 104/120 -> 130/144, so her combo starts at the same distance as everyone else's; before,
# she was forced into the single wire hit while the opponent could already combo her.
CLOSE_ENTER = 130
CLOSE_EXIT = 144
# ---- three-hit physical combo (Task 11; same timing model as Bhutta/Bellows) ----------------
# Each punch's .20 s hit-stun ends exactly when a buffered follow-up becomes active, so the chain
# links; a late press inside the 0.5 s window gives the opponent time to block (combo resets).
# Hit timing follows the animations: startup = frames 0-2, active = contact frame 3, recovery 4.
COMBO_WINDOW = .5
COMBO = ('lpunch', 'rpunch', 'kick_finisher')
COMBO_ATTACKS = {
    'lpunch': NormalAttackSpec(.09, .08, .19, 72, AttackProfile(6, 2, Reaction.HIT, hit_seconds=.20, push_speed=40, gauge_gain=8), (0, 3, 4)),
    'rpunch': NormalAttackSpec(.09, .08, .19, 74, AttackProfile(7, 2, Reaction.HIT, hit_seconds=.20, push_speed=55, gauge_gain=8), (0, 3, 4)),
    'kick_single': NormalAttackSpec(.15, .13, .24, 84, AttackProfile(10, 2, Reaction.HIT, hit_seconds=.26, push_speed=110, gauge_gain=10), (0, 3, 4)),
    'kick_finisher': NormalAttackSpec(.15, .13, .24, 84, AttackProfile(11, 2, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=330, launch_speed=300, gauge_gain=12), (0, 3, 4)),
}
# 'box' (the pre-Task-11 single boxing jab) stays defined for compatibility; it is no longer used.
# Balance 2026-12-02: every fighter's opening punch reaches 72 px and the second 74 (they were 58-72).
FATEMEH_ATTACKS = {**NORMAL_ATTACKS, 'wire': WIRE_ATTACK, 'box': BOX_ATTACK, **COMBO_ATTACKS}
PHYSICAL = ('lpunch', 'rpunch', 'kick_single', 'kick_finisher')

# ---- Thunder Arrow ------------------------------------------------------------------------
ARROW_SECONDS = .30             # total lock, unchanged (Task 6 removed the old .44 s casting wait)
ARROW_RELEASE = .12             # Task 11: the bow animation starts on the press; the arrow leaves
                                # on its release frame after the draw (= the shared kick startup)
ARROW_COOLDOWN = 2.5            # seconds per replenished charge
ARROW_MAX_CHARGES = 3
ARROW_HOLD_STEP = .55
ARROW_SPEED = 950.0             # faster than the 430-520 px/s projectiles, not instantaneous
ARROW_HEIGHT = 104              # bow / chest height above the floor
ARROW_HEAD = 54                 # compact hit region around the head and front shaft
ARROW_THICK = 16
ARROW_FORWARD = 46              # spawn point (arrow tip) ahead of Fatemeh's centre
ARROW_MAX_AGE = 2.0
ARROW_PROFILE = AttackProfile(18, 4, Reaction.KNOCKDOWN, hit_seconds=.35, push_speed=300,
                              launch_speed=260, gauge_gain=20, impact='skill')
ARROW_PROFILES = (ARROW_PROFILE,
                  AttackProfile(24, 4, Reaction.KNOCKDOWN, hit_seconds=.35, push_speed=300, launch_speed=260, gauge_gain=20, impact='skill'),
                  AttackProfile(30, 0, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=350, launch_speed=280, gauge_gain=20, impact='skill'))
SHOCK_SECONDS = .45             # electrical hit-stun overlay on the struck opponent

# ---- Circuit Overload -----------------------------------------------------------------------
ACTIVATION_SECONDS = 1.5        # frozen activation sequence (portrait + wiring), presentation time
OVERLOAD_WARNING = .55          # warning: time to get ready to parry
PULSE_TIMES = (.55, .70, .85)   # multi-hit electrical pulses from the pillars
FINAL_TIME = 1.10               # one massive explosion launches the caught opponent
OVERLOAD_END = 1.40             # pillars collapse, circuits fade, protection ends
OVERLOAD_RECOVERY = .70         # vulnerable recovery: the opponent may counterattack
OVERLOAD_SECONDS = OVERLOAD_END + OVERLOAD_RECOVERY
PULSE_PROFILE = AttackProfile(4, 0, Reaction.KNOCKDOWN, hit_seconds=.3, push_speed=0, launch_speed=380,
                              gauge_gain=0, impact='skill', cinematic='hit')
FINAL_PROFILE = AttackProfile(20, 8, Reaction.KNOCKDOWN, hit_seconds=.4, push_speed=520, launch_speed=520,
                              gauge_gain=0, impact='special', cinematic='final')
OVERLOAD_BLOCKABLE = True       # like every other special: guarding facing Fatemeh takes chip only
# Zone layout (2026-12-03): fixed sections over the whole floor, see plan_zones().
ZONE_W = 180                    # about this wide each
ZONE_GAP = 32                   # between sections: narrower than a body (60 px), so never a safe spot
ZONE_FEET = 26                  # the first section on each side starts this close to Fatemeh
PILLAR_HEIGHT = 380             # danger band: floor up to this height
LIFT_HEIGHT = 150               # caught opponents are held this high
LIFT_SPEED = 650.0


def plan_zones(fx, ox, fallback_direction=1):
    """(direction, [(x0, x1), ...]) left to right: electric floor from Fatemeh's feet to both walls.

    2026-12-03: the floor in front of her used to stay clear, so walking toward her dodged the whole
    ultimate (0 % of casts hit).  Now no spot is safe; only a timed PARRY stops a hit.
    """
    d = 1 if ox > fx else -1 if ox < fx else (1 if fallback_direction >= 0 else -1)
    zones = []
    for x0, x1 in ((0, fx - ZONE_FEET), (fx + ZONE_FEET, WIDTH)):
        n = max(1, round((x1 - x0 + ZONE_GAP) / (ZONE_W + ZONE_GAP)))
        w = (x1 - x0 - ZONE_GAP * (n - 1)) / n
        zones += [(x0 + i * (w + ZONE_GAP), x0 + i * (w + ZONE_GAP) + w) for i in range(n)]
    return d, zones


class ThunderArrow:
    """Horizontal, non-tracking electric arrow; resolves through AbilityArena.strike()."""

    def __init__(self, owner, x, direction, cast_id, level=1):
        self.owner, self.x, self.direction = owner, x, direction
        self.y = FLOOR - ARROW_HEIGHT
        self.hit_id = (owner, 'arrow', cast_id)
        self.age = 0.0
        self.expired = False
        self.level = max(1, min(ARROW_MAX_CHARGES, level))

    @property
    def body(self):
        scale = 1 + .3 * (self.level - 1)
        head, thick = ARROW_HEAD * scale, ARROW_THICK * scale
        x = self.x - head if self.direction > 0 else self.x
        return (x, self.y - thick / 2, head, thick)

    def update(self, arena, dt):
        if self.expired:
            return
        self.age += dt
        self.x += self.direction * ARROW_SPEED * dt
        if self.x < -60 or self.x > WIDTH + 60 or self.age >= ARROW_MAX_AGE:
            self.expired = True
            return
        target = arena.fighters[1 - self.owner]
        was = getattr(target, 'reaction', '')
        if arena.strike(self.owner, self.body, ARROW_PROFILES[self.level - 1], self.x, self.direction, self.hit_id,
                        unblockable=self.level == 3):
            self.expired = True
            fx = getattr(arena, 'fx', None)
            arena.sounds.append('arrow_hit')
            if fx is not None:
                fx.sprite_event('arrow_hit', self.x, self.y, self.direction, CHARACTER_ID).life = .4
                if getattr(target, 'reaction', '') == 'fall' and was != 'fall':
                    shock = fx.sprite_event('shock', target.x, target.y - 80, self.direction, CHARACTER_ID)
                    shock.life, shock.target = SHOCK_SECONDS, 1 - self.owner


class OverloadLift:
    """Carry hook: the electricity lifts a caught opponent and holds it until the explosion."""

    def __init__(self, caster, cast_id):
        self.caster, self.cast_id = caster, cast_id
        self.launched = False
        self.released = False

    def source_active(self):
        c = self.caster
        return bool(c.alive and c.ability == 'overload' and c.attack_id == self.cast_id
                    and c.ability_age < OVERLOAD_END)

    def advance(self, f, dt):
        if self.launched or not self.source_active() or not f.alive:
            self.released = True
            return True                        # shared fall -> down -> get-up resumes
        target = FLOOR - LIFT_HEIGHT
        f.y = max(target, f.y - LIFT_SPEED * dt)
        f.vy = 0
        f.knock_vx = 0
        return False


class CircuitOverload:
    """Floor network, warning, pillar pulses and the final explosion of one cast."""

    def __init__(self, caster, owner, cast_id, opponent):
        self.caster, self.owner, self.cast_id = caster, owner, cast_id
        self.requires_cast_id = cast_id            # removed with the cast (KO, round end, cancel)
        self.direction, self.zones = plan_zones(caster.x, opponent.x, caster.facing)
        self.origin = caster.x
        self.expired = False
        self.fired = set()
        self.token = ('overload', owner, cast_id)
        self.lift = OverloadLift(caster, cast_id)
        self.caught = False
        self.results = []                           # (event, 'hit'/'blocked') for tests/HUD
        self.final_x = None

    @property
    def time(self):
        c = self.caster
        return c.ability_age if c.ability == 'overload' and c.attack_id == self.cast_id else OVERLOAD_END

    @property
    def erupted(self):
        return self.time + 1e-9 >= PULSE_TIMES[0]

    @property
    def warning(self):
        return self.time < PULSE_TIMES[0]

    def boxes(self):
        return [(x0, FLOOR - PILLAR_HEIGHT, x1 - x0, PILLAR_HEIGHT + 4) for x0, x1 in self.zones]

    def zone_for(self, body):
        for box in self.boxes():
            if overlaps(box, body):
                return box
        return None

    def update(self, arena, dt):
        t = self.time
        if t >= OVERLOAD_END:
            self.expired = True
            return
        if self.erupted:
            arena.loops.add('overload_hum')
        events = [(i, pt) for i, pt in enumerate(PULSE_TIMES)] + [(len(PULSE_TIMES), FINAL_TIME)]
        for index, at in events:
            if index in self.fired or t + 1e-9 < at:
                continue
            self.fired.add(index)
            self.discharge(arena, index, index == len(PULSE_TIMES))

    def discharge(self, arena, index, final):
        fx = getattr(arena, 'fx', None)
        arena.sounds.append('fatemeh_blast' if final else 'fatemeh_zap')
        if fx is not None:
            fx.add_shake(16 if final else 11, .35 if final else .22)       # strong camera shake
            strength = 220 if final else 120                               # screen flash
            if strength >= fx.flash:
                fx.flash, fx.flash_left, fx.flash_tier = strength, .09, 'special'
        hit_id = (self.owner, 'overload', self.cast_id, index)
        manager = arena.clone_managers.get(1 - self.owner)
        if manager:
            for clone in manager.living:
                if self.zone_for(clone.body):
                    arena.hit_clone(clone, manager, hit_id)
        target = arena.fighters[1 - self.owner]
        spec = getattr(target, 'ability_spec', None)
        if spec is not None and spec.category == 'skill' and getattr(target, 'protected_casting', False):
            target.cancel_ability()                # a skill's protection (e.g. the bicycle) is no dodge either
        # Lying on the floor or just standing up is no dodge (knockdown combo -> ultimate).
        lying = not self.caught and bool(getattr(target, 'reaction', ''))
        if getattr(target, 'invulnerable', 0) > 0:
            target.invulnerable = 0.
        if final:
            self.final_x = target.x if self.zone_for(target.body) or self.caught else None
            if fx is not None and self.final_x is not None:
                fx.sprite_event('burst', self.final_x, target.y - 70, self.direction, CHARACTER_ID).life = .7
        if not (self.caught or self.zone_for(target.body)):
            return
        profile = FINAL_PROFILE if final else PULSE_PROFILE
        direction = 1 if target.x >= self.caster.x else -1
        # Contact on the near (Fatemeh) side of the target: guard direction is checked against it,
        # and the impact flash appears on the target.  Unblockable variant: contact from behind.
        contact = target.x - direction * 24 if OVERLOAD_BLOCKABLE else target.x + direction * 24
        if self.caught:
            result = arena.combo_strike(self.owner, target, profile, contact, direction, hit_id,
                                        follow_up=self.token, launch_token=self.token)
        else:
            if lying:
                target.combo_lock = self.token
            result = arena.combo_strike(self.owner, target, profile, contact, direction, hit_id,
                                        follow_up=self.token if lying else None,
                                        launch_token=None if final else self.token,
                                        carry=None if final else self.lift)
            if lying:
                target.combo_lock = None
            if result == 'hit' and not final:
                self.caught = target.carry is self.lift    # never set on anchored targets (dummy)
        if result:
            self.results.append((index, result))
        if final and self.caught:
            self.lift.launched = True              # the explosion throws the opponent backward
        if result == 'hit' and fx is not None:
            shock = fx.sprite_event('shock', target.x, target.y - 80, direction, CHARACTER_ID)
            shock.life, shock.target = .35, 1 - self.owner


class Fatemeh(ProfessorFighter):
    character_id = CHARACTER_ID
    skill_label = 'THUNDER ARROW'
    getup_frames = (29, 31)
    normal_attacks = FATEMEH_ATTACKS
    cpu_skill_distance = (220, 1000)
    skill_spec = AbilitySpec('arrow', ARROW_SECONDS, cooldown=0,
                             events=((0, 'bow'), (ARROW_RELEASE, 'arrow')))   # same step
    special_spec = AbilitySpec('overload', OVERLOAD_SECONDS, category='special', gauge_cost=100,
                               protected_until=OVERLOAD_END, execution_start=0,
                               events=((0, 'overload_setup'),), anchor_body=True)

    def __init__(self, x, facing):
        super().__init__(x, facing)
        self.close_mode = False
        self._opponent = None
        self.combo_stage = 0                  # consecutive successful combo hits
        self.combo_timer = 0.0                # time left to input the next combo attack
        self.combo_buffer = False             # next combo attack requested after a hit
        self.last_result = None               # 'hit' / 'blocked' / 'none' of the current attack
        self.combo_completed = 0
        self.arrow_released = False
        self.arrow_charges = ARROW_MAX_CHARGES
        self.arrow_recharge = 0.0
        self.arrow_holding = False
        self.arrow_hold_time = 0.0
        self.arrow_level = 1

    def skill_status(self):
        level = self.charging_level if self.arrow_holding else 0
        label = f'ARROW {self.arrow_charges}/{ARROW_MAX_CHARGES}'
        if level:
            label += f'  LV {level}'
        return label, self.arrow_charges > 0

    @property
    def charging_level(self):
        return min(self.arrow_charges, 1 + int(self.arrow_hold_time / ARROW_HOLD_STEP))

    def arrow_slot_fill(self, index):
        """Presentation: stored energy drains into the bow; cancellation restores it."""
        if index >= self.arrow_charges:
            return self.arrow_recharge / ARROW_COOLDOWN if index == self.arrow_charges else 0.0
        if not self.arrow_holding:
            return 1.0
        starts = (0.0, ARROW_RELEASE, ARROW_HOLD_STEP)
        ends = (ARROW_RELEASE, ARROW_HOLD_STEP, 2 * ARROW_HOLD_STEP)
        order = self.arrow_charges - 1 - index
        start, duration = starts[order], ends[order] - starts[order]
        return 1.0 - max(0.0, min(1.0, (self.arrow_hold_time - start) / duration))

    def ability_available(self, spec):
        return super().ability_available(spec) and (spec.name != 'arrow' or self.arrow_charges > 0)

    # ---- three-hit combo ---------------------------------------------------------------
    def reset_combo(self):
        self.combo_stage = 0; self.combo_timer = 0.0; self.combo_buffer = False

    def note_normal_result(self, result):
        """Called by the arena when this fighter's normal attack resolves (hit / blocked / none)."""
        self.last_result = result
        if result != 'hit' or self.attack not in PHYSICAL:
            self.reset_combo()                    # misses, blocks and wire hits never chain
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
            self.reset_combo()                    # interrupted
        return reacting

    def next_combo_attack(self):
        return COMBO[self.combo_stage] if 0 < self.combo_stage < len(COMBO) else None

    def start_attack(self, name):
        self.attack = name
        self.age = 0.0; self.struck = False; self.attack_id += 1
        self.last_result = None; self.combo_buffer = False

    # ---- dual basic attack ------------------------------------------------------------
    def update_range_mode(self, opponent):
        if self.attack or opponent is None:
            return                                   # never switch in the middle of an attack
        distance = abs(opponent.x - self.x)
        if self.close_mode and distance > CLOSE_EXIT:
            self.close_mode = False
        elif not self.close_mode and distance < CLOSE_ENTER:
            self.close_mode = True

    def _movement(self, dt, control, opponent):
        self.update_range_mode(opponent)
        pressed = bool(control.punch or control.kick)
        self.combo_timer = max(0.0, self.combo_timer - dt)
        if self.reaction or (self.stun and not self.attack):
            self.reset_combo()
        if self.combo_stage and self.combo_timer <= 0 and not self.combo_buffer:
            self.reset_combo()                    # the 0.5 s window expired
        consumed = False
        if self.attack in ('lpunch', 'rpunch') and self.last_result == 'hit' and self.combo_stage:
            spec = self.normal_attacks[self.attack]
            if pressed and self.combo_timer > 0:
                self.combo_buffer = True; consumed = True
            if self.combo_buffer and self.age + 1e-9 >= spec.startup + spec.active:
                self.start_attack(self.next_combo_attack())   # cancels the punch's recovery
                consumed = True
        previous, ended = self.attack_id, self.attack
        super()._movement(dt, type(control)(control.mask) if consumed else control, opponent)
        if ended and not self.attack and ended in PHYSICAL and self.last_result != 'hit':
            self.reset_combo()                    # a physical attack ended without landing
        if self.attack_id != previous and self.attack in ('punch', 'kick'):
            nxt = self.next_combo_attack() if self.combo_timer > 0 else None
            if nxt:
                self.attack = nxt                 # a combo in progress always continues
            elif self.attack == 'kick':
                self.reset_combo(); self.attack = 'kick_single'
            else:                                 # PUNCH: distance decides (chosen once, here)
                # A press on the very frame an attack ends must use the current distance, not the old one.
                self.attack = ''; self.update_range_mode(opponent)
                self.reset_combo(); self.attack = 'lpunch' if self.close_mode else 'wire'
            self.last_result = None; self.combo_buffer = False

    @property
    def basic_style(self):
        return 'box' if self.close_mode else 'wire'

    # ---- abilities -------------------------------------------------------------------
    def begin_ability(self, spec, opponent):
        self._opponent = opponent
        return super().begin_ability(spec, opponent)

    def on_ability_begin(self, spec):
        self.reset_combo()
        self.arrow_released = False
        if spec.name == 'arrow':
            self.arrow_level = min(self.arrow_charges, self.arrow_level)
            self.arrow_charges -= self.arrow_level

    def on_ability_end(self, spec, cancelled):
        # Interrupted during the bow draw (before the release frame): no arrow left the bow, so
        # the skill is refunded instead of spending the whole 5 s cooldown on nothing.
        if spec.name == 'arrow' and cancelled and not self.arrow_released and self.alive:
            self.arrow_charges = min(ARROW_MAX_CHARGES, self.arrow_charges + self.arrow_level)
            if self.arrow_charges == ARROW_MAX_CHARGES:
                self.arrow_recharge = 0.0

    def spawn_effect(self, arena, owner, event, uid, x, direction):
        if event == 'bow':
            arena.sounds.append('bow_charge')       # the bow is presentation only (no hitbox)
        elif event == 'arrow':
            self.arrow_released = True
            arena.add_effect(ThunderArrow(owner, x + direction * ARROW_FORWARD, direction, uid, self.arrow_level))
            arena.sounds.append('arrow_fire')
        elif event == 'overload_setup':
            opponent = arena.fighters[1 - owner]
            arena.add_effect(CircuitOverload(self, owner, uid, opponent))
        else:
            super().spawn_effect(arena, owner, event, uid, x, direction)

    def update(self, dt, control, opponent):
        self._opponent = opponent
        if self.arrow_charges < ARROW_MAX_CHARGES:
            self.arrow_recharge += dt
            while self.arrow_recharge >= ARROW_COOLDOWN and self.arrow_charges < ARROW_MAX_CHARGES:
                self.arrow_recharge -= ARROW_COOLDOWN
                self.arrow_charges += 1
            if self.arrow_charges == ARROW_MAX_CHARGES:
                self.arrow_recharge = 0.0
        held = getattr(control, 'skill_held', None)
        if held is not None:
            if self.arrow_holding and (not self.can_act or not self.alive or self.defeated):
                self.arrow_holding = False
            if not self.arrow_holding and getattr(control, 'skill', False) and self.can_act and self.arrow_charges:
                self.arrow_holding = True
                self.arrow_hold_time = 0.0
                self.facing = 1 if opponent.x >= self.x else -1
            if self.arrow_holding:
                if held:
                    self.arrow_hold_time += dt
                else:
                    self.arrow_level = min(self.arrow_charges, 1 + int(self.arrow_hold_time / ARROW_HOLD_STEP))
                    self.arrow_holding = False
                    self._skill_down = False
                    control = ActionControls(control.mask, control.jump, control.punch, control.kick, True, control.special, held)
            elif getattr(control, 'skill', False):
                control = ActionControls(control.mask, control.jump, control.punch, control.kick, False, control.special, held)
            if self.arrow_holding:
                control = ActionControls(0, skill_held=True)
        elif getattr(control, 'skill', False):
            self.arrow_level = 1
        super().update(dt, control, opponent)

    def clear_round_effects(self):
        super().clear_round_effects()
        self.close_mode = False
        self.reset_combo()
        self.last_result = None
        self.arrow_released = False
        self.arrow_charges = ARROW_MAX_CHARGES
        self.arrow_recharge = 0.0
        self.arrow_holding = False
        self.arrow_hold_time = 0.0
        self.arrow_level = 1
