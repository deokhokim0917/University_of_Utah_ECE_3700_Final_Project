# Reusable character and combat architecture

This update extends the existing game1 project. It does not change hardware protocols, add a professor, replace the game loop, or move the project folders.

## Shared responsibilities

| Module | Responsibility |
| --- | --- |
| `actions.py` | The existing movement/button mask plus skill/special edges, independent of a character |
| `combat_rules.py` | Immutable movement, normal-attack, reaction and cast definitions; internal damage events |
| `professor.py` | One shared update loop for movement, attack windows, hit reaction, knockdown, recovery, casting, invincibility and gauge |
| `combat.py` | Enemy/clone collision selection, final protection gate, HP event collection, body separation, effect lifecycle and CPU inputs |
| `effects.py` | Optional reusable projectile for future abilities |
| `bhutta.py`, `benoit.py` | Character definitions and their unique casts, spawned effects, animation frames and aiming behavior |
| `roster.py` | Identity, fighter factory, portrait paths and visual-class registration |
| `renderer.py` | Registry-based dispatch to a character's visual class |

The existing `common` implementation remains unchanged for other game modes. All professors inherit the same game1 movement rules. Normal attack timings and reach are configurable per character, while default punch/kick values remain unchanged.

## Hit-state model

```mermaid
stateDiagram-v2
    direction TB
    Normal --> HitReaction: Normal attack
    HitReaction --> Normal: Hit timer ends
    Normal --> Knockback: Knockdown skill
    Knockback --> Knockdown: Lands on floor
    Knockdown --> Recovery: Ground timer ends
    Recovery --> Normal: Get-up ends
    Normal --> Casting: Accepted ability
    Casting --> Normal: Cast ends
```

`ProfessorFighter.state` exposes `CombatState` values for idle, walking, jumping, normal attacks, hit reaction, knockback, knockdown, recovery, casting, protected casting, special execution and defeat. These are derived from the actual active reaction/cast rather than maintained in a second independent state variable.

Protection is independent of the visible execution phase: a laser can be in SPECIAL_EXECUTION while `protected_casting` remains true. `hittable` is false while protected, reacting, knocked down, recovering, defeated, or in the brief wake-up immunity interval.

Normal hits use a short standing reaction and a small horizontal push. They do not launch a grounded fighter. Airborne normal hits preserve the current trajectory and land normally. Skills use ballistic knockback, 450 ms grounded, 300 ms get-up, then 220 ms wake-up protection. Input during recovery is consumed, not queued.

## Character configuration

A future professor inherits `ProfessorFighter` and supplies:

- `character_id` and `skill_label`.
- Optional `normal_attacks`: a dictionary replacing either default punch/kick `NormalAttackSpec`. Each spec defines startup, active period, recovery, reach, `AttackProfile`, and three animation indices. This supports a different normal attack without changing shared collision/recovery logic.
- `skill_spec` and `special_spec`: `AbilitySpec` objects.
- `getup_frames` if the character's sprite map differs.
- `ability_frame()` for its current ability pose, or its own visual class for a different atlas format.
- `spawn_effect(...)` to create the unique effect when a scheduled event fires.

`AbilitySpec` defines a finite duration, category, skill cooldown, gauge cost, protected interval, execution start, scheduled events, and whether body collisions may move the caster. Timing is validated so protection and events cannot extend past the cast. Zero-time events run on successful activation; other events fire once when their threshold is crossed. Events may be missed by no frame: crossing a threshold with a longer update still emits it.

The shared base class checks activation eligibility, consumes gauge/cooldown, detects button edges, locks unrelated actions, advances the cast, emits events and restores normal controls. A character does not need its own general-purpose `update()` implementation.

Optional hooks:

| Hook | Use |
| --- | --- |
| `ability_available(spec)` | Prevent stacking or enforce a character-specific eligibility rule |
| `on_ability_begin(spec)` | Choose a random term, initialize a unique effect, set character flags |
| `update_cast(dt, control, opponent)` | Read existing input during the cast, such as horizontal aiming |
| `on_ability_end(spec, cancelled)` | Release character flags after completion or forced cleanup |
| `clear_round_effects()` | Reset character-specific round resources; call the parent method |
| `cast_controls(arena, owner, opponent)` | Give the CPU ability-specific inputs during a cast |

`cancel_ability()` is a forced cleanup entry point for death, reset, round exit, or an accepted hit during an unprotected cast. A protected incoming hit cannot reach that cancellation path. Protection is computed from the active cast and its age; no character-specific invincibility flag needs to be manually switched off. Completing or cancelling a cast clears its protection automatically.

## Attack profiles and collision API

An `AttackProfile` contains damage, blocked chip, reaction type, hit duration, push/launch speeds and gauge reward. Reactions can be:

| Reaction | Result |
| --- | --- |
| `NONE` | Damage without cancelling the current action or creating a reaction |
| `HIT` | Brief upright hit reaction with subtle push |
| `KNOCKBACK` | Upright hit reaction with a configurable stronger horizontal push; no prone phase |
| `KNOCKDOWN` | Backward launch, landing, grounded time and recovery |

Current skills use KNOCKDOWN; current normals use HIT. The reaction configuration is independent of damage and hitbox size.

An ability can register a `ProjectileEffect` through `arena.add_effect(effect)`, or provide a custom object with `owner`, `expired`, and `update(arena, dt)`. An optional `requires_cast_id` binds an effect to the cast that created it. For example, a channel can expire on cancellation while an ordinary launched projectile remains independent.

Custom effects call:

```python
contact = arena.strike(owner, hitbox, profile, origin_x, direction, unique_hit_id)
```

The shared path selects the closest overlapping enemy original/clone, ignores invulnerable originals, applies guard direction, checks protection again, creates the reaction, grants eligible gauge, and queues HP damage. IDs are remembered per round so retrying a consumed strike cannot damage again. A successful contact should stop a single-hit projectile. Return `False` means no valid contact; the effect can keep moving. For an area effect with intentionally distinct pulses, supply one unique ID per intended pulse.

Damage events carry internal HP amounts. The existing UART adapter decomposes those amounts into the already supported damage codes. No new wire code is introduced. Profile damage/chip must be zero or an integer of at least two, since the existing board cannot express one damage point. Multi-packet hardware damage retains the previously documented non-atomic round-boundary limitation.

The existing bicycle, laser and clone containers remain to preserve their tested behavior and visual effects. Their character-specific spawn decisions now live in the corresponding character module. Future effects can use `ability_objects` and `strike()` without adding another character-name branch to the shared combat rules.

## Registering future artwork

Add the new identity, portraits, fighter factory and `visual_class='module.path:ClassName'` to `ROSTER`. `Renderer` loads that class from the roster; it no longer chooses between two fighter types in its draw loop. Menu portrait fallback uses the same registry. Character selection and VS flow remain unchanged.

A visual class receives the UI renderer and provides `portrait`, `draw_fighter`, `backdrop`, `draw_companions`, `draw_effects`, `hud`, and `extra_hud`. Unused effect/companion methods can be no-ops. The existing `benoit_visuals.Visuals` has reusable cached atlas/portrait loading and shared pose/HUD methods; a new subclass can pass a different asset root and override its character-specific effects. Override the inherited backdrop/effect methods when the new character does not use Benoit's effects. Characters with a different sheet format can provide their own visual class entirely.

Keep HP-bar/name rendering in `Renderer`. Keep damage and protection out of visual code. This task adds no new portraits or sprites and no new selectable professor.

## Verified extension points

The regression suite creates an unnamed test fixture, not a shipped character. It supplies different normal attack timing/reach/damage/frames, a custom timed special with a shorter protected interval, and a generic projectile. The shared system handles activation, protection, custom damage, one-hit IDs, normal recovery, and legacy hardware packet translation without editing shared logic for that fixture.
