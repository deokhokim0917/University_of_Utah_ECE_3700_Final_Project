# UAC Tetris: Santa's Forge

A Christmas-themed Tetris set on campus. Five ECE professors throw the pieces, and
Deokho and Junho react to your grade at the end of each run.

## Run

```powershell
python launch.py tetris                  # from the repository root (keyboard)
python launch.py menu --port COM5        # through the arcade menu with the FPGA
```

Or double-click `START_UAC_TETRIS.bat`. Use `START_ARDUINO.bat` for an Arduino joystick
(`--arduino COM15`, plus `--arduino2 COM16` for a second player).

Music is not included. Put your own MP3/OGG/WAV files in `music/` (see `music/ADD_SONGS_HERE.txt`).

## Features

- **Modes:** Play Tetris, Daily Challenge (same pieces for everyone each day), 2-Player Versus,
  and Santa's Forge.
- **Semester:** each level is a week. Week 10 is the midterm and week 15 the final: survive
  30 seconds at higher speed for a bonus.
- **Professor powers:** every 8 cleared lines, the current professor uses a power:
  Benoit *Antenna Beam*, Bellows *Shockwave*, Bhutta *Interrupt*, Habtamu *Prediction*,
  Fatemeh *Amplifier*.
- **Campus events:** pop quizzes with ECE questions, circuit blocks (battery, resistor, capacitor,
  LED) to complete on a breadboard, snow days, short story scenes, and Secret Santa cards.
- **Santa's Forge:** line clears earn materials and ingredients. Craft upgraded block skins in
  four timed stations (heat, hammer, quench, wrap). Skins are cosmetic and never change the score.
- **Records:** top-10 leaderboard with initials, 18 achievements, 10 secrets and stats.
- **Themes:** Christmas or Graduation.

## Controls

| | Move | Soft drop | Rotate | Hard drop | Hold | Pause |
|---|---|---|---|---|---|---|
| Keyboard | Left / Right | Down | Up or X | Space | Shift | P / Esc |
| Versus P1 | A / D | S | W | F | G | P / Esc |
| Versus P2 | Left / Right | Down | Up | Space | Enter | P / Esc |
| Joystick | Stick | Down | Up or A | B | C | D |

Other keys: `M` sound, `N` next song, `R` restart, `F11` fullscreen, `F3` frame-rate counter.

## Files

| Path | Contents |
|---|---|
| `UAC_ECE_Tetris_Premium.py` | Game rules and main loop |
| `arcade_frontend.py` | Menus, records, versus, results |
| `arcade_extras.py`, `campus_events.py` | Achievements, secrets, powers, quizzes, events |
| `forge_game.py`, `forge_screen.py`, `forge_visuals.py` | Santa's Forge |
| `christmas_theme.py`, `winter_effects.py`, `polish_effects.py` | Theme and effects |
| `arduino_controller.py`, `music_player.py`, `render_cache.py` | Input, music, drawing cache |
| `assets/` | Art, sound effects, fonts |
| `tools/` | Scripts that build the sprite sheets, fonts and sounds |
| `tests/` | Forge rule tests (`python -m unittest discover -s tests -v`) |

Your save data (`save_data.json`) is created on first run and is not tracked by git.
