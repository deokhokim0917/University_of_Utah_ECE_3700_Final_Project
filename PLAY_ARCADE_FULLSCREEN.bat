@echo off
rem Presentation mode: UTAH ARCADE menu and both games in fullscreen.
rem Optional: PLAY_ARCADE_FULLSCREEN.bat --port COM5
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py menu --fullscreen %*
) else (
    py -3.12 launch.py menu --fullscreen %*
)
if errorlevel 1 pause
