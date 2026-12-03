@echo off
cd /d "%~dp0"
set /p ARDUINO_PORT=Arduino port for player 1 (Enter for COM15): 
if "%ARDUINO_PORT%"=="" set ARDUINO_PORT=COM15
set /p ARDUINO_PORT2=Second joystick port for player 2 (Enter to skip): 
if "%ARDUINO_PORT2%"=="" (
  python UAC_ECE_Tetris_Premium.py --arduino "%ARDUINO_PORT%"
) else (
  python UAC_ECE_Tetris_Premium.py --arduino "%ARDUINO_PORT%" --arduino2 "%ARDUINO_PORT2%"
)
pause
