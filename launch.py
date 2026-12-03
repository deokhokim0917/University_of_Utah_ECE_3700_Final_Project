"""One launcher for every game. Run `python launch.py --help`.

`python launch.py menu` opens the arcade main screen (choose TETRIS or STREET FIGHT).
Every game runs in its own process, so one game's pygame window, audio and COM port are fully
released before the next one starts.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TETRIS_SCRIPT = ROOT / 'tetris_premium' / 'UAC_ECE_Tetris_Premium.py'
TETRIS_RUNNER = ROOT / 'run_tetris_premium.py'          # runs TETRIS_SCRIPT unchanged + main-menu hooks
# name -> how to start it: ('module', 'pkg.mod') runs `python -m`, ('script', path) runs the file.
GAMES = {'tetris': ('script', TETRIS_RUNNER),           # partner's UAC ECE TETRIS (2026-11-28)
         'tetris-classic': ('module', 'tetris.game'),     # the older NEON STACK Tetris
         'fighter': ('module', 'game1.main'),
         'pocket': ('module', 'game2.main')}
FIGHTERS = ('fighter', 'pocket')
TETRISES = ('tetris', 'tetris-classic')


def game_env():
    """The project root goes first on PYTHONPATH, so a script-run game can import `common`."""
    env = dict(os.environ)
    parts = [str(ROOT)] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep) if p]
    env['PYTHONPATH'] = os.pathsep.join(parts)
    return env


def build_command(game, port=None, mode='keyboard', p2_port=None, p2_protocol='partner', mute=False,
                  fullscreen=False, python=None):
    """The exact command line that starts `game` with the given options."""
    kind, target = GAMES[game]
    cmd = [python or sys.executable] + (['-m', target] if kind == 'module' else [str(target)])
    if game in TETRISES:
        if port:
            cmd += ['--port', port]
        if mute and game == 'tetris':
            cmd += ['--mute']
        if fullscreen and game == 'tetris':
            cmd += ['--fullscreen']                   # handled by run_tetris_premium.py
        return cmd
    if port:
        cmd += ['--mode', 'fpga', '--port', port]
    if p2_port and game == 'fighter':
        cmd += ['--p2-port', p2_port, '--p2-protocol', p2_protocol]
    if mute and game == 'fighter':
        cmd += ['--mute']
    if fullscreen and game == 'fighter':
        cmd += ['--fullscreen']
    return cmd


def run_game(game, **options):
    """Start the game, wait for it to close, return its exit code."""
    return subprocess.call(build_command(game, **options), cwd=str(ROOT), env=game_env())


def main():
    parser = argparse.ArgumentParser(description='Utah Arcade - main menu / Tetris / Street Fight')
    parser.add_argument('game', choices=['menu', *GAMES], nargs='?', default='menu',
                        help='menu (default) opens the arcade main screen')
    parser.add_argument('--port', help='3.3V USB-UART COM port, e.g. COM5')
    parser.add_argument('--mode', choices=['keyboard', 'fpga'], default='keyboard',
                        help='For fighting games: use --mode fpga with --port')
    parser.add_argument('--p2-port', help='Player 2 Arduino USB serial port (Street Fight only)')
    parser.add_argument('--p2-protocol', choices=['partner', 'arcade'], default='partner', help='Player 2 Arduino sketch format')
    parser.add_argument('--mute', action='store_true', help='Start with sound off')
    parser.add_argument('--fullscreen', action='store_true', help='Menu and games fill the screen (presentations)')
    args = parser.parse_args()
    if args.p2_port and args.game not in ('fighter', 'menu'):
        parser.error('--p2-port is only supported for fighter')
    if args.p2_port and args.port and args.p2_port.lower() == args.port.lower():
        parser.error('Player 1 and Player 2 need separate COM ports')
    if args.mode == 'fpga' and not args.port:
        parser.error('--mode fpga requires --port COMx')
    options = dict(port=args.port, mode=args.mode, p2_port=args.p2_port, p2_protocol=args.p2_protocol,
                   mute=args.mute, fullscreen=args.fullscreen)
    if args.game == 'menu':
        from arcade_menu import run_menu
        return run_menu(options)
    return run_game(args.game, **options)


if __name__ == '__main__':
    raise SystemExit(main())
