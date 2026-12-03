# Task 2 — Impact effects, special cut-ins and Training Mode

This update builds on the Task 1 combat architecture (`combat_rules.py`, `professor.py`,
`combat.py`). It does not change damage, chip, hitboxes, cooldowns, gauge costs, reaction
rules, protected-casting windows, Verilog, Quartus files, the UART protocol or input mappings.

## Run

```sh
python launch.py fighter                       # keyboard
python launch.py fighter --mode fpga --port COM5
python -m game1.main --demo-training --demo-character professor_bhutta   # automated training demo
```

The game now opens on a **main menu**: `VERSUS`, `TRAINING`, `EXIT`.

| Screen | Keyboard | Arcade hardware (unchanged mapping) |
| --- | --- | --- |
| Menus | Arrows/WASD, Enter/F confirm, Esc/G back | Joystick, PUNCH confirm, KICK back |
| Training fight | Same fight keys as versus (J skill, K special) | Same as versus (BLOCK+PUNCH skill, BLOCK+KICK special) |
| Training menu | Esc or Backspace | **Hold BLOCK + UP for 0.6 s** (a no-op chord in combat) |
| Training menu items | RESUME / CHANGE PROFESSOR / MAIN MENU | Joystick, PUNCH confirm, KICK resume |

## 1. Impact effects (`impact_fx.py`, `fx_render.py`)

`AbilityArena.register_impact()` is called only after `apply_impact()` accepted a hit, i.e.
after the shared protection/guard gate, the one-hit-ID bookkeeping and the clone throttle.
Whiffs, protected or invulnerable targets and repeated strike IDs therefore never create
an effect. Every damage route uses it: melee, `strike()` (generic effects/projectiles),
`damage_fighter()` (bicycle, textbook words, laser, clone echoes) and clone hits.

| Tier | Burst | Shake | Hit-stop | Extra |
| --- | --- | --- | --- | --- |
| block | small blue ring | none | none | |
| normal | small sparks + brief flash | none | none | |
| skill | large burst, energy particles | 6 px, 0.20 s | 0.055 s | knockback streaks, landing dust |
| special | largest burst, slashes, light pillar, character colour | 11 px, 0.32 s | 0.09 s | stronger landing dust |

The tier is derived from the attack profile (`KNOCKDOWN` → skill) or requested explicitly with
the new optional, presentation-only field `AttackProfile.impact` (`SPECIAL_PROFILE` uses
`'special'`). Shake moves only the playfield band; HP bars and footer stay still. Hit-stop is
capped at 0.12 s and never stacks.

## 2. Cut-in system (`cinematics.py`, `cutin_render.py`)

* `CinematicProfile` (data): id, display name, ability title, portrait (defaults to the VS
  portrait), accent/secondary colours, theme, duration (validated 0.5–1.0 s), subtitle, face
  crop box and policy.
* Profiles live on each `Character` in `roster.py` (`cinematic=`). Characters without one
  get an automatic generic profile, so a new professor always has a cut-in.
* `CinematicDirector` (one per arena) watches for a **validated** special: a cut-in is queued
  only after `begin_ability()` succeeded, once per cast ID.
* `CutInRenderer` draws one engine for all professors: diagonal portrait band, face close-up,
  speed lines, flashes, name/title slam, shutter exit. Themes: `satellite` (Benoit: grid,
  scanline, reticle lock, interference), `clone` (Bhutta: four tinted afterimages, outline,
  circuit traces, X4), `energy` (default for future characters). New themes can be added with
  `CutInRenderer.register_theme(name, fn)`; a visual class may also define
  `cinematic_overlay(surface, cut, band_rect)`.

### Timing policy: presentation pause (`PAUSE`)

When a cut-in is active, `Session.hold_for_presentation()` skips whole fixed simulation steps:
fighters, CPU, cooldowns, ability timers, projectiles and collisions do not advance. Only the
cut-in clock and particles move; rendering, focus handling and FPGA polling continue in the
outer loop. Attack/skill/special edges pressed during a cut-in are discarded; held directions
are kept, so a held joystick aims Benoit's laser immediately afterwards. The cast's
`ability_age` is unchanged during the pause, so the Task 1 protected interval keeps its exact
simulation length. There is no second combat clock. Hit-stop uses the same mechanism.
`OVERLAY` is available as a non-blocking per-profile alternative.

The old small text banners in `benoit_visuals.py`/`bhutta_visuals.py` were replaced by the
shared cut-in. All other character effects (satellite, target lock, beam, DEMUX circuit,
clones) are unchanged.

## 3. Training Mode (`training.py`, `training_stage.py`)

* Flow: `MAIN_MENU → TRAINING → CHARACTER_SELECT (training) → TRAINING`. `Flow(main_menu=False)`
  (the default) keeps the original select-first behaviour for existing code/tests; the
  application enables the menu.
* The select screen lists the full roster, so any enabled professor added to `ROSTER` is
  available automatically.
* `TrainingDummy` subclasses `ProfessorFighter`, so every existing collision route reaches it
  through the unchanged `apply_impact`/`receive_hit` gate. It never moves, attacks, blocks,
  gets knocked down or loses HP; it sways according to the hit tier and sheds straw.
  It stands at `WIDTH * 2/3`.
* `TrainingArena` runs the normal `AbilityArena` against a local permanent `FIGHT` snapshot
  with full HP. Damage events are measured for the HUD (last hit, combo, best, total) and then
  discarded: no authority calls, no HITS packets, no KO, no victory/defeat, no timer.
* FPGA: the board stays in its idle state, where it reports no tap counters, so
  `MaskEdges` derives jump/punch/kick edges from the unchanged held bitmap.
* Leaving training (`MAIN MENU` / `CHANGE PROFESSOR`) discards the whole arena (effects,
  cut-ins, gauge, cooldowns, clones) and starts a fresh authority session, exactly like
  returning to selection from versus.

## Adding Professor Habtamu later

1. Add his portraits/sprite sheet and a visual class as before.
2. Add his `ProfessorFighter` subclass with `special_spec` (Task 1 instructions).
3. Add his `Character` to `ROSTER` with
   `cinematic=CinematicProfile('professor_habtamu', 'PROFESSOR HABTAMU', '<TITLE>', accent=..., theme='energy')`.
   Pick an existing theme or register a new one. Nothing in the cut-in engine, menu,
   select screen or Training Mode needs editing.

## Tests

`python -m unittest discover -s game1/tests -v` and `python -m unittest discover -s tests -v`.
New files: `test_impact_fx.py`, `test_cinematics.py`, `test_training.py`, `test_task2_regression.py`.
`test_task2_regression.py` contains line-ending-independent hashes of the protocol, serial,
input, Tetris and RTL source files. If you intentionally change one of them later, update its hash.
