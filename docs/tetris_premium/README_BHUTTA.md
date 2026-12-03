> Historical notes from the previous update. See **README_REDESIGN.md** and **Redesign_Preview.html** for the current version.

# Character 02 — Professor Bhutta

Bhutta now uses the supplied plaid-shirt design with parted black hair and a long full beard.
The four motion sheets follow the character motion lists in the supplied ECE Tetris art brief.
The current update is the character pass; it uses the game's existing laptop station artwork.

## Preview and play

- Open `Bhutta_Preview.html` for an offline interactive motion preview.
- Open `Bhutta_Motions.gif` for an animated overview.
- Install dependencies with `python -m pip install -r requirements.txt`.
- Start the game with `python UAC_ECE_Tetris_Premium.py`, or `PLAY_TETRIS.bat` on Windows.

Bhutta is one of the five professors on the left; positions shuffle each restart.
His four-frame typing loop runs at his research station. The existing relay logic selects
hold, pass, catch and throw; line clears and stack danger select his reaction poses.
The preview can also play every motion directly. It is a motion viewer, not a separate Tetris game.

## Included artwork

`art/bhutta/` contains:

| File | Contents |
| --- | --- |
| `bhutta_master.png` | Three-pose reference, 1536 × 1024 |
| `bhutta_sheet1.png` | Idle 4, talk 4, walk 4; 1024 × 1024 |
| `bhutta_sheet2.png` | Hold 2, pass 3, catch 3, point 2, wave 2; 1024 × 1024 |
| `bhutta_sheet3.png` | Throw 6, type 4, think 1, shrug 1; 1024 × 1024 |
| `bhutta_sheet4.png` | Cheer 4, clap 2, worried 2, panic 2, facepalm 1, sad 2, coffee 2; 1024 × 1024 |
| `motion_map.json` | Packed-atlas frame rectangles, pivots, anchors and timing |

There are **51 poses and 19 animation states**. Unused cells are transparent. The sheets
are assembled into `assets/prof_bhutta.png`; `assets/layout.json` connects them to the game.
Keep the complete package together. The game Python file is unchanged from the Benoit update,
and Benoit's artwork and metadata are preserved.

The throw's release pose starts at exactly 200 ms, matching the existing block-flight event.
Full throwing duration is 520 ms. These are short generated sprite cycles; additional in-between
frames would be a separate refinement pass.

## Checks

Run `python tools/test_bhutta.py` and `python tools/test_benoit.py`.
Both passed when packaged. Checks cover image sizes, frame bounds, hand/head/foot anchors,
animation boundaries, the four-frame typing cycle, throw release, and legacy animation indexing.
The exported sprites were visually inspected on a dark background; no characters cross cell edges.
The HTML preview's JavaScript syntax also passes.

Full Pygame gameplay and browser interaction could not be tested in the build environment:
Pygame installation was unavailable and Chromium startup was blocked. Please play-test locally.
The original package still requires your full project's `common` modules for FPGA serial mode;
keyboard mode is self-contained.

Do not run the old `tools/make_sprites.py` over these assets: it regenerates placeholder artwork.
