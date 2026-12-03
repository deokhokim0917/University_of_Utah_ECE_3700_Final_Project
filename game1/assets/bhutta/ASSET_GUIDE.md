# Professor Bhutta artwork and animation map

The artwork is an original generated pixel-art interpretation of the supplied photograph: dark hair, full dark beard, gray plaid shirt, dark pants and shoes. The supplied fighting sprites were style references. The FPGA shield and textbook are integrated into the character poses. No photograph is pasted into gameplay.

`fighter.png` is a transparent RGBA **1254 × 1254** PNG: six columns × six rows, **209 × 209** pixels per cell. Indices below are zero-based and row-major. `animations.json` records the same mapping. Keep these dimensions and cell positions when replacing the sheet. The renderer currently selects the documented indices directly from combat state; changing only the JSON does not retime or remap combat animations.

| Indices | Animation |
| --- | --- |
| 0–2 | Idle |
| 3–5 | Walk forward; reverse order for backward |
| 6–7 | Rising/falling jump |
| 8–9 | Crouch |
| 10–11 | Block behind the blue FPGA board |
| 12–14 | Punch startup / active / recovery |
| 15–17 | Kick startup / active / recovery |
| 18 | Open textbook |
| 19 | Shout coding term |
| 20 | Close/recover from textbook skill |
| 21 | DEMUX activation |
| 22 | Enter digital circuit |
| 23 | Summon four copies |
| 24–25 | Spare special-recovery poses |
| 26–27 | Hit/stun poses |
| 28–29 | Kneeling / rising get-up |
| 30–31 | Knockback/fall |
| 32 | Lying on the ground |
| 33–35 | Victory |

Both professors use `STANDING_HEIGHT = 162` in `professor.py`. Each sheet's first standing pose defines its uniform scale. This preserves pose proportions and matches standing height; crouching, jumping and lying poses naturally differ in height. Feet use each cell's opaque bottom bound; horizontal origin is the cell center. Flips use the same anchor. Scaling uses nearest-neighbor sampling. Collision bodies retain the existing 60 × 145 dimensions independently of artwork.

`portrait.png` is the transparent 1278 × 1230 close-up used for the special cut-in. Identical copies in `assets/portraits/select/professor_bhutta.png` and `assets/portraits/vs/professor_bhutta.png` serve the existing menus. No HUD portrait slot was added.

The DEMUX is drawn as exact one-input/four-output circuit geometry in `bhutta_visuals.py`, with select lines and O0–O3 labels. Clones are tinted, translucent copies of the current fighter frame. Words, glyph particles and trails are drawn separately; longer terms fit inside the same 112 × 32 projectile box. Existing impact artwork from `assets/benoit/effects.png` is reused. Keep that earlier asset installed.

The PNG alpha channels and all 36 populated cells were checked. Pygame animation playback and final LCD readability still require a local game test.
