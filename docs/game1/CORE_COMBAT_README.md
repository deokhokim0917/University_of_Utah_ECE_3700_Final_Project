# Core combat patch — Task 1

Apply this patch on top of the **Prof Bhutta Combat Patch** version containing both professors. It contains only new/modified game1 files, not the whole project. Existing artwork, other game modes and hardware files are required and remain installed.

## Changes

- Normal punches and kicks keep their damage and cause a brief upright hit reaction, not a full knockdown. Normal impact sparks are smaller.
- Bicycle/code/laser skills keep their damage and cause backward knockback, grounded knockdown and recovery. Movement and attacks remain locked during those reactions, with protection against repeated knockdown triggers.
- Both professors jump **12.64% higher in the fixed-step simulation**: approximately 180.87 pixels instead of 160.58. Gravity, horizontal speed, stage boundaries and the no-double-jump rule are preserved. The shared config targets a 12.5% ideal-physics increase; discrete integration produces the measured figure above.
- Benoit is stationary and invincible through the full **2.45-second** satellite sequence, including recovery. Left/right input aims the target for the first **0.8 seconds**. It then locks for the existing **0.7-second** dodge window, fires for **0.5 seconds**, and completes **0.45 seconds** of recovery. The beam hits the final aimed location; successful laser hits knock away from Benoit's current side.
- Bhutta is stationary and invincible during the **0.95-second** transformation only. Four clones still spawn at **0.65 seconds**, keep their existing seven-second lifetime, colors, third-hit destruction, attacks and damage. Bhutta becomes vulnerable as soon as transformation ends, even while clones remain active.
- Protection affects only the caster. The opponent continues moving/attacking, and the CPU is not automatically idled because its opponent is casting.
- Character-specific configuration and hooks now reuse shared normal attacks, cast timing/protection, reactions, collision and damage delivery. A roster visual-class field supports future artwork without another two-character conditional. No new professor is implemented.

## Install

1. Close the game.
2. Back up your existing `game1` folder somewhere outside the live project, for example `Desktop\fighter_backup_before_core\game1`.
3. Extract `Core_Combat_Patch.zip` to a temporary folder.
4. Copy its **game1 folder** into the inner project folder containing `launch.py`, `requirements.txt`, `common`, and your existing `game1` folder.
5. Let Windows merge the folders and choose **Replace the files in the destination**. Do not delete the existing game1 folder; this patch contains no replacement artwork.

Your destination using the current folder names is:

`Utah_Arcade_Final_Integrated\Utah_Arcade_Final\`

For example, the new rules file must end up at:

`Utah_Arcade_Final_Integrated\Utah_Arcade_Final\game1\combat_rules.py`

Do not create `game1\game1`. The tables below give every exact path relative to the inner project folder.

## Replace these files

| Path | Change |
| --- | --- |
| `game1/PROF_BENOIT_README.md` | Mark earlier combat instructions as superseded |
| `game1/PROF_BHUTTA_README.md` | Mark earlier combat instructions as superseded |
| `game1/ability_input.py` | Import shared actions; translation/mapping logic unchanged |
| `game1/app.py` | Import shared actions; game flow unchanged |
| `game1/benoit.py` | Laser cast configuration, joystick aiming and character effect hooks |
| `game1/benoit_visuals.py` | Upright hit pose, shared configuration and pre-lock aim marker |
| `game1/bhutta.py` | Transformation configuration and existing clone/code effect hooks |
| `game1/bhutta_visuals.py` | Connect existing clone visuals to the common rendering hooks |
| `game1/combat.py` | Protection-aware damage, anchored casting, generic effects and CPU cast control |
| `game1/professor.py` | Shared attacks, hit states, casting lifecycle and protection |
| `game1/renderer.py` | Roster-driven visual dispatch and smaller normal-hit sparks |
| `game1/roster.py` | Add visual-class registration, preserving the same two entries |
| `game1/screens.py` | Use registered portrait fallback; layout/selection flow unchanged |
| `game1/tests/test_benoit.py` | Update special-interruption regression to protected behavior |
| `game1/tests/test_bhutta.py` | Update normal-hit and protected-transformation expectations |
| `game1/tests/test_frontend.py` | Include upright reaction in optional real-Pygame rendering test |

## Add these new files

| Path | Change |
| --- | --- |
| `game1/CORE_ARCHITECTURE.md` | Shared architecture and future-character extension guide |
| `game1/CORE_COMBAT_README.md` | Installation, changes, controls, tests and limitations |
| `game1/actions.py` | Move character-independent action inputs out of Benoit; existing mapping unchanged |
| `game1/combat_rules.py` | Shared physics and validated attack/cast configurations |
| `game1/effects.py` | Reusable projectile for future abilities |
| `game1/tests/test_combat_core.py` | Focused mechanics, protection, aiming, physics and extension tests |

## Launch and controls

From the outer project folder in PowerShell:

```powershell
cd .\Utah_Arcade_Final
py -3.12 -m game1.main
```

If already in the inner folder, run only the second line. Use your existing Python 3.12 installation and dependencies. This patch adds no dependency.

Existing controls remain: A/D move, W jump, F punch, G kick, H/S block, J skill, K special at full gauge. The same physical joystick left/right bits aim Benoit's laser while he is casting. Before target lock, keyboard A/D provides the equivalent input. After lock, movement input cannot redirect the beam or move Benoit until his sequence ends.

Hardware skill/special chords remain **Block+Punch** and **Block+Kick**. Holding Block after special activation does not block left/right aiming. No additional keyboard-only ability, new button, packet or pin is introduced.

For FPGA mode, use your actual port:

```powershell
py -3.12 -m game1.main --mode fpga --port COM5
```

After VS, start the actual round with the existing board START/KEY1. Keyboard mode remains untimed apart from the existing get-ready sequence; the FPGA retains its round timer.

## Architecture summary

`ProfessorFighter` now owns one shared movement, normal-attack, reaction and casting update. `NormalAttackSpec` holds startup/active/recovery, reach, damage profile and frames. `AttackProfile` chooses damage, chip, hit reaction/knockback/knockdown, push speeds and gauge reward. `AbilitySpec` chooses cast duration, protection, execution start, cost, cooldown and one-shot event times.

A character supplies these definitions and small hooks for unique effect creation, cast input and animation. Future effects can register with `arena.add_effect` and use `arena.strike` for shared collision, invincibility, guard, HP events and unique-hit IDs. `DamageEvent` supports new internal damage amounts through the existing wire-code translator. Renderer registration comes from the roster.

See `CORE_ARCHITECTURE.md` for the full state diagram, extension contract and explanation. Future characters do not need to duplicate knockdown, recovery or invincibility management. Existing character-specific bicycle/laser/clone objects remain in place to preserve their behavior.

## Validation

- **59 existing project tests passed.**
- **103 game1 tests passed**, including **34 focused core-combat tests**.
- **Four Pygame-dependent tests were skipped** because this environment has no Pygame. They cover live keyboard event handling and actual Surface rendering.
- Python syntax compilation passed.
- The measured jump increase is 12.64% for both professors.
- All artwork and every file outside game1 were compared with the pre-change baseline and are unchanged. Input translation differs only in its import of the shared action type; mappings and chords are identical.
- The new-character acceptance test uses an unnamed fixture with custom normal attack timing/reach/damage/frames, cast protection duration and a generic projectile. It is not a selectable or implemented professor.

Run locally from the inner project folder:

```powershell
py -3.12 -m unittest discover -s tests -v
py -3.12 -m unittest discover -s game1/tests -v
```

The second suite contains 107 tests total; with Pygame available, the four skipped tests should also execute.

## Local gameplay checks

1. Select each professor and enter the existing VS/fight flow. Verify the same artwork, names, HP bars and background.
2. Land single punches and kicks: existing damage, small sparks, brief upright reaction, then normal control. Neither normal should cause prone knockdown.
3. Land a bicycle, coding word and laser: verify backward movement, landing, a short grounded phase and get-up. Hold attacks/movement during recovery; they must not interrupt it. Check movement resumes afterward.
4. Jump with both professors. Check the modest height increase, unchanged horizontal speed, stage bounds and no midair re-jump.
5. Fill Benoit's gauge and activate his laser. Move the joystick left/right during the first 0.8 seconds: the marker moves while Benoit stays still. At TARGET LOCKED, the marker stops moving; verify the 0.7-second escape window and firing at the final location. Incoming attacks must not damage/cancel him during the full sequence. After recovery he must move and take damage normally.
6. Fill Bhutta's gauge and transform. Incoming attacks must not interrupt transformation. At its end, verify he is vulnerable while the four colored clones remain. Check existing clone attacks, third-hit destruction and seven-second cleanup.
7. Finish rounds, rematch, return to selection, reset and quit. Check no lingering protection, cast, clones or projectiles.
8. On the physical setup, test joystick aim and existing button chords, HP, board timer, START/KEY1, reset and serial reconnect. No FPGA/Arduino reprogramming is required by this patch.

## Remaining limitations

Live Pygame graphics/animation/audio and physical FPGA/Arduino operation were **not executed here**. Hardware-input aiming is covered by simulated existing edge counters, masks and chords, not a physical joystick test.

The existing hardware damage batching limitation remains: amounts larger than a supported single hit are sent as multiple existing packets. If the board ends the round partway through a batch, later damage is discarded by its existing rules. Near-KO/timeout trades may therefore differ from atomic keyboard-mode damage. No protocol/Verilog/Arduino changes were made to address that earlier limitation.
