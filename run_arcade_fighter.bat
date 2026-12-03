@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py fighter %*
) else (
    py -3.12 launch.py fighter %*
)
