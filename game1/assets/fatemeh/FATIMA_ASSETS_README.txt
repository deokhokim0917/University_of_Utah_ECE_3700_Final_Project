UTAH ARCADE — PROFESSOR FATIMA COMPLETE ASSET PACKAGE
===================================================

1. DELIVERY AND IMPLEMENTATION BOUNDARY
This archive contains 323 transparent PNGs in 82 asset folders. It includes
all requested movement, melee, red-wire, breadboard, electric-bow/Thunder Arrow,
Circuit Domination and reaction categories, independent equipment/projectiles,
and the separate cinematic portrait. No empty placeholders are included.
Two assets are intentionally static: the terminal wire tip and portrait. Bow,
bowstring and breadboard sets contain authored orientation/pose states; they are
not time-based loops. All other sequences have multiple distinct frames.

This is an IMAGE/ANIMATION ASSET PACKAGE. It does not modify Python game code,
Verilog, Arduino, Quartus, hardware packets, controls, collision or balance.
The other six characters are untouched. The included HTML is an offline art
reviewer, not a game implementation. README snippets illustrate sprite loading.
The game code wires the new assets into the existing renderer and state machine.

No requested visual category is missing. Full-game animation integration,
hardware testing, gameplay timing approval and browser display testing remain
unverified. The supplied game differs from the requested presentation in several
ways; sections 7, 9 and 11 describe those conflicts without silently changing it.

2. REFERENCES AND IDENTITY
The definitive reference is the corrected seven-character master, third figure:
Professor Fatima wears a charcoal-black hijab with a small visible brown hair
part, dusty pink blazer, plain black top, straight charcoal tailored trousers,
and black flats. Warm skin, face, clothing and adult proportions are preserved.
The earlier game body atlases are shorter/chibi; new body poses follow the
corrected adult master instead. No real photograph was supplied for this task.

Inspected: Utah_Arcade_Final_Integrated.zip, common/settings.py, input_manager.py,
game1/fatemeh.py, fatemeh_visuals.py, professor.py, combat_rules.py, ability_input.py,
actions.py, roster.py, PROF_FATEMEH_README.md, and all original Fatemeh art atlases.
The game names this same character professor_fatemeh / PROFESSOR FATEMEH. This
delivery uses Fatima in its archive name as requested; it adds no roster entry.

The red jumper wire, black terminal connectors, physical socketed breadboard,
red-wire electric bow, cyan arrow and blue/violet circuit identity are retained.
The original arrow's four authored pulses and transparent portrait are reused.
New body art, physical impacts, warning circuits, connected network, pillars,
node discharge, convergence and final shockwave expand the original vocabulary.
Reference-guided image generation produced the new raster art; extraction,
uniform scaling, alignment and packaging preserve its alpha. Source names/crops,
scales and SHA-256 values are recorded in animation_metadata.json.

3. CONTENTS AND COMPLETE DIRECTORY STRUCTURE
README.txt                     Standalone integration guide and full inventory.
asset_manifest.csv             One row per actual asset folder.
animation_metadata.json        Actual files, dimensions, FPS, frames and sockets.
existing_game_reference.json   Read-only source/timing/control snapshot.
wire_thickness_measurement.json Measured comparison against approved original.
validation_report.json         Technical and manual-review results.
checksums.sha256               File integrity hashes (excluding this checksum file).
character/<animation>/         39 full-body action/reaction sequences.
equipment/<asset>/             Cable, shield, bow, strings and arrows.
portraits/ultimate_cut_in/     Separate transparent original portrait.
vfx/<effect>/                  Independent physical/electrical effect sequences.
review/preview.html            Offline animated asset viewer with flipping/sockets.
review/*_contact_sheet.jpg     All-frame review boards, not runtime assets.
review/gameplay_scale_review.jpg Actual 162px character-scale equipment review.

Every PNG is named frame_000.png, frame_001.png and so on within its folder.
Section 15 lists EVERY folder and its actual counts/dimensions/FPS. Files are
already sliced; do not apply the old 6x6/4x4 atlas slicing to individual frames.

4. ACTUAL GAME RESOLUTION, SCALE AND GROUNDING
The inspected game is 1280x720 with FLOOR=575. FatemehVisuals.COMBAT_HEIGHT=162.
All new body frames share an 896x768 canvas and ground anchor (384,720).
Nominal upright height is 550 source pixels. At 162px display height use one
fixed body scale, 162/550. Crouch/prone/airborne/raised-arm bounds naturally differ.
Do not resize each pose to fill a box or normalize its visible bounds to 162px;
that makes crouches grow and overhead gestures shrink. Uniform per-source body
calibration is recorded, including the shorter overhead-pose atlas layout.

Standing feet are aligned to the fixed world root; airborne/knockback poses keep
local clearance and are drawn relative to the game's moving physics root.
Movement frames are in-place. The game supplies world velocity, jump height,
knockback and recovery locks. Body silhouettes and equipment remain uncropped.
Do not use full image dimensions as hitboxes; large transparent margins are
intentional space for extended limbs, weapons, glows and horizontal flipping.

All sprites face RIGHT. For facing left, flip image pixels and every anchor,
socket offset, projectile direction and local effect offset together.
Let (ax,ay) be image anchor and s its scale:
  facing right: top_left = (world_x-ax*s, world_y-ay*s)
  facing left: mirrored_ax = scaled_image_width-ax*s
               top_left = (world_x-mirrored_ax, world_y-ay*s)
For a body socket p, world_point = world_root +
  (facing*(p.x-body_anchor.x)*s, (p.y-body_anchor.y)*s).
Coordinates in metadata are real output-canvas pixels transformed from inspected
source points. They are visual attachment annotations, not combat hitbox promises.

5. THREE-HIT PHYSICAL COMBO AND DISTANCE SELECTION
Play attack_1_left_punch -> attack_2_right_punch -> attack_3_kick as three distinct
visual actions. Each has five authored poses: startup000, wind-up/preparation001,
extension002, contact003, recovery004. Right punch rotates the rear shoulder and
hip; the kick visibly extends the leg. No wire/electricity is baked into them.
Use melee_physical_impact on confirmed contact, with a larger visual scale for
the third successful hit if desired. That visual choice does not add knockdown
or damage; existing combat logic must decide the outcome.

The supplied source does NOT implement a left/right/kick combo scheduler. It has
boxing/wire chosen on PUNCH and a separate baseline KICK. The new independent
poses support the requested chain; sequencing, buffering and hit rules remain a
later integration decision. Do not claim this package implements the combo.

Close-range visuals are physical punches/kicks. Long-range visuals are red wire.
Do not switch the selected style halfway through an attack. Existing
Fatemeh.update_range_mode already uses hysteresis and checks only while idle:
CLOSE_ENTER=104, CLOSE_EXIT=120 in this supplied version. These are OBSERVED
source constants, not newly proposed thresholds; import current game rules.
The package contains no distance-detection code and introduces no new range.
Existing durations: boxing .06/.08/.15s; wire .13/.10/.35s;
shared kick .16/.12/.30s (startup/active/recovery). Map visual progress into these
windows if preserving the current build, rather than using suggested FPS to
overwrite combat timing or cancel the vulnerable wire recovery.

6. RED WIRE — INDEPENDENT PHYSICAL CABLE
Character sequence: red_wire_startup -> red_wire_extension -> red_wire_attack ->
red_wire_retraction -> red_wire_recovery -> idle.
The body sprites intentionally contain no wire. Per-frame attachments select
the independent cable pose and measured hand point. Draw the wire behind the
body so fingers cover its held connector. The first preparation frame has no
cable; late recovery puts it away. Both facing directions use mirrored sockets.

equipment/red_wire has six poses: coil000, partial001, full002, follow-through003,
retracting loop004, recoiled005. The extension/extended/retraction folders provide
intentional reusable subsets of those poses. They are not extra unique poses.
wire_tip is a static crop of the real black terminal. Do not draw an additional
tip on top of an already complete cable unless using a deliberate segmented rig.
Wire canvas896x448; fixed held-connector anchor(128,224). A native prop display
scale of .20 matches the reference review. Attachment scale .68 is relative to
the body scale, approximately .20 at 162px standing height.

The delivered cable measures approximately20.7% thicker than the approved
original raster at equal downstream display scale. The measurement JSON gives
the red-insulation threshold, sampled run and exact values. The edited art is
uniformly enlarged1.10 during extraction to meet that target. Its visible extent
is therefore also modestly different; clamp/place the tip using existing attack
geometry if needed. This is NOT a change to WIRE_RANGE or hitbox reach.
The existing renderer's thick_wire adds another outline/thickness pass. Bypass
that old pass for these already-sized frames to avoid double thickening.
There are no blue sparks, lightning-whip effects or magical glows in ordinary
wire art. Use red_wire_physical_impact only on a confirmed physical hit.

7. BREADBOARD SHIELD — VISIBLE IN ACTUAL BLOCK FRAMES
Sequence: breadboard_block_activation -> breadboard_block_hold ->
breadboard_block_impact on confirmed block -> hold or block_recovery.
All16 blocking body frames visibly contain the physical breadboard held in both
hands. The rectangular face, terminal holes, center trench and red/blue rails
remain readable at the game's normal scale. The hit sequence tips the board
and braces the body; it has no lightning or generic energy barrier.
The hands and breadboard center are annotated in each frame. Because the board
is embedded, DO NOT call the old draw_board on top of these sprites.
equipment/breadboard supplies four independent front/angled/recoil/lowered views
for alternative rigs or editor use. It must not be combined with embedded-board
frames. Ordinary block feedback uses breadboard_physical_impact, not charge arcs.
This package does not change guard rules, chip, HP, reflection or collision.

8. ELECTRIC BOW / THUNDER ARROW
Presentation sequence: electric_bow_summon -> electric_bow_aim ->
electric_bow_draw -> thunder_arrow_charge -> thunder_arrow_release -> recovery.
The curved red-wire limbs, cyan bowstring and progressively forming arrow are
visible in the actual skill body frames. The rear hand draws toward the cheek.
The nocked arrow is an embedded preview; the traveling projectile is separate.
The release sequence opens the rear hand at frame001; metadata marks that
intended release and the bow-front spawn point. Remove any extra nocked preview
when launching. Emit one projectile from the authoritative event, never once
per rendering frame or from a looped charge animation.

IMPORTANT CURRENT-GAME CONFLICT: ARROW_RELEASE=0.0. The accepted press already
spawns the arrow immediately and the .30s ability is release/dissolve follow-through.
FatemehVisuals.bow_phase only selects old frames4 and5. The supplied draw/charge
art does not authorize adding startup delay, invulnerability or a new cooldown.
To preserve mechanics, enter new release frame001 at the accepted event and
use preparation art only in an approved presentation context. A future full
draw-before-release mode requires a deliberate gameplay/presentation decision.

Original projectile spawn is the leading tip at fighter.x+facing*46, FLOOR-104.
The new pose's measured art socket differs; both are recorded under the release
metadata. Keep gameplay spawn authoritative and align the renderer's visual
offset during integration, or explicitly approve a gameplay change. Do not
silently move the logical projectile because the new bow artwork is wider.
Existing arrow is horizontal/non-tracking, speed950px/s, max age2s, cooldown5s,
54x16 head/shaft hit region. Those values are documentation of supplied source.

equipment/electric_bow and equipment/bowstring are independent alternative rig
parts; the body skill sprites already contain them. Match the string's two ends
to the limb tips if using a custom rig. Do not overlay them on embedded bows.
equipment/thunder_arrow is the original four pulse phases; charged_thunder_arrow
contains two bright variants. vfx/thunder_arrow_projectile is the same arrow
provided under a projectile path. Use ONE of those rendered instances, not both.
The leading-tip anchor is(672,192) on a768x384 canvas. Trail has a separate
rightmost-spark anchor and contains no second arrowhead. Charge/impact/sparks
are independent overlays. On hit or expiry remove the projectile, stop its trail,
then finish the impact/sparks without generating further collision events.

9. CIRCUIT DOMINATION — UPGRADED CIRCUIT OVERLOAD PRESENTATION
The requested display name is CIRCUIT DOMINATION. Existing source ability key
is overload and its current name is Circuit Overload; no rename is applied here.
The package retains blue/violet circuit pads and electrical branches while
adding connected PCB traces, modular node warnings, convergence, multiple
independent strikes, a circuit-wide discharge and a distinct radial final blast.
All major phases are listed in animation_metadata.json. Suggested flow:

Activation: play ultimate_activation; separate portrait cut-in, blue aura,
circuit_domination_activation, ground_illumination and charging particles.
Network: play ultimate_circuit_control; appear then expand the connected floor
network. Tile/position traces and nodes where the game specifies hazards.
Energy pulses travel along actual connected paths, not random screen lightning.
Warnings: show hollow circuit_node_warning, ground_target_warning and
electric_pillar_warning before active strikes. Centers are transparent and
segmented outlines differ from bright active bolts. Game owns warning duration.
Strikes: use electric_pillar_startup -> electric_pillars; node_discharge adds
localized feedback. Sequential_electrical_strikes illustrates three nodes firing
left to right; for real independent hazards, prefer separate pillar instances
at the game's node positions and schedule each from existing pulse events.
Final charge: ultimate_final_charge plus energy_convergence/final_energy_charge
and final_shockwave_warning. Increase circuit brightness through authored frames.
Final blast: ultimate_shockwave_release with massive_final_shockwave,
circuit_wide_discharge and final_electrical_impact. This radial blast is a
separate six-stage sequence, not another pillar or a fixed stage background.
End: electrical_dissipation, circuit_disappearance and ultimate_recovery.
Remove all instances after the fade or immediately on cancellation/reset/exit.

Existing source timings, provided only to preserve current behavior:
  frozen activation presentation1.5s; warning .55s after combat resumes;
  pulse events at .55/.70/.85s; final event1.10s;
  overload ends/protection ends1.40s; vulnerable recovery .70s.
These are NOT new suggested dodge windows. Use current rules if they differ.
Pillars have a 380px danger height in this source. The existing three pulse IDs
and final-event ID already enforce controlled multi-hit behavior. New electrical
frames must not multiply damage. Do not infer a new hitbox from glow or make
the final radial artwork automatically cause fullscreen damage.

The source plan_zones provides deterministic hazard spans and safe gaps. Draw
floor decals and pillars only within those regions; clip overlays to their
intended tiles. Decorative connections may be dim and non-damaging. Never cover
safe gaps with a bright hazard-looking full-screen copy of the circuit network.
Render floor effects behind fighters; keep active cores readable but avoid hiding
the opponent silhouette. Clip large blasts to the playfield and draw HUD last.
All effects are independent transparent sprites, not a baked stage or opponent.

Cleanup ownership: tie effects to (owner,cast_id), stop emission on ability end,
remove residual sprites on KO/round reset/match exit, clear camera flashes and
temporary overlays. No effect file requires permanent screen tint or HUD cover.

10. FRAME METADATA AND HITBOX BOUNDARY
Each entry records actual dimensions/count, recommended FPS, loop policy,
reference direction, canvas anchor, embedded equipment and per-frame file paths.
Attack phase arrays use zero-based actual frame indices. intended_impact_frame
labels a visual contact pose, not a gameplay event. Release frame001 is explicit.
Per-frame source_rect, source_anchor, uniform scale and visible_bounds make
annotations reproducible. Weapon points, nock points, board hands and projectile
points are in output canvas coordinates; null means no applicable socket.
hitbox is deliberately null: existing code determines all collision geometry.
Warnings have warning_frames; strike/dissipation arrays identify presentation
phases. No JSON field requests new damage, cooldown, invulnerability or controls.

11. FOUR-BUTTON COMPATIBILITY AND VERIFIED SOURCE MAPPING
The requested labels are Basic Attack, Basic Skill, Special Ability, Ultimate;
blocking is DOWN. This package adds NO buttons and removes NO existing ability.
However the supplied code does not expose those four labels as distinct action
fields. ActionControls extends punch/kick with skill and special, and has no
separate ultimate field. Verified mapping:
  punch -> close boxing or ranged wire
  kick -> shared baseline physical kick
  skill -> Thunder Arrow
  special -> full-gauge Circuit Overload (the ultimate)
  DOWN or BLOCK -> guard, with crouching state when DOWN
Keyboard reference: F=punch, G=kick, J=skill, K=special; S supplies DOWN,
H supplies BLOCK. W/A/S/D are the supplied movement keys (not arrow-key mapping).
Hardware adapter: hold BLOCK then punch -> skill; BLOCK then kick -> special.
The adapter checks BLOCK specifically for chords, although guard also accepts DOWN.

This conflicts with four separately labeled action buttons in the request.
There is no verified extra Fatima special ability to overwrite, and no independent
ultimate slot in this version. The input layer reconciles the input layer with the
actual newer hardware design if one exists. Preserve every listed move; do not
invent a fifth button or silently assign/remove an ability. The three-hit combo
and full bow-draw presentation likewise need deliberate later integration.

12. EXISTING RENDERING RISKS / UNWANTED GRAPHICS
Inspection found concrete existing electrical layers on ordinary actions:
  - fatemeh_wire_2x3 contains baked cyan sparks.
  - wire contact uses fx_wire, an electrical row.
  - lit breadboard poses contain sparks; draw_board adds fx_charge at state2.
The new ordinary wire/board/physical-impact art omits these, but the old renderer
must stop drawing those legacy electrical overlays. An image package alone
cannot remove a code-triggered overlay or fix a stale cached frame reference.

No reproducible runtime cause for unrelated floating pictures was established.
Old slice_sheet already uses rounded cell boundaries correctly; do not blame it
without evidence. During integration check state-to-file maps, cached frame keys,
the separation of body/equipment/VFX, alpha state restoration, stale sprite events
and round cleanup. Do not select effect rows using body-frame indices. The new
files are individually extracted and their metadata paths are authoritative.
Draw embedded shields/bows once; do not reuse old GUARD_HANDS/BOW_HANDS blindly.
Body source rows with irregular spacing were extracted by silhouette; review
detected and removed adjacent-row slivers from the delivered crop rectangles.

13. PYGAME LOADING EXAMPLE (ILLUSTRATIVE ONLY)
After pygame.display.set_mode, load lazily and preserve alpha:
  import json, pygame
  from pathlib import Path
  root = Path('Fatima_Complete_Assets')
  meta = json.loads((root/'animation_metadata.json').read_text())
  action = meta['animations']['character/attack_1_left_punch']
  frames = [pygame.image.load(str(root/f['file'])).convert_alpha()
            for f in action['frames']]
  scale = 162/550
  image = pygame.transform.smoothscale(frames[frame_index],
              (round(action['frame_width']*scale),
               round(action['frame_height']*scale)))
  ax, ay = action['anchor']
  ax, ay = ax*scale, ay*scale
  if facing < 0:
      image = pygame.transform.flip(image, True, False)
      ax = image.get_width()-ax
  screen.blit(image, (round(world_x-ax), round(world_y-ay)))

Use normalized action progress for gameplay-bound animations. For visual loops,
index=int(elapsed*fps)%frame_count. Clamp non-loops to their last frame, then
transition according to game state. FPS0 is static: index0, no division by zero.
Cache display-size images and flip variants; do not decode every native sprite
at startup on the target machine. All native RGBA frames together occupy about
693.1 MiB before transformed copies. The archive's compressed size is smaller.
Use ordinary alpha blits; no black color key (clothes are black), no blanket
BLEND_ADD on body sprites. Do not threshold all glow to opaque. Preserve
translucent edges and draw world effects before health bars and UI.

14. VALIDATION AND REMAINING WORK
Automated checks decode every PNG, verify RGBA/real transparent margins, actual
dimensions/counts, sequential names, distinct visible frames per animated folder,
metadata/CSV agreement, phase index bounds and attachment target files. The
wire comparison is measured; character/equipment/VFX contact sheets and the
162px-scale composition are reviewed visually. Uniqueness checks alone cannot
prove smooth motion; authored pose progression was also inspected.
The final ZIP is CRC-tested, extracted and compared by SHA-256.
Offline preview JavaScript is checked without claiming a browser gameplay test.
No Python game, hardware or gameplay integration tests were run or implied.
Static tip/portrait and intentional shared projectile/cable subsets are explicitly
identified. No missing visual category is represented by an empty folder.

15. FULL ASSET INVENTORY
character/idle/
  4 PNG(s), 896 x 768, 6 FPS, loop, anchor (384, 720).
  Purpose: idle
  Embedded equipment: none.
character/walk_forward/
  4 PNG(s), 896 x 768, 10 FPS, loop, anchor (384, 720).
  Purpose: walk forward
  Embedded equipment: none.
character/walk_backward/
  4 PNG(s), 896 x 768, 10 FPS, loop, anchor (384, 720).
  Purpose: walk backward
  Embedded equipment: none.
character/jump_start/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: jump start
  Embedded equipment: none.
character/jump_rise/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Airborne poses retain local clearance; world motion remains the game’s responsibility.
  Embedded equipment: none.
character/fall/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Airborne poses retain local clearance; world motion remains the game’s responsibility.
  Embedded equipment: none.
character/landing/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: landing
  Embedded equipment: none.
character/return_to_idle/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: return to idle
  Embedded equipment: none.
character/attack_1_left_punch/
  5 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Physical attack only; contact frame is 003. No electricity or equipment.
  Embedded equipment: none.
character/attack_2_right_punch/
  5 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Physical attack only; contact frame is 003. No electricity or equipment.
  Embedded equipment: none.
character/attack_3_kick/
  5 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Physical attack only; contact frame is 003. No electricity or equipment.
  Embedded equipment: none.
character/hit_light/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: hit light
  Embedded equipment: none.
character/hit_heavy/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: hit heavy
  Embedded equipment: none.
character/knockback/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: knockback
  Embedded equipment: none.
character/knockdown/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: knockdown
  Embedded equipment: none.
character/grounded/
  4 PNG(s), 896 x 768, 5 FPS, loop, anchor (384, 720).
  Purpose: grounded
  Embedded equipment: none.
character/getup/
  4 PNG(s), 896 x 768, 9 FPS, play once / hold, anchor (384, 720).
  Purpose: getup
  Embedded equipment: none.
character/victory/
  4 PNG(s), 896 x 768, 9 FPS, loop, anchor (384, 720).
  Purpose: victory
  Embedded equipment: none.
character/defeat/
  4 PNG(s), 896 x 768, 9 FPS, play once / hold, anchor (384, 720).
  Purpose: defeat
  Embedded equipment: none.
character/red_wire_startup/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Body-only; held red cable is a separate prop at the measured hand point. No electric effects.
  Embedded equipment: none.
character/red_wire_extension/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Body-only; held red cable is a separate prop at the measured hand point. No electric effects.
  Embedded equipment: none.
character/red_wire_attack/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Body-only; held red cable is a separate prop at the measured hand point. No electric effects.
  Embedded equipment: none.
character/red_wire_retraction/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Body-only; held red cable is a separate prop at the measured hand point. No electric effects.
  Embedded equipment: none.
character/breadboard_block_activation/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Breadboard is visibly embedded and gripped in BOTH hands. Do not overlay equipment/breadboard on these frames.
  Embedded equipment: breadboard.
character/breadboard_block_hold/
  4 PNG(s), 896 x 768, 10 FPS, loop, anchor (384, 720).
  Purpose: Breadboard is visibly embedded and gripped in BOTH hands. Do not overlay equipment/breadboard on these frames.
  Embedded equipment: breadboard.
character/breadboard_block_impact/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Breadboard is visibly embedded and gripped in BOTH hands. Do not overlay equipment/breadboard on these frames.
  Embedded equipment: breadboard.
character/breadboard_block_recovery/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Breadboard is visibly embedded and gripped in BOTH hands. Do not overlay equipment/breadboard on these frames.
  Embedded equipment: breadboard.
character/electric_bow_summon/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Bow/string are embedded. Draw/charge contain a nocked arrow preview; do not add a second bow/string/arrow. Existing game releases instantly; these preparation poses are optional presentation assets.
  Embedded equipment: electric_bow, bowstring.
character/electric_bow_aim/
  4 PNG(s), 896 x 768, 10 FPS, loop, anchor (384, 720).
  Purpose: Bow/string are embedded. Draw/charge contain a nocked arrow preview; do not add a second bow/string/arrow. Existing game releases instantly; these preparation poses are optional presentation assets.
  Embedded equipment: electric_bow, bowstring.
character/electric_bow_draw/
  4 PNG(s), 896 x 768, 10 FPS, play once / hold, anchor (384, 720).
  Purpose: Bow/string are embedded. Draw/charge contain a nocked arrow preview; do not add a second bow/string/arrow. Existing game releases instantly; these preparation poses are optional presentation assets.
  Embedded equipment: electric_bow, bowstring, nocked_arrow.
character/thunder_arrow_charge/
  4 PNG(s), 896 x 768, 10 FPS, loop, anchor (384, 720).
  Purpose: Bow/string are embedded. Draw/charge contain a nocked arrow preview; do not add a second bow/string/arrow. Existing game releases instantly; these preparation poses are optional presentation assets.
  Embedded equipment: electric_bow, bowstring, nocked_arrow.
character/thunder_arrow_release/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Intended visual arrow release is frame001; emit once from gameplay event, not every rendered frame. Existing instant cast may begin directly at001.
  Embedded equipment: electric_bow, bowstring.
character/thunder_arrow_recovery/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Return to guard. Keep game state authoritative.
  Embedded equipment: electric_bow, bowstring.
character/red_wire_recovery/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Return to guard. Keep game state authoritative.
  Embedded equipment: none.
character/ultimate_recovery/
  4 PNG(s), 896 x 768, 14 FPS, play once / hold, anchor (384, 720).
  Purpose: Return to guard. Keep game state authoritative.
  Embedded equipment: none.
character/ultimate_activation/
  4 PNG(s), 896 x 768, 12 FPS, play once / hold, anchor (384, 720).
  Purpose: Body only. Circuit network, aura, pillars and final shockwave are independent assets.
  Embedded equipment: none.
character/ultimate_circuit_control/
  4 PNG(s), 896 x 768, 12 FPS, loop, anchor (384, 720).
  Purpose: Body only. Circuit network, aura, pillars and final shockwave are independent assets.
  Embedded equipment: none.
character/ultimate_final_charge/
  4 PNG(s), 896 x 768, 12 FPS, play once / hold, anchor (384, 720).
  Purpose: Body only. Circuit network, aura, pillars and final shockwave are independent assets.
  Embedded equipment: none.
character/ultimate_shockwave_release/
  4 PNG(s), 896 x 768, 12 FPS, play once / hold, anchor (384, 720).
  Purpose: Body only. Circuit network, aura, pillars and final shockwave are independent assets.
  Embedded equipment: none.
equipment/red_wire/
  6 PNG(s), 896 x 448, 14 FPS, play once / hold, anchor (128, 224).
  Purpose: Physical red jumper cable; coil, partial, full, follow-through, retract, recoil. Scale uniformly; fixed left-connector anchor. No electricity.
  Embedded equipment: none.
equipment/red_wire_extension/
  3 PNG(s), 896 x 448, 14 FPS, play once / hold, anchor (128, 224).
  Purpose: Extending sequence; same scale, length grows visibly.
  Embedded equipment: none.
equipment/red_wire_extended/
  2 PNG(s), 896 x 448, 12 FPS, play once / hold, anchor (128, 224).
  Purpose: Full extension and physical follow-through.
  Embedded equipment: none.
equipment/red_wire_retraction/
  3 PNG(s), 896 x 448, 14 FPS, play once / hold, anchor (128, 224).
  Purpose: Follow-through to retracting loop and recoil.
  Embedded equipment: none.
equipment/wire_tip/
  1 PNG(s), 192 x 192, 0 FPS, play once / hold, anchor (96, 96).
  Purpose: Independent black terminal connector crop; static component, not an invented animation.
  Embedded equipment: none.
equipment/breadboard/
  4 PNG(s), 576 x 576, 10 FPS, play once / hold, anchor (96, 288).
  Purpose: Front / angled / recoil / lowered views. Orientation set for independent rigs. Blocking body frames already embed this board; do not double-render.
  Embedded equipment: none.
equipment/electric_bow/
  4 PNG(s), 640 x 768, 12 FPS, play once / hold, anchor (384, 384).
  Purpose: Separate modular bow limbs or string states, for custom rigs ONLY. Current character bow poses embed both. Match endpoints when composing limbs/string; do not independently loop orientation frames.
  Embedded equipment: none.
equipment/bowstring/
  4 PNG(s), 640 x 768, 12 FPS, play once / hold, anchor (384, 384).
  Purpose: Separate modular bow limbs or string states, for custom rigs ONLY. Current character bow poses embed both. Match endpoints when composing limbs/string; do not independently loop orientation frames.
  Embedded equipment: none.
equipment/thunder_arrow/
  4 PNG(s), 768 x 384, 20 FPS, loop, anchor (672, 192).
  Purpose: Original recognizable electrical arrow, four pulse phases. Fixed leading-tip anchor; non-damaging nocked preview only when body has no embedded arrow.
  Embedded equipment: none.
equipment/charged_thunder_arrow/
  2 PNG(s), 768 x 384, 20 FPS, loop, anchor (672, 192).
  Purpose: Bright charged arrow variants, intentionally shared with original projectile art.
  Embedded equipment: none.
vfx/thunder_arrow_projectile/
  4 PNG(s), 768 x 384, 20 FPS, loop, anchor (672, 192).
  Purpose: Independent traveling arrow. Leading tip anchor; world movement, collision and one-hit lifetime come from game.
  Embedded equipment: none.
vfx/melee_physical_impact/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/red_wire_physical_impact/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/breadboard_physical_impact/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_network_appearance/
  4 PNG(s), 768 x 512, 16 FPS, play once / hold, anchor (384, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_network_expansion/
  4 PNG(s), 768 x 512, 16 FPS, play once / hold, anchor (384, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_traces/
  4 PNG(s), 768 x 512, 16 FPS, loop, anchor (384, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_nodes/
  4 PNG(s), 768 x 512, 16 FPS, play once / hold, anchor (384, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_node_warning/
  4 PNG(s), 640 x 640, 16 FPS, play once / hold, anchor (320, 384).
  Purpose: Independent transparent visual; NON-DAMAGING hollow warning. Timing is determined by existing game rules.
  Embedded equipment: none.
vfx/ground_target_warning/
  4 PNG(s), 640 x 640, 16 FPS, play once / hold, anchor (320, 384).
  Purpose: Independent transparent visual; NON-DAMAGING hollow warning. Timing is determined by existing game rules.
  Embedded equipment: none.
vfx/electric_pillar_warning/
  4 PNG(s), 640 x 640, 16 FPS, play once / hold, anchor (320, 384).
  Purpose: Independent transparent visual; NON-DAMAGING hollow warning. Timing is determined by existing game rules.
  Embedded equipment: none.
vfx/final_shockwave_warning/
  4 PNG(s), 640 x 640, 16 FPS, play once / hold, anchor (320, 384).
  Purpose: Independent transparent visual; NON-DAMAGING hollow warning. Timing is determined by existing game rules.
  Embedded equipment: none.
vfx/electric_pillar_startup/
  4 PNG(s), 640 x 832, 16 FPS, play once / hold, anchor (320, 720).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/electric_pillars/
  4 PNG(s), 640 x 832, 16 FPS, loop, anchor (320, 720).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/sequential_electrical_strikes/
  4 PNG(s), 640 x 832, 16 FPS, play once / hold, anchor (320, 720).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_domination_activation/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 400).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_domination_aura/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 400).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/electrical_charging_particles/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 400).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/ground_illumination/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 400).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/electrical_pulses/
  4 PNG(s), 768 x 640, 16 FPS, loop, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/node_discharge/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/final_energy_charge/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/energy_convergence/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/final_electrical_impact/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/electrical_dissipation/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_disappearance/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/circuit_wide_discharge/
  4 PNG(s), 768 x 640, 16 FPS, play once / hold, anchor (384, 352).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/thunder_arrow_charge/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/thunder_arrow_impact/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/thunder_arrow_sparks/
  4 PNG(s), 640 x 512, 16 FPS, play once / hold, anchor (320, 256).
  Purpose: Independent transparent visual; rendering does not emit damage events.
  Embedded equipment: none.
vfx/massive_final_shockwave/
  6 PNG(s), 896 x 896, 18 FPS, play once / hold, anchor (448, 448).
  Purpose: Separate radial six-stage final shockwave; never substitute a pillar or infer fullscreen damage.
  Embedded equipment: none.
vfx/thunder_arrow_trail/
  4 PNG(s), 832 x 576, 18 FPS, play once / hold, anchor (736, 288).
  Purpose: Wake only, no second arrowhead. Rightmost rounded spark is attachment to projectile tail.
  Embedded equipment: none.
portraits/ultimate_cut_in/
  1 PNG(s), 1024 x 960, 0 FPS, play once / hold, anchor (512, 928).
  Purpose: Original approved transparent portrait retained. Independent cut-in; no opponent, stage or baked title.
  Embedded equipment: none.
