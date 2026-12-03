# Switching from the older two-player ZIP to player versus computer

The updated complete ZIP keeps the filename `Utah_Arcade_Complete.zip` but is
a newer version. Download it again; an older copy already saved on your PC
does not change automatically. Both game editions now use the computer.

1. Close the running game and PowerShell window.
2. Download the updated ZIP and use Windows **Extract All** to put it in a new
   folder such as `C:\School\2026 Fall\ECE3700\FinalProject\CPU_Version`.
   Keep your old folder until the new game runs. Do not merge the extraction
   into an older project folder.
3. Open the extracted **inner** `Utah_Arcade_Complete` folder that contains
   `requirements.txt`, `game1`, `game2` and `common`. Many ZIP extractors make
   two nested folders with the same name. Click the File Explorer address bar,
   type `powershell` and press Enter.
4. Check that `dir requirements.txt` displays the file. Then run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m game1.main
```

Use `-m game2.main` on the final line for the simpler game. For future starts,
only the final command is needed from that inner folder. Press Enter in the
game window to start; use A/D to move, W to jump, F/G to punch/kick, H or S to
block. The right-side Summit character is controlled by the computer.

The only files changed for the computer opponent are Python code, tests and
documentation. If you already compiled and programmed the **new Quartus
project from the prior complete arcade ZIP**, it uses the same FPGA bitstream
and UART protocol. A newly compiled image is not needed for this CPU update.
If you still have your original older **15-module board-only Verilog project**
on the DE10-Lite, it never had this game's two-way UART protocol; follow
`04_wiring.md` to compile/program the arcade FPGA project before FPGA mode.

You need **one physical P1 joystick** and at least two P1 action buttons for
FPGA play. The P2 wires in the optional pin map do not need connecting. The
computer opponent runs on the Windows computer; Python reports confirmed hits
to the FPGA, which owns both health values, the countdown and the scores.

For FPGA play, use the same updated game from the inner folder, replacing COM5
with the adapter's actual port:

```powershell
.\.venv\Scripts\python.exe -m game1.main --mode fpga --port COM5
```

Use keyboard mode first. FPGA mode still requires a correctly wired 3.3 V UART
adapter, a compatible compiled FPGA project, and the physical START button.
