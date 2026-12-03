"""Quick static checks; NOT a substitute for Quartus compilation or hardware tests."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
RTL = ROOT / 'fpga' / 'rtl'
QSF = (ROOT / 'fpga' / 'quartus' / 'utah_arcade.qsf').read_text()
TOP = (RTL / 'arcade_top.v').read_text()
SYSTEM = (RTL / 'arcade_system.v').read_text()

modules = {}
for path in sorted(RTL.glob('*.v')):
    assert f'../rtl/{path.name}' in QSF, f'QSF missing {path.name}'
    for module in re.findall(r'\bmodule\s+([a-zA-Z_]\w*)', path.read_text()):
        assert module not in modules, f'Duplicate module: {module}'
        modules[module] = path.name

pins = {}
for pin, port in re.findall(r'set_location_assignment\s+(PIN_\w+)\s+-to\s+\{([^}]+)\}', QSF):
    assert pin not in pins, f'Duplicate FPGA pin: {pin} ({port} vs {pins[pin]})'
    pins[pin] = port

assert len(modules) == 15
assert len(pins) == 83
assert 'SW[9]' in TOP
assert 'tetris_stopwatch' in SYSTEM
assert 'mode_tetris' in SYSTEM
assert 'game_p1' in SYSTEM
assert (ROOT / 'tetris' / 'game.py').exists()
assert (ROOT / 'common' / 'tetris_serial.py').exists()
assert (ROOT / 'fpga' / 'quartus' / 'utah_arcade.qpf').exists()
print(f'PASS: {len(modules)} unique RTL modules in QSF; {len(pins)} distinct pin assignments; unified game sources present')
print('NOTE: This checks file structure only — it does NOT compile HDL or test the DE10-Lite.')
