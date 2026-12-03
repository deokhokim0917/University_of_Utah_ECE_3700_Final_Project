# Image prompts — STREET FIGHTER (ECE SHOWDOWN)

Written 2026-11-30. Each section lists:
- the file name to send back,
- which existing images to attach as references,
- the required size,
- the prompt (English works best for image models).

Game resolution is 1280×720. Characters must keep the faces, clothes and pixel-art look of the attached references.

Reference images live in `game1/assets/`:

| Character | Reference image |
|---|---|
| Bhutta | `portraits/select/professor_bhutta.png` |
| Benoit | `portraits/select/professor_benoit.png` |
| Habtamu | `habtamu/habtamu_portrait.png` |
| Bellows | `bellows/bellows_portrait.png` |
| Fatemeh | `fatemeh/fatemeh_portrait.png` |
| Deokho | `deokho/deokho_portrait.png` |
| Junho | `../assets/junho_selection/frame_000.png` |

---

## 1. Deokho portrait without the earbud (most important)
- **Send back as:** `deokho_portrait_fixed.png` (1254×1254, transparent background)
- **Attach:** `game1/assets/deokho/deokho_portrait.png`

```
Edit the attached image only. Remove the small white wireless earbud from his left ear and paint
natural skin and ear in its place, matching the surrounding pixel-art shading. Keep everything else
pixel-identical: face, curly black hair, black glasses, camouflage military uniform, tactical vest,
pose, colors, outline style, framing and the transparent background. Output 1254x1254 PNG with
transparency. Do not add any headphones, earbuds or accessories.
```

## 2. "ECE SHOWDOWN" game logo
- **Send back as:** `ece_showdown_logo.png` (about 1600×600, transparent background)
- **Attach:** nothing required (optionally the Deokho and Benoit portraits for colour mood)

```
Original fighting-game title logo that reads exactly "ECE SHOWDOWN" in two stacked words, ECE smaller
on top, SHOWDOWN large below. Heavy italic slanted metallic letters with a chrome face, thick dark
outline, crimson red and electric cyan rim light, a small lightning bolt and circuit-trace details
cut into the letters, subtle spark particles. Original design, not resembling any existing game's
logo. Centered, clean edges, transparent background PNG, about 1600x600, no other text.
```

## 3. Fighter title screen background (main menu with VERSUS / TRAINING / 2 PLAYERS)
- **Send back as:** `showdown_title_bg.png` (1920×1080)
- **Attach:** `game1/assets/school_stages/pixel/ece_department.png` (style and place reference)

```
Wide 16:9 background for a fighting game title screen, 1920x1080. A university engineering
department hallway at night, dramatic and moody: dark navy and deep crimson lighting, a red
illuminated block-letter U sign glowing on the wall, office doors, light haze and dust in the air,
faint glowing circuit-board lines running across the floor and walls, a few drifting sparks.
Detailed pixel-art style matching the attached reference. Keep the whole image fairly dark and
low-contrast so white menu text on the left and character cards on the right stay readable; no
bright objects in the left third. No people, no characters, no text, no UI, no watermark.
```

## 4. VS screen background (shown before each fight)
- **Send back as:** `vs_background.png` (1920×1080)
- **Attach:** nothing required

```
Fighting-game "versus" splash background, 1920x1080, no characters and no text. The screen is split
by a jagged diagonal lightning seam from top-right to bottom-left: left half glowing crimson red
energy, right half glowing electric blue energy, with radial speed lines bursting from the center,
crackling electricity along the seam, floating embers and small circuit-trace patterns in the
energy. Leave the large left and right areas fairly clean for character portraits and the center
clear for a big "VS" emblem added later. High-impact arcade style, rich but not noisy, no
watermark.
```

## 5. Round announcement text set (8 images, same style)
- **Send back as:**
  - `announce_round1.png`
  - `announce_round2.png`
  - `announce_final_round.png`
  - `announce_fight.png`
  - `announce_ko.png`
  - `announce_you_win.png`
  - `announce_you_lose.png`
  - `announce_draw.png`
- **Format:** each about 1600×500, transparent background.
- **How to run it:** generate one at a time and swap only the quoted words. After the first image, attach it so the rest match.

```
Arcade fighting-game announcement text that reads exactly "FIGHT!" (one line), as a transparent PNG
about 1600x500. Huge bold italic letters with a bright gold-to-orange gradient face, thick black
outline, inner white highlight, a short red speed-streak trail behind the letters and a few bright
sparks. Original lettering, not copying any existing game's font or logo. Centered, crisp edges,
transparent background, no other text or objects.
```

Words to use, one per image:
- `ROUND 1`
- `ROUND 2`
- `FINAL ROUND`
- `FIGHT!`
- `K.O.`
- `YOU WIN`
- `YOU LOSE`
- `DRAW`

For `K.O.` add: "red-to-crimson face instead of gold, with a cracked impact shockwave behind it".

## 6. STREET FIGHTER card for the arcade main menu
- **Send back as:** `fighter_card.png` (1320×800)
- **Attach:** all 7 character reference images listed at the top (Deokho from section 1 once it is fixed)

```
Key art for a fighting-game menu card, 1320x800, detailed pixel-art style. The seven attached
characters stand together as rival fighters in a university ECE classroom with a big whiteboard,
in dynamic fighting stances facing the viewer: the camouflage-uniform student with glasses in
front center leaning into a punch, the student in a black t-shirt beside him, and the five
professors behind them in a V formation. Keep every face, hairstyle, glasses, outfit and color
exactly as in the attached references; do not invent new characters or accessories; no earbuds.
Dramatic red and blue rim lighting, sparks and slight motion lines. Leave the bottom 25% darker
and simple, because a title band is drawn over it. No text, no logos, no watermark.
```

## 7. (Optional) A fourth stage
- **Send back as:** `rooftop.png` (1672×941, the same size as the existing stages)
- **Attach:**
  - `game1/assets/school_stages/pixel/classroom.png` (style)
  - `game1/assets/wasatch_twilight.png` (mountains)

```
Pixel-art fighting-game stage background, 1672x941, matching the attached classroom stage exactly in
pixel density, palette softness and level straight-on camera. Location: the flat rooftop of a
university engineering building at sunset, the snowy Wasatch mountains and a city skyline in the
distance, HVAC units, an antenna mast and a low parapet wall in the middle distance. Continuous
clear flat concrete floor across the full width in the bottom 32% (fighters stand at 80% of the
image height), nothing tall in the foreground. Extend the sides naturally for horizontal camera
panning. No people, no characters, no text, no UI, no watermark.
```

---

## Where each image will go
| Image | Used for |
|---|---|
| 1 | Replaces the portrait on character select, VS, HUD and the WRONG ANSWER cut-in. The original is kept as a backup. |
| 2 | Fighter title screen (instead of the plain "ECE SHOWDOWN" text) |
| 3 | Fighter title / character-select background |
| 4 | VS intro screen |
| 5 | Round start, FIGHT!, K.O. and result moments (replacing plain text) |
| 6 | Arcade main menu STREET FIGHTER card (replaces the screenshot card) |
| 7 | Added to the random stage rotation |

---

## Batch 2 (2026-12-01): the 11 images still missing

Images 1–5 of batch 1 are already in the game. The batch-2 prompt below asks for the 9 that were never saved, plus 2 new ones:
- `cpu_mystery.png` (CPU slot on the character select screen)
- `victory_bg.png` (end-of-match victory screen)

`astra_refs/REF01_deokho_portrait.png` is now the earbud-free version. After saving the images to `astra_refs/output/`, run `py -3.12 tools/install_showdown_art.py`. The exact prompt text is in the chat message of 2026-12-01.
