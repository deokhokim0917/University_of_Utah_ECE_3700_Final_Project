# Character selection

The roster now contains only **PROFESSOR BHUTTA** and **Prof Benoit**, both fully playable as the player or CPU. Crimson and Summit have been removed from this game's roster and renderer. Mirror matches are disabled by default in `roster.py`, so the other professor becomes the CPU opponent.

Use arrows/WASD to move, Enter/F/Space to confirm, and Esc/G/Backspace to go back. FPGA menus use joystick, Punch to confirm and Kick to go back. The existing menu layout and VS presentation are retained, with final pixel-art portraits for both professors.

The flow is selection → CPU reveal → VS → fight. VS lasts 2.5 seconds and may be skipped after 0.8 seconds after releasing confirm. Release all held controls, including J/K, before combat input is accepted.

At results, Enter/F continues or rematches; Esc/G returns to selection. In FPGA mode, board START/KEY1 starts the actual round. Keyboard R returns to selection. Back on selection opens a cancellable exit prompt.

See `PROF_BHUTTA_README.md` for installation, the current file list, controls, clone rules, hit reactions and testing. `assets/bhutta/ASSET_GUIDE.md` explains the sprite map. `PROF_BENOIT_README.md` describes Benoit's retained bicycle and orbital abilities.
