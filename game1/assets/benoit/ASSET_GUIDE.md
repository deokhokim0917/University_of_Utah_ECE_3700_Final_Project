# Prof Benoit pixel assets

The photo is used as an appearance reference: swept dark brown hair, trimmed brown beard, light gray heather polo and natural proportions. Dark trousers and sneakers complete the unseen lower body. The reference pixel images guide the crisp arcade style. No photograph, institution logo, backdrop or text is pasted into the game.

## Character atlas

`fighter.png`: RGBA PNG, **1254 × 1254**, **6 columns × 6 rows**, **209 × 209 pixels per cell**. Indices below are zero-based and row-major. The renderer retains a common scale, anchors each pose to the floor, and mirrors it for the opposite facing direction. It uses nearest-neighbor scaling.

| Animation | Frame indices |
| --- | --- |
| Idle | 0, 1, 2 |
| Walk forward | 3, 4, 5 |
| Walk backward | 5, 4, 3 |
| Jump | 6, 7 |
| Crouch | 8, 9 |
| Block | 10, 11 |
| Punch startup / active / recovery | 12 / 13 / 14 |
| Kick startup / active / recovery | 15 / 16 / 17 |
| Bicycle summon / launch / recovery | 18 / 19 / 20 |
| Satellite activation / targeting / firing | 21 / 22 / 23 |
| Special recovery | 24, 25 |
| Take damage | 26, 27 |
| Stunned | 28, 29 |
| Knockout | 30, 31, 32 |
| Victory | 33, 34, 35 |

The same map is in `animations.json`. Punch/kick animations follow the combat startup/active/recovery windows. Walk/idle loop with elapsed game time; skill/special follow their ability timelines. Knockout uses a separate rendering clock so it can finish after the round stops.

## Effect atlas

`effects.png`: RGBA PNG, **1448 × 1086**, **4 columns × 3 rows**, **362 × 362 pixels per cell**.

| Frames | Effect |
| --- | --- |
| 0–3 | Upright bicycle with rotating spokes |
| 4–7 | Satellite panels deploy and emitter charges |
| 8–11 | Expanding ground impact |

Each row shares a single crop rectangle when loaded, keeping wheel centers registered and allowing panels/bursts to expand instead of being stretched individually. Bicycle wheel phase follows travelled distance; mirroring reverses the visible spin direction. Effects are separate entities; their size does not affect fighter hurtboxes.

Reticles, charge particles, summoning particles, trails, beam bands, flashes and shockwaves are runtime graphics in `benoit_visuals.py`. This gives the beam an exact 96-pixel damaging width. They are not baked into the fighter atlas.

## Portraits

- `portrait.png`: cinematic cut-in.
- `../portraits/select/professor_benoit.png`: selection portrait (path relative to assets is `portraits/select/professor_benoit.png`).
- `../portraits/vs/professor_benoit.png`: VS portrait (path relative to assets is `portraits/vs/professor_benoit.png`).

All three use the same original pixel-art likeness, saved separately so each role can later be replaced independently. Portraits preserve their aspect ratio. The CPU-side portrait is mirrored to face inward. There is no photograph backdrop or text embedded in them. The existing HP-bar layout has no small portrait slot, so no new slot is added.

## Replacement specifications

For drop-in replacements, retain PNG alpha, filenames, atlas grids and frame order. Keep all standing feet on a consistent cell baseline, maintain the same head/body size across poses, face right in source images, and keep extended arms/legs inside their cells. Use clean transparent margins and crisp pixel clusters. Keep portraits free of text so mirroring remains valid.

`fighter.png` and `effects.png` are required assets; missing required atlases should be restored from the patch. Selection/VS portraits are optional: if missing, the cached cinematic portrait provides the Prof Benoit fallback. Keep `portrait.png` installed.
