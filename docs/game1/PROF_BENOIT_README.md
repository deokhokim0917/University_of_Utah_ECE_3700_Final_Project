# Professor Benoit — current version (Task 14)

**Read this section first.** Everything below it describes earlier patches (the old pixel atlas,
the joystick-aimed single laser), which Task 14 replaced. Full details:
`BENOIT_INTEGRATION_CHANGELOG.md` in the project root.

| Button | Move |
|---|---|
| Punch / Kick | **Left Punch → Right Punch → Kick** combo. It advances only on hits within 0.5 s, and the third hit knocks down. |
| DOWN (or BLOCK) | **Orange bicycle shield.** Protection starts on the press; raise → hold (one still frame) → impact → release. |
| J / BLOCK+PUNCH | **Rolling orange bicycle** (5 s cooldown). It spawns behind him, rolls, hits once (20) and keeps rolling off-stage. |
| K / BLOCK+KICK | **TRIPLE ORBITAL STRIKE** (full gauge). Strikes I and II auto-lock the opponent's current x (0.25 s warning each); Strike III is the 240 px Wide-Area Finisher (0.6 s warning). Damage 9 + 11 + 16. No manual aiming. |

- **Art:** `game1/assets/benoit/character|bicycle|satellite|vfx|portraits` plus `animation_metadata.json`.
- **Code:** gameplay is in `game1/benoit.py`; drawing is in `game1/benoit_pack_visuals.py`.

---

> Core combat update: `CORE_COMBAT_README.md` and `CORE_ARCHITECTURE.md` supersede this earlier patch guide for hit reactions, jumping, special protection and laser targeting. Normal punches/kicks now stagger without knockdown. Specials have timed protection; the laser is joystick-aimed before lock. The original artwork and move damage remain installed.

> Current version: apply `Prof_Bhutta_Combat_Patch.zip` after the Benoit patch. The roster now contains only PROFESSOR BHUTTA and Prof Benoit. Both use knockback, knockdown, get-up recovery and the same standing height. For current installation and test counts, see `PROF_BHUTTA_README.md`. The installation inventory below describes the earlier Benoit patch.

# Prof Benoit patch

This patch adds **Prof Benoit** as a playable fighter and CPU opponent, with pixel-art animation, Bicycle Rush and Orbital Laser Strike. The character-selection menu, VS portraits, fight HUD names and result text use **Prof Benoit** exactly. The game window title is **Fighter**. School/course branding has been removed from game1 Python source and its screens.

## Install: merge, do not delete the original folder

1. Close the running game.
2. Make a backup copy of your existing `game1` folder outside the project.
3. Extract `Prof_Benoit_Patch.zip` to a temporary folder.
4. Copy the extracted `game1` folder into the **inner project folder containing `launch.py`, `common`, `game1` and `requirements.txt`**.
5. Choose **Replace the files in the destination** for matching filenames. Let Windows merge the folders.
6. Keep all other existing files, especially `game1/assets/wasatch_twilight.png`. Do not delete or replace the entire project folder.

For your current folder layout, the final character module should be at:

`Utah_Arcade_Final_Integrated\Utah_Arcade_Final\game1\benoit.py`

The final sprite sheet should be at:

`Utah_Arcade_Final_Integrated\Utah_Arcade_Final\game1\assets\benoit\fighter.png`

Do not create a nested `game1\game1` folder. No FPGA recompilation is needed for this patch.

## Files to replace

Paths are relative to the inner project folder. If a listed file is absent because the earlier menu patch was not installed, add it instead.

| Path | Change |
| --- | --- |
| `game1/__init__.py` | Remove the old branding from the module description |
| `game1/main.py` | Unbranded window title; start the game1 front end |
| `game1/app.py` | Integrate abilities, damage delivery, audio, CPU and transition input protection |
| `game1/flow.py` | Correct up/down navigation for the expanded roster's second row |
| `game1/menu_input.py` | Include J/K in the input-release barrier |
| `game1/roster.py` | Add enabled Prof Benoit with factory, portraits and sprite configuration |
| `game1/screens.py` | Remove branding; add portrait fallback and alpha-aware portrait bounds |
| `game1/renderer.py` | Render the pixel fighter, separate effects, cooldown and gauge |
| `game1/tests/test_frontend.py` | Update integration checks for the expanded roster and renderer |
| `game1/CHARACTER_SELECT_README.md` | Updated menu instructions |

## New files

| Path | Purpose |
| --- | --- |
| `game1/benoit.py` | Fighter state, cooldown, gauge, bicycle and orbital objects |
| `game1/combat.py` | Arena/CPU extensions and legacy FPGA damage translation |
| `game1/ability_input.py` | New action edges and FPGA button chords |
| `game1/benoit_visuals.py` | Cached sprite animation and effect rendering |
| `game1/audio.py` | Synthesized summon, laser and impact sounds |
| `game1/assets/benoit/fighter.png` | 36-frame transparent character atlas |
| `game1/assets/benoit/effects.png` | Bicycle, satellite and impact atlas |
| `game1/assets/benoit/portrait.png` | Cinematic portrait |
| `game1/assets/benoit/animations.json` | Animation frame map |
| `game1/assets/benoit/ASSET_GUIDE.md` | Atlas layout and replacement specifications |
| `game1/assets/portraits/select/professor_benoit.png` | Selection portrait |
| `game1/assets/portraits/vs/professor_benoit.png` | VS portrait |
| `game1/tests/test_benoit.py` | Targeted mechanics, input-logic and asset tests |
| `game1/PROF_BENOIT_README.md` | This guide |

The patch does not change anything in `common`, `game2`, `tetris` or `fpga`. Existing normal movement, damage codes, health bars, background and hardware timer code are reused. Bhutta is now implemented by the subsequent combat patch.

## Start on your Windows computer

If PowerShell is currently in the outer `Utah_Arcade_Final_Integrated` folder:

```powershell
cd .\Utah_Arcade_Final
py -3.12 -m game1.main
```

If you are already in the inner folder, run only the second command. Use `py -3.12`, because your screenshot showed that the `python` alias was unavailable.

If dependencies are missing, run this in the inner folder:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 -m game1.main
```

The existing `py -3.12 launch.py fighter` command also works from the inner folder.

## Controls

| Action | Keyboard | FPGA |
| --- | --- | --- |
| Select a fighter | Arrows or WASD | Joystick |
| Confirm / skip VS after minimum delay | Enter / F / Space | Punch |
| Back in menus or at round/match results | Esc / G / Backspace | Kick |
| Move in fight | A / D | Existing joystick left/right |
| Jump | W | Existing Up |
| Punch / Kick | F / G | Existing Punch / Kick |
| Block | H / S | Existing Block / Down |
| Bicycle Rush | **J** | **Hold Block, then press Punch** |
| Orbital Laser Strike | **K**, when gauge is full | **Hold Block, then press Kick**, when full |
| Return to selection during keyboard play | R | Use Kick at the result screen |
| Next round | Enter / F | Board START / KEY1 |
| Exit | Esc during a fight; Esc then confirm on selection | Kick then Punch on selection |

J/K activate the selected professor’s own abilities. Release held controls after menu transitions. With slide switches, turn actions OFF before pressing again.

## How the abilities work

**Punch:** existing 90 ms startup, 100 ms active period, 220 ms recovery, 8 damage, 10 gauge on an unblocked hit.

**Kick:** existing 160 ms startup, 120 ms active period, 300 ms recovery, 12 damage, 14 gauge on an unblocked hit. Normal hitboxes and movement are reused; each attack has a per-fighter increasing attack ID.

**Bicycle Rush:** J starts a five-second cooldown and materializes one bicycle behind the fighter, relative to the activation direction. After a 360 ms summon, it rolls on the floor, accelerates from 430 toward 700 pixels/second, rotates its wheel animation based on distance, and expires on hit, at the boundary, or after four seconds. It deals 20 damage, or 4 when blocked, and awards 20 gauge for an unblocked hit. It cannot damage its owner. A jumping opponent can clear its independent 132-by-82 hitbox. Holding J does not repeat the skill.

**Orbital Laser Strike:** K requires 100 gauge and consumes it once. The short cut-in and satellite deploy while gameplay continues. At 800 ms the satellite stores the opponent's position. A 700 ms warning follows; the final 250 ms show charging. The 96-pixel-wide beam then fires for 500 ms at that stored position. It deals 32 damage, or 8 when blocked, at most once per cast. Moving outside the beam before impact avoids the attack. Recovery lasts 450 ms. Taking a hit interrupts the cast; consumed gauge is not refunded. KO or round transitions remove all effects.

Gauge is capped at 100; misses and blocked attacks give no gauge. The shared reaction system also grants 4 gauge for taking an original fighter’s unblocked hit; clone hits grant neither fighter gauge. Gauge/cooldown reset on each new round as well as on a new match. Skills cannot begin while stunned, attacking, airborne, blocking or defeated. Both player and CPU use the same ability rules. The CPU also gets a reaction delay before moving away from a locked beam.

All balancing constants are at the top of `game1/benoit.py`. Reticle, summon particles, trails, beam bands and shockwave geometry are drawn separately from fighter sprites. The bright beam's width matches its collision width; large cosmetic impact sparks do not extend damage range.

## FPGA behavior and limitation

Run with your actual serial port:

```powershell
py -3.12 -m game1.main --mode fpga --port COM5
```

After VS, wait for **FIGHTERS READY**, then press **board START / KEY1**. The existing protocol has no remote START command. The physical board retains its get-ready countdown, 99-second round timer, HP and scores. Keyboard mode has no round timer; its existing short get-ready sequence is retained.

The board accepts damage values 8, 12, 2 and 3. This patch translates a single 20-damage bicycle collision into existing 12+8 HITS packets, and a single 32-damage laser collision into 12+12+8 packets. Existing serial sequence numbers, acknowledgments and round filtering handle delivery; no unsupported codes are sent and Python never overwrites board HP. Blocked skill/special damage is translated similarly.

**These packets are not an atomic hardware damage transaction.** If the board ends a round during a batch, remaining damage is discarded by its existing round-state rules. A simultaneous multi-ability trade near KO/timeout can therefore resolve differently from keyboard mode, where the whole simulation step is applied atomically. Fully atomic arbitrary damage would require a protocol/Verilog extension, which this patch does not make. Physical latency, chords and round-boundary behavior need a board test.

## Validation completed here

- 59 existing project tests passed.
- 42 front-end/mechanics/asset/input-logic tests passed.
- 4 Pygame-dependent tests were skipped: the runtime does not have Pygame, and package downloads are blocked.
- Python syntax compilation passed.
- All 36 fighter cells and 12 effects cells were checked for visible artwork; PNG alpha channels and atlas dimensions were checked.
- No branding strings remain in game1 runtime Python files.
- No unchanged FPGA files, cache files or other games are included.

Actual Pygame rendering, live keyboard/window input, sound playback, seven-inch-LCD readability and physical FPGA operation were not executed here. The sprite atlases and portrait were visually inspected, but animation alignment should be reviewed in the running game.

## Test on your computer

1. Run the automated suites from the inner project folder:

```powershell
py -3.12 -m unittest discover -s tests -v
py -3.12 -m unittest discover -s game1/tests -v
```

The current suite count and validation limits are recorded in `PROF_BHUTTA_README.md`.

2. Launch the game. Move right to the **Prof Benoit** tile. Confirm him; check his portrait and exact name on selection, VS, HUD and results. Try selecting **PROFESSOR BHUTTA** too.
3. Check idle/walking in both directions, jumping, crouch/block, F punch and G kick. Press J facing both directions. Check the bike starts behind him, stays upright/on the ground, spins its wheels and damages once.
4. Hold J for longer than five seconds: no repeat should occur. Release and press again after READY. Miss a bicycle and check it cleans up and grants no gauge.
5. Land unblocked normal attacks to fill the gauge. Ten punches give 100 gauge. Press K early to confirm it is unavailable; when full, press K and verify it empties only once.
6. Check the cut-in, satellite deployment, TARGET LOCKED warning, beam and impact. When the CPU uses the special, move after target lock to dodge. Confirm the target position stops following you.
7. Complete rounds, rematch and return to selection. Check full health, starting positions, zero gauge, ready skill and no leftover bicycle/laser effects. Close the window normally.
8. On FPGA, use Block+Punch and Block+Kick and verify the board HP, timer, START/KEY1, resets and disconnect recovery. Test a special near KO and near timer zero to assess the batching limitation above.
9. Check the seven-inch display: names, warning, cooldown and gauge should remain readable. F1 shows the original fighter collision boxes; projectile/beam hitboxes are fixed by the constants above.

Optional automated demo captures:

```powershell
py -3.12 -m game1.main --demo --smoke 110 --mute --screenshot vs_check.png
py -3.12 -m game1.main --demo --smoke 450 --mute --screenshot fight_check.png
```

The demo now selects Prof Benoit automatically. It does not bypass cooldown or gauge requirements.
