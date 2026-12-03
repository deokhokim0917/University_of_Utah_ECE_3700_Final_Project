# Junho — complete available image asset library

312 exported transparent PNG assets across 107 groups. The package includes the approved three-hit bottle combo, Hydro Cyclone, Hydro Guard, Maximum Hydro Overdrive, movement, reactions, victory/defeat, seven portrait outputs, twelve reusable bottle views, two UI overlays and isolated VFX. Source atlases and the approved master reference are preserved. No game or hardware code was modified.

Open **previews/index.html** locally in a browser. It needs no server, dependencies, network or installation. Choose an animation or demonstration route, scrub frames, flip facing, change scale and show anchors. Route previews show artwork ordering at a fixed root; they do not simulate gameplay collision or camera movement.

## Appearance and cap rules

Junho is the athletic student from the approved reference: green unbranded baseball cap, black short-sleeved shirt, gray joggers and white unbranded sneakers. His signature jug is translucent gray with blue water, one black handle and black lid. The cap faces forward in every normal state, including Cyclone, Guard, reactions and victory/defeat. The ultimate drinking and placement poses remain forward. Cap reversal is explicit; subsequent rush, final kick and aftermath use the backward cap. Play cap_restore before returning to normal idle. During the lift/rotation the cap is deliberately held above the head; this is not an accidental costume change.

## Approved moves and source conflicts

| Role | This library | Inspected game limitation |
|---|---|---|
| Basic attack | Horizontal swing → reverse swing → overhead jug smash; third confirmed hit may knock down | Supplied code still has jab/straight/bottle/kick and no basic knockdown |
| Basic skill | Hydro Cyclone: startup, full rotation, limited contacts, stronger final strike, recovery | Supplied code still has standalone Water Bottle Smash |
| Defense | Immediate Hydro Guard, stable vertical jug, slosh and unbroken plastic compression | Apply existing DOWN/block reduction immediately, independently of raise frames |
| Ultimate | Drink, cap reverse, green energy, 0.6s warning, rush, confirmed attacks, final downward kick, recovery | Existing special_spec already refers to this ultimate |
| Separate Special | Unresolved design item; no invented artwork | No distinct fourth ability exists in supplied implementation |

The old entrance intentionally leaves the cap backward. Future integration must change that behavior to meet the latest forward-cap normal-state requirement. Existing crouch is supported and included. There is no standalone normal movement dash; ultimate dash assets are included. Facing uses horizontal mirroring, so a separate turnaround sequence is unnecessary. No old generic basic punches/kicks are included as normal combo assets. Punch/kick poses in rapid_ground/rapid_air are ultimate-only, as requested.

## Canvas, registration and timing

All body sprites use 1024×1024 transparent canvases with root/ground anchor **(512,928)**. Reference standing height is 550 source pixels. Render at **162/550 = 0.29454545** for the inspected 1280×720 game with FLOOR=575. Calibrate once per atlas; the separately sized celebration row is calibrated once for that row. Never resize each pose to its visible bounding box. This would enlarge crouches and prone poses.

Every frame records source rectangle, anatomical registration origin, scale and pixel transform. Registration uses fixed atlas column roots and row floor lines; there is no runtime bbox centering. Intentional airborne pose offsets are preserved within the canvas. Gameplay supplies world x/y, gravity, jump travel, dash travel and knockback. Do not add a second automatic root-motion track.

Right-facing position: draw at `(world_x - anchor_x*scale, world_y - anchor_y*scale)`. For left-facing sprites flip horizontally and use `width-anchor_x` for anchors, hand points and contact points. Do not reverse time order. Cap orientation is relative to the face, so mirroring preserves forward/backward meaning.

Idle and guard hold intentionally use one static frame: zero repeated foot/head/bottle movement. The optional idle expression is a one-shot variation. Guard impact/recovery are brief reactions, not a continuous shaking loop. Walking uses four authored poses; basic swings use six phases each, overhead seven phases, Cyclone spin eight views. This is an illustrated keyframe library, not motion-captured interpolation.

Recommended presentation FPS is stored per group: 10 for normal movement/reactions, 16 for combo, 18 for Cyclone/effects, 20 for rush; static poses have FPS 0. Retiming to gameplay events takes precedence over these defaults. Every PNG is listed individually in asset_manifest.csv, including preserved source/reference PNGs clearly marked non-gameplay.

## Bottle attachments and effects

Held bottles are embedded in body artwork for accurate grip and occlusion. Ninety frame uses have measured hand landmarks; water-center landmarks are recorded where blue water is visible. Do not draw a duplicate independent jug over these frames. Prop variants are reusable for floor placement, drops, empty-jug aftermath or future art rigs. They are not automatically interchangeable overlays on embedded poses. Each prop records a handle grip and floor point. Fixed prop scale produces a roughly 165-pixel upright jug (about 49 world pixels at the reference scale), matching the held design.

During the ultimate, place the independent empty_upright jug at the cached placement world position. Bottle_place frames 0–1 contain the jug; frames 2–3 do not. Keep the separate jug visible until retrieval. Reactions without a held bottle use the dropped jug beside the fighter. Victory frame 0 has no jug; frames 1–3 include it. After retrieval, cap_restore has optional free-hand grip points for the separate empty jug; alternatively leave it on the floor during the cap reset and hand it back at forward idle. Preserve the prop across the transition rather than making it vanish.

VFX are independent transparent images. Each frame has an effect_origin: splash/debris bases map to ground contact; rings to their center; speed trails to their leading point. Effect bindings name the pose landmark or event and local offset. Small and medium Cyclone contact bursts are reusable only for gameplay-confirmed hits. Do not use the number of images to infer damage, total hits, cooldown or invulnerability. Third combo knockdown and the stronger Cyclone final strike are design cues for future game integration.

## Ultimate timing and branches

The inspected game uses a 2.0s frozen activation, then a **0.6s** dodge warning. Dash direction is locked, speed 1850 world pixels/s and range at most 800; gameplay handles walls. On a confirmed hit, ground contacts occur at .05/.12/.19s, uppercut .28s, air contacts .45/.54/.63/.72s, final impact 1.15s, landing 1.40s, retrieval 1.77s, empty drink 2.10s, inspection 2.45s and completion 2.75s after hit confirmation. These are reference event times, not a change to code. Retiming instructions and source values are in animation_metadata.json.

A miss or block skips rapid attacks and the final kick. Use miss_recovery and retrieval; existing miss retrieval is .32s and end .57s after dash stop. Protection is not permanent: retain existing vulnerability rules. Opponent sprites are never baked into any asset. The two UI images read exactly HYDRATION LEVEL: 100% and OVERDRIVE ACTIVATED and should be drawn in screen space without mirroring.

## Files and validation

character/ contains normal movement, combo, defense, reactions and outcomes. skills/ contains Cyclone and ultimate phases. props/, vfx/, portraits/ and ui/ contain reusable independent images. metadata/ contains detailed reports, timings and measurements. source_atlases/ and references/ preserve the generation source. production/ contains packaging scripts and prompt history only; these are not game code and need not ship in a game build.

See metadata/validation_report.json for checks actually performed and metadata/archive_validation.json for ZIP integrity. Visual reviews cover the supplied reference, source art, extracted pose sheets, attachment marks and gameplay-scale composites. Automated checks do not establish perfect anatomical likeness or live-game behavior. The package has not been installed or tested inside the game, and the supplied code still requires the design changes listed above.
