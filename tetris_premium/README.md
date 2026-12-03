# UAC Tetris — Santa's Forge

Run START_UAC_TETRIS.bat (or `python launch.py tetris` from the repository root).
For your joystick and four buttons, run START_ARDUINO.bat (Enter selects COM15).
An unavailable controller falls back to keyboard; disconnection pauses active play.
Your personal best is saved locally in save_data.json (not tracked by git).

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

## UAC Pixel font
Big text (intro lines, menu buttons, headings, large numbers) uses UAC Pixel, an
original pixel font made for this game to match the snowy title lettering.
It is drawn on a 14-pixel grid and the game snaps it to 28/42/56 px so it stays
crisp; it gets a dark outline and drop shadow automatically. Small print keeps
UAC Snow Round. Rebuild or edit letters with tools/build_pixel_font.py (fontTools).

## Arcade update: everything new

**Menu:** Play Tetris, Daily Challenge, 2-Player Versus, Santa's Forge, Records, then a
small row with How to Play, Theme (Xmas / Grad), Sound and Exit.

- **Dean's List (leaderboard):** a top-10 score asks for 3 initials (joystick up/down picks a
  letter, left/right moves, A confirms; or just type them on the keyboard).
- **Daily Challenge:** everyone gets the same piece order today (seeded by the date).
  Today's best daily score is shown on the Records screen. Cheat codes are disabled here.
- **Achievements (18):** pop-up toasts, and each one pays Santa's Forge materials.
- **Secrets (10):** found secrets are counted on the menu (Secrets found n/10); the Records
  stats page shows hints for the ones still missing. Typed codes (U-A-C, E-C-E, L-E-D, B-U-G,
  C-L-K, and the arrow code) work again during Tetris.
- **Professor powers (automatic):** every 8 cleared lines fill the meter under the grade
  report. The professor currently throwing blocks fires their power:
  Benoit *Antenna Beam* (3 perfect-fit pieces), Bellows *Shockwave* (bottom 2 rows shatter),
  Bhutta *Interrupt* (gravity paused 8 s), Habtamu *Prediction* (gold best-spot outline for
  6 pieces), Fatemeh *Amplifier* (line points x2 for 15 s).
- **Exams:** week 10 is the MIDTERM and week 15 the FINAL. Survive 30 seconds at 1.5x gravity
  for a 5,000 / 10,000 point bonus. Passing the final throws graduation caps.
- **2-Player Versus:** same pieces for both; clearing 2/3/4 lines sends 1/2/4 grey rows to the
  rival. First to top out loses; the series score is kept until you leave.
  Player 1 = Team Deokho, Player 2 = Team Junho.
- **Results:** Deokho and Junho walk in and react to your grade.
- **Attract mode:** leave the menu alone for 60 seconds and a bot plays a demo game,
  alternating with the Dean's List. Any button returns to the menu.
- **Records screen:** Dean's List, Achievements, Stats & Secrets (left/right to switch pages).
- **Intro:** captions sit on a ribbon plate and type out; the logo drops in with a shake,
  a snow burst and a shine. After the first full viewing, A / Enter skips it.
- **Graduation theme:** professors in doctoral gowns and tams (assets/graduation, built by tools/build_grad_sheets.py), confetti, a CLASS OF banner,
  and its own short intro. Optional art: assets/graduation_hall.png, graduation_menu.png,
  graduation_campus.png (prompts in GRADUATION_ART_PROMPTS.txt). Optional music: put tracks in
  music/graduation/ and they play while the theme is on.

### New Christmas art (wired in)
- assets/intro_delivery.png: final intro scene (Santa's sleigh dropping tetromino gifts over campus)
- assets/thanks_card.png: the "Leave the arcade?" screen, with credits
- assets/ui/intro_caption_plate.png: ribbon behind the intro captions
- assets/ui/santa_hats.png: Santa hats on the professors, an elf hat for Deokho, antlers for Junho,
  and a mix for the students (Christmas theme only; Graduation uses gowns)
- assets/ui/best_plaque.png: the Personal best plaque on the menu
- assets/ui/report_card.png: the game-over report card
- assets/ui/material_icon.png: shown next to forge materials (menu, forge, report card, toasts)
- assets/ui/pause_cocoa.png: hot cocoa on the pause screen
Every one is optional: if a file is missing, the game draws the old version.

### Christmas characters and new forge blocks
- Characters use the original drawings (no hats). Optional: redrawn hat sheets in assets/xmas/
  (built by tools/build_xmas_sheets.py) or assets/ui/santa_hats.png turn hats back on.
- assets/blocks/: four new Santa's Forge sets with 3 upgrade levels each: Candy Cane, Gingerbread,
  Ornament Glass and Gift Wrap (cut from the generated sheets by tools/build_block_sets.py).

### Campus events
- **Pop Quiz** - in weeks 2, 4, 7 and 12 a professor stops class with an ECE question (33 questions,
  each from the professor whose subject it is). Up/Down + A, or keys 1-4. Right: 250 x week points
  and a gold star. Wrong or too slow (20 s): one grey row on your next piece.
- **Circuit blocks** - some pieces carry a battery, resistor, capacitor or LED. Clear the line it is in
  to put it on the breadboard (top left). All four: CIRCUIT COMPLETE, the LED lights, 500 x week points.
- **Snow Day** - sometimes (from week 4) class is cancelled: gravity runs at half speed for 15 s, snow
  piles on the blocks and every line earns a snowball bonus.
- **Deokho & Junho** - four short story scenes: the first game, week 3, week 5 and after the midterm.
  Replay them from Records > Story.
- **Secret Santa cards** - Tetrises, right answers, circuits and snow days can drop a gift. Gifts are
  unwrapped after the game. 7 cards (Deokho and Junho are rare holographic cards); duplicates give
  3 forge materials. See the collection in Records > Cards.
- Prof. Bellows has a new sheet with the same proportions as the other professors
  (lined up with tools/replace_sheet.py).
- Event art lives in assets/events (prepared from the source art by tools/build_event_art.py).

### Smoother starts and harder classes
- Every game starts with a short 3-2-1-GO! countdown on the chalkboard; after a story scene or a
  pop quiz the screen fades back and a short READY? / GO! plays before the pieces move again.
- Class gets harder as the score climbs: 1,500 = pieces 15% faster, 4,000 = faster and no landing
  outline, 8,000 = a grey row rises every 30 s, 15,000 = top speed and a row every 20 s.

### Santa's Forge 2.0
- Tetris drops ingredients: coal (any line clear), iron (3+ lines), ice crystal (a Tetris),
  copper wire (a finished circuit), gold (a right quiz answer), peppermint (a snow day).
- Forging takes four stations: HEAT (pump the bellows, keep the needle in the gold zone),
  HAMMER (three timed strikes), QUENCH (dunk at the orange glow), WRAP (press the arrows shown).
  0-18 points: 7+ bronze, 11+ silver, 15+ gold. A gold star gives half the materials back.
  A failed craft costs half the materials and no ingredients.
- Costs: level 1 = 4 materials + 2 coal, level 2 = 8 + 2 coal + 2 iron, level 3 = 12 + 2 iron + 1 ice + 1 gold.
  Fully upgraded sets can be polished (6 materials + 1 coal) for a better star.
- Tabs (joystick up/down): Workshop, Orders (3 letters a day, extra rewards), Elves (Pip slows the
  heat loss, Bram widens the hammer zone, Tilly gives wrap time and a free mistake), Showcase.
- The workshop grows as you upgrade (4 and 10 levels in total).
- Art lives in assets/forge2 (cut from the source sheets by tools/build_forge_art.py).

### Polish pass
- One font family: labels and speech bubbles use UAC Snow Round, big text UAC Pixel
  (no more Comic Sans / Consolas fallbacks on Windows).
- Pacing: at most one pop quiz or story scene every 90 seconds of play; they queue up and
  never interrupt an exam. Big banners queue too, and the snow-day sign gets the stage alone.
- Game over: Secret Santa cards unwrap right next to the report card (no extra screen);
  initials are asked only for a top-10 score.
- Gold: a Tetris has a 1-in-4 chance to drop gold; the first daily forge order always pays gold.
- Pause > Main Menu asks "Quit this run?" first.
- Speed cap: score difficulty and exam speed together never go faster than about 62 ms a row.
- Every screen change uses the same short cross-fade; toasts slide in at the right during play.
- Records > Achievements has two roomy pages (up/down).
- The intro's last scene now holds the title and tagline for a few seconds before the menu.

### Final art and optimization
- Forge hammer station: new workshop wall and low anvil; Santa's hammer lands on the hot block.
- Graduation theme: its own hall, menu and campus pictures.
- Optimization (screens look the same, pixel for pixel, in the test renders):
  text, panels and layers that were redrawn every frame are now made once and reused
  (about 5-12x less drawing work per frame); backgrounds load the first time they are needed;
  images are recompressed losslessly; unused images and the old gift screen are removed.
- F3 shows a frame-rate counter (off by default).
- Fix: Secret Santa cards, story progress and quiz/circuit/snow-day stats are now kept
  after restarting the game (they were saved but not read back).

### Versus keyboard
| | Move | Soft drop | Rotate | Hard drop | Hold |
|---|---|---|---|---|---|
| Player 1 | A / D | S | W | F | G |
| Player 2 | Left / Right | Down | Up | Space | Enter or Right Shift |

P / Esc pauses the match.

### Two joysticks
Either plug in two boards:

    python UAC_ECE_Tetris_Premium.py --arduino COM15 --arduino2 COM16

(START_ARDUINO.bat asks for the second port; press Enter to skip it), or let one board
send both joysticks on one line:

    X: 512 | Y: 512 | Buttons: 0000000 | X2: 512 | Y2: 512 | Buttons2: 0000000

Saved data (leaderboard, stats, achievements, secrets, theme) lives in save_data.json.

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
