UTAH ARCADE — PROFESSOR HABTAMU COMPLETE ASSET PACKAGE
====================================================

1. DELIVERY AND SCOPE
This archive contains 357 actual transparent PNGs in 88 asset folders:
31 normal character sequences, 29 muscular sequences, six independent sequences
for EACH student, 15 independent effect sequences and one static portrait.
The extra muscular victory/defeat and student return-to-waiting sequences extend
the requested directory list. Every required visual category is present.

The PNGs are authored animation keyframes, not a skeletal rig or an integrated
game. All multi-frame sets contain distinct visible images. The one-frame
ultimate portrait is intentionally static and reuses the supplied original.
No requested visual asset is omitted or represented by an empty placeholder.

This delivery does NOT modify any game Python, Verilog, Arduino or Quartus file.
It does not modify the other playable characters' existing assets. New Junho
and Deokho PNGs live only in this Habtamu package as independently composited
shield assistants. They do not add roster entries or companion HP/hitboxes.
Gameplay integration, hardware testing and final animation timing in the game
remain unverified. The offline HTML is an artwork reviewer, not game code.

2. REFERENCE PRIORITY AND IDENTITY
Inspected the supplied Utah_Arcade_Final_Integrated.zip and corrected seven-
character master image.png. Habtamu is the fifth master figure; Junho sixth;
Deokho seventh. Read Habtamu's gameplay/visual classes, original asset guide,
both playable student visual classes and guides, settings, common fighter,
professor, combat rules, actions, input manager and ability adapter.
Source hashes, constants and measured standing bounds are in
existing_game_reference.json. Source atlas hashes/crops/scales are in
animation_metadata.json. No real photograph was supplied for this request.

Normal Habtamu: bald, clean-shaven, brown skin, approved face, white button shirt
with blue-gray horizontal chest/sleeve stripes, dark navy trousers, black shoes
with pale sole trim. Adult proportions follow the master, not the older chibi
combat atlas. Muscle form preserves that identity with a broad bare muscular
chest/shoulders/arms, powerful legs and torn striped shirt remnants at the waist.
The original muscular double-biceps portrait remains the separate cut-in.

Junho: forward green cap, black T-shirt, gray joggers, plain white sneakers;
no water jug is needed in this shield sequence. Deokho: recognizable curls and
black glasses, green camouflage uniform, black tactical vest, gloves and boots,
with the BLACK BERET explicitly required by the current request.

Reference conflicts are resolved explicitly by the current user instructions:
- The old Habtamu companions wear denim/henley and are smaller. Those designs
  are not used for the new student shields.
- Junho's older guide says backward cap; the current master/request say forward.
- Deokho's master/older art show curls without a beret. The requested black beret
  is added while retaining his face, glasses, curls, uniform and body proportions.
- The source transformation lasts 10 seconds; the requested target is 15.
  Artwork does not change that timer or silently patch the existing source.

3. FILES AND DIRECTORY STRUCTURE
README.txt                       Standalone integration handoff and full inventory.
asset_manifest.csv               One row per actual animation/asset directory.
animation_metadata.json          Actual counts, dimensions, files, anchors, sockets.
existing_game_reference.json     Observed source constants, measurements, conflicts.
attachment_measurements.json     Grounded student/hand pair alignment checks.
validation_report.json           Automated checks and their limits.
checksums.sha256                 Integrity hashes, excluding the checksum file itself.
generation_prompts.json          Production prompt provenance, including refinements.
character/normal/<state>/        31 sequences, normal and growth cinematic.
character/muscular/<state>/      29 sequences, full alternate form and expiry.
students/junho/<state>/          Six independent full-body student sequences.
students/deokho/<state>/         Six equivalent independent student sequences.
portraits/ultimate_cut_in/       Separate transparent original muscular portrait.
vfx/<effect>/                   15 independent animation sequences.
review/preview.html              Offline animated viewer, facing and shield selection.
review/*_contact_sheet.jpg       All-frame visual review boards, not runtime sprites.
review/shield_gameplay_scale.jpg Actual 162px student-scale composite review.
review/shield_detail.jpg         Enlarged expression/attachment review.

All runtime PNG filenames are sequential frame_000.png, frame_001.png, etc.
The complete folder-by-folder inventory in section 15 is authoritative.
These are already-sliced frames. Do not apply the old 6x6 atlas slicer to them.

4. VERIFIED WORLD SCALE AND STABLE GROUND ANCHORS
The supplied game is 1280 x 720 with FLOOR=575. Normal Habtamu and BOTH separate
playable student renderers explicitly use COMBAT_HEIGHT=162. The current muscle
renderer uses a visual factor of 1.06, giving 171.72px standing height.

Original alpha>=128 standing measurements:
- Habtamu normal cell000: 186px tall; existing scale162/186.
- Habtamu muscle cell000: 186px tall; existing scale162/186 *1.06.
- Playable Junho core cell000: 261px tall; scale162/261.
- Playable Deokho fighter cell000: 157px tall; scale162/157.
- Old shield Junho:336px; old shared scale150/336. Old Deokho331px thus displayed
  about147.77px. That old companion scale is deliberately NOT used here.

New body/student canvas:1024 x832. Common ground/root anchor:(448,768).
Normal reference upright height:550px. Each student independently calibrates its
standing artwork to550px. Muscle reference upright height:583px, from550*1.06.
Use ONE downstream world scale s=162/550 for every body/student PNG, in both forms.
Muscle width/height is already authored/baked into its raster; do not multiply
the muscular sprites by1.06 again. NEVER multiply student scale by the muscle
factor or the gameplay movement/jump modifiers.

The displayed student reference-height ratio is1:1 because BOTH actual playable
renderers specify162, not because their heights were arbitrarily forced to match
Habtamu. Their different body shapes, clothing silhouettes and natural pose
height changes are preserved. Crouching, leaning and recoil do not trigger a
per-frame fit-to-height operation. Source calibration is uniform per atlas;
the deliberate growth/expiry transition records its smooth scale interpolation.

For right-facing sprites:
  top_left = world_root - anchor * s
For a left-facing image flipped across its full canvas:
  flipped_anchor = (frame_width - anchor.x, anchor.y)
Mirror every horizontal socket/root offset too. Keep y and scale unchanged.
Standing roots are at FLOOR. Airborne roots follow game physics. Airborne poses
retain local clearance; do not ground-align each airborne foot to the arena.

5. MOVEMENT, REACTIONS AND MELEE
Both forms include idle, forward/back walk, jump start/rise, fall, landing,
left punch, right punch, kick, all four blocking phases, all five volleyball
phases, light/heavy hit, knockback, knockdown, grounded, get-up, victory and defeat.
Grounded poses are state-held; get-up begins only when the game permits it.
Do not advance damage/recovery animation solely by global elapsed time.

The intended three-hit visual combo is LEFT PUNCH -> RIGHT PUNCH -> KICK.
Each attack has five actual poses:000 startup,001 wind-up,002 extension,
003 contact,004 recovery. Left and right punches use different shoulder/torso
rotation. The kick extends a leg. Contact sockets are measured on frame003.
Ordinary attacks use restrained physical impacts, no electrical effects.
The third successful attack can support the requested knockdown presentation;
artwork does not grant every punch a knockdown or define damage values.

The shipped shared combat source has separate punch and kick actions, not this
automatic three-stage combo scheduler. Integration must explicitly reconcile
combo progression with existing hit confirmation and attack rules. The package
does not claim the requested combo already exists in that source.

6. STUDENT WAITING, RANDOM SELECTION AND EXPRESSIONS
Each student has four-frame idle_waiting, surprised_grab, pitiful_shield_hold,
distressed_shield_impact, relieved_recovery and return_to_waiting sequences.
Both are independently renderable; neither is baked into Habtamu.

The expressions are in the actual PNGs: worried raised brows, wide nervous eyes,
pleading miserable mouths, exaggerated startled/crying recoil, then exhausted
relief or resentment. Deokho keeps his beret and glasses. Junho keeps his cap
forward relative to his head even when glancing back. No blood or severe injury.
Gameplay-size and enlarged review composites show the expressions and grip.

Observed waiting offsets in world pixels, mirrored with facing:
  normal:   Junho(-74,0), Deokho(-118,0)
  muscular: Junho(-88,0), Deokho(-132,0)
The extra14px in muscular mode is existing source spacing, not a scale factor.
The source moves followers at520px/s and clamps waiting roots at arena edges;
retain game-owned following/arena policy. Two assistants may overlap other
sprites visually; do not give them new collision boxes to solve draw ordering.

The source already chooses either student with equal probability once at block
onset and retains that choice through release. Both complete sets are equivalent
alternatives. Do not alternate students every frame or reroll on each blocked
hit. Exclude the selected student from the waiting draw pass to prevent duplicates.

7. IMMEDIATE BLOCK, GRIP ATTACHMENTS AND RELEASE
The shared guard state responds to DOWN or BLOCK immediately subject to existing
grounded/action restrictions. Art never gates defense behind a pre-cast timer.
The old visual pull lasts0.08s, release0.16s. These are observed source values;
recommended preview FPS is not a new mandatory block delay.

Render layers: unselected waiting student, Habtamu, selected student, then a
small redraw of Habtamu's gripping hand over the student's shoulder/upper arm.
The new body PNGs deliberately contain no students. No student/equipment double
rendering is needed. The hand redraw is an occlusion patch from the same body
image, not a second body or a separate invented hand asset.

animation_metadata.json -> shield_attachments[form][student][phase] gives every
paired frame, hand coordinate, student grab coordinate, selected student frame,
root offset and redraw radius. The measured grip is on the posterior shoulder/
upper-arm contour at the hand's actual height. All held student roots remain
at the floor; their proportions and scale never change to fit the hand.

For attached frames, with both actors using s:
  student_world_root = habtamu_world_root + facing-adjusted(root_offset * s)
  hand_world = habtamu_world_root + facing-adjusted((hand-anchor) * s)
  student_grip_world = student_world_root + facing-adjusted((grip-anchor) * s)
The two grip points coincide. The JSON root offset's y is0. Small pose-specific
horizontal changes are necessary to keep the grip during student recoil.
Hand redraw uses a circular clip centered at body_hand_point with the recorded
hand_redraw_radius, then redraws that part of the existing body sprite.

Grab000 starts with the student waiting and Habtamu reaching; grab001-003 attach
and move forward. Hold and impact remain attached. Release opens the hand and
returns the selected student toward its waiting slot. The separate return-to-
waiting walk can bridge a longer follower travel before idle. Game logic owns
world interpolation; do not introduce a delay before defense becomes active.

Normal and muscular attachment tables are DIFFERENT. Student scale is identical.
Do not reuse the old HAND_POINTS/COLLAR_POINTS with these new frames. The old
front-x cap and independent foot-y clamp can break a correctly solved new grip;
resolve arena constraints for the composite pair, rather than clamping one actor
after socket placement. This is a rendering integration issue, not fixed by PNGs.

8. IMMEDIATE VOLLEYBALL SKILL
Sequence: startup -> upward launch -> automatic jump -> open-palm downward spike
-> opponent reaches wall -> independent wall burst -> Habtamu descends/lands.
Both normal and muscular forms have the complete body sequence. No separate
ball or extra projectile is required: the opponent is the volleyball-like target.

On an accepted skill action, start startup000 immediately. Observed source:
5s cooldown, launch event0.14s, automatic jump0.20s, spike event0.52s, total1.15s.
The source also requires a valid alive/hittable target in its existing range.
These are documented observations, not new values introduced by the artwork.
Launch art contact is frame002, jump takeoff001, spike open-palm contact002,
volleyball landing contact002. Per-frame measured contact coordinates are given.
Source opponent motion, wall carry, damage profiles and unique combo tokens
remain authoritative. A blocked launch or interrupted skill must retain the
existing behavior; visual effects alone must not force a hit or teleport target.

Synchronize pose exposure to those gameplay phases. Do NOT concatenate every
four-frame clip at its preview FPS and thereby add an artificial casting delay.
The character animation starts immediately; contact events remain game-owned.

9. DEDICATED VOLLEYBALL WALL IMPACT
vfx/volleyball_wall_impact contains SIX actual RGBA PNGs,1024x832, recommended24FPS
(about0.25s playback), impact anchor(768,416), zero recommended extra wall offset.
000 initial contact flash;001 strong burst;002 peak directional shock/debris;
003 brief aftershock;004-005 dissipation. Remove the instance after005 rather
than holding its last motes forever. No opponent, wall or stage is embedded.

Reference direction is RIGHT WALL: the plume projects LEFT into the arena.
For a left-wall collision flip the whole image and mirror its anchor. Place
the anchor at the actual contact event location. No separate directional atlas
is needed. Clipping beyond the arena edge is normal; do not shift contact into
the arena just to show the entire transparent canvas.

The inspected WallCarry generates its wall_impact event only after the opponent
centre reaches WIDTH-48 or48. Its effect event uses x=WIDTH or0 and
y=opponent.y-70. Reuse that actual event, not the skill button or spike contact
time. No new wall damage is implied by the effect. It never permanently modifies
the background. Dust/debris/shock all disappear after the short playback.

10. MUSCLE TRANSFORMATION AND EXPIRATION
The cinematic has four four-frame normal-directory stages: ultimate_activation,
transformation_start, transformation_growth, transformation_complete. The body
progresses from intact shirt through expanding shoulders/chest and torn shirt
to the final broad bodybuilder pose/guard. Aura, growth ribbons and completion
burst are separate VFX. No opponent, UI or screen backdrop is baked into bodies.

The ultimate cinematic should begin immediately when accepted. The source's
protected transformation lasts1.30s, shirt-tear event0.65s. Fit the visual stages
inside that protected cinematic; do not add an unrelated pre-cast delay.
Temporary invulnerability ends at cinematic completion. The active muscular
form is NOT invulnerable for its entire duration and has no permanent shield aura.

REQUESTED ACTIVE DURATION:15 seconds, counted after the cinematic.
OBSERVED SOURCE:MUSCLE_SECONDS=10.0 and HUD bar denominator10.0. Both require
deliberate later integration changes for15 seconds. This asset archive does not
claim the shipped timer has changed. Do not bake15 seconds into a PNG sequence.

Movement speed x1.2 and jump HEIGHT x1.2 are gameplay modifiers. The source uses
the square-root relationship for jump velocity through its movement config.
Neither means scaling the sprite or students by20%. The source also contains
a separate damage multiplier1.5; no ability or balance field is silently removed
or overwritten by this visual delivery.

Muscular transformation_end and return_to_normal provide eight progressive
reduction/restoration frames. The shirt returns as part of the stylized visual
transition. Expiration/dissipation VFX are separate. Queue the ending visual
until the ongoing attack finishes, as requested; game logic owns the15s timer,
stat reversion and latched attack damage. The old deflate visual lasts0.45s;
timing adaptation is an integration task. Final return frame003 reaches normal
standing scale. Students keep their normal scale through the entire transition.

11. MUSCULAR LANDING SHOCKWAVE
Use muscular landing/volleyball_landing body poses, plus independent landing
impact(compression), dust, and expanding elliptical shockwave. All effect anchors
place the visual at the actual ground landing point. They can be mirrored with
facing without changing height or damage. Shockwave frames000 startup,
001-002 visible expansion/active phase,003 breaking/fading recovery.

Those active VISUAL frames belong to ONE landing event. Damage at most once
per opponent per landing-event ID; never emit damage every rendered frame.
Walking, standing and position correction must not generate landing attacks.
Do not infer reach from the wide shockwave artwork or enlarge a collision box
because Habtamu's muscles are wider. Existing collision reference is60x145 at
(-30,-145) relative to the feet for both forms, recorded as reference only.

Source limitation: the current code arms slam only after genuine player-input
jumps with its minimum airborne test; it clears arming during abilities.
Therefore an automatic volleyball jump does not automatically create that slam.
The assets support both landing visuals. If all muscular landings should damage,
The game code reconciles that rule; this package does not alter it.

12. FOUR-BUTTON COMPATIBILITY AND EXISTING SPECIAL
Observed action fields are punch, kick, skill, special. Habtamu skill='spike';
special='muscle' is the gauge-consuming transformation. The source contains no
separate ultimate field or additional Habtamu-specific special attack to replace.
Keyboard ability edges:J skill, K special. The hardware adapter uses BLOCK+
PUNCH for skill and BLOCK+KICK for special. Shared guard accepts DOWN or BLOCK;
the hardware ability chord checks BLOCK specifically. Hardware remains unchanged.

The requested labels Basic Attack / Basic Skill / Special Ability / Ultimate do
not map one-to-one onto those shipped fields. Do not silently overwrite special,
remove kick, add a fifth button, or invent a new special attack. Integration must
explicitly reconcile this naming/control mismatch while preserving abilities.

13. PYGAME INTEGRATION AND RENDERING REVIEW ITEMS
Load PNGs with convert_alpha after display initialization. Preserve dark clothing
and translucent effects: no black color key, no blanket additive blending on
bodies/students. Pre-scale/cache the active frame sets at gameplay scale. Full-
resolution decoding of every frame requires about 1105.8 MiB before copies;
load by state/form and avoid retaining redundant source-size flip/scale copies.
Preserve aspect ratio. Never fit each opaque bounding box to a fixed rectangle.

Use explicit filenames/dimensions from JSON/CSV. The old atlas indices and
four-frame effect indexing must be replaced, especially the six-frame wall burst.
Render VFX below HUD/health bars; end/clear temporary effects on completion,
cancel, KO, round reset or match exit. The muscular aura is a subtle presentation
loop, not a permanent immunity barrier. Keep body physics separate from art.

Observed integration mismatches: obsolete companion outfits and150px scale;
old sockets and independent clamping;10s timer/HUD; old atlas index conventions;
new five-pose melee combo versus shared two-action combat. A stale image cache,
wrong animation key, wrong flip anchor or drawing the selected student twice
can also produce visual problems; those are review items, not reproduced bugs.
No full game was executed here. PNG replacement alone cannot fix code-level bugs.

14. VALIDATION AND PRACTICAL LIMITS
Automated validation decodes every PNG, verifies RGBA and transparent margins,
actual dimensions/counts, sequential names, distinct visible frames, metadata/
CSV agreement, all mandatory folders, phase ranges and attachment targets.
Hand/student grip equality and zero vertical student-root displacement are
checked for every attached pairing. Scale metadata is identical in both forms.
The ZIP is CRC-tested, extracted, and every extracted file compared by SHA-256.
The offline preview JavaScript is exercised with a simulated canvas and actual
PNG paths; browser display and real gameplay timing are not claimed tested.

Manual review covers identity/clothes, left/right punches/kick, volleyball open-
palm motion, progressive transformation, pitiful student faces, gameplay-size
shield composition, both-form scale, separate wall/ground effects and slice
boundaries. Exact anatomical continuity and smoothness still need a final
in-game timing pass; independent generated keyframes are not motion-capture.
No requested asset category is missing. Engine integration/hardware remain open.

15. COMPLETE ASSET INVENTORY
character/normal/idle/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Idle progressive body poses; gameplay owns movement and state transitions.
character/normal/walk_forward/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Walk forward progressive body poses; gameplay owns movement and state transitions.
character/normal/walk_backward/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Walk backward progressive body poses; gameplay owns movement and state transitions.
character/normal/jump_start/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Jump start progressive body poses; gameplay owns movement and state transitions.
character/normal/jump_rise/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Jump rise progressive body poses; gameplay owns movement and state transitions.
character/normal/fall/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Fall progressive body poses; gameplay owns movement and state transitions.
character/normal/landing/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Landing progressive body poses; gameplay owns movement and state transitions.
character/normal/volleyball_landing/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Spike descent, approach, landing contact at002, and recovery. World jump height comes from physics.
character/normal/attack_1_left_punch/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 1 left punch. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/normal/attack_2_right_punch/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 2 right punch. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/normal/attack_3_kick/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 3 kick. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/normal/block_student_grab/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/normal/block_student_hold/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/normal/block_student_impact/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/normal/block_student_release/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/normal/volleyball_startup/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball startup progressive body poses; gameplay owns movement and state transitions.
character/normal/volleyball_launch/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball launch progressive body poses; gameplay owns movement and state transitions.
character/normal/volleyball_auto_jump/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball auto jump progressive body poses; gameplay owns movement and state transitions.
character/normal/volleyball_spike/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball spike progressive body poses; gameplay owns movement and state transitions.
character/normal/hit_light/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Hit light progressive body poses; gameplay owns movement and state transitions.
character/normal/hit_heavy/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Hit heavy progressive body poses; gameplay owns movement and state transitions.
character/normal/knockback/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Knockback progressive body poses; gameplay owns movement and state transitions.
character/normal/knockdown/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Knockdown progressive body poses; gameplay owns movement and state transitions.
character/normal/grounded/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Grounded breathing/recovery poses. Hold or loop while the game remains knocked down; do not start get-up automatically.
character/normal/getup/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Floor push, kneel, rise and ready stance. Synchronize to existing get-up state.
character/normal/victory/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Victory progressive body poses; gameplay owns movement and state transitions.
character/normal/defeat/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Defeat progressive body poses; gameplay owns movement and state transitions.
character/muscular/idle/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Idle progressive body poses; gameplay owns movement and state transitions.
character/muscular/walk_forward/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Walk forward progressive body poses; gameplay owns movement and state transitions.
character/muscular/walk_backward/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Walk backward progressive body poses; gameplay owns movement and state transitions.
character/muscular/jump_start/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Jump start progressive body poses; gameplay owns movement and state transitions.
character/muscular/jump_rise/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Jump rise progressive body poses; gameplay owns movement and state transitions.
character/muscular/fall/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Fall progressive body poses; gameplay owns movement and state transitions.
character/muscular/landing/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Landing progressive body poses; gameplay owns movement and state transitions.
character/muscular/volleyball_landing/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Spike descent, approach, landing contact at002, and recovery. World jump height comes from physics.
character/muscular/attack_1_left_punch/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 1 left punch. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/muscular/attack_2_right_punch/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 2 right punch. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/muscular/attack_3_kick/
  5 PNG(s); 1024 x 832; 14 FPS; one-shot / state-held; anchor [448, 768].
  Physical attack 3 kick. Five distinct startup/wind-up/extension/contact/recovery poses. Contact frame003. Combo scheduling is an integration task; no new damage or knockdown rule supplied.
character/muscular/block_student_grab/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/muscular/block_student_hold/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/muscular/block_student_impact/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/muscular/block_student_release/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Habtamu body only. Independently composite either full-scale student using shield_attachments; both selections supported. Guard activates from input immediately.
character/muscular/volleyball_startup/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball startup progressive body poses; gameplay owns movement and state transitions.
character/muscular/volleyball_launch/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball launch progressive body poses; gameplay owns movement and state transitions.
character/muscular/volleyball_auto_jump/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball auto jump progressive body poses; gameplay owns movement and state transitions.
character/muscular/volleyball_spike/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Volleyball spike progressive body poses; gameplay owns movement and state transitions.
character/muscular/hit_light/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Hit light progressive body poses; gameplay owns movement and state transitions.
character/muscular/hit_heavy/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Hit heavy progressive body poses; gameplay owns movement and state transitions.
character/muscular/knockback/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Knockback progressive body poses; gameplay owns movement and state transitions.
character/muscular/knockdown/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Knockdown progressive body poses; gameplay owns movement and state transitions.
character/muscular/grounded/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Grounded breathing/recovery poses. Hold or loop while the game remains knocked down; do not start get-up automatically.
character/muscular/getup/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Floor push, kneel, rise and ready stance. Synchronize to existing get-up state.
character/muscular/victory/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Victory progressive body poses; gameplay owns movement and state transitions.
character/muscular/defeat/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Defeat progressive body poses; gameplay owns movement and state transitions.
students/junho/idle_waiting/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Independent full-scale adult student; neutral to mildly worried. Same scale with normal and muscular Habtamu.
students/junho/surprised_grab/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; wide eyes, alarmed open mouth. Same scale with normal and muscular Habtamu.
students/junho/pitiful_shield_hold/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Independent full-scale adult student; raised worried brows, pleading eyes and miserable mouth. Same scale with normal and muscular Habtamu.
students/junho/distressed_shield_impact/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; startled/comically miserable crying recoil. Same scale with normal and muscular Habtamu.
students/junho/relieved_recovery/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; exhausted, resentful, relieved. Same scale with normal and muscular Habtamu.
students/junho/return_to_waiting/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; recovering composure while stepping back. Same scale with normal and muscular Habtamu.
students/deokho/idle_waiting/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Independent full-scale adult student; neutral to mildly worried. Same scale with normal and muscular Habtamu.
students/deokho/surprised_grab/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; wide eyes, alarmed open mouth. Same scale with normal and muscular Habtamu.
students/deokho/pitiful_shield_hold/
  4 PNG(s); 1024 x 832; 10 FPS; loop; anchor [448, 768].
  Independent full-scale adult student; raised worried brows, pleading eyes and miserable mouth. Same scale with normal and muscular Habtamu.
students/deokho/distressed_shield_impact/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; startled/comically miserable crying recoil. Same scale with normal and muscular Habtamu.
students/deokho/relieved_recovery/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; exhausted, resentful, relieved. Same scale with normal and muscular Habtamu.
students/deokho/return_to_waiting/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Independent full-scale adult student; recovering composure while stepping back. Same scale with normal and muscular Habtamu.
character/normal/ultimate_activation/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
character/normal/transformation_start/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
character/normal/transformation_growth/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
character/normal/transformation_complete/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
character/muscular/transformation_end/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
character/muscular/return_to_normal/
  4 PNG(s); 1024 x 832; 12 FPS; one-shot / state-held; anchor [448, 768].
  Progressive transformation body; separate aura. Gameplay owns cinematic protection and duration.
vfx/melee_impact/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/volleyball_launch/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/volleyball_spike/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/volleyball_landing/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Spike descent, approach, landing contact at002, and recovery. World jump height comes from physics.
vfx/muscular_landing_dust/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/muscular_landing_shockwave/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/muscular_landing_impact/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/student_shield_impact/
  4 PNG(s); 768 x 640; 18 FPS; one-shot / state-held; anchor [384, 400].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/transformation_activation/
  4 PNG(s); 896 x 896; 18 FPS; one-shot / state-held; anchor [448, 640].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/transformation_growth/
  4 PNG(s); 896 x 896; 18 FPS; one-shot / state-held; anchor [448, 640].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/transformation_completion/
  4 PNG(s); 896 x 896; 18 FPS; one-shot / state-held; anchor [448, 640].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/muscular_aura/
  4 PNG(s); 896 x 896; 18 FPS; loop; anchor [448, 640].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/transformation_expiration/
  4 PNG(s); 768 x 768; 18 FPS; one-shot / state-held; anchor [384, 384].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/transformation_dissipation/
  4 PNG(s); 768 x 768; 18 FPS; one-shot / state-held; anchor [384, 384].
  Independent transparent visual; no damage is emitted by frame advancement.
vfx/volleyball_wall_impact/
  6 PNG(s); 1024 x 832; 24 FPS; one-shot / state-held; anchor [768, 416].
  Right-wall contact burst projects left into arena. Trigger only at actual wall collision. Flip around impact anchor for left wall. Remove after six frames.
portraits/ultimate_cut_in/
  1 PNG(s); 1024 x 960; 0 FPS; one-shot / state-held; anchor [512, 928].
  Original supplied muscular portrait retained as a separate transparent cut-in.
