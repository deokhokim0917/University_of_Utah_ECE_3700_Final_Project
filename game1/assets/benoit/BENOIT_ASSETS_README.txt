PROFESSOR BENOIT — COMPLETE ANIMATION & VFX ASSET PACKAGE
Utah Arcade / University of Utah ECE3700

DELIVERY AND STATUS
This is an artwork package for future Python/Pygame integration. It contains actual individual transparent RGBA PNG frames, separate equipment and effects, metadata and a visual preview. No supplied game Python, Verilog, Arduino or Quartus files were modified. New gameplay mechanics, timing, collisions, damage caps, input mapping and hardware behavior are not implemented or tested by these PNGs.

All required asset categories are present. No empty placeholder folders. The single-frame bicycle shield hold is intentional: a fixed pose is preferred to oscillating body/prop motion. master_design and ultimate_cut_in are also static assets. Collision bicycle frames deliberately reuse rolling phases, and shield frames reuse the exact canonical bicycle with rigid placement. These are documented shared equipment frames, not newly drawn motion claims. The generation prompts are included for provenance; the built-in image generator produced the artwork. Production extraction/registration/compositing exported the individual PNGs.

REFERENCES AND APPEARANCE
Primary reference: approved seven-character Master Proportion Review sheet (image.png), Benoit fourth from left. Preserve swept brown hair, trimmed brown beard, warm light skin, athletic adult proportions, light lavender-gray short-sleeve polo, black belt, charcoal trousers, black sneakers with white sole trim. Existing sprites and asset guides were inspected. A separate original reference photograph was not supplied and was not inspected.
The approved road bicycle has an orange diamond frame/fork, turquoise drop handlebars, black saddle, narrow black tires and silver spokes. The current renderer already adds a front headlight, included here as a small lamp plus separate glow. Amber spoke reflectors make the rotating wheels readable. The same design is used for shield, rolling, collision, spawn and exit.
Satellite identity follows the supplied existing effects: silver central armored body, cyan core, two blue solar panels with gold hinges, antenna, downward laser emitter. One design is shared across all three strikes.
reference_report.json lists source hashes and inspected files. Current executable code takes priority over outdated historical patch README statements.

DIRECTORY GUIDE
character/: complete movement, three independent melee attacks, shield raise/hold/impact/release, bicycle summon, ultimate command, legacy orbital targeting/recovery, hit reactions, fall/grounded/get-up, victory and defeat.
bicycle/: canonical master, shield stages, skill assembly,8-frame rolling loop, continued-rolling collision and exit disassembly.
satellite/: appearance, idle/orbit, target acquisition, charging, firing, recharging, final discharge and disappearance.
portraits/ultimate_cut_in/: separate transparent portrait, no background or title baked in.
vfx/: physical impacts, headlight, dust, shared satellite activation/interface and exactly THREE strike folders with warnings, beams, impacts and dissipation.
review/: contact sheets plus actual-game-scale shield composition and larger grip review.
preview.html: optional offline animation viewer. Open after extracting all files together. It can show individual assets, assembled shields, both facing directions and the three strike demonstrations. It is a visual tool, not a gameplay implementation.
asset_manifest.csv lists every delivered sequence. animation_metadata.json is the source of truth for pixel coordinates, dimensions, frame counts and timing. attachment_measurements.json provides a compact equipment summary. checksums.sha256 and validation_report.json record delivery checks.

SCALE, ANCHORS AND JITTER PREVENTION
Source game:1280x720; FLOOR=575. Existing standing height162 world pixels. Original fighter atlas1254x1254,6x6 cells209x209; first opaque body bbox(46,26)-(166,204), height178; old uniform factor162/178.
New body canvas1024x832, root/ground anchor(448,768). Upright reference height550 source pixels; use uniform world scale162/550=0.2945454545. Do not resize each pose to its own alpha bounds. Crouching, raised arms and prone bodies intentionally have different visible bounds. Preserve padding or compensate exactly with recorded source/pixel transforms.
Grounded poses register to measured soles. Air poses use a shared row baseline so bent legs do not cause fake ground contact. Physics moves the world root; never add a second vertical jump trajectory in rendering. Stationary attack supporting feet are registered; arm, leg, torso twist and bracing remain articulated. The single shield hold has zero animation-driven oscillation.
For a source point(a_x,a_y), draw the uniformly scaled image at(world_x-a_x*s, world_y-a_y*s). For left facing, horizontally flip the whole image and use(canvas_width-a_x,a_y). Mirror hand crops, bike and light consistently. Retain the game's existing60x145 body collision reference; alpha bounds are visual measurements, not replacement hurtboxes.
All PNGs have RGBA alpha. Use ordinary alpha composition; hidden RGB in fully transparent pixels is not a painted backdrop. Cache decoded/scaled frames; do not rebuild surfaces or recompute alpha bounds per tick. Bilinear/smooth scaling suits this illustrated set; choose nearest only if intentionally retaining the older pixel look.

NORMAL MOVEMENT AND MELEE
Idle: four subtle breathing frames, no deliberate whole-body translation. Forward and backward gait sequences are independently drawn. Jump startup, rising, falling and landing have four articulated phases each.
Left punch, right punch and kick each have five frames:0 ready/startup,1 windup/chamber,2 contact,3 retract,4 recovery. Right cross visibly rotates the rear shoulder/torso; left jab is a lead-arm strike. Kick is the third attack. Independent physical impact VFX contain no electrical decoration.
The intended left-punch -> right-punch -> kick combo and knockdown only after the third successful hit require a future combo scheduler. The current code has separate punch/kick actions with ordinary stagger. PNG contact cues must never apply damage themselves. Retain balance values unless the integration task explicitly changes them.

BICYCLE SHIELD
Begin defensive collision on DOWN immediately. The short raise artwork is presentation and must not delay protection. Raise frame0 is preparation/reach with the bike on the floor; subsequent frames lift it using the measured near-hand frame grip.
Hold uses one fixed body and one fixed bicycle PNG. Do not bob, change scale, or oscillate their offset with elapsed time. The grip is at the lower orange seat-tube/crank junction, a physically understandable one-handed carry; the other fist braces the upper body.
Use matching character/bicycle shield states and per-frame attachment records. The exported shield bicycle canvases share the body's root, so their root offset is(0,0). Placement is already baked into transparent margins; do NOT apply the recorded rigid_offset again. That field documents the canonical-raster assembly transform.
Draw body, bicycle, then the small gripping-hand region from the SAME body frame using the listed hand point and redraw radius. This restores fingers in front of the orange tube while keeping torso/arm behind the bicycle. The preview demonstrates this order. Apply the same mirrored transform to all layers. Do not draw review composites as an extra sprite.
Shield impact has four small bracing/recoil phases and independent orange/cream sparks. The bicycle remains intact and keeps its scale. Return to the same fixed hold pose after impact. Release frames0-1 lower the held frame; frame2 settles toward the floor; frame3 rests there. Hide or return the equipment after release. Do not leave an unattached bicycle suspended.

ROLLING BICYCLE SKILL
The source creates the bicycle immediately at x - facing*98. Its current .36-second summon delay precedes motion; the character skill has total .82s and cooldown5s. The supplied short summon supports immediate input response. Removing the existing motion delay is a future integration decision, not a change made here.
Use skill_spawn for short mechanical materialization: wheels, orange frame, components, complete bike. Partial components are deliberate spawn/exit phases; all rolling/shield frames show the complete bike. Follow with the eight-frame continuous skill_rolling loop. The game supplies world translation; the sprites do not move themselves across the arena.
Wheel/crank phase advances clockwise while traveling right in45-degree steps. Choose phase from distance divided by measured circumference; mirror the entire sprite for left movement. Keep the body/frame size fixed. Existing code's four-frame distance/26 lookup must be adapted to this eight-frame loop.
Headlight glow is independent, anchored to the measured front lamp and mirrored with travel. Rolling dust trails behind; do not attach dust to the front wheel accidentally.
On collision emit one physical impact and preserve bicycle x, speed, distance and active rolling. The optional skill_collision sequence continues wheel movement; it is not a destroyed/stopped bicycle. Existing hit_fighter prevents repeated damage while consumed controls removal. Do not set consumed merely because the opponent was hit.
Remove only when the entire visible bicycle exits the arena, on KO/round cleanup, or the existing6-second safety timeout. Optional exit disassembly is cosmetic at/after the boundary; it must never trigger immediately on opponent contact. Clear after the last frame. The older patch README incorrectly describes hit removal and4seconds; current code continues through contact and uses6seconds.
Keep original132x82 collision footprint unless explicitly rebalanced. Cosmetic bike dimensions approximate the current211x131 display using the same uniform body world scale. Actual measurements below and in JSON take priority over nominal design targets.

TRIPLE ORBITAL STRIKE
Exactly three distinct strike groups are delivered. The future scheduler must create THREE separate attack events; do not interpret each beam frame as another hit. No damage values, prediction formula, invulnerability changes, knockback values or total cap are invented in this artwork package.
Suggested intro: portrait from0 to.45s, satellite appearance from0 to.4s, shared targeting interface over the scene. Begin the first warning after intro. Keep one satellite instance: acquire, charge, fire, recharge, acquire again, fire, maximum charge, final discharge, disappear.
STRIKE1 CURRENT POSITION: sample opponent current position, freeze a precise crosshair/ground ring, show approximately.5s warning, then fire the narrow cyan-white beam and compact impact. The target must remain dodgeable after locking.
STRIKE2 PREDICTIVE: directional scan, amber chevrons and double reticle communicate prediction. Calculate predicted position in code, freeze it at warning start, show approximately.5s warning, then fire the stronger double-rail beam and stronger impact. PNGs contain no opponent and no baked target coordinates.
STRIKE3 WIDE-AREA FINISHER: maximum-charge energy, broad triple-band caution marker, approximately.6s warning, large multi-ribbon white/cyan beam, wide ground burst, expanding shockwave, smoke/debris, then dissipation. The footprint is intentionally larger; it must disappear fully after playback.
Warnings each contain4frames. Suggested playback8FPS for first/second=.5s,6.6667FPS for third=.6s. Hold warning until the actual strike event if scheduling runs late; never silently shorten the dodge window. Timing remains subject to integration/balance.
Each laser has6frames:0-1 ignition/startup,2-3 active presentation,4-5 breakup. Contact cue isframe2. If gameplay fires at the end of a warning, schedule ignition during the final warning portion or begin active frame2 at the gameplay event; do not accidentally append an extra hidden cast delay. Suggested18FPS for first/second,15FPS for final. Impacts/dissipation are separate four-frame effects.
Suggested cosmetic widths96,144,288 world pixels establish a1:1.5:3 progression, not damage hitboxes. Use one fixed transform per beam sequence based on its measured peak dimensions, never fit each changing frame independently. Beam ground contact anchor is(512,864); align its top with LASER_TOP240 and bottom with FLOOR575. Warning/impact anchors align to(target_x,FLOOR). Metadata gives warning scale and beam XY scale recommendations. A warning's area should describe the eventual damaging footprint chosen by code, not merely the glow radius.
Horizontal facing does not change a vertical laser. Only directional scan chevrons need mirroring to match predicted travel. Clear dissipation after its last frame, including any remaining faint motes, and remove satellite after disappearance. No arena crater or opponent is embedded.

EXISTING SPECIAL AND FOUR-BUTTON COMPATIBILITY
The inspected game exposes punch,kick,skill,special. J activates bicycle; K activates the existing manually aimed single orbital. Hardware uses BLOCK+Punch for skill and BLOCK+Kick for special; ordinary guard accepts DOWN or BLOCK, while the chord specifically tests BLOCK. Do not invent or change physical input bits in this artwork task.
There is no already separate unrelated Benoit Special beyond that orbital mechanic. Its visual identity is preserved through special_orbital_targeting, special_recovery and compatible satellite/first-strike effects. The legacy orbital allows horizontal manual aim for.8s, locks, warns.7s with charging in the final.25s, fires.5s and recovers.45s. Its existing protection spans2.45s. These source timings differ from the requested three dodge warnings and are documented, not silently overwritten.
The integrator must explicitly reconcile Basic Attack/Basic Skill/Special/Ultimate with current actions: keep manual single orbital as Special if desired and add Triple Orbital Strike to Ultimate, or perform an explicitly authorized upgrade. This package does not remove the old special or claim a new hardware mapping is installed.

DAMAGE, RECOVERY AND CLEANUP
Light hit, heavy hit, knockback, knockdown, grounded, getup, victory and defeat all have separate poses. Knockback world motion comes from simulation; do not add per-frame x translation again. Hold the final grounded pose until get-up event; animate get-up over the existing reaction timer. Clear bicycles, satellites and queued strikes on KO/round transition according to future game rules.

VALIDATION AND LIMITS
PNG decoding, dimensions, alpha, sequential filenames, manifest correspondence, required folders, frame phase ranges, attachment pairing, exact fixed hold, distinct frame pixels, source ZIP immutability and final ZIP extraction/checksums are validated by the included report. Review JPGs show real alpha composition on a neutral dark field. Browser preview logic is checked separately; no claim of live Pygame, keyboard/controller, FPGA, sound, target prediction, damage or dodge detection testing is made. These assets require loader/state/attachment integration and are not a drop-in replacement for the old6x6 atlas.
Missing artwork categories: none. Missing separate photo reference: not supplied. Unverified: complete live integration, practical timing/balance, hardware mapping and final arena readability in the running game. Code-level issues such as wrong per-frame cropping, double scaling, early projectile removal, or repeated frame-driven damage cannot be fixed by replacing PNGs alone.

MEASURED EQUIPMENT AND ATTACHMENTS
{
  "bicycle_visible_source": [
    718,
    442
  ],
  "bicycle_visible_world": [
    211.484,
    130.189
  ],
  "body_canvas": [
    1024,
    832
  ],
  "body_anchor": [
    448,
    768
  ],
  "world_scale": 0.29454545454545455
}

SHIELD RAISE
frame000: hand=[425.532, 621.833]; bicycle_grip=[391.474, 605.7470000000001]; attached=False; error_world_px=None
frame001: hand=[429.532, 558.391]; bicycle_grip=[429.474, 558.7470000000001]; attached=True; error_world_px=0.1062
frame002: hand=[428.532, 507.526]; bicycle_grip=[428.474, 507.747]; attached=True; error_world_px=0.0673
frame003: hand=[421.718, 479.186]; bicycle_grip=[421.474, 478.747]; attached=True; error_world_px=0.148
SHIELD HOLD
frame000: hand=[418.429, 477.186]; bicycle_grip=[418.474, 476.747]; attached=True; error_world_px=0.13
SHIELD IMPACT
frame000: hand=[416.667, 475.66]; bicycle_grip=[416.474, 475.747]; attached=True; error_world_px=0.0624
frame001: hand=[417.718, 480.897]; bicycle_grip=[417.474, 480.747]; attached=True; error_world_px=0.0844
frame002: hand=[423.769, 483.897]; bicycle_grip=[423.474, 483.747]; attached=True; error_world_px=0.0975
frame003: hand=[418.429, 474.897]; bicycle_grip=[418.474, 474.747]; attached=True; error_world_px=0.0461
SHIELD RELEASE
frame000: hand=[416.667, 475.66]; bicycle_grip=[416.474, 475.747]; attached=True; error_world_px=0.0624
frame001: hand=[418.667, 540.359]; bicycle_grip=[418.474, 540.7470000000001]; attached=True; error_world_px=0.1277
frame002: hand=[379.359, 543.647]; bicycle_grip=[405.474, 572.7470000000001]; attached=False; error_world_px=None
frame003: hand=[368.545, 546.173]; bicycle_grip=[391.474, 605.7470000000001]; attached=False; error_world_px=None

ALL DELIVERED ANIMATIONS (actual counts; dimensions are full padded canvases)
character/idle: 4 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
character/walk_forward: 4 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
character/walk_backward: 4 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
character/jump_start: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/jump_rise: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/fall: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/landing: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/attack_1_left_punch: 5 frame(s), 1024x832, 14 FPS, loop=False, anchor=[448, 768], contact=[2]
character/attack_2_right_punch: 5 frame(s), 1024x832, 14 FPS, loop=False, anchor=[448, 768], contact=[2]
character/attack_3_kick: 5 frame(s), 1024x832, 14 FPS, loop=False, anchor=[448, 768], contact=[2]
character/bicycle_shield_raise: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/bicycle_shield_hold: 1 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
character/bicycle_shield_impact: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/bicycle_shield_release: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/bicycle_skill_summon: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/ultimate_activation: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/special_orbital_targeting: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/special_recovery: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/hit_light: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/hit_heavy: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/knockback: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/knockdown: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/grounded: 4 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
character/getup: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/victory: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
character/defeat: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
bicycle/skill_rolling: 8 frame(s), 1024x640, 16 FPS, loop=True, anchor=[512, 576], contact=[]
bicycle/master_design: 1 frame(s), 1024x640, 0 FPS, loop=False, anchor=[512, 576], contact=[]
bicycle/skill_collision: 4 frame(s), 1024x640, 18 FPS, loop=False, anchor=[512, 576], contact=[]
bicycle/skill_spawn: 4 frame(s), 1024x640, 16 FPS, loop=False, anchor=[512, 576], contact=[]
bicycle/skill_exit: 4 frame(s), 1024x640, 16 FPS, loop=False, anchor=[512, 576], contact=[]
bicycle/shield_raise: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
bicycle/shield_hold: 1 frame(s), 1024x832, 8 FPS, loop=True, anchor=[448, 768], contact=[]
bicycle/shield_impact: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
bicycle/shield_release: 4 frame(s), 1024x832, 12 FPS, loop=False, anchor=[448, 768], contact=[]
satellite/appearance: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/idle_orbit: 4 frame(s), 1024x768, 10 FPS, loop=True, anchor=[512, 550], contact=[]
satellite/target_acquisition: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/charging: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/firing: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/recharging: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/final_discharge: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
satellite/disappearance: 4 frame(s), 1024x768, 10 FPS, loop=False, anchor=[512, 550], contact=[]
vfx/bicycle_shield_impact: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[1]
vfx/bicycle_headlight: 4 frame(s), 768x640, 18 FPS, loop=True, anchor=[384, 400], contact=[]
vfx/bicycle_rolling_dust: 4 frame(s), 768x640, 18 FPS, loop=True, anchor=[384, 400], contact=[]
vfx/bicycle_collision: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/shared/satellite_activation: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/shared/targeting_interface: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/melee_impact: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[1]
vfx/general_hit_effects: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_1_current_position/targeting_reticle: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_1_current_position/ground_warning: 4 frame(s), 768x640, 8 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_1_current_position/ground_impact: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[1]
vfx/triple_orbital_strike/strike_1_current_position/dissipation: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_2_predictive/movement_scan: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_2_predictive/predicted_target: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_2_predictive/ground_warning: 4 frame(s), 768x640, 8 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_2_predictive/ground_impact: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[1]
vfx/triple_orbital_strike/strike_2_predictive/dissipation: 4 frame(s), 768x640, 18 FPS, loop=False, anchor=[384, 400], contact=[]
vfx/triple_orbital_strike/strike_3_finisher/maximum_charge: 4 frame(s), 1024x832, 18 FPS, loop=False, anchor=[512, 600], contact=[]
vfx/triple_orbital_strike/strike_3_finisher/wide_area_warning: 4 frame(s), 1024x832, 6.667 FPS, loop=False, anchor=[512, 600], contact=[]
vfx/triple_orbital_strike/strike_3_finisher/ground_impact: 4 frame(s), 1024x832, 18 FPS, loop=False, anchor=[512, 600], contact=[1]
vfx/triple_orbital_strike/strike_3_finisher/shockwave: 4 frame(s), 1024x832, 18 FPS, loop=False, anchor=[512, 600], contact=[]
vfx/triple_orbital_strike/strike_3_finisher/smoke_debris: 4 frame(s), 1024x832, 18 FPS, loop=False, anchor=[512, 600], contact=[]
vfx/triple_orbital_strike/strike_3_finisher/dissipation: 4 frame(s), 1024x832, 18 FPS, loop=False, anchor=[512, 600], contact=[]
vfx/triple_orbital_strike/strike_1_current_position/laser_beam: 6 frame(s), 1024x960, 18 FPS, loop=False, anchor=[512, 864], contact=[2]
vfx/triple_orbital_strike/strike_2_predictive/laser_beam: 6 frame(s), 1024x960, 18 FPS, loop=False, anchor=[512, 864], contact=[2]
vfx/triple_orbital_strike/strike_3_finisher/giant_laser_beam: 6 frame(s), 1024x960, 15 FPS, loop=False, anchor=[512, 864], contact=[2]
portraits/ultimate_cut_in: 1 frame(s), 1280x960, 0 FPS, loop=False, anchor=[640, 928], contact=[]

ADDITIONAL MEASURED REVIEW
idle: planted support-sole horizontal span 0.2945 gameplay pixels.
attack_1_left_punch: planted support-sole horizontal span 0.1473 gameplay pixels.
attack_2_right_punch: planted support-sole horizontal span 0.7364 gameplay pixels.
attack_3_kick: planted support-sole horizontal span 0.2945 gameplay pixels.
bicycle_shield_hold: planted support-sole horizontal span 0.0 gameplay pixels.
Decoding all source PNG canvases simultaneously requires approximately806.44MiB before caches. Prefer state-specific loading and gameplay-resolution caches.
