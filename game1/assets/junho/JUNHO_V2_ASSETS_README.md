# Junho V2 — Complete Image Assets

Junho V2 uses the supplied portrait as the primary facial reference: visible black center-parted hair, natural facial proportions, black short-sleeved shirt, gray joggers and white sneakers. No headwear appears in the new character art. The display name is **Junho**.

This is an image package. No Python, game, FPGA, Arduino, Verilog or Quartus code was changed. The existing game's mechanics are not updated by this ZIP.

## Start here

Open previews/index.html locally in a browser. It embeds metadata and needs no server. The animation browser supports frame scrubbing, mirroring, anchor display and independent root movement. The Hydro Prison tab supports close hit, medium hit, empty miss and individual layer toggles. Static contact sheets and compositing checks are also included.

There are **338 exported PNG frames across 130 groups**, plus master/source artwork and previews. Four deliberately transparent PNGs serve as the opponent placement region and drain/disappearance endpoints.

- reference/character_master/master.png: facial angles/expressions and full-body references.
- character/, skills/, props/, vfx/, portraits/, ui/: individual RGBA PNGs.
- animation_metadata.json: exact frame paths/counts/dimensions, timing, anchors, sockets and mirroring.
- asset_manifest.csv: every image, including sources and previews, with dimensions, anchors, FPS and provenance status.
- metadata/animation_index.md: complete group catalog.
- ASSET_REUSE_REPORT.md and metadata/asset_reuse_audit.json: decisions and original paths for all 107 V1 groups.
- metadata/validation_report.json and metadata/preview_validation.json: validation evidence.
- SHA256SUMS.txt: hashes of all other packaged files.

## Animation coverage

Normal movement: stationary idle, forward/backward walks, jump startup/rise/fall/landing, four-pose turnaround and crouch. Reactions: light/heavy hit, knockback, knockdown, grounded, getup, victory, defeat and defeated hold. The supplied normal-movement design supports crouch but not an independent dash; no obsolete rush animation is substituted.

The new combo is horizontal bottle swing (6 frames, 18 FPS), overhead head smash (6 frames, 16 FPS), then rising uppercut (6 frames, 18 FPS). The refined overhead contact is at head height. The third hit visually supports upward launch. Contact indices and phase names are in metadata; no collision or damage is implemented. Basic VFX are small separate trails/flashes. Old large basic water splashes are reassigned exclusively to Hydro Prison effects.

Hydro Guard includes rapid deployment, immutable hold, brief impact/compression/slosh and release. Its independent enlarged prop is approximately twice the standard height. Animate separate water effects over the fixed hold to avoid body jitter.

Hydro Cyclone includes two-handed startup, acceleration, complete four-orientation spin, stepping spin, direction transition, multi-hit presentation, final rotation and recovery. Water trails, vortex, rotation lines, particles and impacts are separate. The game supplies actual left/right world movement; PNGs do not travel across the screen.

Hydro Prison replaces green Overdrive completely: one two-handed ground slam, separate impact, giant layered jug, water fill/current/bubble/turbulence/damage effects, draining/shrinking/release and empty miss. No cap reversal, green transformation, rush, green afterimage or downward-kick finisher is included.

Portraits include selection, thumbnail, HUD, ultimate activation, victory, defeat and an alternate selection. The transparent nameplate reads only Junho.

## Registration and timing

Character canvas: **1024×1024**. Ground/body root: **(512,928)**. Standing reference: **550 pixels**. Use one scale of **162/550** for the supplied game's 162-pixel fighter height. Original arena: 1280×720, floor 575.

Place each image at world_root minus anchor multiplied by scale. Prefer a per-frame anchor over the group default. Mirror around the world root. Never fit/recenter frames using alpha bounds: crouching, leaning, swinging and jumping naturally change them.

Exports use fixed anatomical calibration per sheet, manually registered roots and row floor baselines. The ultimate recovery row has its own documented calibration because its standing source figure was larger. Source transforms are recorded per frame and in metadata/source_registration.json. No per-frame bbox scale fitting is used.

Idle and guard hold use one immutable PNG. Other articulation/recoil is intentional. Airborne images retain a virtual ground root; world jumping/falling/knockback belongs to the game. Turnaround begins right, passes front, and ends left; change logical facing after the transition. Its final two poses are mirrored exports.

Recommended rates: walks 10 FPS; attacks 16–18; guard deployment 30; Cyclone loops 16; Prison expansion 20; water/current/bubbles 8–12; tiny flashes 24. FPS 0 means hold until state change. These are visual recommendations, not gameplay timings.

## Bottle attachment

Held bottles are already embedded for coherent finger/grip placement. **Do not draw a second held jug over them.** Per-frame handle_grip values are manual visual annotations, not a skeletal rig. Independent props include inspected floor/handle/effect sockets. Guard prop deployment scales around a fixed handle anchor.

Separate standard, overhead, uppercut, Cyclone, enlarged guard, Prison activation and giant variants are present. The small floor jug is embedded in slam contact/follow-through. Empty-handed caster/recovery frames exclude the disconnected floor prop; hand off to the independent giant system after the hands release it.

## Hydro Prison layers

All giant layers: **1088×1536**, base anchor **(515,1470)**. The giant source was generated at 1086×1448, rather than enlarging a small jug.

Bellows's giant speaker uses **1.8×162 = 291.6 world pixels**. Hydro Prison follows that preferred height. Its source visible height is 1416, so its recommended scale is **291.6/1416**.

Render in this order:

1. giant_bottle_back
2. Existing opponent sprite clipped by interior_mask
3. One interior_water fill OR current_loop layer, plus optional interior effects
4. Transparent giant_bottle_front
5. Foreground bubbles/highlights

The mask's alpha is opaque inside the usable volume. Its matching polygon is in metadata/hydro_prison_geometry.json. opponent_placement/frame_000.png is deliberately transparent. No trapped fighter is baked into the layers; any existing opponent reaction can be used.

Interior front alpha is capped at 72/255; water at 110/255. Measured transmission through water plus front remains above 40%, with a median around 65%, before localized bubbles. Draw one fill/current layer at a time; stacking variants obscures the opponent. Distortion assets are illustrated refraction overlays, not a shader.

Five water levels are exported: low, rising, half, nearly full and full. Registered currents, bubbles, turbulence, pressure pulses and distortion support hold. Damage flashes/bursts contain no fighter or damage values.

## Forward placement, hit and miss

Never center the giant bottle on Junho. Suggested full-size forward offsets at the recommended fighter scale are **118 pixels close** and **185 pixels medium**, multiplied by facing. These are adjustable art placements, not capture ranges. The closest tested full-size placement leaves about 15 pixels between visible caster and bottle.

The prop deliberately advances during expansion. Pair fractions 0.18 → 0.42 → 0.72 → 1.0 with medium offsets 40 → 100 → 150 → 185, or close offsets 40 → 75 → 100 → 118. This hands off from the small floor jug and grows away from the caster. Character world motion remains independent. Hold the final position during shrinking.

Hit presentation: preparation → single slam → expansion → fill/current → drain → shrink/disappear → recovery. Miss: same preparation/slam/expansion, brief empty hold, shrink/disappear, recovery. A distant opponent stays outside; do not teleport it to force a hit. The game determines capture range, timing, damage, release and opponent motion.

## Provenance and validation

New illustrated artwork uses the built-in image tool; specifications are in metadata/generation_prompts.json and metadata/refinement_prompt.txt. Local export registered frames, separated/composited requested layers, applied masks/opacity limits and typeset the nameplate. Compatible old jugs and isolated cyan effects were retained as documented. No old capped body/portrait or green ultimate artwork was imported.

Source atlases can contain unused draft poses; animation_metadata.json defines the actual runtime frame selection.

PNG decoding, dimensions, alpha, counts, paths, canvas bounds and original game hash were checked. Master/portrait likeness, character contact sheets and Prison composites were visually reviewed. The final ZIP is CRC-tested, fully extracted and compared file-by-file using SHA256.

Preview JavaScript was exercised across 676 frame/mirroring cases and 102 Prison scene cases using real PNG headers and an emulated DOM/canvas. Native Chromium rendering was blocked by the environment's local socket restriction; static image composites were rendered and inspected separately.

Required unfinished image categories: none. Unsupported standalone dash is intentionally absent. Likeness is a stylized interpretation. No gameplay integration/collision/timing test was performed; in-engine timing and interpolation remain to be assessed when the assets are integrated.
