UTAH ARCADE — PROFESSOR BELLOWS COMPLETE ASSET PACKAGE
====================================================

1. DELIVERY AND SCOPE
This package contains 298 transparent PNG files in 75 asset folders: 70 animated
sequences/orientation sets and 5 deliberately static equipment components.
It supplies the complete requested Bellows art inventory, including movement,
three independent attacks, defense, damage reactions, foam shield, deployment,
independent turret, hammer/wrench construction, giant speaker, and sonic VFX.
There are no empty animation folders or placeholder PNG files.

This is an asset package plus visual integration example, not a patched game.
The original combat code and hardware interface have not been modified.
No requested asset category is omitted. Game event wiring, gameplay playtesting,
Pygame runtime testing, and DE10-Lite/Arduino testing remain integration work.
Individual poses are authored arcade keyframes; they are not motion-capture or
pixel-identical automated in-betweens. Review at the intended game display size.

2. VISUAL REFERENCE AND PROVENANCE
The supplied corrected master is definitive for Bellows: clean-shaven angular
face, short swept light-brown hair, burgundy cable-knit sweater, white collar,
charcoal trousers and brown leather shoes, with adult body proportions.
The older game body atlas uses a shorter/chibi silhouette; new body animations
follow the corrected master instead. No Bellows photograph was supplied.
The source game ZIP was inspected before building the art.

The original foam, turret, speaker, sonic, and effect atlases are reused where
appropriate. Their dark metal, burgundy panels, logic-gate badge, green wiring,
amber turret lights and lime speaker cones remain recognizable. New tools,
components, body poses, disappearance poses and supplemental VFX extend them.
Body frames contain no baked-in foam wedge, turret, speaker, hammer or wrench.
Use the attachment records to render held equipment with the character.
animation_metadata.json records each source image SHA-256, source crop and scale.
The original source atlases are not duplicated inside this archive.

3. PACKAGE CONTENTS
README.txt                    This integration guide and complete inventory.
asset_manifest.csv            Actual frame counts, sizes, suggested FPS and status.
animation_metadata.json       Per-frame paths, anchors, source data and attachments.
construction_timeline.json    Normalized adjustable construction choreography.
mechanics_reference.json      Extracted numeric constants from the supplied game.
integration_example.py        Pygame loader, attachment renderer and visual selectors.
validate_assets.py            Repeatable PNG/manifest/metadata and selector checks.
validation_report.json        Results from validation before packaging.
checksums.sha256              SHA-256 of packaged files, excluding this checksum file.
review/preview.html           Offline animation and full ultimate presentation player.
review/*_contact_sheet.jpg    Character, equipment and VFX inspection boards.
review/attachment_review.jpg  Composited foam, hammer and wrench placement review.
character/<animation>/        Body-only transparent PNG sequences.
equipment/<asset>/            Independent equipment, components and device sequences.
vfx/<effect>/                 Independently positioned transparent effects.

Each asset folder contains frame_000.png, frame_001.png, etc. The full directory
inventory, including every actual dimension and count, is in section 12 below.
Review JPG files are documentation, not runtime assets.

4. ORIENTATION, ANCHORS, SCALE AND TRANSPARENCY
All authored sprites face right. Use horizontal flipping for left-facing art.
Character canvas: 768 x 640. Fixed world ground anchor: (384, 600).
Nominal upright art height: 550 pixels; crouches, airborne and prone poses have
different visible heights by design. Do not scale each frame by its own bounds.
Render at one fixed character scale: desired_standing_height / 550.
The existing renderer uses a 162-pixel standing height, so start at 162/550.
Its turret height is 0.6x standing height and speaker height is 1.8x standing height.
Use turret scale = standing_height*0.6/300; speaker = standing_height*1.8/660.
All speaker stages share one scale so an incomplete stage naturally grows.

Draw top-left = world_anchor - metadata_anchor*scale. When flipping the image,
mirror the anchor x as flipped_image_width - original_anchor_x*scale.
Mirror attachment offsets around the body's world anchor, not around the hand.
Ground alignment remains fixed for standing poses; physics must supply world
movement, jumping and knockback. Airborne/prone poses retain intended clearance.
The step-back animation is in-place: presentation code supplies retreat travel.

Tool images have a fixed grip anchor (256, 320), not a floor anchor. Foam uses
(80, 256), the rear-face grip. The attachment's point is measured on the body
canvas; attachment.scale multiplies the body scale. Render behind_body tools
first, then the body, then front attachments (foam). Respect the recorded frame
index for hammer/wrench orientations; they are not autonomous looping tools.
Sonic wave and blast anchors (80, 230) are LEFT emission tips. A centered blit
would misalign the blast with the speaker baffle.

PNG assets are straight-alpha RGBA with transparent margins and soft antialiasing.
Use pygame.image.load(...).convert_alpha() after display initialization, followed
by ordinary alpha blits. No opaque background/chroma-key removal is needed.
Charging rings and distortion remain translucent. screen_distortion is a ripple
overlay texture, not an implemented framebuffer displacement shader.
Load on demand and cache display-sized frames; full native decoding of every
PNG consumes approximately 471.0 MiB before transformed copies.

5. PLAYBACK AND BASIC COMBO
The manifest FPS values are visual suggestions, not combat timing changes.
For a timed action, map existing action progress 0..1 across its frame count.
For loops, use elapsed*FPS modulo count. For non-loops, clamp to the last frame.
Static equipment has FPS=0 and one frame; handle it without division by zero.
Gameplay events must come from the existing game, never from preview frame index.

Combo: attack_1_left_punch -> attack_2_right_punch -> attack_3_kick.
Each punch contains wind-up 0, extension 1, impact 2, recovery 3.
Kick uses preparation 0, extension 1, impact 2, recovery 3 and neutral finish 4.
They are separately playable sequences. Their engine windows, hitboxes, damage,
cancel/buffer behavior and input gating remain governed by the game.
Use return_to_idle after a reaction if appropriate; don't interrupt engine locks.
Normal block holds its last defensive pose. block_impact is a separate flinch.
Light/heavy hits, knockback, knockdown, grounded and getup are separate states.

6. FOAM WEDGE SHIELD
Play foam_shield_activation -> foam_shield_hold (loop while allowed) ->
foam_shield_impact on a valid block -> hold or foam_shield_recovery.
Metadata attaches the physical wedge to the hands and removes it at the start/
end of the reach/lower gesture. Body-only files stay reusable independently.
equipment/foam_wedge frames show rest, compression, stronger compression and
spring-back. The impact body sequence selects these poses with hand corrections.
Spawn vfx/foam_shield_impact at the front face on the game's block event.
These are restrained foam chips, dust and impact strokes, not a magical shield.
The game continues to own collision, guard rules, duration and damage reduction.

7. LOGIC-GATE TURRET — PRESERVE THE EXISTING GAME
The inspected bellows.py has two resource slots with this lifecycle:
READY -> RESERVED -> DEPLOYED -> RECHARGING -> READY.
Deployment is INSTANT in the same simulation step. The 0.16-second body gesture
is cosmetic and must not add an action lock or delay the turret's creation.
turret_deployment frames: 0 startup, 1-2 gesture/deploy, 3 recovery, suggested25FPS.
Draw its independent deploy/idle art at its own floor position and facing.
Placement offset is 72 display pixels; arena edge clamp is 40 pixels.
Direction locks at placement. The turret is untargetable, with no body/hurtbox
and no obstacle collision. Keep it outside fighter collision candidates.

Shots occur at turret ages 0.35 and 1.15 seconds (0.80-second interval).
The original telegraph shows dim charge during the last 0.32 seconds before a
shot, bright during the last 0.15. First-shot recoil lasts under0.08 seconds;
recovery continues until0.18 seconds after that shot. These visual windows can
select normalized frames without changing the authoritative fire events.
The turret immediately vanishes after its SECOND shot. There is no extra wait
for its disappearance frames. Already emitted shells continue independently.
The 5-second slot recharge begins exactly once when the turret disappears or
is consumed by the ultimate, not at placement or the first shot.
Optional disappear art is a detached cosmetic effect only. It must not retain
a live turret, block a slot, delay recharge or produce another projectile.

For charge, use equipment/logic_gate_turret/charge and vfx/turret_charge.
For fire, use fire poses plus turret_muzzle at the existing muzzle point.
Spawn one independent projectile only when LogicGateTurret.fire is called.
Animate turret_projectile and optional turret_projectile_trail along the existing
shell; turret_impact appears on a confirmed hit. The impact uses original spark
art, matching the game's existing effect reuse. No projectile behavior is added.
Existing muzzle: base + direction*61, floor-69. Shell speed560px/s, hitbox26x20,
maximum age4s; profile damage10/guard2, hit0.26s, push150, gauge10.
Read constants from the current game during integration; do not hard-code this
documentation over newer gameplay tuning. mechanics_reference.json is a snapshot.

8. ULTIMATE CONSTRUCTION — ADJUSTABLE PRESENTATION
Existing eligibility: full gauge100, nearest own active unreserved turret within
190px. Consume that turret through the existing game path, starting its slot
recharge exactly once. Do not create another turret slot or duplicate consumption.
BUILD_OFFSET is95px. Bellows and the speaker have separate world/presentation
anchors. Bellows works from the rear side, facing the speaker and opponent.

First play ultimate_activation; reveal the speaker frame/components. Then drive
construction_timeline.json with normalized presentation progress:
  0.00-0.15  hammer draw / initial frame
  0.15-0.38  hammer swings / partial speaker
  0.38-0.50  wrench draw / partial speaker
  0.50-0.74  wrench tightening / final assembly
  0.74-0.88  completion / complete speaker
  0.88-1.00  step backward / complete speaker
Suggested construction length:1.8 seconds (within requested1.5-2.0 seconds).
The inspected existing frozen construction presentation is1.4 seconds. The same
normalized choreography supports it. Changing presentation length is an explicit
integration choice: do not silently lengthen combat locks or fire deadlines.
The inspected roster CinematicProfile uses duration=CONSTRUCTION_SECONDS and
kind=sequence. Its cues are construct at0,.36,.55,.72s, cable at.9s and
speaker_charge at1.08s. Remap those presentation cues if changing build duration.
Keep the shared frozen presentation clock synchronized with the chosen duration.

character/ultimate_construction is a24-frame convenience montage containing
the same separately delivered draw/swing/tighten/complete/step-back poses; it is
intentional reuse, not24 additional unique poses. Play at13.333FPS for1.8seconds.
The normalized per-phase timeline is preferred when syncing the device and tools.
hammer_impact adds a separate4-frame contact/follow-through option. At each actual
visual strike, layer hammer_impact and construction_sparks at the tool contact;
choose one impact event per stroke. During tightening, place the bolt/washer
sequence at the cabinet work point and use the supplied wrench orientation.
Static panel, cone and cable components may translate/rotate into place; do not
double-draw them over assembly frames that already contain those components.
The existing assembly sequence visibly expands a turret base into a tall speaker.
The static frame is an alternative initial stage for a component-build presentation.

Keep the giant speaker in an independent presentation object. The complete pose
is intentionally static; charge, vibrate, fire and disappear are actual sequences.
After assembly, Bellows steps backward, the speaker charges, and sonic_blast_reaction
provides Bellows' braced reaction. Keep the speaker anchored while its cones move.

9. SONIC DISCHARGE AND RECOVERY
After construction, combat time resumes under the existing sonic ability.
WAVE_START=0.15s; WAVE_SPEED=2600px/s. PRESSURE_END=2.10s;
SONIC_SECONDS=2.35s. The original speaker baffle emission point is base +
direction*78, floor-121. The hit band is floor-270 through floor.
Existing sonic profile: damage32, guard8, knockdown, hit0.3s, launch300.
Opponent carry, pin, wall impact, release and gravity remain owned by existing
SonicPin/AbilityArena behavior. No new damage/cooldown/limits are introduced.

Charge: equipment/giant_speaker/charge + vfx/speaker_charge (hollow lime rings).
Release: fire poses, vfx/sonic_blast at the emission tip, then vibrate and looping
sonic_wave while the existing pressure phase is active. Scale the visible wave's
reach to the authoritative front; do not let a fixed PNG imply a larger hitbox.
Layer screen_distortion lightly over the wave region. Use sonic_impact on the
game's confirmed impact event, floor_dust along contact and sonic_dissipation
on release. Draw them independently; the opponent is never baked into an effect.
Speaker disappearance belongs to the existing post-pressure visual window;
remove it when the sonic cast ends/cancels even if its last frame was not shown.
Use ultimate_recovery -> idle only when the engine permits it.

10. PYTHON/PYGAME INTEGRATION
Open review/preview.html after extracting the whole ZIP to view frames, flip,
show anchors/attachments and play the full ultimate presentation. It uses local
relative image paths and embedded metadata, so no server/network is needed.
For the Python art player, use a Pygame-enabled environment and run:
  python integration_example.py
Arrow keys choose an asset, F flips, C toggles construction.
It is an art preview, not a gameplay or hardware test.

Minimal game-side usage after pygame.display.set_mode:
  from integration_example import SpriteBank, frame_at
  bank = SpriteBank(path_to_extracted_asset_root)
  name = 'character/attack_1_left_punch'
  idx = frame_at(bank.meta[name], action_elapsed,
                 progress=action_elapsed / existing_action_duration)
  bank.draw_character(screen, name, idx, (fighter.x, fighter.y),
                      scale=162/550, facing=fighter.facing)

For turrets, call bank.draw_turret(screen, turret, bellows.TURRET_SHOT_TIMES).
The helper reads state only. Existing LogicGateTurret.update/fire/vanish/consume
must remain the sole owners of resource transitions and shell spawning.
For construction, bank.draw_construction accepts progress and separate body_foot
and speaker_base arguments. It does not move the fighter's logical collision body.
For sonic, speaker_visual receives WAVE_START/PRESSURE_END/SONIC_SECONDS from the
current game. Keep its clock independent of the frozen construction presentation.
Map current state names in bellows_visuals.py to these paths; replacing old atlas
files in place is insufficient because this package uses individual PNGs and new
anchor metadata. Preserve its independent draw_turret/draw_speaker/draw_sequence
architecture. The loader's bounded image cache avoids loading the full archive.

11. VERIFICATION AND LIMITS
validation_report.json records actual image decoding, RGBA/transparency checks,
consistent canvas sizes, nonempty visible content, transparent outer borders,
sequential filenames, unique visible frames within every animated sequence,
attachment targets, CSV agreement, required inventory and visual-selector tests.
Source grids were extracted using connected silhouettes for full raised hands,
prone bodies and equipment. Contact sheets and composited tool grips were reviewed.
Unique pixels alone do not prove natural animation; visual pose review supplements
that automated check. Native keyframe cadence may need engine-specific holds.
Static reusable parts are explicitly marked static withFPS0. Tool orientation sets
are selected by attachments. Several device poses/VFX intentionally reuse the
original game artwork, and ultimate_recovery reuses return_to_idle.
The offline preview JavaScript passed syntax and simulated-render checks. Browser
rendering could not be tested because Chromium was blocked by the environment.
ZIP extraction and hashes were checked after packing. See checksums.sha256 for
an external recheck. Full-game, Pygame display and hardware tests were not run.

12. COMPLETE DIRECTORY / ANIMATION character/idle/
  4 frame(s), 768 x 640, 6 FPS, loop, anchor (384, 600).
  
character/walk_forward/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  
character/walk_backward/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  
character/jump_start/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  
character/jump_rise/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/fall/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/landing/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/return_to_idle/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/attack_1_left_punch/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/attack_2_right_punch/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/attack_3_kick/
  5 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/block/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/block_impact/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/hit_light/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/hit_heavy/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/knockback/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/knockdown/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/grounded/
  4 frame(s), 768 x 640, 6 FPS, loop, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/getup/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/foam_shield_activation/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_hold/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_impact/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_recovery/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/turret_deployment/
  4 frame(s), 768 x 640, 25 FPS, once / hold final, anchor (384, 600).
  Deployment gesture is a 0.16-second visual flourish; turret spawns immediately and movement remains unlocked.
character/ultimate_activation/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  
character/victory/
  4 frame(s), 768 x 640, 7 FPS, once / hold final, anchor (384, 600).
  
character/defeat/
  4 frame(s), 768 x 640, 7 FPS, once / hold final, anchor (384, 600).
  
character/hammer_draw/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/hammer_swing/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/wrench_draw/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/wrench_tightening/
  4 frame(s), 768 x 640, 12 FPS, loop, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/hammer_impact/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/construction_completion/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/stepping_backward/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/sonic_blast_reaction/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/ultimate_construction/
  24 frame(s), 768 x 640, 13.3333 FPS, once / hold final, anchor (384, 600).
  24 authored keyframes over 1.8 seconds; normalized timeline supports 1.4-second existing cinematic or requested 1.5-2.0-second presentation.
character/ultimate_recovery/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Deliberate reuse of authored return-to-idle motion after sonic cast.
equipment/foam_wedge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (80, 256).
  Original foam artwork reused; normal, compression, strong compression, spring-back. Per-frame rear-face grip corrected.
equipment/logic_gate_turret/deploy/
  2 frame(s), 512 x 384, 16 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/idle/
  2 frame(s), 512 x 384, 6 FPS, loop, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/charge/
  2 frame(s), 512 x 384, 12 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/fire/
  3 frame(s), 512 x 384, 30 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/cooldown/
  3 frame(s), 512 x 384, 20 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/giant_speaker/assembly/
  6 frame(s), 640 x 768, 8 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/partial/
  3 frame(s), 640 x 768, 10 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/final_assembly/
  3 frame(s), 640 x 768, 10 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/complete/
  1 frame(s), 640 x 768, 0 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/charge/
  2 frame(s), 640 x 768, 14 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/vibrate/
  4 frame(s), 640 x 768, 24 FPS, loop, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/fire/
  5 frame(s), 640 x 768, 24 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/logic_gate_turret/disappear/
  4 frame(s), 512 x 384, 16 FPS, once / hold final, anchor (256, 352).
  Optional cosmetic exit only. Existing turret is removed immediately after second shot/consumption; never delay slot recharge for this visual.
equipment/giant_speaker/disappear/
  4 frame(s), 640 x 768, 16 FPS, once / hold final, anchor (320, 736).
  Optional cosmetic exit only. Existing turret is removed immediately after second shot/consumption; never delay slot recharge for this visual.
equipment/hammer/
  4 frame(s), 512 x 512, 12 FPS, once / hold final, anchor (256, 320).
  Four authored tool orientations with fixed grip anchor. Select using body attachment metadata; do not play independently out of sync.
equipment/wrench/
  4 frame(s), 512 x 512, 12 FPS, once / hold final, anchor (256, 320).
  Four authored tool orientations with fixed grip anchor. Select using body attachment metadata; do not play independently out of sync.
equipment/giant_speaker/bolts/
  4 frame(s), 384 x 384, 12 FPS, once / hold final, anchor (192, 192).
  Bolt/washer fastening progression; independently position at cabinet work point.
equipment/giant_speaker/components/panel/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/components/cone/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/frame/
  1 frame(s), 640 x 768, 0 FPS, once / hold final, anchor (320, 736).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/components/cable/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
vfx/turret_projectile/
  4 frame(s), 512 x 512, 20 FPS, loop, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/turret_muzzle/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/construction_sparks/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/turret_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/sonic_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/floor_dust/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/sonic_wave/
  3 frame(s), 832 x 448, 15 FPS, loop, anchor (80, 230).
  Original sustained lime pressure-wave pulses; anchor is LEFT emission tip, not image center.
vfx/sonic_blast/
  6 frame(s), 832 x 448, 15 FPS, once / hold final, anchor (80, 230).
  Original start, expanding front, sustained pressure and release. Scale width to authoritative wave reach; stage/opponent visible through alpha.
vfx/foam_shield_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_deployment/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_charge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_projectile_trail/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/hammer_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/screen_distortion/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/sonic_dissipation/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/speaker_charge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Separate hollow lime charging rings; no cabinet or cone baked into this overlay.
character/idle/
  4 frame(s), 768 x 640, 6 FPS, loop, anchor (384, 600).
  
character/walk_forward/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  
character/walk_backward/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  
character/jump_start/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  
character/jump_rise/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/fall/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/landing/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/return_to_idle/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Rising/falling artwork retains clearance above fixed world anchor; physics supplies additional motion.
character/attack_1_left_punch/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/attack_2_right_punch/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/attack_3_kick/
  5 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Separate reusable attack; engine owns hit timing and damage.
character/block/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/block_impact/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/hit_light/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/hit_heavy/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Standing reaction. Hold last block pose while blocking; ordinary hits do not imply knockdown.
character/knockback/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/knockdown/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/grounded/
  4 frame(s), 768 x 640, 6 FPS, loop, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/getup/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Silhouette-based extraction preserves complete prone poses and avoids source-grid overlap.
character/foam_shield_activation/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_hold/
  4 frame(s), 768 x 640, 10 FPS, loop, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_impact/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/foam_shield_recovery/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Body-only; use per-frame foam attachment. Foam compression is cosmetic, not new shield HP or mechanics.
character/turret_deployment/
  4 frame(s), 768 x 640, 25 FPS, once / hold final, anchor (384, 600).
  Deployment gesture is a 0.16-second visual flourish; turret spawns immediately and movement remains unlocked.
character/ultimate_activation/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  
character/victory/
  4 frame(s), 768 x 640, 7 FPS, once / hold final, anchor (384, 600).
  
character/defeat/
  4 frame(s), 768 x 640, 7 FPS, once / hold final, anchor (384, 600).
  
character/hammer_draw/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/hammer_swing/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/wrench_draw/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/wrench_tightening/
  4 frame(s), 768 x 640, 12 FPS, loop, anchor (384, 600).
  Equipment remains independent; hand positions and tool frames are in attachment metadata.
character/hammer_impact/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/construction_completion/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/stepping_backward/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/sonic_blast_reaction/
  4 frame(s), 768 x 640, 12 FPS, once / hold final, anchor (384, 600).
  Step-back is in place. Engine/presentation supplies travel; sonic reaction does not move the logical fighter body.
character/ultimate_construction/
  24 frame(s), 768 x 640, 13.3333 FPS, once / hold final, anchor (384, 600).
  24 authored keyframes over 1.8 seconds; normalized timeline supports 1.4-second existing cinematic or requested 1.5-2.0-second presentation.
character/ultimate_recovery/
  4 frame(s), 768 x 640, 10 FPS, once / hold final, anchor (384, 600).
  Deliberate reuse of authored return-to-idle motion after sonic cast.
equipment/foam_wedge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (80, 256).
  Original foam artwork reused; normal, compression, strong compression, spring-back. Per-frame rear-face grip corrected.
equipment/logic_gate_turret/deploy/
  2 frame(s), 512 x 384, 16 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/idle/
  2 frame(s), 512 x 384, 6 FPS, loop, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/charge/
  2 frame(s), 512 x 384, 12 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/fire/
  3 frame(s), 512 x 384, 30 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/logic_gate_turret/cooldown/
  3 frame(s), 512 x 384, 20 FPS, once / hold final, anchor (256, 352).
  Reused original independent turret poses. Authoritative shot events, not frame count, drive projectiles.
equipment/giant_speaker/assembly/
  6 frame(s), 640 x 768, 8 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/partial/
  3 frame(s), 640 x 768, 10 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/final_assembly/
  3 frame(s), 640 x 768, 10 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/complete/
  1 frame(s), 640 x 768, 0 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/charge/
  2 frame(s), 640 x 768, 14 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/vibrate/
  4 frame(s), 640 x 768, 24 FPS, loop, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/giant_speaker/fire/
  5 frame(s), 640 x 768, 24 FPS, once / hold final, anchor (320, 736).
  Original assembly/vibration art retained at one uniform scale; draw completed speaker at 1.8x displayed character height.
equipment/logic_gate_turret/disappear/
  4 frame(s), 512 x 384, 16 FPS, once / hold final, anchor (256, 352).
  Optional cosmetic exit only. Existing turret is removed immediately after second shot/consumption; never delay slot recharge for this visual.
equipment/giant_speaker/disappear/
  4 frame(s), 640 x 768, 16 FPS, once / hold final, anchor (320, 736).
  Optional cosmetic exit only. Existing turret is removed immediately after second shot/consumption; never delay slot recharge for this visual.
equipment/hammer/
  4 frame(s), 512 x 512, 12 FPS, once / hold final, anchor (256, 320).
  Four authored tool orientations with fixed grip anchor. Select using body attachment metadata; do not play independently out of sync.
equipment/wrench/
  4 frame(s), 512 x 512, 12 FPS, once / hold final, anchor (256, 320).
  Four authored tool orientations with fixed grip anchor. Select using body attachment metadata; do not play independently out of sync.
equipment/giant_speaker/bolts/
  4 frame(s), 384 x 384, 12 FPS, once / hold final, anchor (192, 192).
  Bolt/washer fastening progression; independently position at cabinet work point.
equipment/giant_speaker/components/panel/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/components/cone/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/frame/
  1 frame(s), 640 x 768, 0 FPS, once / hold final, anchor (320, 736).
  Static reusable equipment component; animate its world transform during assembly.
equipment/giant_speaker/components/cable/
  1 frame(s), 640 x 640, 0 FPS, once / hold final, anchor (320, 320).
  Static reusable equipment component; animate its world transform during assembly.
vfx/turret_projectile/
  4 frame(s), 512 x 512, 20 FPS, loop, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/turret_muzzle/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/construction_sparks/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/turret_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/sonic_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/floor_dust/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Reused original VFX. The existing game already uses construction-spark artwork for turret impacts; same intentional reuse here.
vfx/sonic_wave/
  3 frame(s), 832 x 448, 15 FPS, loop, anchor (80, 230).
  Original sustained lime pressure-wave pulses; anchor is LEFT emission tip, not image center.
vfx/sonic_blast/
  6 frame(s), 832 x 448, 15 FPS, once / hold final, anchor (80, 230).
  Original start, expanding front, sustained pressure and release. Scale width to authoritative wave reach; stage/opponent visible through alpha.
vfx/foam_shield_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_deployment/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_charge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/turret_projectile_trail/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/hammer_impact/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/screen_distortion/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/sonic_dissipation/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Independent transparent overlay; distortion is a visible ripple texture, not an implemented framebuffer-displacement shader.
vfx/speaker_charge/
  4 frame(s), 512 x 512, 16 FPS, once / hold final, anchor (256, 256).
  Separate hollow lime charging rings; no cabinet or cone baked into this overlay.
