# ECE Tetris — pixel-art update

## Latest update: relay and animation polish

- Reviewed and corrected 112 palm positions across the four revised professors'
  hold, pass, catch and throwing poses. A windup now carries the block in the
  raised throwing hand.
- A pass winds up while the block is still held, and releases at the final pass
  pose (105 ms into the animation).
- Flying blocks keep a fixed release point. Arm movement or a professor rotation
  no longer changes an already-started arc.
- The held block and outgoing flight use the same piece type after the next-piece
  queue advances. A professor keeps that piece identity while changing stations.
- A four-line celebration starts after the throw. An older scheduled celebration
  cannot interrupt a newer throw.
- The offline preview now has 0.25×/0.5×/1×/2× speed, scrubbing, frame stepping,
  looping controls, palm markers and moving blocks. Missing motions are labeled.

**Open Redesign_Preview.html** (or **OPEN_PREVIEW.bat** on Windows) to inspect the
update without installing Python. The preview needs the extracted `assets` folder
beside it. It is an animation viewer, not a browser version of Tetris.

No artwork was regenerated in this update: image generation was still unavailable.
The new desks and tools remain reference-only, and the game's existing stations
remain installed. All existing PNG pixels are preserved.

Open **Redesign_Preview.html** to compare all five professors and play their motions.
Bhutta remains the reference; Benoit, Habtamu, Bellows and Fatemeh have new pixel-art
atlases. Each replacement contains 54 poses, including relay, reactions and research
motions. Upright poses are aligned to Bhutta's 164-pixel rendered standing height.
The artwork uses the supplied faces and outfits, with individual body builds retained.

The board, HOLD panel, carried blocks and flying blocks now share beveled pixel tiles:
dark outlines, a bright top-left edge, shaded lower edges and an inset center. Character
scaling uses nearest-neighbor sampling to keep the pixel edges crisp.

## Play

1. Extract the whole zip into one folder.
2. Install Python and run `python -m pip install -r requirements.txt`.
3. Run **PLAY_TETRIS.bat**, or `python UAC_ECE_Tetris_Premium.py`.

Arrow keys move/rotate; Space drops; Shift holds; P pauses; R restarts; M toggles sound.

## Desks and tools: reference only

As requested, **art/redesign/station_design_reference.png** stays a design reference.
It includes RF antennas and instruments, an fNIRS mannequin and embedded board, AI
whiteboard and brain model, audio mixer and microphone, and a circuit bench with a
multimeter. It still has a white background and is **not installed in the game**.
The game retains its existing desks and research equipment. The new station image
is also shown in the preview page.

## Included files

- `assets/prof_*.png` and `assets/layout.json`: installed character art and animation metadata.
- `art/redesign/*_atlas.png`: full source sheets, retaining the generated pixels and alpha.
- `art/redesign/*_motion_map.json`: frame bounds, foot pivots, hand anchors and timing.
- `Redesign_Preview.html`: offline interactive animation and block preview.
- `art/redesign/station_design_reference.png`: proposed desk and tool artwork.

The original Bhutta sheets are retained in `art/bhutta/`. The older motion GIFs are
historical previews; use Redesign_Preview.html for the current assets. Do not run the
original `tools/make_sprites.py`: it overwrites these assets with placeholders.

## Validation and limits

Run `python tools/test_redesign.py`, `python tools/test_benoit.py`, and
`python tools/test_bhutta.py`. Geometry, animation boundaries, compatibility and throw
release at 200ms were checked. Game logic was compared against the original package.
Run `python tools/test_relay_motion.py` for the eight relay/throw regression tests.
If Node.js is installed, `node tools/test_preview.js` checks the 20 preview motions,
timeline controls, frame bounds and release timing in a simulated DOM.
The generated artwork is made of short pose cycles, not motion-captured animation;
some pose-to-pose size variation remains. Relay/throw hand anchors were visually
calibrated; other motion anchors remain approximate.

Pygame could not be installed in the build environment and the browser could not
launch, so a live gameplay and interactive preview test is still needed locally.
Python and JavaScript syntax were checked, the preview's logic was exercised without
a browser, and character/throw contact sheets were visually inspected. These checks
do not replace a real game and browser play-test. The original FPGA serial mode still needs the `common`
modules from the user's full project; those were not included in the source zip.
