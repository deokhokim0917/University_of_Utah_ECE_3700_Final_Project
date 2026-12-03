UTAH ARCADE - PROFESSOR BHUTTA COMPLETE ASSETS
Production date: 2026-11-21

1. PACKAGE AND SCOPE
====================
181 actual sequential RGBA PNG frames in 43 animation directories:
  105 original-character frames, 28 independent clone frames, 48 VFX frames.
All requested animation categories are populated. This is an asset package,
not a patched or playable copy of Utah Arcade. The provided game's source code,
hardware protocol, collision logic and damage rules have not been changed.
All artwork is compact keyframe animation, not high-frame-count inbetweening.

2. APPROVED APPEARANCE
=====================
Primary identity reference: the approved seven-character master, first figure.
Bhutta retains swept-back dark hair, long full black beard, thick eyebrows,
gray/rust/white plaid button-up long-sleeve shirt, charcoal trousers, and black
sneakers with pale/white soles. Adult body proportions replace the older game's
shorter/chibi silhouette. No equipment is attached to these character poses.
Clones retain this recognizable silhouette and clothing with a dark violet/navy
palette. Minor hand-drawn detail and anatomy variation remains between poses.

3. FILES AND COMPLETE DIRECTORY INVENTORY
========================================
README.txt                   This self-contained integration guide.
asset_manifest.csv           One row per animation; actual counts and dimensions.
animation_metadata.json      Exact per-frame file list, FPS, anchors, source
                             rectangles, scaling, opaque bounds and phase ranges.
integration_example.py       Pygame loader/blitter and independent clone controller.
validation_report.json       Measured file and structural checks, and limitations.
checksums.sha256             SHA-256 of every other file in this package.
review/preview.html          Offline animation player; open after extracting ZIP.
review/*_contact_sheet.jpg    Visual inspection sheets, NOT gameplay assets.
production/                  Reproducible extraction scripts, selected source
                             atlases, source Batch A manifest and prompt notes.

Each animation folder contains frame_000.png ... frame_NNN.png, starting at 0.
Additional recovery_to_idle and residual_digital_fragments folders make the
requirements that were omitted from the sample tree explicit.
  character/idle/
  character/walk_forward/
  character/walk_backward/
  character/fall/
  character/landing/
  character/jump_start/
  character/jump_rise/
  character/attack_1_left_punch/
  character/attack_2_right_punch/
  character/attack_3_kick/
  character/block/
  character/block_impact/
  character/hit_light/
  character/hit_heavy/
  character/knockback/
  character/knockdown/
  character/grounded/
  character/getup/
  character/skill_syntax_error/
  character/ultimate_activation/
  character/ultimate_recovery/
  character/victory/
  character/defeat/
  character/recovery_to_idle/
  clones/idle/
  clones/run/
  clones/attack_startup/
  clones/attack/
  clones/attack_recovery/
  clones/disappear/
  clones/summon/
  vfx/holographic_terminal/
  vfx/programming_code/
  vfx/syntax_error_warning/
  vfx/digital_glitch/
  vfx/digital_explosion/
  vfx/digital_particles/
  vfx/residual_digital_fragments/
  vfx/clone_attack_impact/
  vfx/ultimate_dark_energy/
  vfx/clone_spawn/
  vfx/clone_shadow_trail/
  vfx/clone_disappearance/

4. MEASURED ANIMATION INVENTORY
===============================
Animation path                           #    pixels      FPS playback
character/idle                             4  768x640    6  loop
character/walk_forward                     4  768x640   10  loop
character/walk_backward                    4  768x640   10  loop
character/fall                             4  768x640   10  once/hold
character/landing                          4  768x640   10  once/hold
character/jump_start                       3  768x640   12  once/hold
character/jump_rise                        2  768x640    8  once/hold
character/attack_1_left_punch              5  768x640   14  once/hold
character/attack_2_right_punch             5  768x640   14  once/hold
character/attack_3_kick                    6  768x640   12  once/hold
character/block                            4  768x640   12  once/hold
character/block_impact                     4  768x640   12  once/hold
character/hit_light                        4  768x640   12  once/hold
character/hit_heavy                        4  768x640   12  once/hold
character/knockback                        4  768x640   10  once/hold
character/knockdown                        4  768x640   10  once/hold
character/grounded                         4  768x640    6  loop
character/getup                            4  768x640   10  once/hold
character/skill_syntax_error              12  768x640   12  once/hold
character/ultimate_activation              4  768x640   10  once/hold
character/ultimate_recovery                4  768x640   10  once/hold
character/victory                          4  768x640    7  once/hold
character/defeat                           4  768x640    7  once/hold
character/recovery_to_idle                 4  768x640   10  once/hold
clones/idle                                4  768x640    8  loop
clones/run                                 4  768x640   14  loop
clones/attack_startup                      4  768x640   14  once/hold
clones/attack                              4  768x640   14  once/hold
clones/attack_recovery                     4  768x640   14  once/hold
clones/disappear                           4  768x640   12  once/hold
clones/summon                              4  768x640   12  once/hold
vfx/holographic_terminal                   4  512x512   10  once/hold
vfx/programming_code                       4  512x512   10  loop
vfx/syntax_error_warning                   4  512x512   10  loop
vfx/digital_glitch                         4  512x512   16  once/hold
vfx/digital_explosion                      4  512x512   16  once/hold
vfx/digital_particles                      4  512x512   16  once/hold
vfx/residual_digital_fragments             4  512x512   16  once/hold
vfx/clone_attack_impact                    4  512x512   16  once/hold
vfx/ultimate_dark_energy                   4  512x512   10  loop
vfx/clone_spawn                            4  512x512   16  once/hold
vfx/clone_shadow_trail                     4  512x512   16  once/hold
vfx/clone_disappearance                    4  512x512   16  once/hold

"once/hold" means play once and clamp to the last pose until the gameplay state
changes. Do not loop block entry, knockdown, getup, attacks, victory or defeat.
Grounded is a subtle breathing loop. Fall is a one-shot held while descending.
Ultimate aura frames 0-2 grow in size: for a steady long aura, hold frame 3 or
alternate 2-3 instead of looping the full buildup. All FPS values are suggestions.

5. ORIENTATION, SCALE, ANCHORS AND ALPHA
======================================
Character and clone frames: 768 x 640 pixels, ground/world anchor (384, 600).
Nominal neutral standing artwork height: approximately 550 pixels.
Facing: screen-right; horizontal flip for screen-left.
All coordinates use a top-left canvas origin. Canvas anchors are continuous
coordinates: for a flipped image use (width - anchor_x, anchor_y).
Blit top-left = (world_x - anchor_x, world_y - anchor_y), after applying scale.
At the supplied game's 162-pixel standing height, use scale = 162 / 550 for
EVERY character/clone frame, including crouching, jumping and prone poses.
Do not individually scale each opaque bounding box to the same height.
Do not recompute ground anchors from each frame at runtime: that destroys the
intentional airborne clearance and causes dissolving clones to move vertically.

Batch A was translated using its supplied exact frame anchors, without resizing
its artwork. New source atlases use uniform scale per atlas, corrected pivots,
and measured ground alignment. Low/prone poses keep the same anatomical scale.
Airborne knockback, rising/falling poses and dissolution fragments deliberately
do not have their lowest visible pixel on the ground line. Physics supplies
world-space translation. Very small subpixel/hand-drawn foot variation remains.
Frames have generous common-canvas padding. All substantial ink lies inside it.

VFX frames: 512 x 512 pixels. Default center anchor (256, 256).
ultimate_dark_energy and clone_spawn use ground anchor (256, 448).
Effects preserve their growing/shrinking size within a fixed canvas.
PNG is straight alpha, with truly zero-alpha background pixels and partially
transparent antialiased edges. Use convert_alpha() and ordinary alpha blits;
do not set a color key or blindly apply additive blending to entire images.
Tiny very-low-alpha atlas residue outside padded extraction bounds is omitted.
No backgrounds were painted behind the delivered gameplay sprites.

6. MOVEMENT, DEFENSE, DAMAGE AND RECOVERY
=======================================
idle/walk_forward/walk_backward are loops. Keep backward-walking sprites facing
the opponent; walking direction is world velocity, not automatic sprite facing.
jump_start: 3 frames (anticipation, crouch, push-off), then jump_rise: 2 airborne
poses. Hold the second airborne pose until vertical velocity changes sign;
then fall. On floor collision play landing and return to idle/movement.
Avoid changing physics jump height based on artwork bounds.

block: entry into forearm guard, then hold last frame. block_impact: short
grounded compression/stagger, then block hold if input is still held.
hit_light and hit_heavy stay standing. Ordinary punches must not trigger
knockdown by default. Use game-defined hit severity to select knockback or
knockdown. Suggested strong-hit chain: knockback -> knockdown -> grounded ->
getup -> idle, controlled by floor collision and gameplay stun duration.
defeat is a kneeling collapse; for a KO already on the floor, hold grounded
instead of forcing the fighter back up into the standing defeat entry.
victory is a fist raise. recovery_to_idle is an optional common recovery;
skill and ultimate already contain action-specific recovery poses.

7. THREE-HIT BASIC COMBO
=======================
Attack 1: attack_1_left_punch, 5 frames at 14 FPS (~0.357 s).
  0-1 wind-up, 2 partial extension, 3 full left jab impact, 4 recovery.
Attack 2: attack_2_right_punch, 5 frames at 14 FPS (~0.357 s).
  0-1 wind-up, 2 partial extension, 3 right cross impact, 4 recovery.
Attack 3: attack_3_kick, 6 frames at 12 FPS (0.500 s).
  0 knee chamber, 1 partial extension, 2 full extension, 3 impact follow-through,
  4 knee retraction, 5 guard.
The separate animations can be reused individually or queued in order 1->2->3.
Recommended visual active frames: punch frame 3; kick frames 2-3. One attack
instance must not deal damage once per rendered active frame. Keep hit IDs,
input buffers, cancel windows, combo timing and damage in the game authority.
Horizontal flipping changes screen direction, not the authored combo identity.

8. SYNTAX ERROR CHARACTER PHASES AND SEPARATE EFFECT TIMING
=========================================================
skill_syntax_error contains 12 frames at 12 FPS, nominal total 1.0 second.
Frames 0-3: hands rise and open (0.000-0.333 s).
Frames 4-7: alternating typing hands (0.333-0.667 s).
Frames 8-9: command preparation and forward activation (0.667-0.833 s).
Frames 10-11: recover fighting guard (0.833-1.000 s).
The engine may loop typing frames 4-7 while charging; do not loop all 12 frames.

Suggested separate effect schedule relative to cast start:
  0.150 s: holographic_terminal appears beside the caster's hands.
  0.333 s: programming_code begins; cycle its 4 frames or hold completed code.
  0.550 s: syntax_error_warning appears near the target, 4 frames at 10 FPS.
  0.750 s: digital_glitch overlays the target area, 4 frames at 16 FPS.
  0.833 s: digital_explosion starts at the target torso, 4 frames at 16 FPS.
  0.875 s: digital_particles begins around the impact, 4 frames at 16 FPS.
  1.083 s: residual_digital_fragments drifts away, 4 frames at 16 FPS.
  1.000 s: caster returns to idle; target VFX may finish independently.
Tune the authoritative hit timestamp to match the expanding blast (for example
0.895 s, explosion frame 1), not every VFX frame. This is a visual proposal,
not a change to the game's damage or skill cooldown values.

Placement starting points in 162-pixel-character gameplay units:
  Terminal center: (caster_x + facing*65, caster_y - 95), scale about 0.40.
  Code: over terminal monitor center, scale about 0.18; use terminal frame 1
        as the blank monitor hold if overlaying code (frames 2-3 include UI bars).
  Warning: (target_x, target_y - 180), scale about 0.45-0.60 for readability.
  Glitch/explosion/particles: (target_x, target_y - 75), scale about 0.45-0.65.
These are starting values, not measured screen-layout constraints. Keep the
warning clamped to the visible screen. Text is English and must NOT be mirrored
when the caster faces left; reposition its anchor without flipping lettering.
If visual damage should stay where it occurred, snapshot target position when
the explosion starts. If a warning tracks a moving target, update only its
world anchor before detonation. No opponent is permanently baked into any VFX.
digital_glitch provides overlay scanlines; actual displacement of target pixels
requires an engine render effect and is not implemented by a PNG alone.

9. INDEPENDENT SHADOW CLONE ULTIMATE
==================================
Original Bhutta: ultimate_activation (4 frames at 10 FPS) -> summoning hold
as needed -> ultimate_recovery (4 frames at 10 FPS) -> idle.
Draw ultimate_dark_energy behind the original, rooted at the ground anchor.
At activation frame 2, instantiate 3 or more clone entities as game rules allow.
Use staggered spawn positions and start delays (e.g. 0.00, 0.10, 0.20 s), and
their own animation timers. Each clone's finite sequence is:
  summon -> idle (optional waiting) -> run -> attack_startup -> attack ->
  attack_recovery -> disappear -> remove entity.
summon uses the authored disappearance sequence in reverse; it is a deliberate
reuse, not an empty placeholder or an alpha-faded static stand-in.

Run frames are in-place. Each clone independently owns x, y, velocity, facing,
target reference, animation name/time, attack ID and one-hit latch. Chase the
current opponent while running. When in range, stop and lock facing for the
attack. Attack frame 2 is the strongest full-extension pose. A clone attempts
one hit, completes recovery, dissolves, and is removed even if that hit misses.
Collision, damage, blockers and cancel conditions remain game responsibilities.
Never reset clone.x/y every tick from original Bhutta's current position.
Never select clone frames using the original fighter's current animation index.

Separate effects:
  clone_spawn at each clone's spawn position during summon.
  clone_shadow_trail behind moving clones; short lived and facing-aware.
  clone_attack_impact only when authoritative collision reports a hit.
  clone_disappearance at the clone's last world position during dissolution.
Clear clones, queued spawns, hit registries and attached VFX at round end/reset.
Also cancel pending summons if the game's ultimate-interruption rules require it.
integration_example.py supplies a small independent controller with per-clone
timers, chase motion, staggered starts, one attack callback and automatic cleanup.
It is an integration example, not a replacement for the authority's hit rules.

10. PYTHON / PYGAME LOADING
==========================
Extract this directory beside your code, then after pygame.init() and
pygame.display.set_mode(...):

    from integration_example import load_animation, frame_at, blit_at
    frames, anchor = load_animation('character/idle', scale=162/550)
    frame = frames[frame_at('character/idle', state_elapsed_seconds)]
    blit_at(screen, frame, anchor, (fighter.x, fighter.y), fighter.facing)

Import using your project package path or add this directory to sys.path once.
Reset state_elapsed_seconds when changing animation. Cache loaded and scaled
frames; do not open PNGs every frame. Share immutable frame surfaces among clones,
but never share mutable state timers. Preload clones and both facing directions
if frame flipping becomes a performance concern. Use dt in seconds throughout.
Load only the animations you need: all 181 unscaled RGBA frames consume roughly
300 MiB decoded, substantially more than their compressed PNG files. At the
suggested gameplay scale the character frames use far less memory.

11. MIGRATION FROM THE ATTACHED UTAH ARCADE GAME
===============================================
The uploaded game1/assets/bhutta/fighter.png is a 6x6 atlas of 209x209 cells.
Its animations.json and frame indices describe the old textbook/DEMUX design.
These new separate PNG files are NOT a drop-in 6x6 fighter.png replacement.
Keep the old portraits and other characters unless separately changing them.

Relevant source in the uploaded archive:
  game1/bhutta.py: Bhutta ability_frame/spawn_effect and CloneManager.advance.
  game1/bhutta_visuals.py: draw_fighter, draw_clones and draw_effects.
  game1/assets/bhutta/animations.json: old index-based animation definitions.

The existing CloneManager.advance assigns clone positions from the original
fighter each tick, and BhuttaVisuals.draw_clones uses the original fighter's
frame index. Replace those couplings with independent clone state and position
when adopting this ultimate. The old skill throws code words from a textbook;
replace its visual sequence with Syntax Error's cast phases and target-based VFX.
The asset manifest alone does not change those gameplay behaviors.
Use named animation lookup, common anchors and phase metadata in the renderer.
Retain the project's authoritative collision/damage/network behavior and hardware
input integration. No FPGA or Arduino firmware changes are part of this package.

12. REUSE AND PRODUCTION PROVENANCE
==================================
All six Batch A sheets were inspected and reused:
  idle, walk_forward, walk_backward, fall, landing: all four source frames each.
  jump: first three source frames -> jump_start; final frame -> jump_rise.
  fall frame 0 is additionally reused as the second jump_rise pose.
Original Batch A pixels were neither repainted nor enlarged; only extraction
and canvas/anchor translation were applied. Its source manifest is retained.
The older 6x6 game artwork was inspected for identity and integration mapping,
but not used as new production animation because it has different proportions.
No real photograph was provided among the attachments.

New art was generated using the built-in image-generation tool, with approved
master and Batch A idle as character references. A separate inbetween atlas adds
partial punch and kick extensions. Selected source atlases are included under
production/source/; extraction rectangles are in animation_metadata.json.
A broad-glow clone atlas and an early broad-glow Syntax Error atlas were rejected;
they are not used in this ZIP. Clone summon intentionally reverses dissolution.
recovery_to_idle intentionally shares ultimate recovery and idle poses.

13. VALIDATION AND LIMITATIONS
=============================
validation_report.json records actual checks: expected categories, PNG decoding,
RGBA/zero alpha, consistent dimensions, frame counts and numbering, no substantial
ink at output boundaries, unique frames within each animation, fixed anchors,
manifest consistency, and independent clone lifecycle checks. Contact sheets
were reviewed for articulated movement, correct outfit, clear attack phases,
ground alignment and separation of ordinary hit reactions from knockdown.
The final ZIP is CRC-tested, extracted and its file hashes compared to originals.

Missing requested animation categories: NONE.
Missing requested PNG/VFX categories: NONE.
Remaining integration/quality limits:
  - Compact 2-12-keyframe clips, usually four frames; no optical-flow or fabricated
    duplicate-frame padding. Hand-drawn details and cross-atlas poses can vary.
  - Subpixel anatomy/foot variation remains; anchors are standardized, not a claim
    of motion-capture precision. Review playback at your actual game resolution.
  - Pygame is not installed in this production environment. PNGs and the pure
    Python clone controller are tested, but Pygame rendering, collision/damage,
    complete game playback and FPGA/Arduino operation are not run here.
  - The old game still requires integration as described above. No standalone
    game executable, sound effects, hitbox authoring or hardware changes included.
  - True target-pixel glitch displacement is an engine feature, beyond overlay PNGs.

To review: extract ZIP and open review/preview.html in a browser. Choose any
animation, play/pause, adjust playback rate, flip character facing, and show the
anchor. Browser viewer uses the actual PNG files without external dependencies.
Do not use contact-sheet JPEGs as sprites; they intentionally have dark backgrounds.
