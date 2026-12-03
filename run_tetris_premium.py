"""Start the partner's UAC TETRIS (tetris_premium/) with FPGA and main-menu support.

`launch.py tetris` runs this file.  Nothing in tetris_premium/ is edited; two things are added
around it:

1. FPGA board (`--port COMx`).  The partner's own --port code reads the board only while a Tetris
   run is on screen, so the joystick could not use the new menus, Santa's Forge, quizzes or the
   2-player mode.  BoardControls feeds the board into the game's own controller input instead:
     joystick -> move / select,  buttons 1-4 -> A B C D  (PUNCH, KICK, SKILL, START/SPECIAL)
     P1 joystick = player 1 everywhere,  P2 joystick = player 2 in 2-Player Versus.
   The FPGA stopwatch (HEX3..HEX0) runs only while a run or a versus match is really being played.

2. When started from the UTAH ARCADE main menu (arcade_return.enabled()):
     TAB                              -> save and go back to the UTAH ARCADE game select
     hold KEY0 / a HOME button 1 s    -> the same
     tap KEY0 / a HOME button         -> restart the current run or match (elsewhere: back)
   plus a small hint pill in the top-right corner.

3. Smoothness (same pixels): the class room is built on the loading screen instead of freezing the
   first "Play Tetris" for over a second, and the white flash after a line clear uses a fast blit.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / 'tetris_premium'
SCRIPT = PACKAGE / 'UAC_ECE_Tetris_Premium.py'

HINT_PLAY = 'TAP HOME : RESTART    HOLD HOME / TAB : GAME SELECT'
HINT_BOARD = 'HOLD HOME / TAB : GAME SELECT'
HINT_KEYS = 'TAB : GAME SELECT'


# ---- FPGA board -> the partner's controller input ----------------------------------------------------
def stick(mask):
    """Board button bits -> the (x, y, 'ABCD...') values of the partner's joystick board."""
    x = 0 if mask & 4 else 1023 if mask & 8 else 512
    y = 0 if mask & 1 else 1023 if mask & 2 else 512
    return x, y, ''.join('1' if mask & (1 << bit) else '0' for bit in (4, 5, 6, 7)) + '000'


def in_run(app):
    """A Tetris run or versus match is on screen (also paused, in a quiz, or just finished)."""
    if app.state in ('tetris', 'versus', 'quiz', 'result', 'versus_result'):
        return True
    if app.state == 'pause':
        return app.active_mode in ('tetris', 'versus')
    return app.state == 'story' and bool(app.story) and app.story.get('back') == 'tetris'


class Stopwatch:
    """What common.tetris_serial reads to drive the FPGA stopwatch: run_id, paused, over."""

    def __init__(self):
        self.run_id, self.paused, self.over = 0, True, False
        self.run = None

    def action(self, name):
        pass

    def follow(self, app):
        if app.state == 'versus' and app.versus is not None:
            match = app.versus
            run, playing = ('versus', id(match)), match.countdown <= 0 and match.winner is None
        elif app.state == 'tetris' and app.game is not None:
            run, playing = ('tetris', app.game.run_id), app.countdown is None and not app.game.over
        else:
            run, playing = self.run, False
        if run != self.run:
            self.run = run
            self.run_id += 1                      # new run: the FPGA stopwatch restarts at 00:00
        self.paused = not playing


class BoardControls:
    """Replaces the partner's SerialControls: both joysticks, on every screen."""

    active = None                                 # the open board, polled from ArcadeApp.update

    def __init__(self, port, factory=None):
        from common.tetris_serial import TetrisSerial
        self.port = port
        self.manager = TetrisSerial(port, factory=factory)
        self.manager._handle_input = self._handle
        self.snapshots = self.manager.parser.feed
        self.manager.parser.feed = self._feed
        self.clock = Stopwatch()
        self.app = None
        self.snap = None
        self.connecting = True
        self.labelled = False
        BoardControls.active = self

    def _feed(self, raw):
        for snap in self.snapshots(raw):
            self.snap = snap                      # _handle also needs player 2's buttons
            self.connecting = not self.manager.connected
            yield snap

    def _handle(self, game, mask, counters, now):
        app, snap = self.app, self.snap
        p1, p2 = stick(snap.mask1), stick(snap.mask2)
        if self.connecting:                       # buttons held while connecting are not presses
            app.edge.feed(*p1, now)
            app.edge2.feed(*p2, now)
            return
        app.controller_input(*p1, now)
        app.controller_input2(*p2, now)

    def update(self, app):
        """Once per frame, on every screen."""
        self.app = app
        if not self.labelled:
            self.labelled = True
            app.link = 'FPGA ' + self.port
        self.clock.follow(app)
        try:
            self.manager.poll(self.clock, app.now)
        except (OSError, RuntimeError) as exc:    # cable pulled: pause, keyboard keeps working
            print('FPGA disconnected; keyboard remains available:', exc)
            self.close()
            app.link = 'KEYBOARD MODE'
            if app.stage:
                app.stage.link_label = app.link
            if app.state in ('tetris', 'forge', 'versus'):
                app.pause()

    def poll(self, game, now):
        pass                                      # the partner's Tetris-only call; update() does it all

    def close(self):
        if BoardControls.active is self:
            BoardControls.active = None
        self.manager.connected = False
        try:
            self.manager.close()
        except OSError:
            pass


def install_board(tetris, frontend):
    tetris.SerialControls = BoardControls
    real_update = frontend.ArcadeApp.update

    def update(self, dt):
        if BoardControls.active is not None:
            BoardControls.active.update(self)
        real_update(self, dt)

    frontend.ArcadeApp.update = update


# ---- smoothness ----------------------------------------------------------------------------------------
def fast_scene(size):
    """The scene surface, with a quick full-screen additive fill (pygame's own takes ~12 ms, this <1 ms)."""
    import pygame as pg

    class Scene(pg.Surface):
        def fill(self, color, rect=None, special_flags=0):
            if rect is None and special_flags == pg.BLEND_RGB_ADD:
                glow.fill(color)
                return self.blit(glow, (0, 0), special_flags=special_flags)
            return super().fill(color, rect, special_flags)

    glow = pg.Surface(size).convert()
    return Scene(size).convert()


def install_smooth(tetris, frontend):
    real_stage, real_app = tetris.LectureRenderer.__init__, frontend.ArcadeApp.__init__

    def stage_init(self, *args, **kwargs):
        real_stage(self, *args, **kwargs)
        self.scene = fast_scene(self.scene.get_size())       # redrawn completely every frame

    def app_init(self, g, *args, **kwargs):
        real_app(self, g, *args, **kwargs)
        self.game = g['ArcadeGame']()                        # what start_tetris() builds on the first run
        self.game.best = self.records['tetris_best']
        self.stage = g['LectureRenderer'](self.link)
        self.stage.audio = self.audio

    tetris.LectureRenderer.__init__ = stage_init
    frontend.ArcadeApp.__init__ = app_init


# ---- back to the UTAH ARCADE game select ---------------------------------------------------------------
class MenuReturn:
    """TAB / a 1 s KEY0-HOME hold -> quit (game select); a short KEY0-HOME tap -> restart / back."""

    def __init__(self):
        from arcade_return import BackHold
        self.hold = BackHold()
        self.app = None
        self.requested = False
        self.was_held = False                     # BACK was down on the previous poll
        self.fired = False                        # this press already became 'game select'

    def translate(self, events):
        """The partner's loop saves and closes cleanly on QUIT (ESC now only pauses / goes back)."""
        import pygame as pg
        out = [pg.event.Event(pg.QUIT) if e.type == pg.KEYDOWN and e.key == pg.K_TAB else e for e in events]
        if self.requested:
            self.requested = False
            out.append(pg.event.Event(pg.QUIT))
        return out

    def board(self, app, manager):
        """After each serial poll: KEY0 / HOME level from the latest status frame."""
        held = bool(manager is not None and manager.connected and manager.back_previous)
        if self.hold.update(held, time.monotonic()) and not self.fired:
            self.requested = self.fired = True
        if held:
            self.was_held = True
        elif self.was_held:                       # released before 1 s: a tap
            tapped = not self.fired and manager is not None and manager.connected
            self.was_held = self.fired = False
            if tapped:
                self.tap(app)

    @staticmethod
    def tap(app):
        app.idle_ms = 0
        if in_run(app):
            if app.active_mode == 'versus':
                app.start_versus()
            else:
                app.save()
                app.start_tetris()
        elif app.state == 'initials':
            app.action('D')                       # keep the high score, then show the results
        elif app.state != 'menu':
            app.action('back')

    def hint(self):
        if BoardControls.active is None:
            return HINT_KEYS
        return HINT_PLAY if self.app is not None and in_run(self.app) else HINT_BOARD


def install_return(frontend):
    import pygame as pg
    from arcade_return import draw_hint
    hooks = MenuReturn()
    real_get, real_flip = pg.event.get, pg.display.flip
    real_update = frontend.ArcadeApp.update

    def get(*args, **kwargs):
        return hooks.translate(real_get(*args, **kwargs))

    def flip(*args, **kwargs):
        surface = pg.display.get_surface()
        if surface is not None:
            draw_hint(surface, BoardControls.active is not None, hooks.hold.progress, hooks.hint())
        return real_flip(*args, **kwargs)

    def update(self, dt):
        hooks.app = self
        real_update(self, dt)                     # polls the board first (install_board)
        board = BoardControls.active
        hooks.board(self, board.manager if board else None)

    pg.event.get, pg.display.flip = get, flip
    frontend.ArcadeApp.update = update
    return hooks


def fullscreen_display():
    """--fullscreen: the partner's set_mode((W, H), SCALED | RESIZABLE) becomes SCALED | FULLSCREEN."""
    import pygame as pg
    real_set_mode = pg.display.set_mode

    def set_mode(size=(0, 0), flags=0, *args, **kwargs):
        return real_set_mode(size, (flags & ~pg.RESIZABLE) | pg.SCALED | pg.FULLSCREEN, *args, **kwargs)

    pg.display.set_mode = set_mode


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    sys.path[:0] = [str(PACKAGE), str(ROOT)]        # partner modules + common (FPGA client)
    if '--fullscreen' in argv:                      # not a partner option: handled here
        argv.remove('--fullscreen')
        fullscreen_display()
    import UAC_ECE_Tetris_Premium as tetris
    import arcade_frontend as frontend
    from arcade_return import enabled
    install_smooth(tetris, frontend)
    install_board(tetris, frontend)
    if enabled():
        install_return(frontend)
    sys.argv = [str(SCRIPT)] + argv
    tetris.main()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
