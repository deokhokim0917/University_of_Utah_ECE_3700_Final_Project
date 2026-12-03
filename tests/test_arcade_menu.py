"""UTAH ARCADE main menu and the shared launcher (launch.py / arcade_menu.py)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg
import launch
import arcade_menu
import arcade_return
import run_tetris_premium
from common.protocol import Snapshot, TETRIS

ROOT = Path(__file__).resolve().parents[1]


class FakeBoard:
    """A serial port the test fills with FPGA status frames."""

    def __init__(self):
        self.rx = bytearray()
        self.written = bytearray()
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.rx)

    def read(self, n):
        data = bytes(self.rx[:n])
        del self.rx[:n]
        return data

    def write(self, data):
        self.written.extend(data)
        return len(data)

    def close(self):
        self.closed = True

    def status(self, session, mask=0, back=False):
        self.rx.extend(Snapshot(session=session, state=TETRIS, seconds=0, hp1=0, mask1=mask,
                                linked=True, back=back).encode())


class BackHoldTests(unittest.TestCase):
    def test_hold_one_second(self):
        hold = arcade_return.BackHold()
        self.assertFalse(hold.update(True, 10.0))
        self.assertFalse(hold.update(True, 10.5))
        self.assertAlmostEqual(hold.progress, .5)
        self.assertTrue(hold.update(True, 11.0))

    def test_short_press_does_not_return(self):
        hold = arcade_return.BackHold()
        hold.update(True, 0.0); hold.update(True, .6)
        self.assertFalse(hold.update(False, .7))                   # released: starts over
        self.assertFalse(hold.update(True, .8))
        self.assertFalse(hold.update(True, 1.7))
        self.assertTrue(hold.update(True, 1.8))

    def test_only_active_when_started_from_menu(self):
        saved = os.environ.pop(arcade_return.ENV, None)
        try:
            self.assertFalse(arcade_return.enabled())
            os.environ[arcade_return.ENV] = '1'
            self.assertTrue(arcade_return.enabled())
        finally:
            os.environ.pop(arcade_return.ENV, None)
            if saved is not None:
                os.environ[arcade_return.ENV] = saved


class BoardInputTests(unittest.TestCase):
    def test_joystick_and_punch_drive_the_menu(self):
        port = FakeBoard()
        board, error = arcade_menu.open_board('COM5', lambda: port)
        self.assertEqual(error, '')
        board.poll(0)                                              # sends HELLO (Tetris-mode handshake)
        self.assertTrue(port.written)
        session = board.link.session
        port.status(session, mask=0); self.assertEqual(board.poll(10), [])          # baseline
        self.assertTrue(board.connected)
        port.status(session, mask=1 << 3); self.assertEqual(board.poll(20), [pg.K_RIGHT])
        port.status(session, mask=1 << 3); self.assertEqual(board.poll(30), [])      # held: no repeat
        port.status(session, mask=0); board.poll(40)
        port.status(session, mask=1 << 2); self.assertEqual(board.poll(50), [pg.K_LEFT])
        port.status(session, mask=1 << 4); self.assertEqual(board.poll(60), [pg.K_RETURN])
        board.close()
        self.assertTrue(port.closed)

    def test_held_button_at_connect_is_not_a_press(self):
        port = FakeBoard()
        board, _ = arcade_menu.open_board('COM5', lambda: port)
        board.poll(0)
        port.status(board.link.session, mask=1 << 4)
        self.assertEqual(board.poll(10), [])

    def test_missing_port_reports_error(self):
        def broken():
            raise OSError('could not open port')
        board, error = arcade_menu.open_board('COM99', broken)
        self.assertIsNone(board)
        self.assertIn('COM99', error)


class FakeApp:
    """The parts of the partner's ArcadeApp that run_tetris_premium touches."""

    def __init__(self, state='tetris', mode='tetris'):
        from types import SimpleNamespace as NS
        self.state, self.active_mode, self.now, self.idle_ms = state, mode, 0, 5000
        self.calls, self.link, self.stage, self.story, self.versus, self.countdown = [], '', None, None, None, None
        self.game = NS(run_id=1, over=False)
        self.edge = NS(feed=lambda *a: self.calls.append(('seed1',)))
        self.edge2 = NS(feed=lambda *a: self.calls.append(('seed2',)))

    def controller_input(self, x, y, buttons, now):
        self.calls.append(('p1', x, y, buttons))

    def controller_input2(self, x, y, buttons, now):
        self.calls.append(('p2', x, y, buttons))

    def __getattr__(self, name):
        if name in ('save', 'start_tetris', 'start_versus', 'action', 'pause'):
            return lambda *a: self.calls.append((name, *a))
        raise AttributeError(name)


class TetrisRunnerTests(unittest.TestCase):
    class Manager:
        connected, back_previous = True, False

    def tearDown(self):
        run_tetris_premium.BoardControls.active = None

    def test_tab_quits_to_the_game_select(self):
        """2026-12-02 version: ESC only pauses inside the new Tetris, so TAB closes it (QUIT saves first)."""
        hooks = run_tetris_premium.MenuReturn()
        events = hooks.translate([pg.event.Event(pg.KEYDOWN, key=pg.K_TAB), pg.event.Event(pg.KEYDOWN, key=pg.K_LEFT)])
        self.assertEqual([e.type for e in events], [pg.QUIT, pg.KEYDOWN])

    def test_home_hold_quits_once_without_restarting(self):
        m, app, hooks = self.Manager(), FakeApp(), run_tetris_premium.MenuReturn()
        m.back_previous = True
        hooks.board(app, m)
        hooks.hold.since -= 1.0                                     # held for a second already
        hooks.board(app, m); hooks.board(app, m)
        self.assertEqual([e.type for e in hooks.translate([])], [pg.QUIT])
        self.assertEqual(hooks.translate([]), [])
        m.back_previous = False; hooks.board(app, m)
        self.assertEqual(app.calls, [])

    def home_tap(self, app):
        m, hooks = self.Manager(), run_tetris_premium.MenuReturn()
        m.back_previous = True; hooks.board(app, m)
        m.back_previous = False; hooks.board(app, m)
        self.assertEqual(hooks.translate([]), [])
        return app.calls

    def test_home_tap_restarts_the_run_or_goes_back(self):
        for state in ('tetris', 'pause', 'result', 'quiz'):
            self.assertEqual(self.home_tap(FakeApp(state)), [('save',), ('start_tetris',)], state)
        self.assertEqual(self.home_tap(FakeApp('versus', 'versus')), [('start_versus',)])
        self.assertEqual(self.home_tap(FakeApp('forge', 'forge')), [('action', 'back')])
        self.assertEqual(self.home_tap(FakeApp('initials')), [('action', 'D')])          # keeps the high score
        self.assertEqual(self.home_tap(FakeApp('menu')), [])

    def test_lost_board_is_not_a_home_tap(self):
        m, app, hooks = self.Manager(), FakeApp(), run_tetris_premium.MenuReturn()
        m.back_previous = True; hooks.board(app, m)
        m.connected = False; hooks.board(app, m)
        self.assertEqual(app.calls, [])

    def test_board_drives_both_players_on_every_screen(self):
        port, app = FakeBoard(), FakeApp('menu')
        board = run_tetris_premium.BoardControls('COM5', lambda: port)
        board.update(app)                                           # HELLO
        self.assertEqual(app.link, 'FPGA COM5')
        session = board.manager.session

        def status(m1, m2):
            port.rx.extend(Snapshot(session=session, state=TETRIS, seconds=0, hp1=0, mask1=m1, mask2=m2,
                                    linked=True).encode())
            board.update(app)
        status(1 << 4, 0)                                           # held while connecting: only remembered
        self.assertEqual(app.calls, [('seed1',), ('seed2',)])
        app.calls.clear()
        status(1 << 0 | 1 << 4 | 1 << 7, 1 << 3 | 1 << 5)
        self.assertEqual(app.calls, [('p1', 512, 0, '1001000'), ('p2', 1023, 512, '0100000')])
        board.close()
        self.assertTrue(port.closed)

    def test_unplugged_board_pauses_and_leaves_the_keyboard(self):
        port, app = FakeBoard(), FakeApp('tetris')
        board = run_tetris_premium.BoardControls('COM5', lambda: port)
        port.read = lambda n: (_ for _ in ()).throw(OSError('unplugged'))
        board.update(app)
        self.assertEqual(app.calls, [('pause',)])
        self.assertIsNone(run_tetris_premium.BoardControls.active)
        self.assertEqual(app.link, 'KEYBOARD MODE')

    def test_stopwatch_runs_only_during_play(self):
        watch, app = run_tetris_premium.Stopwatch(), FakeApp('menu')
        watch.follow(app); self.assertEqual((watch.run_id, watch.paused), (0, True))
        app.state, app.countdown = 'tetris', {'ms': 3000}
        watch.follow(app); self.assertEqual((watch.run_id, watch.paused), (1, True))       # 3-2-1: 00:00, stopped
        app.countdown = None
        watch.follow(app); self.assertEqual((watch.run_id, watch.paused), (1, False))
        app.state = 'pause'
        watch.follow(app); self.assertEqual((watch.run_id, watch.paused), (1, True))
        app.state = 'tetris'
        watch.follow(app); self.assertEqual((watch.run_id, watch.paused), (1, False))      # resumes, no reset
        app.game.run_id = 2
        watch.follow(app); self.assertEqual(watch.run_id, 2)                               # new run

    def test_fast_flash_looks_the_same(self):
        pg.display.init(); pg.display.set_mode((64, 48))
        plain, fast = pg.Surface((64, 48)).convert(), run_tetris_premium.fast_scene((64, 48))
        for s in (plain, fast):
            for x in range(64):
                s.fill((x * 4, 255 - x * 4, 120), (x, 0, 1, 48))
            s.fill((26, 26, 26), special_flags=pg.BLEND_RGB_ADD)
        self.assertEqual(pg.image.tobytes(plain, 'RGB'), pg.image.tobytes(fast, 'RGB'))

    def test_partner_files_unchanged(self):
        import hashlib
        digest = hashlib.sha256()
        for path in sorted((ROOT / 'tetris_premium').glob('*.py')):
            digest.update(path.name.encode() + b'\0' + path.read_bytes())
        self.assertEqual(digest.hexdigest()[:16], PARTNER_SHA)


# UAC_Tetris_Full.zip (2026-12-02) was '8a2bb71cd49da161'.  One intended change since (2026-12-03):
# arcade_extras.py uses assets/graduation for the professors and draws no caps on anyone's head.
PARTNER_SHA = '135534b69c80427b'


class LauncherTests(unittest.TestCase):
    def test_commands(self):
        py = 'PY'
        self.assertEqual(launch.build_command('tetris', python=py), [py, str(launch.TETRIS_RUNNER)])
        self.assertEqual(launch.build_command('tetris', port='COM5', mute=True, python=py),
                         [py, str(launch.TETRIS_RUNNER), '--port', 'COM5', '--mute'])
        self.assertEqual(launch.build_command('tetris-classic', port='COM5', python=py),
                         [py, '-m', 'tetris.game', '--port', 'COM5'])
        self.assertEqual(launch.build_command('fighter', python=py), [py, '-m', 'game1.main'])
        self.assertEqual(launch.build_command('fighter', port='COM5', p2_port='COM6', python=py),
                         [py, '-m', 'game1.main', '--mode', 'fpga', '--port', 'COM5',
                          '--p2-port', 'COM6', '--p2-protocol', 'partner'])
        self.assertEqual(launch.build_command('pocket', port='COM5', p2_port='COM6', python=py),
                         [py, '-m', 'game2.main', '--mode', 'fpga', '--port', 'COM5'])

    def test_every_game_target_exists(self):
        self.assertTrue(launch.TETRIS_SCRIPT.is_file())
        self.assertTrue(launch.TETRIS_RUNNER.is_file())
        self.assertTrue((ROOT / 'tetris_premium' / 'assets' / 'layout.json').is_file())
        for name, (kind, target) in launch.GAMES.items():
            if kind == 'module':
                self.assertTrue((ROOT / (target.replace('.', '/') + '.py')).is_file(), name)

    def test_partner_tetris_can_import_the_shared_fpga_client(self):
        """Run from its own folder (as the launcher does), the script still finds common/tetris_serial."""
        code = 'import common.tetris_serial, arduino_controller; print("ok")'
        out = subprocess.run([sys.executable, '-c', code], cwd=str(ROOT / 'tetris_premium'),
                             env=launch.game_env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(out.stdout.strip(), 'ok', out.stderr)

    def test_menu_lists_tetris_and_street_fighter(self):
        self.assertEqual([c['game'] for c in arcade_menu.CHOICES], ['tetris', 'fighter'])
        self.assertEqual([c['title'] for c in arcade_menu.CHOICES], ['TETRIS', 'STREET FIGHTER'])

    def test_card_art_and_menu_sounds_exist(self):
        for game in ('tetris', 'fighter'):
            self.assertTrue((arcade_menu.ASSETS / f'{game}_card.png').is_file(), game)
        self.assertTrue(arcade_menu.MUSIC.is_file())
        self.assertTrue(all(p.is_file() for p in arcade_menu.SOUNDS.values()))

    def test_fullscreen_commands(self):
        py = 'PY'
        self.assertEqual(launch.build_command('fighter', fullscreen=True, python=py)[-1], '--fullscreen')
        self.assertEqual(launch.build_command('tetris', fullscreen=True, python=py)[-1], '--fullscreen')
        self.assertNotIn('--fullscreen', launch.build_command('tetris-classic', fullscreen=True, python=py))


class MenuStateTests(unittest.TestCase):
    def test_keys(self):
        state = arcade_menu.MenuState()
        self.assertIsNone(state.key(pg.K_RIGHT))
        self.assertEqual(state.index, 1)
        self.assertIsNone(state.key(pg.K_d))
        self.assertEqual(state.index, 0)                       # wraps around
        self.assertIsNone(state.key(pg.K_a))
        self.assertEqual(state.key(pg.K_RETURN), 'fighter')
        self.assertEqual(state.key(pg.K_f), 'fighter')         # PUNCH key also plays
        state.key(pg.K_LEFT)
        self.assertEqual(state.key(pg.K_SPACE), 'tetris')
        self.assertEqual(state.key(pg.K_ESCAPE), 'quit')


class MenuLoopTests(unittest.TestCase):
    def test_play_both_games_and_return(self):
        calls = []
        script = [(5, pg.K_RETURN), (10, pg.K_RIGHT), (15, pg.K_f), (20, pg.K_ESCAPE)]
        real_flip = pg.display.flip
        frame = [0]

        def flip():
            frame[0] += 1
            for at, key in script:
                if frame[0] == at:
                    pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            real_flip()

        def fake_run(game, **options):
            calls.append((game, options, pg.display.get_init()))
            return 0 if game == 'tetris' else 2

        pg.display.flip = flip
        saved = os.environ.pop(arcade_return.ENV, None)
        try:
            code = arcade_menu.run_menu({'port': 'COM5', 'mute': True}, run_game=fake_run, max_frames=300,
                                        board_factory=lambda: FakeBoard(), transition=0)
            self.assertEqual(os.environ.get(arcade_return.ENV), '1')      # games know they came from the menu
        finally:
            pg.display.flip = real_flip
            os.environ.pop(arcade_return.ENV, None)
            if saved is not None:
                os.environ[arcade_return.ENV] = saved
        self.assertEqual(code, 0)
        self.assertEqual([c[0] for c in calls], ['tetris', 'fighter'])
        self.assertTrue(all(c[1] == {'port': 'COM5', 'mute': True} for c in calls))   # options passed on
        self.assertTrue(all(c[2] is False for c in calls))     # menu window closed while a game runs


class MenuLookTests(unittest.TestCase):
    def test_transition_plays_then_launches(self):
        calls, frames = [], [0]
        real_flip = pg.display.flip

        def flip():
            frames[0] += 1
            if frames[0] == 3:
                pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT))
            if frames[0] == 6:
                pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
            real_flip()

        def fake_run(game, **options):
            calls.append((game, frames[0]))
            pg.display.init(); pg.display.set_mode((1, 1))
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))   # quit when the menu returns
            return 0

        pg.display.flip = flip
        try:
            arcade_menu.run_menu({'mute': True}, run_game=fake_run, max_frames=200, transition=.3)
        finally:
            pg.display.flip = real_flip
            os.environ.pop(arcade_return.ENV, None)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], 'fighter')
        self.assertGreater(calls[0][1], 6 + 5)                    # transition frames were drawn first

    def test_fullscreen_menu_stays_up_behind_game(self):
        """--fullscreen: the menu window is NOT closed while the game runs (no desktop flash)."""
        calls, frames, done = [], [0], [False]
        real_flip = pg.display.flip

        def flip():
            frames[0] += 1
            if frames[0] == 3:
                pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
            if done[0]:
                pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
            real_flip()

        def fake_run(game, **options):
            before = frames[0]
            import time as _t; _t.sleep(.3)
            calls.append((game, pg.display.get_init(), frames[0] - before, options.get('fullscreen')))
            done[0] = True
            return 0

        pg.display.flip = flip
        try:
            code = arcade_menu.run_menu({'mute': True, 'fullscreen': True}, run_game=fake_run,
                                        max_frames=300, transition=0)
        finally:
            pg.display.flip = real_flip
            os.environ.pop(arcade_return.ENV, None)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        game, display_up, frames_during, fullscreen = calls[0]
        self.assertTrue(display_up)                 # menu window still open while the game runs
        # LOADING is drawn once, not continuously: redrawing it behind the fight cost ~40 % of a core.
        self.assertLessEqual(frames_during, 2)
        self.assertTrue(fullscreen)
        self.assertEqual(os.environ.get('SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS'), '0')

    def test_selected_card_grows(self):
        pg.display.init(); pg.font.init()
        screen = pg.display.set_mode((arcade_menu.W, arcade_menu.H))
        menu = arcade_menu.MenuScreen(screen)
        state = arcade_menu.MenuState()
        for i in range(60):
            menu.draw(state, i / 60)
        self.assertGreater(menu.scale[0], 1.0)
        self.assertLess(menu.scale[1], 1.0)
        self.assertIsNotNone(menu.art['tetris'])
        self.assertIsNotNone(menu.art['fighter'])


if __name__ == '__main__':
    unittest.main()
