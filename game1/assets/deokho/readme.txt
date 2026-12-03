DEOKHO KIM - IMAGE ASSET GUIDE
=========================================

CONTENTS AND INSTALLATION
This package contains PNG artwork and this text guide only. No game code,
audio, executable files, or original reference photographs are included.
Suggested destination: game1/assets/deokho/
Create that folder and copy the PNG files into it. These are new assets;
there is no requirement to overwrite an existing character's files.
The game code adapts the paths to the actual project's asset loader.

Character display name: Deokho Kim
Optional title: BLACK DRAGON COMMANDO
Ultimate display name: BLACK DRAGON / 흑룡 강림
Render those strings in the game's UI, not into these images.
Do not add school/course branding to artwork or game UI.

ART DIRECTION
Young man based on supplied references: black hair, thick black glasses,
green camouflage Special Forces jacket and matching trousers, dark tactical
vest, gloves and black boots. All body animations use the same design.
The shield carries the supplied Black Dragon unit emblem on a blue inset.
The summon is a wingless East Asian dragon with black scales, long horns,
whiskers, crimson eyes, black smoke and red lightning.

READING THE ATLASES
All frame numbers below are ZERO-BASED, reading left-to-right then top-to-bottom.
Grid sizes mean COLUMNS x ROWS. Read the actual PNG dimensions; do not assume
each file is 1024 pixels or that its cell dimensions are whole numbers.
For a column c, boundaries are round(c * image_width / columns) and
round((c + 1) * image_width / columns). Use the same rule for rows.
Slice the full grid cell, retaining padding. No border or gutter subtraction.
The exact delivered dimensions are listed at the end of this guide.

These are illustrated keyframes, not a rigged or engine-tested animation.
Use timing, interpolation of world position, and per-frame pivot offsets to
make motion continuous. Do not scale each pose to its own opaque bounding box:
that makes crouching and falling characters grow or shrink.
Use one body scale based on the standing figure; calibrate the ability sheet
to the same visible standing height. Match other fighters by visible height,
not by source cell size. Keep the character's feet on the arena baseline.
Maintain separate per-frame foot, wrist and target attachment offsets.

PNG alpha must be preserved. Do not color-key black: black hair, vest, boots,
shield and dragon scales are intentional opaque artwork. Glow/smoke have
partial alpha. A few near-zero-alpha pixels may remain outside the artwork;
they should not define collision bounds or automatic cropping bounds.
Use nearest-neighbor scaling for sprites. Use normal alpha compositing for
dark smoke/dragon and shield; an optional additive pass is only for bright FX.
Body sprites face RIGHT; mirror body, offsets, projectile motion and FX for
left-facing play. To keep the shield emblem unmirrored, draw that prop as an
independent overlay and adjust its location instead of flipping its badge.

1. deokho_fighter_6x6.png - 36 COMBAT KEYFRAMES
Row 1: 00 idle A; 01 idle B; 02 idle C;
       03 walk stride A; 04 walk passing; 05 walk stride B.
Row 2: 06 jump rise; 07 jump fall; 08 crouch;
       09 standing guard grip; 10 crouched guard grip; 11 guard recoil.
Row 3: 12 jab windup; 13 jab contact; 14 jab recovery;
       15 straight-punch windup; 16 straight-punch contact; 17 recovery.
Row 4: 18 roundhouse windup; 19 kick contact; 20 kick recovery;
       21 close-strike windup; 22 elbow contact; 23 recovery.
Row 5: 24 light hit; 25 heavy hit; 26 losing balance;
       27 airborne fall; 28 lying on back; 29 getting up.
Row 6: 30 deep landing crouch; 31 rising from landing; 32 ready;
       33 victory fist; 34 military finishing stance; 35 exhausted stance.
Guard frames intentionally have no shield baked in. Attach the shield prop.
Suggested idle loop 00-01-02-01, walk loop 03-04-05-04 at about 6-10 fps.
Attacks use anticipation/contact/recovery with the contact frame held briefly.
Ordinary light hits use 24; reserve 25-29 for stronger knockdown sequences.
Movement lock, hit-stun, knockback and damage are implementation logic.

2. deokho_abilities_4x4.png - 16 ENTRANCE / SKILL / ULTIMATE POSES
00 parachute descent, arms up; 01 bent-knee descent;
02 landing preparation; 03 landing crouch;
04 harness detachment; 05 ready after landing;
06 reaching to equipment; 07 presenting cyan-lit EMP;
08 throw windup; 09 release; 10 follow-through; 11 recovery;
12 salute; 13 summon preparation; 14 pointing command; 15 finishing pose.
Canopy, shield and dragon are separate layers. A small held gadget is visible
in 07-08; spawn the separate projectile when changing to release frame 09.

3. deokho_portrait.png - SELECTION / VS / ULTIMATE CUT-IN
One transparent waist-up portrait. Use this same artwork for the selection
tile, versus screen and ultimate cinematic crop. Red rim lighting belongs
to the portrait. Panel backgrounds and text should be rendered separately.

4. deokho_parachute_3x2.png - 6 CANOPY / SUSPENSION-LINE STATES
00 fully deployed; 01 slight sway; 02 landing flare;
03 detaching / slackening; 04 partially collapsed; 05 folded canopy.
There is no soldier baked into these sprites. Position the bottom harness
connector at the fighter's raised hands / harness; fit canopy width to roughly
2-3 standing body widths. The source includes the long suspension lines.
After touchdown, animate collapse behind the fighter, then fade and remove.
Suggested whole entrance duration: 2-3 seconds, including descent and landing.
Use the combat dust row at touchdown. Do not leave the canopy in normal play.

5. deokho_shield_2x2.png - 4 TACTICAL SHIELD STATES
00 front three-quarter guard; 01 angled raised guard;
02 impact / recoil with sparks; 03 lowered tilted shield.
Overlay at the guard wrist position, in front of upper body, while blocking.
Use shield height about 70-85 percent of standing fighter height as a starting
point. Adjust angle and offset for crouched guard. Hide after guard release.
The front badge is based on the supplied unit reference, including its dragon.

6. deokho_emp_device_3x2.png - 6 EMP PROJECTILE STATES
00 inert; 01 armed cyan LEDs; 02 flying angle A;
03 flying angle B; 04 landed warning; 05 electrical ignition.
Render much smaller than the fighter, roughly a palm-sized gadget.
Animate projectile travel and optional bounce in code, fixed forward arc.
Use 04 for the avoidable warning delay, then trigger the separate shockwave.
The gadget is an invented arcade prop, not a real device schematic.

7. deokho_emp_fx_4x2.png - 8 TACTICAL ELECTRIC PULSE FRAMES
00 ignition spark; 01 compact pulse; 02 small ring; 03 medium ring;
04 peak ring; 05 thinning ring; 06 residual arcs; 07 fading particles.
Anchor at the landed gadget's world position. Blue/cyan electronic arcs and
square particles distinguish this skill from magical purple electricity.
Suggested playback around 12-18 fps, with peak briefly held if appropriate.
The visible ring is artwork, not an automatic hitbox. Use the existing skill
damage system and a gameplay radius. Spawn only one EMP at a time initially.

8. deokho_dragon_summon_2x2.png - 4 EMERGENCE STAGES
00 enormous red eyes in black smoke; 01 smoky dragon outline;
02 solid coiling dragon roar; 03 forward-ready dragon.
Layer behind Deokho during the salute and pointing command. Render the dragon
much larger than the fighter, roughly 2.5-4 fighter heights where the arena
allows. Crossfade the illustrated stages; do not treat them as an idle loop.

9. deokho_dragon_charge_2x2.png - 4 HORIZONTAL CHARGE POSES
00 acceleration; 01 full extension; 02 body undulation; 03 trailing follow-through.
All charge to the RIGHT. Mirror for left-facing. Use world movement to carry
the dragon across the arena; these are poses, not separate positions.
Show the red warning path first, allow about 0.6 seconds to dodge, then lock
direction and charge. The dragon must not redirect to follow a moving target.

10. deokho_dragon_capture_4x2.png - 8 CAPTURE / SLAM / EXIT STAGES
00 rising catch; 01 open coil around empty center; 02 tightening impact coil;
03 dive windup; 04 downward dive; 05 ground-contact pose;
06 final rise / eye flash; 07 smoke dissolution.
No opponent is baked into the art. On a CONFIRMED hit, animate the actual
opponent's hit pose with the dragon. Place the target inside the open coil in
01; for 02 draw the target visibly over the inner glow and use a masked lower
coil segment as a foreground layer if needed. These PNGs are flattened art,
not supplied front/back rig layers; the renderer defines any occlusion masks.
Move the target upward for catch, then downward for the slam. Trigger the
slam-effect atlas at ground contact and use the target's own knockdown frames.
If the charge misses, skip capture and slam; exit/fade the dragon instead.

11. deokho_combat_fx_4x3.png - 12 SUPPORT EFFECTS
00-03 landing dust: compact, expanding, spreading, fading.
04-07 metal impact: spark, peak impact, scattered sparks, fading particles.
08-11 red rightward attack-path warning: low, bright, peak, fading.
Dust uses ground anchor; metal sparks attach to shield contact position.
Warning is placed along the intended charge lane, mirrored for the other side.
Do not enlarge warning artwork to imply an unavoidable full-screen attack.

12. deokho_slam_fx_4x2.png - 8 BLACK / RED ULTIMATE IMPACT FRAMES
00 initial flash; 01 compact blast; 02 growth; 03 peak explosion;
04 shock ring; 05 thinning ring / smoke; 06 residual smoke; 07 fading wisps.
Anchor to the opponent's slam location at arena ground height. Render large,
but preserve the fighter silhouettes through appropriate layer ordering.
Screen shake, arena darkening and flash overlays are code-driven and are not
separate image files. This atlas can supply small cropped hit flashes for
the coil impacts if needed; no extra duplicate image assets are necessary.

IMPLEMENTATION NOTES
Use the user's full character prompt for mechanics and balance. This package
only supplies the visual keyframes. Preserve existing controls, health bars,
cooldowns, gauge logic and external input communication. Add Deokho as a new
character without removing any existing character. Do not treat the EMP as
an instruction to disable hardware communication.
Suggested visual sequence: entrance -> ready; jab -> straight -> kick ->
elbow; EMP preparation -> throw -> warning -> pulse; guard grip + shield;
ultimate portrait + salute + eyes -> summon -> point -> warning -> charge ->
on-hit catch/coil/dive/slam -> dissolve + military finish.
Restore movement after the activation cinematic for the dodge window.
Damage, invincibility, target lock, hit-stun and camera recovery require code;
they have not been implemented or tested by this image-only delivery.
Validate pivots, both facing directions, body scale and timing in the game.

CREATION
Artwork was generated with the built-in image-generation tool using the
supplied likeness, green uniform, parachute, unit badge and dragon references.
Prompt set: matching pixel-art combat atlas, entrance/ability atlas, portrait,
parachute states, emblem shield states, fictional EMP projectile and pulse,
black-dragon summon/charge/capture, landing/guard/warning FX and slam FX.
Spacing and alpha corrections preserve the generated art's frame ordering.

DELIVERED IMAGE DIMENSIONS (width x height; grid columns x rows)
deokho_fighter_6x6.png: 1254 x 1254; grid 6 x 6
deokho_parachute_3x2.png: 1536 x 1024; grid 3 x 2
deokho_shield_2x2.png: 1254 x 1254; grid 2 x 2
deokho_dragon_summon_2x2.png: 1254 x 1254; grid 2 x 2
deokho_emp_device_3x2.png: 1536 x 1024; grid 3 x 2
deokho_emp_fx_4x2.png: 1774 x 887; grid 4 x 2
deokho_abilities_4x4.png: 1254 x 1254; grid 4 x 4
deokho_portrait.png: 1254 x 1254; grid 1 x 1
deokho_dragon_charge_2x2.png: 1536 x 1024; grid 2 x 2
deokho_dragon_capture_4x2.png: 1774 x 887; grid 4 x 2
deokho_combat_fx_4x3.png: 1536 x 1024; grid 4 x 3
deokho_slam_fx_4x2.png: 1774 x 887; grid 4 x 2
