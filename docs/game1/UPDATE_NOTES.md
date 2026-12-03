# Street Fighter update: arena background and untimed rounds

This update changes only Arcade Fighter's background and round-timer behavior.
Tetris, the Verilog sources, keyboard controls, combat rules, character drawing,
and computer opponent are unchanged. Pocket Fighter keeps its existing timer.

## Install and launch

Extract the complete updated ZIP into a new directory. Open a terminal inside
its `Utah_Arcade_Final` folder and run:

```sh
python launch.py fighter
```

If the existing dependencies are not installed:

```sh
python -m pip install -r requirements.txt
```

Enter starts the round. A/D move, W jumps, F/G attack, H/S block, R resets, and
Esc exits, exactly as before. The short three-second GET READY sequence remains.

To update an existing extracted project instead, replace the five Python files
listed below and copy `game1/assets/wasatch_twilight.png` into the same relative
path. Copy the new notes and test file if desired. Keep the folder structure.
No Quartus recompilation or FPGA reprogramming is required for these changes.

## Changed files

| File | Change |
| --- | --- |
| `game1/main.py` | Selects untimed local rounds for Arcade Fighter. |
| `game1/renderer.py` | Loads the bundled arena, draws subtle lantern glows and drifting motes, and hides the round timer. The fighter drawing method is unchanged. |
| `common/app.py` | Accepts an optional round-timer setting and passes it to the local authority. Default behavior remains timed. |
| `common/authority.py` | Supports untimed rounds and centralizes round completion in `finish_round()`. HP, damage, KO results, draws, and first-to-two scoring are preserved. |
| `common/ui.py` | Allows Arcade Fighter to omit the timer badge and show VS. Pocket Fighter's HUD is unchanged. |

Added: `game1/assets/wasatch_twilight.png`, `tests/test_game1_untimed.py`, and
this file. All other original files are unchanged.

## Background

The new original artwork depicts a twilight Wasatch overlook: layered mountain
ranges, a distant illuminated city, carved stone architecture, crimson banners,
warm lanterns, and a textured stone terrace. A dark parapet behind the fighters
keeps the red and cream characters legible. The floor aligns with the existing
fighter positions and shadows.

The PNG is bundled and located relative to `renderer.py`, not the terminal's
working directory. It is scaled to the existing 1280 x 720 logical canvas once
at startup. The existing window letterboxing handles resizing and fullscreen.
Only small cached light glows and twelve motes animate; the image is not loaded
or rescaled on every frame. No extra dependency, font, or online asset download
is needed beyond the existing project requirements.

Artwork provenance: `wasatch_twilight.png` was originally AI-generated for this
update. It is not a copied Street Fighter stage or a downloaded stock asset.
Art brief: an original, hand-painted-style 2D arcade mountain terrace at dusk,
with atmospheric depth, cool stone shadows, warm lantern light, and an empty,
readable fighting area; no characters, logos, text, or UI baked into the image.

## Timer and future FPGA integration

For `python launch.py fighter`, Python no longer maintains a round countdown,
shows seconds, or ends a round because time has elapsed. Rounds end on KO;
double KOs remain draws. The pre-fight GET READY countdown and animation,
physics, attack, and AI timing remain because they are separate from round time.

The shared snapshot still has a `seconds` field for compatibility with existing
code. In untimed local play its value is an unused zero placeholder; it is
neither decremented nor used as an end condition.

`LocalAuthority.finish_round()` provides a guarded round-completion boundary
for a future external timeout event. It compares HP and records the result only
while a round is active, so duplicate calls cannot award extra wins. There is
currently no new Verilog timer, UART command, or hardware event handler.

The project's pre-existing `--mode fpga --port ...` path is unchanged and still
uses hardware-reported match state. This update does not disable a timer already
implemented by that existing FPGA firmware. Use the launch command above for
untimed local play while developing your separate FPGA timer.

## Validation

- Python syntax checks passed for the modified code and new tests.
- All 59 unit tests passed: the 51 existing tests plus 8 untimed-round tests.
- Untimed rounds stay active across the old 60-second boundary and beyond an
  hour, including when HP is unequal. Damage, block damage, KO, double KO,
  first-to-two scoring, reset, and rematch behavior were checked.
- The bundled PNG was decoded and validated; its path is included in the ZIP.
- Original-file comparisons confirmed that only the five Python files above
  changed. The fighter drawing method is unchanged.
- Pygame window execution and frame performance could not be tested in the
  editing environment: Pygame was unavailable and package downloads were
  blocked. These are not claimed as passing runtime tests.

You can run the same logic tests locally:

```sh
python -m unittest discover -s tests
```

Once Pygame is installed, the existing headless smoke-test option checks the
renderer, assets, and game loop:

```sh
python -m game1.main --smoke 600 --demo --mute
```
