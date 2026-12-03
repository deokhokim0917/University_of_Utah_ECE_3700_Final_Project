# Professor Bellows

Character ID `professor_bellows`, display name **PROFESSOR BELLOWS**. Selectable in versus (PvP and vs CPU) and Training Mode.

**Task 10:** he is now drawn entirely from the supplied named animation pack in `game1/assets/bellows/`. The old atlases are gone; only `bellows_portrait.png` is kept. His signature mechanics are preserved: the **Foam Wedge** guard, the **Logic-Gate Turret** and the **Giant Speaker** ultimate.

## Controls (unchanged mapping; four actions plus guard)

| Action | Keyboard | FPGA board |
|---|---|---|
| Basic Attack (combo) | F (punch), G (kick) | PUNCH, KICK |
| Basic Skill: Logic-Gate Turret | J | BLOCK + PUNCH |
| Ultimate: Giant Speaker Construction | K | BLOCK + KICK |
| Block (Foam Wedge) | **S / DOWN**, or H | joystick **DOWN**, or BLOCK |

- No input was remapped, and no FPGA, Arduino or UART code was touched.
- Blocking with DOWN already worked engine-wide: `mask & (BLOCK | DOWN)`.
- The BLOCK button / H key still works too, because the board also uses it as the modifier for skill and ultimate.
- There are only four action groups; the requested separate "Special Ability" maps onto the same Skill and Ultimate buttons every professor uses.

## How he plays

| Input | What happens |
|---|---|
| **Punch → Punch → Punch** (or Kick for any follow-up) | **LEFT PUNCH → RIGHT PUNCH → KICK.** Each step needs the previous hit to *connect* and the next press within **0.5 s**. A press during the punch is buffered and cancels its recovery. A miss, a block or being hit resets the combo. Single punches only stagger; the third hit (`kick_finisher`) knocks the opponent back and down. Kick on its own is a plain kick. Timing is identical to Bhutta's Task 9 combo (shared `note_normal_result` arena hook). |
| **Block (DOWN)** | Shared guard rules and damage reduction (chip only), with no foam HP and no invulnerability. Visual sequence: `foam_shield_activation` (0.16 s) → `foam_shield_hold` loop → on every blocked hit, `foam_shield_impact` (the wedge compresses, frames 1–2, then springs back) plus `vfx/foam_shield_impact` at the wedge's front face → `foam_shield_recovery` when released. The wedge is a separate attachment held in his hands, facing the attacker, in both directions. There are no lightning or energy effects on blocks or physical attacks. |
| **Skill: Logic-Gate Turret** | Unchanged gameplay. Instant placement 72 px ahead, with no cast or movement lock. The direction locks at placement. It fires exactly two shells (12 dmg / 6 chip) at turret ages 0.35 s and 1.15 s, then vanishes. Two slots; each recharges for 5 s only once its own turret is gone. Shown with `turret_deployment` (body gesture plus deployment dust), turret `deploy/idle/charge/fire/cooldown` poses, `turret_charge` → `turret_muzzle` → `turret_projectile` + trail → `turret_impact`. After the second shot the turret is already gone and recharging; the cosmetic `disappear` frames are a sprite effect only. |
| **Ultimate: Giant Speaker Construction** | Needs a full gauge and one of his own turrets within 190 px (otherwise nothing is spent: `FULL GAUGE REQUIRED`, `DEPLOY A TURRET`, `MOVE CLOSER TO TURRET`). |

## Ultimate sequence

1. **Select and reserve** the nearest eligible turret (exactly as before). Bellows' working spot is 95 px behind it (`work_x`). His casting position is a further `STEP_BACK` = 60 px back (clamped to the arena).
2. **Construction: a 2.0 s world-freezing sequence.** The opponent, shells, timers and particles are paused; the cast is protected.
   - **0.00–0.50 s:** the shared portrait cut-in band (the existing cut-in system) over `ultimate_activation`. The consumed turret opens into a frame (speaker `assembly` frames).
   - **0.50–2.00 s:** `construction_timeline.json` mapped onto 1.5 s:
     - draw hammer, with the empty speaker `frame`;
     - **two hammer strokes**: the side panel and the cones are lowered in and fixed (`partial` 0→1→2), each stroke with `hammer_impact` + `construction_sparks`;
     - draw wrench;
     - **wrench tightening**: `final_assembly` with the bolt/washer sequence at the work point;
     - completion: `complete` speaker;
     - **step back**: Bellows walks from `work_x` to his casting position while the speaker's charge rings start.
   - The hammer and wrench are separate attachments taken from the metadata.
   - Sound cues: construct, hammer_hit ×2, wrench_ratchet ×2, cable, construct, speaker_charge.
3. **Discharge (2.35 s cast, protected; timings unchanged):**
   - **Charge:** speaker `charge` + `speaker_charge` rings (0–0.15 s). Bellows points at the speaker (`sonic_blast_reaction`).
   - **Blast:** speaker `fire` frames and `sonic_blast` from the emission tip, then the speaker `vibrate` loop and a looping `sonic_wave`. The visible wave is always scaled to the authoritative front, so the picture never implies a bigger hitbox.
   - Light `screen_distortion` ripples over the wave; `floor_dust` along the floor.
   - **One** damage event: 32 dmg, or 8 chip on block; `sonic_impact` on the confirmed hit and at the wall.
   - The wall pin, carry, hold and release are unchanged (`SonicPin`).
   - At 2.10 s: `sonic_dissipation`, speaker `disappear`, Bellows `ultimate_recovery`.
4. **Cleanup:** the speaker requires its own cast id, so it is removed on cast end or cancel, on KO and on round reset. Turrets, shells, combo state and the deployment pose are all reset by `clear_round_effects()`.

## Constants (`game1/bellows.py`)

| Constant | Value |  | Constant | Value |
|---|---|---|---|---|
| `COMBO_WINDOW` | 0.5 s | | `CONSTRUCTION_SECONDS` | **2.0** (was 1.4) |
| `lpunch` / `rpunch` | 6 / 7 dmg, HIT, 0.20 s stun | | `ACTIVATION_END` | 0.50 s |
| `kick_single` / `kick_finisher` | 10 HIT / 11 KNOCKDOWN | | `STEP_BACK` | 60 px |
| `TURRET_SLOTS` / recharge | 2 / 5.0 s | | `SONIC_PROFILE` | 32 dmg, 8 chip, 0 gauge |
| shots | 0.35 s, 1.15 s | | `WAVE_START` / `PRESSURE_END` / `SONIC_SECONDS` | 0.15 / 2.10 / 2.35 s |
| `SHELL_PROFILE` | 12 dmg, 6 chip | | `ULTIMATE_RADIUS` / `BUILD_OFFSET` | 190 / 95 px |

All damage values (6, 7, 10, 11, 32 and chips 2/8) are 0 or ≥ 2, so they map onto the existing FPGA damage packets.

## Art (`game1/assets/bellows/`, see `BELLOWS_ASSETS_README.txt`)

- `character/<anim>/frame_NNN.png`: 768x640 canvas with ground anchor (384, 600), facing right, no baked-in equipment. Drawn at one scale: 162/550.
- `equipment/`: foam wedge (grip 80,256), hammer and wrench (grip 256,320), turret (scale 162·0.6/300), speaker stages (scale 162·1.8/660).
- `vfx/`: effects at a 512 centre anchor. The sonic wave and blast use the left emission tip (80, 230).
- Attachments follow `animation_metadata.json`: behind-body tools, then the body, then the front foam. When flipped, attachments are mirrored around the body anchor.
- To replace the art, keep the folder and metadata format and overwrite the PNGs and `animation_metadata.json`. Display scales and VFX sizes are the constants at the top of `bellows_visuals.py`.
- The 24-frame `ultimate_construction` montage is shipped but not loaded, because the per-phase animations are used instead.

## Task 13 note

`assets/bellows/character/ultimate_construction/` (the pack's 24-frame convenience montage) was never loaded:
the construction is drawn from its separate parts, and `test_bellows` asserts the montage is not duplicated.
It was moved to `_archive_unused_task13/` in the project root (outside the game folder) to reduce the package
size. Copy it back to restore it; no code refers to it.
