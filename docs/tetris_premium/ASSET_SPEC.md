# Character art spec (for the AI image tool)

## Bhutta update

`prof_bhutta.png` now contains 51 poses from four motion sheets. Like Benoit, it uses explicit
frame rectangles, pivots, scales, anchors and animation durations in `layout.json`.
The 1536 × 1024 master and four 1024 × 1024 source sheets are in `art/bhutta/`.
See `README_BHUTTA.md` and `Bhutta_Preview.html` for the current character pass.

## Benoit update

`prof_benoit.png` now uses 42 packed source frames and 19 animation states.
Its `layout.json` entry supplies `rects`, per-frame `pivots` and `scales`, native-pixel
hand/head `anchors`, and animation objects with explicit `frames` and `durations_ms`.
The Sheet renderer accepts both this format and the original grid format below.
Do not apply the legacy fixed-cell dimensions to the new Benoit image.
See `README_BENOIT.md` and open `Benoit_Preview.html` to review the update.

## Original grid specification (other characters)

The game loads **one PNG per character**; every motion of that character is a row/segment in the same PNG.
Props (bike, speaker, laptop desk, whiteboard, circuit bench, microphone etc.) are drawn by the game as
separate layers, so the character art should NOT contain them (a pen or a coffee cup in a hand is fine).

## Format
- Transparent background, front-facing, same character size and the same foot line in every frame.
- Grid of equal cells, 10 columns, filled left to right, top to bottom. Suggested cell: 352 x 384 px
  (the game scales it; the placeholder art is 176 x 192). Keep ~10 px empty margin around the figure.
- Feet stand on the same y line in every cell; the figure is centred horizontally.
- Same pixel style, outline and lighting in every frame of every character.
- File names: prof_bellows.png, prof_benoit.png, prof_bhutta.png, prof_fatemeh.png, prof_habtamu.png,
  me.png (Deokho), junho.png, students.png (6 crowd students, same motions each).

## Professor motions (in this order; frames per motion)
idle 4, talk 4, point 2, hold 2, pass 3, catch 3, throw 6, cheer 4, clap 2, worried 2, panic 2, facepalm 1,
sad 2, coffee 2, wave 2, walk 4, shrug 1, think 1, **plus one personal "work" motion (4 frames)**:

| Professor | Work motion | What it looks like |
|---|---|---|
| Benoit  | tune   | electromagnetics: reaching up with one arm to adjust a dish antenna, looking up (antennas and analyser are drawn by the game) |
| Bellows | listen | big over-ear headphones, eyes closed, one hand on an ear cup, head swaying to music |
| Bhutta  | type   | typing fast on a laptop (hands low in front, eyes on the screen, hands alternate) |
| Habtamu | write  | right arm up writing on a whiteboard, left hand on hip, glancing at the board |
| Fatemeh | probe  | holding a multimeter probe over a circuit, other hand open, leaning in slightly |

Details: `throw` = wind-up, wind-up, release (arm high), follow-through x2, recover. `pass`/`catch` = both arms out, hands open (a block is drawn by the game).

## Deokho / Junho motions (cheering section, shown from the waist up behind a desk)
idle 4, talk 2, clap 4, cheer 2, flex 2, point 2, panic 2, sip 2, sleep 2, startle 1, facepalm 1, wave 2, fist 1,
highfive 2, highfive_l 2, raise 2, card 2, phone 2, selfie 2, laugh 2, shrug 1, smug 1, argue 2, lean 1.
Deokho: glasses, slightly buff, hyper cheerleader. Junho: calm, no glasses, centre-parted hair. No military or gym items.

## Crowd students
6 different students, each with: idle 2, cheer 2, clap 2, sleep 1, phone 1.

## After you have the PNGs
The game also needs `assets/layout.json` (which cells belong to which motion, plus the hand and head position in every
cell, used for the held blocks, score cards and phones). Send me the PNGs and I will fit that file.
