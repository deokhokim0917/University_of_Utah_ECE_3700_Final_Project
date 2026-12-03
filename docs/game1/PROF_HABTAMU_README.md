# Professor Habtamu — The Muscle Professor

Third playable professor, built on the existing shared systems (`ProfessorFighter`,
`AbilitySpec`, `AttackProfile`, protected casting, cut-in director, Training Mode). No
hardware, UART, Quartus or button-mapping change. Same controls as the other professors:
J / BLOCK+PUNCH = skill, K / BLOCK+KICK = special.

## Current balance (2026-12-03)

These values replace the older numbers in the rest of this file.

| Value | Before | Now |
|---|---|---|
| Volleyball Spike damage | 16 (launch 6 + spike 10) | **24 (10 + 14)** |
| Volleyball Spike cooldown | 7.0 s | **5.0 s** |
| Muscular damage multiplier | ×1.25 | **×1.5** |
| Muscular punches / kicks | 8 / 9 / 13 / 14 | **8 / 10 / 14 / 15** |
| Muscular spike / Ground Slam | 21 / 10 | **36 / 15** |
| Punch reach (1st / 2nd) | 66 / 70 | **72 / 74** |

Muscle form (15 s, speed ×1.4, jump ×1.2), slam reach and spike range are unchanged.

## Task 13 balance patch and fixes

Before → after (all values from `habtamu.py`; see `CODE_FIX_CHANGELOG.md` in the project root):

| Value | Task 12 | Task 13 |
|---|---|---|
| Volleyball Spike damage | 20 (launch 8 + spike 12); 30 while muscular | **16 (launch 6 + spike 10)** in both forms |
| Volleyball Spike cooldown | 5.0 s | **7.0 s** |
| Muscular damage multiplier | ×1.5 on punches, kicks, spike and slam | **none (×1.0)** |
| Muscular punches / kick | 9 / 11 / 15 / 17 | **6 / 7 / 10 / 11** (same as normal form and the other professors) |
| Landing shockwave (Ground Slam) | 12 HP, push 300 px/s, reach ±120 px | **8 HP, push 200 px/s, reach ±100 px** (VFX width follows the reach) |
| Muscle form, speed, jump | 15 s, ×1.2, ×1.2 | unchanged |

Still exactly one slam check per genuine landing, one damage event per spike contact. The muscular spike
keeps its stronger visuals (special impact tier); only the damage bonus is gone.

* **Waiting students** hold one static idle frame (`WAITING_FRAME = 0`), so their heads no longer nod.
* **Instant guard visual:** the gameplay guard was already active on the press. The grab animation now
  starts at its first *attached* frame (a student is in front on the very first guard frame) and plays
  1 → 2 → 3 in 0.09 s (was 0 → 3 in 0.16 s). Random selection per block, no reroll while held, release ends
  the guard at once (all unchanged and tested).

## Task 12 summary

- **Art:** the named pack in `game1/assets/habtamu/` (see `HABTAMU_ASSETS_README.txt` and `animation_metadata.json`).
  - 31 normal and 29 muscular body animations.
  - 6 animations for each student.
  - 15 effects, including the 6-frame volleyball wall impact.
  - The two portraits are kept.
- **One scale for everything:** 162/550 for every body and student frame, in both forms. The muscular art already contains its bulk. The students are drawn at their playable-character height and are never resized.
- **Anti-jitter, the main fix.** The supplied keyframes drift inside their canvas: idle slides about 41 px and a kick about 48 px at game scale. This is also the cause of the Fatemeh shaking.
  - `game1/tools/build_stabilization.py` measured every frame once and wrote `stabilization.json`.
  - The renderer adds that per-frame horizontal correction to the frame, its contact points and its hand points, mirrored with facing. Planted poses pin the rear heel, moving or airborne poses pin the torso, and guard holds use half of each.
  - World position, collision and physics never use image sizes. Frames are cropped to their visible pixels to save memory, but each keeps its own anchor, so cropping never moves a drawing.
  - Measured in the tests on the actual drawn pixels, after the fix:
    - idle: heel ≤ 2 px, torso ≤ 6 px (breathing);
    - idle → punch → punch → kick → idle: heel ≤ 5 px;
    - student shield hold: ≤ 5 px. It was about 30 px with the pack's raw root offsets.
- **Combo:** LEFT PUNCH → RIGHT PUNCH → KICK. It is hit-confirmed with a 0.5 s window, and the third hit knocks down. A miss, a block or an interruption resets it. (Task 13: no muscular damage bonus any more.) The rules are the same as Bhutta's, Bellows' and Fatemeh's.
- **Muscle form:** lasts **15 s**, counted after the protected 1.3 s cast.
  - If it expires during an attack or the spike, the stats revert at once, but the deflate animation waits until that action ends.
  - The deflate uses `transformation_end` → `return_to_normal` plus the expiration and dissipation effects.

## Art (pre-Task 12, superseded)


All artwork is the supplied set in `game1/assets/habtamu/` (see `readme.txt` there). Crop
boundaries are proportional (`round(col * width / cols)`), as the asset guide requires.

| File | Used for |
| --- | --- |
| `habtamu_normal_6x6.png` / `habtamu_muscle_6x6.png` | Combat frames (same 36-frame mapping). One fixed scale per form: normal = 162 px standing, muscle = 1.06x. |
| `habtamu_transformation_4x2.png` | The 8-frame transformation, scaled from normal height (frame 0) to muscular height (frame 7). |
| `companion_denim_4x3.png` = **Junho**, `companion_glasses_4x3.png` = **Deokho** | Human Shield companions (one shared scale, 150 px). |
| `habtamu_effects_4x5.png` | Launch, spike, wall impact (mirrored for the left wall), ground slam, transformation burst. |
| `habtamu_portrait.png` | Select tile, select preview, VS screen. |
| `habtamu_muscle_portrait.png` | MUSCLE TRANSFORMATION cut-in (face close-up + red double-biceps silhouettes). |

Hand and collar attachment points for the shield were measured on frames 10/11/30 and on
companion frames 4-10 (`HAND_POINTS`, `COLLAR_POINTS` in `habtamu_visuals.py`).

## Volleyball Spike (skill)

* Activates only if the opponent is alive, hittable and within 135 px horizontally / 90 px
  vertically. Otherwise nothing happens: no animation, no pull, no cooldown, no damage.
* One automatic 1.15 s cast: 0.14 s launch (8 dmg, knock-down launch) → 0.20 s Habtamu jumps
  and tracks → 0.52 s spike (10 dmg, Task 13) → opponent flies to the far wall at 1500 px/s → wall
  impact (effect, dust, shake) → falls → existing knockdown and get-up.
* Total 16 damage (Task 13; it was 20) and a 7 s cooldown (Task 13; it was 5 s); each contact has a
  unique hit ID, so it can damage only once.
* The spike connects only through a combo token that the launch gave the opponent, so the
  shared invulnerability rules stay intact. Protected or invulnerable opponents are never
  launched. A blocked launch deals chip damage only and the spike whiffs.
* If the cast is interrupted, Habtamu falls normally and the opponent lands normally.

## Muscle Transformation (special)

* 100 gauge. Cut-in "PROFESSOR HABTAMU / MUSCLE TRANSFORMATION", then a 1.3 s protected
  animation (shirt tears at 0.65 s). Protection ends exactly when the animation ends.
* The muscular state then lasts **15.0 s of simulation time** (Task 12; it was 10 s before).
  Cut-in, pause, hit-stop and the animation never count. It cannot be re-activated or
  extended while active; the gauge is not consumed by a rejected press.
* While muscular: walk speed x1.2, jump height x1.2 (jump speed x sqrt 1.2, no double jump), the
  Ground Slam, and stronger spike visuals. Task 13 removed the x1.5 damage bonus (it was punch 9,
  spike 12+18, slam 12): damage is the same in both forms.
* Expiry restores all stats and shows a short smoke transition.

## Ground Slam (passive while muscular)

A genuine player jump (jump input, at least 0.12 s airborne) that lands while armed creates
the pack's landing impact, dust and expanding shockwave (drawn exactly 200 px wide = the hit
reach) and one 8-damage knockback hit (Task 13: ±100 px, push 200 px/s; low targets only; at most once per landing
event). Walking, idling, position corrections and the automatic volleyball jump never trigger it
(the spike already is the attack).

## Human Shield (blocking animation)

Purely visual on top of the unchanged block rules: DOWN (or BLOCK) guards on the very first
frame, with the same chip damage and guard stun, and releasing ends the guard at once.
Junho and Deokho wait behind Habtamu (74 / 118 px; +14 px while muscular).

**Selection.** When a block starts, one student is chosen at random (50/50, unseeded) and kept
for the whole sequence. There is no alternation and no reroll while DOWN is held.

**Sequence (Task 12).**

1. Grab: `block_student_grab` + `surprised_grab`, 0.16 s of art. The guard is already active.
2. Hold: `block_student_hold`, looping only the two calm hand frames, with `pitiful_shield_hold`.
3. Impact: `block_student_impact` + `distressed_shield_impact` + `student_shield_impact`, then
   back to the same hold spot.
4. Release: `relieved_recovery` at the shield spot (`SHIELD_FRONT` 86 / 94 px), then
   `return_to_waiting` back to the slot.

**Grip.** The held student is pinned so that its measured grab point sits on Habtamu's drawn
hand, using the `shield_attachments` table. The hand is then redrawn over the shoulder from the
same body image, with a circular patch.

**Drawing rules.** A student is never drawn twice in one frame, and is never resized. The
students are not fighters: no hitbox, no HP, no collision, never selectable. Playable Junho and
Deokho are untouched.

## Shared changes (backward compatible)

* `professor.py`: `speed_scale` (default 1.0); optional `juggle_token` / `carry` /
  `reaction_events` combo hooks; `receive_hit(..., follow_up=None)`. Also, a fighter KO'd in
  mid-air now drops to the floor instead of freezing in the air.
* `combat.py`: `combo_strike()`; `apply_impact(..., follow_up=None)`; reaction-event handling;
  per-character CPU skill distance (`cpu_skill_distance`, default unchanged).
* `impact_fx.py`: `sprite_event()` for character-drawn effect sprites.
* `renderer.py` / `training_stage.py`: optional `draw_foreground` pass after the fighters.
* `training.py` / `training_stage.py`: a launch-type hit makes the anchored dummy spring up
  and settle.
* `audio.py`: synthesized cues for spike, wall, slam, flex and tear.

Damage, cooldowns and abilities of Bhutta and Benoit are unchanged.
