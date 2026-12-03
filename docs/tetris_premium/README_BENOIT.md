> Historical notes from the previous update. See **README_REDESIGN.md** and **Redesign_Preview.html** for the current version.

# Character 01 — Benoit

Benoit's new pixel-art atlas is installed in the game: 42 poses mapped to 19 animation states.
Open `Benoit_Preview.html` to inspect the motions without installing anything.
`Benoit_Motions.gif` provides a quick animated overview.

## Play

Install Python 3, then open a terminal in this extracted folder:

```sh
python -m pip install -r requirements.txt
python UAC_ECE_Tetris_Premium.py
```

On Windows you can also run `PLAY_TETRIS.bat` after installing the requirements.
Arrow keys move/rotate, Space drops, Shift holds, P pauses, R restarts, M toggles sound.

Benoit is one of the five professors on the left. Their positions are randomized on each restart.
He adjusts his antenna at a research station, passes/catches blocks in the relay, and throws when
he reaches the front. Line clears and tall stacks trigger the existing celebration/worry logic.

## Included motions

Idle, talk, hold, pass, catch, overhead throw, cheer, clap, antenna adjustment,
worried, panic, facepalm, sad, walk, wave, shrug, think, coffee, faint.
The preview exposes every motion; the existing game's event rules decide which are used during play.
These are short sprite loops, mostly two poses; they are a first animation pass, not a full set of
hand-drawn in-between frames. Walking in particular is a two-pose approximation.

## Integration

- `assets/prof_benoit.png`: transparent atlas made with the built-in image generator.
- `assets/layout.json`: explicit frame rectangles, foot pivots, scale, hand/head anchors and durations.
- `UAC_ECE_Tetris_Premium.py`: packed-atlas support alongside the existing grid-sheet format.
- `Benoit_Preview.html`: offline animation preview using the same atlas and metadata.
- `tools/test_benoit.py`: asset, timing and compatibility validation without requiring Pygame.

The overhead throw releases at 200 ms, matching the existing block flight event.
The original game rules and other characters are retained. Install the whole folder together;
the new image also needs the updated renderer and layout file.
Do not run the old `tools/make_sprites.py` over these assets: it regenerates the placeholder artwork.

The uploaded package does not contain `common/tetris_serial.py` or `common/protocol.py`.
Keyboard mode is self-contained. For FPGA serial mode, place this update in your full original project
where that `common` package is available. Hardware/serial behavior was not tested here.

## Validation

The included asset/timing tests pass, including all frame bounds and anchors, legacy animation
indexing, and the exact 200 ms throw release. Python and preview JavaScript syntax checks pass.
The actual Pygame game could not be launched in the build environment because Pygame was unavailable
and package installation failed. The HTML preview was syntax-checked but could not be browser-tested
because the environment blocked Chromium startup. The atlas was visually inspected through a
rendered contact sheet. Please play-test the extracted package on your computer.

## Art direction

Match the supplied Benoit portrait and sprite references: swept dark hair, short full beard,
gray-lavender polo, charcoal trousers and dark sneakers. Detailed arcade pixel shading,
consistent adult proportions, three-quarter view, transparent background, separate poses
for Tetris reactions, with no baked-in blocks or antenna. The generated background was
cleaned in a second image-generation pass. Source alpha is preserved by the renderer.
