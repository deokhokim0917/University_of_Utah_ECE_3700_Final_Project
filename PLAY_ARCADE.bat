@echo off
rem UTAH ARCADE main menu: choose TETRIS or STREET FIGHT.
rem Optional: PLAY_ARCADE.bat --port COM5   (FPGA board; passed to the chosen game)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py menu %*
) else (
    py -3.12 launch.py menu %*
)
if errorlevel 1 pause
