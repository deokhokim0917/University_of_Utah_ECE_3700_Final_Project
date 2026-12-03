# Deokho Kim — BLACK DRAGON COMMANDO

Deokho Kim is a **new** playable character (roster id `deokho_kim`). He sits sixth in the roster, after the five
professors, and replaces nobody. All artwork comes from the supplied `Deokho_Image_Assets.zip`, copied
unchanged into `game1/assets/deokho/`. No image was generated.

| File | Role |
|---|---|
| `game1/deokho.py` | Gameplay: the combo chain, entrance timing, ability specs (legacy EMP / Black Dragon classes kept) |
| `game1/deokho_commands.py` | ATTENTION! and WRONG ANSWER! gameplay (command hold, guard snapshot, answer, stamp) |
| `game1/deokho_command_visuals.py` | Command frames, push-ups, bubbles, stamp; extends the unchanged `deokho_visuals.py` |
| `game1/assets/deokho_commands/` | New images (Deokho poses, wave, stamp, per-opponent push-ups) and their manifest |
| `game1/deokho_visuals.py` | Rendering from the supplied sheets: entrance, shield, EMP, dragon, cut-in theme `dragon` |
| `game1/tests/test_deokho.py` | Entrance, combo, shield, compatibility and visual tests |
| `game1/tests/test_deokho_commands.py` | ATTENTION! / WRONG ANSWER! tests (all opponents, all branches, rendering) |

The controls are unchanged. The existing PUNCH and KICK inputs drive the combo, and the existing SKILL and
SPECIAL actions drive ATTENTION! and WRONG ANSWER!. On the FPGA board those are BLOCK+PUNCH and BLOCK+KICK. No
UART, Verilog, Arduino, pin or button-mapping code was touched.

## Airborne insertion (round start)
- **When it plays:** during each round's existing **COUNTDOWN**, the board's or keyboard authority's own
  3-second count. The simulation never runs during the countdown, so neither player can move or attack.
  FIGHT, the round timer and HP are never delayed or changed.
- **Length:** the entrance takes 2.5 s, so it finishes before the countdown does. It replays only when a new
  round actually starts (a new `round_id` creates a fresh arena). It never plays in Training.
- **Timeline:**
  - 0–1.3 s: descent under the canopy (ability frames 0, 1, 2; canopy 0/1 sway, then 2 flare).
  - 1.3 s: landing crouch (frame 3), landing dust and the `landing` sound. The title *DEOKHO KIM / BLACK
    DRAGON COMMANDO* appears from 1.3 to 2.45 s.
  - 1.55 s: harness detach (frame 4); the canopy collapses behind him (3 → 4).
  - 1.85 s onward: ready stance (frame 5); the folded canopy (5) fades out by 2.4 s.
- **Physical position:** his real position stays at his start point the whole time. Only the drawing is
  lifted into the air.

## Special Forces combat (basic attacks)
- **Chain:** PUNCH starts a **jab**, KICK starts a **roundhouse**. After a link connects (hit or block), the
  next PUNCH or KICK cancels into the next link: jab → straight → roundhouse → elbow (body frames 12–23).
  You can also press within 0.12 s after the link ends.
- **Misses:** a whiff never chains.
- **Facing:** he does not turn toward the opponent mid-string.

| Link | Startup / active / recovery (s) | Reach | Damage (chip) | Push |
|---|---|---|---|---|
| jab | .09 / .07 / .19 | 72 | 6 (2) | 40 |
| straight | .06 / .08 / .19 | 78 | 7 (2) | 60 |
| roundhouse | .15 / .09 / .22 | 98 | 10 (2) | 90 |
| elbow | .07 / .08 / .28 | 76 | 9 (2) | **320** (final knockback) |

All four links are faster than the shared punch (startup .09) and shorter than the shared kick (reach 110).
They use the normal HIT reaction, so they cause no knockdowns. The full chain does 32 damage out of 200 HP.

## Tactical shield (defense)
- **Mechanics:** these are the existing guard mechanics, unchanged.
- **Shield art:** while blocking, a shield is drawn over the guard frames (body 9, 10, 11) at the wrist:
  - frame 0 when standing, 1 when crouching;
  - frame 2 on impact, with a recoil plus metal sparks (`combat_fx` 4–7);
  - frame 3 for 0.12 s after he lowers it.
- **Emblem:** the shield is never mirrored, so the Black Dragon emblem always reads correctly.

## ATTENTION! (skill) — replaces the EMP grenade
- **Input:** the existing SKILL action (keyboard J, FPGA BLOCK+PUNCH chord). Cooldown 9 s (2026-12-02); the hit gives no gauge.
- **Defence check — once:** the opponent's guard is read from the arena's snapshot taken *before* either
  fighter updates in the step the skill is accepted (`AbilityArena.guard_snapshot`), so the result never
  depends on which player slot Deokho is in. It is never checked again.
- **Already defending:** whistle preparation → raise → blow + sound waves, "RESISTED!" over the opponent,
  then he lowers the whistle (0.78 s total). Zero damage, no movement, no kick, cooldown applies.
- **Not defending (confirmed):** the opponent is held (cannot walk, run, jump, guard, attack or cast; an
  unprotected cast is cancelled; a knocked-down opponent is snapped upright, an airborne one is frozen in
  the air). Deokho crouches, takes off (0.12 s), flies to the held opponent (0.30–0.90 s, any distance,
  both arena edges) and the flying kick connects once: **16 damage, knockdown**. He lands (0.22 s) and
  returns to his fighting stance (0.28 s). The flight ends on the opponent, so it cannot miss.
- **Protected opponents:** an opponent inside its own protected ultimate cannot be commanded: whistle only.
- **Frames:** body 0 → `deokho_whistle_raise` → `deokho_attention_whistle` → body 8 → `deokho_kick_tuck`
  → `deokho_kick_extended` → body 7 → body 8 → body 0-2. Waves: `deokho_attention_soundwave` (code-moved).

## WRONG ANSWER! (ultimate, full gauge) — replaces Black Dragon
1. **Cut-in (0.85 s, world paused):** the shared portrait cut-in with the original portrait, title
   "WRONG ANSWER!", theme `drill`.
2. **Question (0.65 s):** Deokho points (ability frame 14) and shouts "ARE YOU TIRED?". The opponent is
   held, startled (its own hit frame). A YES/NO bubble appears above the opponent's head and follows it.
3. **Answer (exactly 3.0 s of simulation time):** only the DEFENDER's controls count — joystick/keys LEFT =
   YES, RIGHT = NO (highlighted), PUNCH confirms. A highlight alone is not an answer. No confirmation
   within 3.0 s = NO RESPONSE. A countdown bar and seconds are shown. The CPU answers through the same
   controls (YES, NO or timeout).
4. **Branch (2.80 s, identical for all three):**
   - YES → "WEAK!" — the opponent cowers (own hit frame) with sweat drops and blush.
   - NO → "THEN DO 100 PUSH-UPS!" — after a 0.25 s reaction the opponent drops down and does three
     real push-ups with its own push-up frames (`assets/deokho_commands/pushups/<fighter>/`), ending at
     the bottom position. Push-ups deal no damage.
   - NO RESPONSE → "ANSWER ME!" — the opponent hesitates upright with "?" marks.
5. **Judgment (0.24 s):** Deokho's judgment gesture (`deokho_judgment`), the arena darkens.
6. **Stamp (0.30 s):** the red WRONG ANSWER! stamp falls onto the opponent (unmirrored text), squashes on
   impact: **28 damage once, knockdown** (balance 2026-12-02: 16 → 28), hit-stop, shake, flash, shockwave, debris. Same for every branch.
7. **Recovery (0.70 s):** the stamp fades, Deokho holds the judgment then finishing pose (ability 15) and
   is vulnerable from 0.3 s after the impact. The opponent's normal knockdown/get-up plays.

## Never stuck
The hold lives in `ProfessorFighter.command_hold`; it re-validates every step and is released by the
finishing strike, the end/cancel of Deokho's cast, KO and round reset (`clear_round_effects`). Both
commands are removed with the cast (`requires_cast_id`). Training Mode: the straw dummy never answers, so
WRONG ANSWER ends in the timeout branch and the stamp.

## Legacy
`EMPGrenade`, `BlackDragon` and their sheets stay in the code/assets (imports, art), but no input starts
them any more. Their tests were retired from `test_deokho.py`; see `tests/test_deokho_commands.py`.
