@echo off
cd /d "%~dp0"
set "PY=py -3.12"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo.
echo 1. Tetris
 echo 2. Street Fight (Utah Arcade Fighter)
 echo 3. Street Fight (Pocket Fighter)
set /p choice="Choose game (1/2/3): "
if "%choice%"=="1" %PY% launch.py tetris
if "%choice%"=="2" %PY% launch.py fighter
if "%choice%"=="3" %PY% launch.py pocket
pause
