# Junho (V2)

Junho is a playable character (roster id `junho`), seventh in the roster after Deokho Kim.
- **Name:** exactly **Junho**. No nickname, title or subtitle.
- **Look (V2):** natural black hair and **no hat**, black short-sleeved T-shirt, gray joggers, white sneakers, and a large translucent water bottle.

The art comes unchanged from the supplied `Junho_V2_Complete_Assets.zip` (in `assets/junho/`); no image was generated. Full details: `JUNHO_V2_CHANGELOG.md` in the project root.

| File | Role |
|---|---|
| `junho.py` | Gameplay: combo, mobile Hydro Cyclone, Hydro Prison (state machine, capture, hold, release); all balance constants |
| `junho_pack_visuals.py` | Rendering from the pack; layered giant bottle; `TrappedOpponent` (draws any captured fighter inside the bottle) |
| `renderer.py` | Generic `claims_fighter` / `draw_claimed` hook used by the prison (other characters are unaffected) |
| `tests/test_junho.py`, `tests/test_task16.py` | 44 + 27 tests |

**Controls (unchanged mapping):**

| Input | Move |
|---|---|
| PUNCH (or KICK) | Combo |
| DOWN / BLOCK | Hydro Guard |
| BLOCK + PUNCH (keyboard J) | Hydro Cyclone |
| BLOCK + KICK (keyboard K) | Hydro Prison (full gauge) |
| LEFT / RIGHT during the Cyclone | Move while spinning |

## Moves

| Move | What it does |
|---|---|
| Bottle combo | Horizontal swing (6) → overhead head smash (8) → rising uppercut (10, **launches** the opponent upward; they fall and get up naturally). Each next swing needs a hit and a press within 0.5 s. Small trails and sparks only. |
| Hydro Guard | Blocks on the first held step. He raises an **enlarged** bottle in a fixed hold; on impact it compresses and sloshes; on release it shrinks back. |
| Hydro Cyclone | 5 s cooldown. Junho spins and **moves with LEFT / RIGHT at 70 % speed**. Five 2-damage contacts plus an 8-damage knockback final strike (16 total). |
| Hydro Prison | Cut-in, then one two-handed **ground slam**. A Bellows-speaker-sized **giant bottle** grows **in front of** him (118–185 px). One capture check: an opponent up to about 249 px ahead is trapped. Water fills, they struggle and take 6 ticks, then are released (32 total). Otherwise the bottle stays **empty** (no damage). |

All damage figures are on the 200-HP ledger; the HUD shows half. Junho has no separate Special Ability: his special input is the ultimate, as for every character.
