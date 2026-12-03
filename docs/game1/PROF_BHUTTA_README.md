# Professor Bhutta (complete rework, Task 9)

## Task 13 fixes

- **FPGA board guard restored.** Blocking draws a DE10-Lite-style board in front of his crossed forearms.
  It has a blue PCB, a MAX 10 chip, a 7-segment display reading `C0dE`, LEDs, switches, buttons, a GPIO
  header and USB/VGA connectors.
  - It is code-drawn with pygame primitives in `game1/fpga_board.py`; no image files were added or generated.
    The current asset pack has no board (the original board was baked into the retired `fighter.png` atlas).
  - It is placed per frame at the stabilised forearm grip, held still during the guard, and tilted toward
    the opponent.
  - The face is never mirrored, so the display reads correctly both ways. It flashes on a blocked hit.
- **Shadow Clone guaranteed targeting.** Three things made clones miss:
  1. Clones overlapped, so a clone's punch landed while the target was still in the previous clone's hit
     reaction, when it can't be hit.
  2. The target walked or jumped out of the fixed attack box after the clone stopped.
  3. The 2.4 s run limit dissolved clones that could not catch up.

  Now each clone:
  - is locked on the opponent (never Bhutta, never an invalid index);
  - lunges into striking distance during its wind-up, and up to an airborne target's height;
  - waits its turn while the target can't legally be hit;
  - strikes the locked target through `arena.combo_strike`, which keeps the same blocking, invulnerability,
    protection and KO gates.

  If the run limit is reached, the clone shadow-steps beside the target instead of dissolving. A clone
  that has started its wind-up can no longer be swatted away; before that it is still destructible.
  Every clone still has one unique hit ID: one damage event, 6 dmg each (24 max).
  Measured: 4/4 hits against an idle, running, jumping or cornered target, and 4/4 blocked against a
  blocking one (chip only).
- **1×4 DEMUX restored.** When the clones spawn, a compact DEMUX block appears above him:
  - a single input from his hand goes into the block, which has four outputs `O0`-`O3`;
  - each output is wired to its own clone, with signal pulses as each clone materialises;
  - select bits `S1 S0` are shown.

  It is facing-aware, its text is never mirrored, it fades after 1 s and the arena clears it on reset.
- **Anti-drift:** the punches and kick drifted 16-21 px inside their animations. Bhutta now uses the same
  per-frame stabilisation as Habtamu and Fatemeh (`assets/bhutta/stabilization.json`, body and clones).


Bhutta now uses the supplied `Bhutta_Complete_Assets` package:
- 105 character frames
- 28 independent shadow-clone frames
- 48 VFX frames

They live in `game1/assets/bhutta/character|clones|vfx`, with `animation_metadata.json`. The asset README is
kept as `BHUTTA_ASSETS_README.txt`. The old 6×6 `fighter.png` atlas, `animations.json` and `ASSET_GUIDE.md` are
removed. The select, VS and HUD portraits are unchanged.

| File | Role |
|---|---|
| `game1/bhutta.py` | Gameplay: three-hit combo, SYNTAX ERROR, independent `ShadowClone` entities, `CloneManager` |
| `game1/bhutta_visuals.py` | Named-animation renderer (`AnimationLibrary`), clone/VFX drawing, cut-in theme `shadow` |
| `game1/tests/test_bhutta.py` | 34 tests: combo, skill, clones, assets, scale, flipping, state→animation mapping |

## Rendering
- **Scale:** every character and clone frame uses the single scale 162 / 550 and the common anchor (384, 600)
  from the asset README. Frames are never individually rescaled or re-anchored, so jumps, knockback and prone
  poses keep their authored clearance.
- **Facing left:** the image and its anchor are mirrored. Text VFX (SYNTAX ERROR, the code) are never mirrored.
- **Timing:**
  - Loop or hold timing and FPS come from `animation_metadata.json`.
  - Attack, skill and ultimate poses follow the gameplay clocks, so the drawn impact frame is the real
    active window.
- **State → animation:**

| State | Animation |
|---|---|
| idle | idle |
| walking toward / away from the opponent | walk_forward / walk_backward (always facing the opponent) |
| rising | jump_start (push-off), then jump_rise |
| falling, then touching down | fall, then landing |
| blocking | block (entry, then hold) |
| guard hit | block_impact |
| light / heavy hit | hit_light / hit_heavy |
| knockdown sequence | knockback, then knockdown, then grounded, then getup |
| skill | skill_syntax_error |
| ultimate | ultimate_activation, a summoning hold, then ultimate_recovery |
| victory | victory |
| KO standing | defeat (kneeling collapse) |
| KO already on the floor | knockback / grounded hold |

- **Loading:** frames are decoded and scaled once, when the fight's visuals are preloaded (about 1 s on the
  build machine). They aren't kept full-size in the image cache.

## Basic attack: LEFT PUNCH → RIGHT PUNCH → KICK
- **Inputs:**
  - The Basic Attack input (PUNCH: keyboard F / board PUNCH) starts a left punch.
  - KICK (G / board KICK) alone is an ordinary kick.
- **Advancing the combo:** it moves to the next attack only when the previous one **hits**, and the next
  press comes within **0.5 s** of that hit. Either button continues the combo.
  - A press made while the punch is still animating is buffered. It then cancels the punch's recovery frame,
    so the next attack links.
- **Resetting:** a miss, a blocked hit, or Bhutta being hit resets the combo.
- **Duplicate damage:** each attack instance has one hit (`struck` flag plus a unique melee id).
- **Knockdown:** single punches and the standalone kick never knock down. The third hit of a completed combo
  (`kick_finisher`) knocks the opponent backward and down.
- **Numbers:**

| Attack | Startup / active / recovery (s) | Reach | Damage (chip) |
|---|---|---|---|
| Left punch | .09 / .08 / .19 | 66 | 6 (2) |
| Right punch | .09 / .08 / .19 | 70 | 7 (2) |
| Kick finisher | .15 / .13 / .24 | 86 | 11 (2), push 330, launch 300 |
| Standalone kick | .15 / .13 / .24 | 86 | 10, no knockdown |

- **Why the punch hit-stun is 0.20 s:** the engine never lets a fighter in a hit reaction be struck again. A
  0.20 s hit-stun therefore ends exactly when the buffered follow-up becomes active, so the combo connects. A
  late press inside the window gives the opponent time to block, which resets the combo.

## Basic skill: SYNTAX ERROR
- **Cast (1.0 s):** 12 frames at 12 FPS.
- **Effect schedule (from cast start):**

| Time (s) | Effect |
|---|---|
| 0.15 | Holographic terminal appears |
| 0.33 | Programming code over the monitor |
| 0.45 | Red SYNTAX ERROR warning above the opponent; the blast point locks there, and a red bracket marks the real blast area on the floor |
| 0.70 | Digital glitch, including an engine-side scanline displacement of the target area |
| 0.833 | Digital explosion |
| 0.875 | Particles |
| 0.895 | **The hit** |
| 1.083 | Residual fragments |

- **On a hit:** 16 damage and a knockdown (knocked back), once only. Blocking takes 4 chip.
- **Dodging:** after the warning appears there is 0.44 s before the hit, which is enough to walk out, jump, or
  block. The lock point is never more than 720 px from Bhutta.
- **Cooldown:** 7 s (balance 2026-12-02; it was 5 s).
- **Casting:** Bhutta is protected and can't move or attack while typing and sending the command (until
  0.833 s). His guard recovery after that can be hit.
- **Cleanup:** the effect object removes itself after 1.35 s. A KO or round reset before detonation cancels it.

## Ultimate: SHADOW CLONES
1. **Cut-in:** a full gauge plays the shared portrait cut-in (theme `shadow`), which pauses the opponent's
   movement and attacks.
2. **Activation:** a protected, uninterruptible 1.0 s cast (ultimate_activation, summoning hold,
   ultimate_recovery) with dark energy behind him.
3. **Spawning:** at activation frame 2 (0.2 s), **4 independent `ShadowClone` entities** are created at
   staggered positions, with start delays of 0 / 0.1 / 0.2 / 0.3 s.
4. **What each clone owns:** its x, y and velocity; facing; target; state machine and timer (summon → idle
   wait → run → attack_startup → attack → attack_recovery → disappear → gone); run speed and stopping range;
   attack id; and a one-hit latch.
5. **What each clone does:**
   - It chases the opponent's current position.
   - It stops and locks its facing once in range.
   - It attacks once (6 damage, the full-extension frame is the active window) and dissolves whether it hit
     or missed.
   - It plays clone_spawn, shadow_trail, clone_attack_impact (only on a confirmed hit) and
     clone_disappearance.
   - Clone positions are never copied from Bhutta.
6. **Total damage:** at most 4 × 6 = 24.
7. **Bhutta during the clone attacks:** he moves normally once his 1 s cast ends, while the clones keep
   fighting. A second squad can't be summoned while one exists.
8. **Hitting the clones:** the opponent can destroy a clone with one hit; other characters' attacks use the
   same `clone_managers` interface.
9. **Cleanup:** clones are removed when they finish, when Bhutta is KO'd, and at round end or reset.
10. **KO by the clones:** KO settling waits until the last clone has finished.

## Controls (unchanged)
- **Keyboard:**
  - F = basic attack (combo)
  - G = kick
  - J = SYNTAX ERROR
  - K = SHADOW CLONES
  - S (DOWN) or H = block
- **FPGA / Arduino:**
  - joystick DOWN or the BLOCK button = block
  - PUNCH = combo
  - KICK = kick
  - BLOCK+PUNCH = skill
  - BLOCK+KICK = ultimate
- **Nothing in the hardware path changed:** no pin, UART, Verilog, Quartus or Arduino code.
