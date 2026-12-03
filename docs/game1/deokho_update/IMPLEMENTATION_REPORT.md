# Deokho ability update — ATTENTION! and WRONG ANSWER!

Implemented 2026-11-23 against the local `game1` folder, which was the source of truth. The art comes from
`Deokho_Complete_Ability_Assets.zip` and was copied unchanged. The previous asset ZIP turned out to be
byte-identical to `game1/assets/deokho/`, so nothing in it needed restoring. The gameplay and rendering
code was written fresh for the current game. The `Game1_Deokho_Update.zip` code mentioned in the asset
readme was never supplied and was not used.

Backup of every pre-change source, doc and test file: `../_backup_pre_deokho_2026-11-23/` (sits next to
the project folder).

## 1. Changelog

### New files
| File | Purpose |
|---|---|
| `game1/deokho_commands.py` | ATTENTION! / WRONG ANSWER! gameplay: one-time guard snapshot, the command hold, flight, answer window, branches, stamp |
| `game1/deokho_command_visuals.py` | `DeokhoCommandVisuals(DeokhoVisuals)`: command frames, push-ups (`claims_fighter` hook), bubbles, timer, captions, darkening, stamp, cut-in theme `drill` |
| `game1/assets/deokho_commands/**` | 35 PNGs plus `animation_manifest.json`, copied unchanged from the asset ZIP |
| `game1/tests/test_deokho_commands.py` | 32 tests (see §5) |
| `docs/deokho_update/*` | This report, `pushup_checklist.csv`, and manifests copied from the asset ZIP |

### Edited files (small, additive)
| File | Change |
|---|---|
| `game1/deokho.py` | `skill_spec` → `attention` and `special_spec` → `wrong_answer`, spawned through `spawn_effect`. EMP / Black Dragon specs kept as `LEGACY_*`, along with their classes. `skill_label` changed to "ATTENTION!". The ultimate is refused if the opponent is inside its own protected cast. `end_cast_at` and the vulnerable-finish logic now apply to any Deokho cast. The combo chain is unchanged. |
| `game1/professor.py` | Adds the `command_hold` attribute. While it is set, the holder's `hold()` replaces the fighter's own update. It is cleared on round reset and KO. It is inactive in all ordinary play. |
| `game1/combat.py` | `AbilityArena.guard_snapshot` (each fighter's guard before the step's updates) and `command_controls` (the step's controls). `AbilityCPU` answers through `cpu_controls` while it is held. |
| `game1/roster.py` | Deokho `visual_class` → `game1.deokho_command_visuals:DeokhoCommandVisuals`. The cut-in becomes a portrait cut-in titled "WRONG ANSWER!" using the original portrait. |
| `game1/audio.py` | 12 new synthesized cues (`DEOKHO_COMMAND_CUES`). They are generated after all existing cues, so every existing sound keeps its seed. |
| `game1/DEOKHO_README.md` | New ability sections; the EMP / Black Dragon sections were replaced by a "Legacy" note. |
| `game1/tests/test_deokho.py` | The 19 EMP / Black Dragon tests were removed (those abilities can no longer be triggered). The cinematic test was updated. The training test's budget went from 8 s to 11 s (the ultimate now contains the mandatory 3 s answer window). |
| `game1/tests/test_task16.py` | The expected Deokho `visual_class` was updated to the new subclass. |

### Untouched
- `game1/deokho_visuals.py`, which holds the parachute entrance, tactical shield and basic-attack rendering. It is byte-identical (pinned by a test).
- All original images, including `game1/assets/deokho/*`.
- Other characters' code and art.
- `common/`, `fpga/`, `arduino/`, `tetris/`, `game2/`.
- UART code, pin mappings and input mappings.

## 2. Animation manifest

All new images face **right**. For left-facing fighters the image and its anchor are flipped together. The
stamp is never mirrored. Anchors are the feet / ground point and are given in source pixels; rendered
size = source × scale.

### Deokho (new frames)
| Key | File | Source px | Scale | Rendered px | Anchor (src) |
|---|---|---|---|---|---|
| whistle_raise | `deokho_whistle_raise.png` | 418×314 | 0.591241 | 247×186 | (209, 299) |
| whistle_blow | `deokho_attention_whistle.png` | 314×314 | 0.591241 | 186×186 | (173, 299) |
| kick_tuck | `deokho_kick_tuck.png` | 418×314 | 0.591241 | 247×186 | (209, 299) |
| kick_extended | `deokho_kick_extended.png` | 418×314 | 0.591241 | 247×186 | (209, 299) |
| judgment | `deokho_judgment.png` | 418×314 | 0.591241 | 247×186 | (209, 299) |

Scale check: whistle_raise visible height 275 px × 0.591 = **162.6 px**. That matches `COMBAT_HEIGHT = 162`
in `deokho_visuals.py`.

### Effects
| Key | File | Source px | Scale | Anchor | Mirrored |
|---|---|---|---|---|---|
| wave | `deokho_attention_soundwave.png` | 256×256 | 0.5 × (0.55→1.45 grow) | (128, 128) | with Deokho |
| stamp | `deokho_wrong_answer_stamp.png` | 512×256 | 0.65 (squash 1.12×0.78 at impact) | (256, 128) | never |

### Original Deokho frames reused (`deokho_fighter_6x6.png` = body, `deokho_abilities_4x4.png` = ability)
| Frame | Used for |
|---|---|
| body 0, 1, 2 (cycle 0-1-2-1) | whistle preparation (0) and recovery into the fighting stance |
| body 7 | dropping to the floor after the kick |
| body 8 | launch crouch; landing crouch |
| ability 14 | pointing at the opponent (question, answer, branch) |
| ability 15 | military finishing pose (WRONG ANSWER recovery) |

### ATTENTION! timeline (cast seconds)
| Time | Deokho frame | Event |
|---|---|---|
| 0.00–0.12 | body 0 | guard snapshot read once; resisted or confirmed (the opponent is held) |
| 0.12–0.26 | whistle_raise | `whistle_raise` sound |
| 0.26–0.54 | whistle_blow | "ATTENTION!" shout; three sound waves (0.45 s each, 0.09 s apart); `whistle` sound |
| *resisted* 0.54–0.66 | whistle_raise | "RESISTED!" over the opponent |
| *resisted* 0.66–0.78 | body 0-2 | cast ends at 0.78; 5 s cooldown |
| *confirmed* 0.54–0.59 | body 8 | launch |
| *confirmed* 0.59–0.66 | kick_tuck | takeoff: rises to the flight height |
| *confirmed* travel (0.30–0.90 s) | kick_tuck for the first 25 %, then kick_extended | x eases toward the held opponent (≈1100 px/s); y = target feet − 56 |
| hit + 0.00–0.08 | kick_extended | one strike: 16 damage, knockdown, shake, hit-stop 0.07 s |
| hit + 0.08–0.22 | body 7 | drops to the floor, 34 px recoil |
| hit + 0.22–0.34 | body 8 | landing |
| hit + 0.34–0.50 | body 0-2 | cast ends; vulnerable from the hit onward |

### WRONG ANSWER! timeline
| Phase | Length | Deokho | Opponent (own renderer unless noted) |
|---|---|---|---|
| cut-in | 0.85 s (paused) | portrait band | – |
| question | 0.65 s | ability 14 | hit frame (startled); bubble greyed |
| answer | ≤ 3.00 s exactly | ability 14 | idle; YES/NO bubble live, timer bar |
| branch | 2.80 s (every branch) | ability 14 + caption | YES: hit frame + sweat; NO: push-ups (below); timeout: idle + "?" |
| judgment | 0.24 s | judgment | hit frame; arena darkens |
| stamp drop | 0.30 s | judgment | stamp falls (ease-in), shadow grows |
| impact | instant | judgment | 32 damage once, knockdown, hit-stop 0.12 s, shake, flash |
| recovery | 0.70 s | judgment 0.35 s → ability 15 → stance | the shared knockdown / get-up |

## 3. Push-up animation (all opponents)

Source canvas 896×640, scale 0.294545 (rendered 264×189), anchor (448, 600) at the fighter's x on the
floor. This is the same world scale as the other fighters' packs (162/550).

| Frame | Pose | Bounding box top in source (Bhutta example) |
|---|---|---|
| 000 | kneeling / getting down | 290 |
| 001 | top (arms extended) | 284 |
| 002 | middle | 346 |
| 003 | bottom | 411 |

Order: 0 (0.30 s), then [1, 2, 3, 2, 1] × 3 (0.12 s each), then 3 held (0.45 s) until the stamp lands.
That is 2.55 s. The branch also includes a 0.25 s standing reaction first, using the opponent's own hit
frame. Three push-up grunts play, one at the bottom of each repetition.

**Checklist:** `pushup_checklist.csv` lists every opponent. In short:

| Opponent | Folder | Frames | Integrated | Verified |
|---|---|---|---|---|
| Professor Bhutta | `pushups/bhutta/` | 000–003 | yes | headless render, both facings, all 4 frames; gameplay all branches |
| Professor Benoit | `pushups/benoit/` | 000–003 | yes | same |
| Professor Habtamu | `pushups/habtamu/` | 000–003 | yes | same |
| Professor Habtamu (muscular form) | `pushups/habtamu_muscular/` | 000–003 | yes (picked when `f.muscular`) | asset load and vertical motion only |
| Professor Bellows | `pushups/bellows/` | 000–003 | yes | headless render, both facings, all 4 frames; gameplay all branches |
| Professor Fatemeh | `pushups/fatemeh/` | 000–003 | yes | same |
| Junho | `pushups/junho/` | 000–003 | yes | same |
| Deokho | – | – | n/a | mirror matches are disabled in the roster |

Other reaction poses (startled, fear, hesitation, knockdown, get-up) are each opponent's **own existing**
frames, drawn by its own renderer. No new reaction sprites were supplied for these. The effects layered
on top ("!", sweat drops, blush lines, "?" marks) are drawn in code.

## 4. Controls
- **Deokho:** SKILL = ATTENTION! (keyboard J / FPGA skill edge), SPECIAL = WRONG ANSWER! (K / FPGA special
  edge). These are the existing inputs, unchanged.
- **Defender:** LEFT = YES, RIGHT = NO, PUNCH confirms. Player 1 keyboard: A / D / F. Player 2 Arduino:
  joystick left/right plus punch. Only the defender's slot is read; a highlighted choice alone does not
  count.
- **CPU defender:** picks YES, NO or timeout, highlights after 0.7 s and confirms at 1.25 s, using the same
  controls.

## 5. Test results (executed with Python 3.12.10 and pygame 2.6.1 on this PC)
- **`game1/tests` (all modules):** 538 tests, 20 failures and 3 errors. These are exactly the same tests
  that failed before any change (baseline: 525 tests, 20 failures, 3 errors). They are pre-existing
  fingerprint, countdown and hardware-hash checks.
- **`tests/` at the project root:** 66 tests with 4 failures. The same 4 failures happen against the
  pre-change backup copy.
- **`test_deokho_commands.py`:** 32 / 32 pass. They cover:
  - **ATTENTION!**
    - resisted outcome: zero damage, no movement, no kick, cooldown;
    - confirmed outcome: visible flight with more than 30 airborne frames and travel only toward the
      target, then exactly one 16-damage event;
    - nothing escapes it: a late block, a late jump, running away, or attacks / skills afterwards;
    - far side and both arena edges;
    - airborne and knocked-down targets;
    - slot-order independence, in both directions;
    - the correct frames (raise → blow → tuck → extended → original stance).
  - **WRONG ANSWER!**
    - question → answer phases;
    - LEFT selects YES and RIGHT selects NO; a highlight alone is not an answer;
    - PUNCH with no selection is ignored;
    - the attacker cannot answer;
    - the timeout lands at exactly 3.000000000 s; a confirm 0.02 s before the deadline still counts;
    - all three captions;
    - the NO branch plays the push-ups (frames 0, 1, 2, 3; three repetitions) without damage;
    - **6 opponents × 3 branches → 32 damage each**, from one damage event, ending in a knockdown, with the
      hold and lock cleared afterwards;
    - all branch lengths are identical;
    - the held defender cannot move, jump or attack;
    - CPU YES / NO / timeout work, including CPU push-ups;
    - Deokho as player 2 against a human defender;
    - refused while the opponent is in a protected ultimate;
    - cleanup on round reset.
  - **Other**
    - Training mode with the dummy;
    - full rendering of all phases for every opponent, facing both directions;
    - the push-ups are claimed and drawn;
    - every opponent's push-up frames exist and move vertically;
    - original Deokho art and `deokho_visuals.py` hashes are unchanged.
- **Regression tests that still pass:** the existing Deokho entrance-timing, combo, shield and visual
  tests (except the entrance test that already failed in the baseline), plus every other character's suite.
- **Real game window (not headless), keyboard mode, audio on:**
  - `--demo --demo-character deokho_kim --smoke 4800` ran with a logging wrapper.
  - The CPU-driven demo fired ATTENTION! (confirmed, 1 damage event) and WRONG ANSWER! (YES and
    timeout branches, 1 damage event each).
  - The process exited with code 0.
  - A screenshot from the live window was checked.

## 6. Known limitations
- **No human play-test yet.** I did not play the game by hand with a keyboard or with FPGA / Arduino
  hardware. Hardware input was checked by reading the code only (it uses the same `ActionControls` mask
  and punch edge).
- **Reaction poses are reused, not new art.** Startled, fear and hesitation use each opponent's own
  hit / idle frames plus drawn effects; no new reaction sprites were supplied for them.
- **Forced upright.** A knocked-down opponent is snapped upright when commanded ("attention!"). This is
  instant, with no transition frames.
- **Habtamu muscular push-ups only checked as assets.** The muscular-form push-ups are wired in, but no
  test renders them during a live muscular form.
- **Original sounds are not voice clips.** The whistle, shouts and stamp are synthesized tones / noise.
- **Pre-existing failures are unchanged.** The baseline failing tests (countdown / entrance state,
  hardware file hashes, asset-count fingerprints) were not fixed, because they are outside this task.
