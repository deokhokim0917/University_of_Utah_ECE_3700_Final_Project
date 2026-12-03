# Professor Fatemeh (the prompt's "Professor Fatima")

Character ID `professor_fatemeh`, display name **PROFESSOR FATEMEH** (spelled as in the supplied photo and asset pack). To show "FATIMA" instead, change the name strings in her `roster.py` entry. She is selectable in versus and Training Mode, and works as Player 1 or the CPU. Her controls are the same as every professor's.

## Task 11 summary (named animation pack, physical combo, instant skills)

- All 39 supplied body animations are drawn by name from `game1/assets/fatemeh/character/`, at one scale (162/550) and the common ground anchor, and flipped for facing left. The pack's red wire is a separate attachment drawn behind her hand. The breadboard and the electric bow are already painted into their body frames, so they are drawn exactly once.
- **Glitch fix:** the old renderer drew electrical effects on ordinary attacks. The wire hit used the electrical `fx_wire` row, the old wire atlas had cyan sparks baked in, and blocked hits added `fx_charge` arcs. It also overlaid the breadboard and bow from a second atlas at another scale, so props could float or appear twice. All of that is gone:
  - Punches, kick, wire and block now use only the physical impact effects.
  - Every effect sprite belongs to an event and expires.
- The ultimate is presented as **CIRCUIT DOMINATION**. The ability key stays `overload` and the gameplay rules are unchanged.

## Task 13: remaining jitter removed

Task 12 pinned her feet, but two supplied loops still moved the upper body while she stood still:

- **Idle:** frames 2-3 lean back, so the head swayed about 11 px (torso about 7 px) four times a
  second. Idle now breathes slowly (2 fps) between frames 0 and 1, which are nearly identical.
  Measured on the rendered pixels: head ≤ 2 px, torso ≤ 1 px, in both directions.
- **Guard hold:** the 4 hold frames shifted the torso about 7 px. The guard now holds **one** stable
  frame (`breadboard_block_hold` frame 2). It continues the activation's last pose within about 1 px, and
  the hold is pixel-identical frame to frame.
- **Blocked-hit recoil:** frames 0-1 of `breadboard_block_impact` lean about 15 px *forward* of the guard
  before recoiling, which read as a pop. The recoil plays frames 2 → 3, then the guard resumes.
- Both guard animations are now pinned by the rear heel (they used the half-heel / half-torso mode),
  so the feet never slide.
- Attacks keep every authored frame (the lean into a punch is the animation); their heel stays within
  5 px in both directions, and her world x never changes.

All abilities, timings and damage are unchanged.

## Task 12: anti-jitter fix (her reported shaking)

The pack's keyframes drift inside their canvas: idle about 28 px, punches about 50 px, block hold about 30 px at game scale. Task 11 drew every frame at the same anchor, which is why she slid forward and backward in idle, attacks and blocking.

`stabilization.json` (built by `game1/tools/build_stabilization.py`) now gives a per-frame horizontal correction:

- the rear heel is pinned for planted poses;
- the torso is pinned for moving or airborne poses;
- guard holds and channelling use half of each.

The correction is applied to the body, the wire attachment and the board and bow points, mirrored with facing. The guard-hold loop also plays at 6 fps. Gameplay, abilities and timings are unchanged.

Result, measured on the drawn pixels in `test_task12`:

- idle + full combo: heel ≤ 5 px, down from about 50;
- breadboard hold: about 7 px of pose change remains, down from about 30.

## Moves

| Input | What happens |
|---|---|
| **Punch at close range: LEFT PUNCH → RIGHT PUNCH → KICK** | Chosen when the opponent is close (inside 104 px, back to the wire beyond 120 px; hysteresis, so it can't flicker).<br>Each follow-up needs the previous hit to connect and the next press (Punch or Kick) within **0.5 s**. A press made during a punch is buffered.<br>A miss, a block or being hit resets the combo. Single punches only stagger (6 / 7 dmg); the third hit (11 dmg) knocks back and down.<br>Hit timing follows the animation: startup = frames 0-2, the **contact frame 003 = the active window**, recovery = frame 4.<br>Same rules and timings as Bhutta and Bellows. |
| **Punch at long range: Red Wire** | Unchanged gameplay: connects up to 182 px centre-to-centre, 6 dmg, startup 0.13 / active 0.10 / recovery 0.35 s.<br>Visual sequence: `red_wire_startup` → `extension` → `attack` → `retraction` → `recovery`, with the separate red cable attached to her hand in both directions. `red_wire_physical_impact` appears only on a confirmed hit.<br>A wire hit never counts as a combo hit. A combo in progress always continues even if the opponent was pushed out of close range, so range can't corrupt it. The style is chosen only when an attack starts. |
| Kick | On its own it is a plain physical kick (10 dmg); during a combo it continues the chain. |
| Block: **Breadboard Shield** | Joystick or keyboard **DOWN** (or the existing BLOCK button / H key, unchanged). Shared guard rules (chip only), with no invulnerability.<br>Visual sequence: `breadboard_block_activation` → `hold` → `impact` (the board tips) plus `breadboard_physical_impact` on each blocked hit → `recovery` on release. |
| **Skill: Thunder Arrow** | **Starts on the press** (no casting timer). The cooldown also starts on the press (5.0 s).<br>The bow animation is the attack itself: summon → aim → draw → charge (0.16 s, the same as the shared kick's startup). One arrow leaves on the release frame. The total lock stays 0.30 s, the same as before.<br>The arrow is a separate projectile: 950 px/s, horizontal, chest-high, 18 dmg, knockdown. It is removed on hit or off-screen.<br>If she is hit during the draw, no arrow is fired and the skill is refunded. |
| **Ultimate: CIRCUIT DOMINATION** | Full gauge only. Starts on the press with the protected, world-freezing activation; it can't be cancelled by hits. Phases are below. |

**Controls note:** the game has four action groups: Punch, Kick, Skill (BLOCK+PUNCH / J) and Special = the ultimate (BLOCK+KICK / K). Fatemeh never had a separate "special ability" besides the ultimate, so none was invented or removed, and no buttons were remapped.

## CIRCUIT DOMINATION phases (gameplay = the former Circuit Overload)

1. **Activation (1.5 s, world frozen, starts on the press):**
   - The shared portrait cut-in band plays (`circuit` theme) over `ultimate_activation`, with the activation ring, aura, ground illumination and charging particles.
   - Then `ultimate_circuit_control`: the circuit network appears under her and expands, and circuit plates and nodes light up on the planned hazard zones.
   - The opponent is frozen; attack presses are discarded.
2. **Circuit formation:** when the opponent regains control, the danger zones light up.
   - Warnings are hollow and dashed, so they look different from active strikes: `circuit_node_warning`, `electric_pillar_warning`, a `ground_target_warning` per zone, and dashed edges marking exactly the gameplay hit box (floor up to 380 px). Dim, non-damaging traces link her to each zone.
3. **Warning (0.55 s):**
   - The electric floor covers the whole stage, from Fatemeh's feet to both walls (2026-12-03). The gaps between sections are narrower than a body, so walking toward her, walking away, jumping or a protected skill (Benoit's bicycle) does not dodge it.
   - Only a timed PARRY (press guard just before each hit) stops a hit. Nothing is random.
4. **Overload:**
   - Independent `electric_pillar_startup` → `electric_pillars` instances erupt on every hazard tile, nearest first (sequential), with `node_discharge` on every pulse.
   - Final charge (0.85–1.10 s): `ultimate_final_charge` with `energy_convergence`, `final_energy_charge` and a `final_shockwave_warning` on the hazards.
   - Final event (1.10 s): `ultimate_shockwave_release`, `massive_final_shockwave` from her (clipped to the playfield), `circuit_wide_discharge` on the hazards, and `final_electrical_impact` on a caught target. Then `electrical_dissipation` and `circuit_disappearance`.
   - A caught opponent takes 3 pulses × 4 dmg while being lifted 150 px, then the final explosion (20 dmg) launches them backward.
   - Total 32 damage.
   - Holding guard does not reduce it; each hit can be parried.
5. **Recovery (0.7 s):**
   - Pillars collapse and the circuits fade.
   - Her protection ends at 1.40 s and she is open for 0.7 s.
   - Everything (zones, lift, loop sound, cinematic, invulnerability) is cleared on every path, including KO and round end.

## Hit rate

Since 2026-12-03 the ultimate always connects unless each hit is parried (measured with every opponent, six start distances and ten kinds of movement). Before, an opponent who walked toward Fatemeh was never hit.

## Adjustable parameters (`game1/fatemeh.py`)

| Parameter | Value |
|---|---|
| `WIRE_RANGE` | 182 px (`BOX_*` kept only for compatibility, unused) |
| `COMBO_WINDOW` / `COMBO_ATTACKS` | 0.5 s / lpunch 6, rpunch 7, kick 10, finisher 11 |
| `WIRE_PROFILE` / `BOX_PROFILE` | 6 / 7 dmg |
| `WIRE_ATTACK` / `BOX_ATTACK` timings | see table above |
| `CLOSE_ENTER` / `CLOSE_EXIT` | 104 / 120 |
| `ARROW_SPEED` | 950 px/s |
| `ARROW_PROFILE` | 18 dmg, chip 4 |
| `ARROW_COOLDOWN` | 5.0 s |
| `ARROW_RELEASE` / `ARROW_SECONDS` | 0.16 / 0.30 s (bow draw is the attack animation; total lock unchanged) |
| `ACTIVATION_SECONDS` | 1.5 |
| `OVERLOAD_WARNING` | 0.55 |
| `PULSE_TIMES` | 0.55 / 0.70 / 0.85 |
| `FINAL_TIME` | 1.10 |
| `OVERLOAD_END` | 1.40 |
| `OVERLOAD_RECOVERY` | 0.70 |
| `PULSE_PROFILE` / `FINAL_PROFILE` | 4×3 + 20 dmg, chip 0 / 8 |
| `ZONE_W` / `ZONE_GAP` / `ZONE_FEET` | 180 / 32 / 26 |
| `PILLAR_HEIGHT` / `LIFT_HEIGHT` | 380 / 150 |
| `OVERLOAD_BLOCKABLE` | True |

All damage values decompose into the existing FPGA packets (12/8/3/2).

## Task 6 fixes (old atlas; superseded by the Task 11 art)

- **Grounding:** the supplied combat sheet's rows sit at different heights in their cells (feet at y=187, 180, 177, 171, ~165). One fixed origin made attacks, guards, hit reactions and victory poses float 8–25 px. Each grounded frame is now anchored at its own feet; jump frames use their row's ground line.
- **Wire visibility:** the wire frames get a dark outline, a thicker red core and a light highlight, all derived from the supplied art. The length and the 122 px reach are unchanged.

## Art (Task 11)

All art comes from the supplied pack in `game1/assets/fatemeh/` (see `FATIMA_ASSETS_README.txt` and `animation_metadata.json`). Only `fatemeh_portrait.png` is kept from the old set; the pack's cut-in portrait is the same picture. Nothing is generated.

- **Bodies:** `character/<anim>/frame_NNN.png`, an 896x768 canvas with ground anchor (384, 720), drawn at one scale (162/550).
- **Red wire:** `equipment/red_wire`, attached per frame at body scale × 0.68.
- **Effects:** `vfx/*` at the scales in `VFX_SCALE` at the top of `fatemeh_visuals.py`. Floor plates are stretched to each hazard tile (`CIRCUIT_TILE`), and pillars are scaled to `PILLAR_HEIGHT`.
- **Gameplay is independent of the images:** hit boxes come from `fatemeh.py` geometry. The arrow's logical spawn point (46 px ahead, 104 px up) is unchanged. The drawn arrow glides from the bow's nock onto that line over 0.08 s, and nothing of it is drawn behind the bow hand.
