# UAC Tetris — Santa's Forge

Extract the entire ZIP into a new folder. Run START_UAC_TETRIS.bat.
For your joystick and four buttons, run START_ARDUINO.bat (Enter selects COM15).
An unavailable controller falls back to keyboard; disconnection pauses active play.
To keep your previous personal best, copy save_data.json from your old game folder.

## The Christmas opening
A 20-second, non-skippable cinematic plays on each launch: the snowy workshop,
Santa preparing his forge, animated hammer strikes, then the finished blocks and
UAC Tetris title. Santa uses aligned ready/wind-up/strike/recoil poses, with a fast
downswing, brief impact hold, contact flash, sparks, local shake and metallic sound.
Mute and window-close remain available. The old skip-intro launcher is removed.

## Tetris is the main game
Play Tetris is the largest menu button. Its rules, piece colors, seven-piece bag,
scoring, personal best, professors/students, Christmas music, Santa flybys and
snowball events remain intact. Clearing lines now also earns forge materials:

| Rows cleared | Materials |
|---|---:|
| Single | 2 |
| Double | 5 |
| Triple | 9 |
| Tetris | 14 |

Materials save as soon as a clear is processed. Your run's earnings appear on the
results screen. They never replace or multiply the ordinary Tetris score.

## Santa's Forge (replaces Tower Builder)
Santa gives new saves 12 materials so you can try forging immediately.
Browse Snow Original, Frostglass, Hearthstone and Aurora. Snow Original is always
available. The other three sets each have three upgrade levels, costing 4, 8 and
12 materials. All seven Tetris colors are preserved in every set.

Start an upgrade and time three hammer strikes. Gold center: Perfect (3 points).
Green zone: Good (2). Nearby: Rough (1). A miss gives 0. Score at least 5 of 9 to
upgrade. Successful sets equip automatically for your next Tetris run. Higher
levels add richer edging, small highlights and a masterwork detail. You can
re-equip any owned set or return to the original snow blocks at any time.

A failed craft costs half the listed materials; your current level is never lost.
Leaving an unfinished craft resets the strikes and keeps your materials. Completed
crafts and your equipped set save automatically. There is no random success roll,
real-money purchase, gameplay bonus, changed piece shape or score advantage.

## Controller and keyboard

| Screen | Joystick | A | B | C | D |
|---|---|---|---|---|---|
| Menu | Select | Confirm | Back | Sound | Back |
| Tetris | Move; down drops; up rotates | Rotate | Hard drop | Hold | Pause |
| Forge | Browse sets | Start / strike / continue | Back / pause | Equip | Pause |

Keyboard menus use arrows and Enter. In Tetris: arrows move/rotate, X rotates,
Space hard-drops, Shift holds, P/Esc pauses. In the forge: arrows browse,
Enter/Space/X starts or strikes, Shift equips, Backspace goes back, P/Esc pauses.
The forge pause menu offers Resume, How to Play and Main Menu. No fifth button
is needed. Mouse clicks operate menus and forge buttons.

M toggles sound, N advances music files, F11 toggles fullscreen. R restarts Tetris.
F8 previews the Tetris snowball event; F9 previews Santa's flyby. The gameplay key
legend stays removed; controls are in How to Play and the workshop interface.

## Softer UI
The bundled UAC Snow Round fonts soften straight corners while keeping readable
letterforms. Labels now use mixed case. Personal-best numbers are larger and gold.
The font is a renamed, rounded derivative of DejaVu Sans; the original license and
modification notice are in assets/fonts/. The reproducible builder is in tools/.

## Music and previews
Your complete original Christmas Playlist.mp3 is included unchanged and streamed
from disk. It is one continuous mix; N restarts it when it is the only track.
Add MP3/OGG/WAV files to music/ for a multi-file playlist on the next launch.
PREVIEW_CHRISTMAS.html shows the revised menu, forge, hammer motion and title.
These are rendered layout previews, not captures of a running SDL/Pygame game.
Art prompts are in FORGE_ART_PROMPTS.txt and the prior prompt files.

## Requirements and verification
Python, pygame and pyserial. Install if needed:
    python -m pip install -r requirements.txt

Pure forge-rule tests (no Pygame needed):
    python -m unittest discover -s tests -v

Checked: upgrade costs/success/failure/cancellation, no double charge or clear
rewards, old-save migration, equipped skins passed to Tetris, controller navigation,
mandatory intro timing, hammer contact event timing, source compilation, unchanged
Game/ArcadeGame rule classes, valid assets and fonts, audio headroom, and menu/forge
layout previews. Live Pygame graphics/audio and your physical controller still need
a check on your Windows PC. The launcher keeps any error messages visible.

The optional legacy FPGA --port route needs your external common/ package; the
original upload did not include it. Use --arduino for the four-button menus.
