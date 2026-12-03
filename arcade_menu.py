"""UTAH ARCADE main screen: choose TETRIS or STREET FIGHTER.

Run it with `python launch.py` (or `launch.py menu`, or PLAY_ARCADE.bat).
  LEFT / RIGHT (or A / D, or the FPGA joystick)     choose
  ENTER / SPACE / F, or the FPGA PUNCH button        play
  ESC                                                quit
Inside a game started from here: TAB, or holding the FPGA KEY0 for 1 s, comes back (arcade_return).

The chosen game runs as its own process (launch.run_game).  Windowed, the menu window is closed
while it runs and reopens when the game exits, so a single window is on screen.  With --fullscreen
the menu stays up behind the game as a black LOADING screen, so the desktop never flashes between.  With --port the menu reads
the P1 joystick over the existing protocol (BoardInput) and closes the COM port before the game
starts.  Options given to the launcher (--port, --p2-port, --mute ...) are passed on unchanged.
"""
import math
import os
import time
from pathlib import Path
import pygame as pg

ROOT = Path(__file__).resolve().parent
W, H = 1280, 720
CHOICES = (
    {'game': 'tetris', 'title': 'TETRIS', 'subtitle': 'UAC ECE TETRIS  //  ECE LECTURE HALL',
     'accent': (255, 196, 70)},
    {'game': 'fighter', 'title': 'STREET FIGHTER', 'subtitle': 'ECE SHOWDOWN  //  PROFESSORS & STUDENTS',
     'accent': (232, 52, 70)},
)
TETROMINOES = (((0, 0), (1, 0), (2, 0), (3, 0)), ((0, 0), (1, 0), (0, 1), (1, 1)), ((1, 0), (0, 1), (1, 1), (2, 1)),
               ((0, 0), (0, 1), (1, 1), (2, 1)), ((1, 0), (2, 0), (0, 1), (1, 1)))
BLOCK_COLORS = ((55, 223, 243), (249, 204, 76), (185, 105, 255), (75, 139, 255), (91, 232, 145))
LEFT_KEYS = (pg.K_LEFT, pg.K_a)
RIGHT_KEYS = (pg.K_RIGHT, pg.K_d)
PLAY_KEYS = (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_f)


class MenuState:
    """Selection logic only (no pygame), so it can be tested headless."""

    def __init__(self, count=len(CHOICES)):
        self.count = count
        self.index = 0
        self.message = ''

    def move(self, step):
        self.index = (self.index + step) % self.count
        self.message = ''

    def key(self, key):
        """'quit', a game name to start, or None."""
        if key == pg.K_ESCAPE:
            return 'quit'
        if key in LEFT_KEYS:
            self.move(-1)
        elif key in RIGHT_KEYS:
            self.move(1)
        elif key in PLAY_KEYS:
            return CHOICES[self.index]['game']
        return None


class BoardInput:
    """P1 joystick / buttons from the FPGA while the menu is open.

    Uses the existing Tetris-mode handshake (common/tetris_serial.TetrisSerial) with an idle game,
    so the board's stopwatch stays stopped; no new UART command or Verilog.  Rising edges only:
    LEFT / RIGHT choose, PUNCH plays.
    """
    LEFT, RIGHT, PUNCH = 1 << 2, 1 << 3, 1 << 4

    class _Idle:
        run_id, paused, over = 0, True, False

        def action(self, name):
            pass

    def __init__(self, port, factory=None):
        from common.tetris_serial import TetrisSerial
        self.link = TetrisSerial(port, factory=factory)
        self.link._handle_input = self._handle
        self.previous = None
        self.pending = []
        self.idle = self._Idle()

    @property
    def connected(self):
        return self.link.connected

    def _handle(self, game, mask, counters, now):
        if self.previous is None:
            self.previous = mask                  # buttons held at connect are not presses
            return
        rising = mask & ~self.previous
        self.previous = mask
        if rising & self.LEFT:
            self.pending.append(pg.K_LEFT)
        if rising & self.RIGHT:
            self.pending.append(pg.K_RIGHT)
        if rising & self.PUNCH:
            self.pending.append(pg.K_RETURN)

    def poll(self, now_ms):
        """Menu keys pressed on the board since the last poll."""
        self.link.poll(self.idle, now_ms)
        if not self.link.connected:
            self.previous = None
        keys, self.pending = self.pending, []
        return keys

    def close(self):
        try:
            self.link.close()
        except Exception:
            pass


def open_board(port, factory=None):
    """BoardInput, or (None, reason) when the port cannot be opened."""
    if not port:
        return None, ''
    try:
        return BoardInput(port, factory), ''
    except Exception as exc:                      # no board / wrong COM port / port busy
        return None, f'FPGA {port}: {exc}'.split('\n')[0][:90]


# ---- art --------------------------------------------------------------------------------------------
ASSETS = ROOT / 'arcade_assets'
# Optional art: drop a PNG with one of these names into arcade_assets/ and the menu uses it.
CUSTOM = {'background': 'menu_background.png', 'logo': 'logo.png'}
CARD_W, CARD_H, BAND_H = 470, 380, 96
TRANSITION_SECONDS = .75
MUSIC = ROOT / 'game1' / 'assets' / 'audio' / 'bgm' / 'title.wav'          # original, generated in-project
SOUNDS = {'move': ROOT / 'game1' / 'assets' / 'audio' / 'combat' / 'navigate_0.wav',
          'play': ROOT / 'game1' / 'assets' / 'audio' / 'combat' / 'confirm_0.wav'}


def load_image(path, height=None, width=None, trim=True):
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    try:
        image = pg.image.load(str(path)).convert_alpha()
    except (pg.error, FileNotFoundError):
        return None
    if trim:
        box = image.get_bounding_rect(min_alpha=16)
        if box.width and box.height:
            image = image.subsurface(box).copy()
    if height or width:
        k = min(height / image.get_height() if height else 9e9, width / image.get_width() if width else 9e9)
        image = pg.transform.smoothscale(image, (max(1, round(image.get_width() * k)),
                                                 max(1, round(image.get_height() * k))))
    return image


def cover(image, size):
    """Scale and centre-crop `image` so it fills `size` (no letterboxing)."""
    w, h = size
    k = max(w / image.get_width(), h / image.get_height())
    scaled = pg.transform.smoothscale(image, (max(w, round(image.get_width() * k)),
                                              max(h, round(image.get_height() * k))))
    x, y = (scaled.get_width() - w) // 2, (scaled.get_height() - h) // 2
    return scaled.subsurface((x, y, w, h)).copy()


def soft_glow(size, color, spread=28):
    """A blurred rounded rectangle used as an additive halo behind the selected card."""
    w, h = size[0] + spread * 2, size[1] + spread * 2
    small = pg.Surface((max(1, w // 8), max(1, h // 8)))
    small.fill((0, 0, 0))
    pg.draw.rect(small, color, small.get_rect().inflate(-spread // 4, -spread // 4), border_radius=4)
    glow = small
    for _ in range(2):                                     # cheap blur: shrink and grow back
        half = (max(1, glow.get_width() // 2), max(1, glow.get_height() // 2))
        glow = pg.transform.smoothscale(pg.transform.smoothscale(glow, half), glow.get_size())
    return pg.transform.smoothscale(glow, (w, h))


class MenuAudio:
    """Title loop and two UI sounds from the project's own generated audio; silent if unavailable."""

    def __init__(self, enabled=True):
        self.ok = False
        self.sounds = {}
        if not enabled:
            return
        try:
            if not pg.mixer.get_init():
                pg.mixer.init()
            self.sounds = {k: pg.mixer.Sound(str(v)) for k, v in SOUNDS.items() if v.is_file()}
            for snd in self.sounds.values():
                snd.set_volume(.6)
            if MUSIC.is_file():
                pg.mixer.music.load(str(MUSIC))
                pg.mixer.music.set_volume(.45)
                pg.mixer.music.play(-1, fade_ms=900)
            self.ok = True
        except pg.error:
            self.ok = False

    def play(self, name):
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()

    def fade(self, ms):
        if self.ok:
            try:
                pg.mixer.music.fadeout(ms)
            except pg.error:
                pass

    def resume(self):
        """Back from a game: the title loop fades in again (sounds stay loaded)."""
        if self.ok and MUSIC.is_file():
            try:
                pg.mixer.music.play(-1, fade_ms=600)
            except pg.error:
                pass


class MenuScreen:
    def __init__(self, screen):
        from common.ui import UI
        self.screen = screen
        self.ui = UI()
        background = (load_image(ASSETS / CUSTOM['background'], trim=False)
                      or load_image('game1/assets/wasatch_twilight.png', trim=False))
        self.background = cover(background, (int(W * 1.08), int(H * 1.08))) if background else None
        self.logo = load_image(ASSETS / CUSTOM['logo'], width=760)
        if self.logo is not None and self.logo.get_height() > 130:
            self.logo = load_image(ASSETS / CUSTOM['logo'], height=130)
        self.shade = pg.Surface((W, H), pg.SRCALPHA)
        self.shade.fill((8, 10, 22, 135))
        self.dim = pg.Surface((CARD_W, CARD_H - BAND_H), pg.SRCALPHA)
        self.dim.fill((6, 8, 18, 120))
        self.art = {}
        for choice in CHOICES:
            image = load_image(ASSETS / f"{choice['game']}_card.png", trim=False)
            self.art[choice['game']] = cover(image, (CARD_W, CARD_H - BAND_H)) if image else None
        self.glow = {c['game']: soft_glow((CARD_W, CARD_H), c['accent']) for c in CHOICES}
        shine = pg.Surface((90, CARD_H))                       # grey ramp, added onto the picture
        shine.fill((0, 0, 0))
        for i in range(90):
            v = int(70 * (1 - abs(i - 45) / 45))
            pg.draw.line(shine, (v, v, v), (i, 0), (i, CARD_H))
        self.shine = pg.transform.rotate(shine, -18)            # corners fill with black: adds nothing
        self.scale = [1.0 for _ in CHOICES]
        self.last_t = None
        self.sparks = [((i * 97) % W, (i * 53) % H, 14 + (i * 7) % 30, 1 + i % 3) for i in range(46)]

    # ---- background ----------------------------------------------------------------------------
    def draw_background(self, s, t):
        if self.background:
            dx = int((math.sin(t * .07) * .5 + .5) * (self.background.get_width() - W))
            dy = int((math.cos(t * .05) * .5 + .5) * (self.background.get_height() - H))
            s.blit(self.background, (-dx, -dy))                   # slow drift across the picture
        else:
            s.fill((16, 18, 34))
        s.blit(self.shade, (0, 0))
        for x0, y0, speed, size in self.sparks:                    # rising embers
            y = (y0 - t * speed) % (H + 20) - 10
            x = x0 + 12 * math.sin(t * .8 + x0)
            pg.draw.circle(s, (255, 190, 110), (int(x), int(y)), size)
            if math.sin(t * 2 + y0) > .3:
                pg.draw.circle(s, (255, 240, 200), (int(x), int(y)), max(1, size - 1))

    def draw_title(self, s, t):
        self.ui.text(s, 'UNIVERSITY OF UTAH  //  ECE 3700', W // 2, 40, 20, (220, 210, 200), center=True, bold=True,
                     track=4)
        if self.logo is not None:
            s.blit(self.logo, (W // 2 - self.logo.get_width() // 2, 66))
        else:
            pulse = int(40 * (math.sin(t * 2) * .5 + .5))
            self.ui.text(s, 'UTAH ARCADE', W // 2 + 4, 72, 84, (150 + pulse, 28, 44), center=True, bold=True, track=6)
            self.ui.text(s, 'UTAH ARCADE', W // 2, 68, 84, (246, 240, 227), center=True, bold=True, track=6)
        self.ui.text(s, 'CHOOSE YOUR GAME', W // 2, 176, 24, (255, 214, 120), center=True, bold=True, track=6)

    # ---- cards ----------------------------------------------------------------------------------
    def card_surface(self, choice, selected, t):
        w, h = CARD_W, CARD_H
        card = pg.Surface((w, h), pg.SRCALPHA)
        card.fill((14, 16, 30, 235))
        art = self.art.get(choice['game'])
        if art is not None:
            card.blit(art, (0, 0))
        elif choice['game'] == 'tetris':
            self.tetris_scene(card, t)
        else:
            self.fighter_scene(card, t)
        if not selected:
            card.blit(self.dim, (0, 0))
        else:                                                       # light sweep across the picture
            x = int(-200 + ((t % 2.6) / 2.6) * (w + 400))
            card.blit(self.shine, (x, -40), special_flags=pg.BLEND_RGB_ADD)
        accent = choice['accent']
        band = pg.Surface((w, BAND_H), pg.SRCALPHA)
        band.fill((6, 8, 16, 235))
        card.blit(band, (0, h - BAND_H))
        pg.draw.line(card, accent if selected else (70, 76, 96), (0, h - BAND_H), (w, h - BAND_H), 3)
        self.ui.text(card, choice['title'], w // 2, h - BAND_H + 10, 50, accent if selected else (225, 225, 232),
                     center=True, bold=True, track=3)
        self.ui.text(card, choice['subtitle'], w // 2, h - BAND_H + 66, 15, (190, 196, 210), center=True, bold=True,
                     track=1)
        pg.draw.rect(card, accent if selected else (90, 96, 120), card.get_rect(), 6 if selected else 2,
                     border_radius=10)
        return card

    def card_rect(self, i, scale, lift=0):
        cx = W // 2 - CARD_W // 2 - 30 if i == 0 else W // 2 + CARD_W // 2 + 30
        cy = 222 + CARD_H // 2 - lift
        w, h = int(CARD_W * scale), int(CARD_H * scale)
        return pg.Rect(cx - w // 2, cy - h // 2, w, h)

    def draw_card(self, s, i, choice, selected, t, scale, centre=None):
        card = self.card_surface(choice, selected, t)
        rect = self.card_rect(i, scale, 6 * (math.sin(t * 3) + 1) if selected else 0)
        if centre is not None:
            rect.center = centre
        if selected:                                                # pulsing halo in the card's colour
            glow = self.glow[choice['game']]
            g = pg.transform.smoothscale(glow, (int(glow.get_width() * scale), int(glow.get_height() * scale)))
            g.set_alpha(int(255 * (.35 + .4 * (math.sin(t * 4) * .5 + .5))))
            s.blit(g, g.get_rect(center=rect.center), special_flags=pg.BLEND_RGB_ADD)
        s.blit(pg.transform.smoothscale(card, rect.size), rect)
        if selected and centre is None:
            tri = 14 + 4 * math.sin(t * 6)
            cx, ty = rect.centerx, rect.y - 18
            pg.draw.polygon(s, choice['accent'], [(cx - tri, ty - tri), (cx + tri, ty - tri), (cx, ty)])

    def tetris_scene(self, s, t):
        """Fallback when arcade_assets/tetris_card.png is missing."""
        cell = 24
        well = pg.Rect(CARD_W // 2 - cell * 5, 14, cell * 10, CARD_H - BAND_H - 28)
        pg.draw.rect(s, (24, 52, 44), well)
        pg.draw.rect(s, (120, 86, 52), well, 4)
        for i, shape in enumerate(TETROMINOES):
            fall = (t * 70 + i * 97) % (well.height - 2 * cell) - 60
            col = 1 + (i * 2) % 7
            for dx, dy in shape:
                block = pg.Rect(well.x + (col + dx) * cell, well.y + int(fall) + dy * cell, cell - 2, cell - 2)
                if well.y - cell < block.y < well.bottom - 3 * cell:
                    pg.draw.rect(s, BLOCK_COLORS[i], block, border_radius=3)

    def fighter_scene(self, s, t):
        """Fallback when arcade_assets/fighter_card.png is missing."""
        self.ui.text(s, 'VS', CARD_W // 2, 100, 64, (255, 220, 120), center=True, bold=True)

    # ---- whole screen ---------------------------------------------------------------------------
    def draw(self, state, t, board_status=''):
        s = self.screen
        dt = 0.0 if self.last_t is None else max(0.0, min(.1, t - self.last_t))
        self.last_t = t
        for i in range(len(CHOICES)):                               # smooth zoom toward the target size
            target = 1.06 if i == state.index else .93
            self.scale[i] += (target - self.scale[i]) * min(1.0, dt * 10)
        self.draw_background(s, t)
        self.draw_title(s, t)
        for i, choice in sorted(enumerate(CHOICES), key=lambda e: e[0] == state.index):   # selected on top
            self.draw_card(s, i, choice, i == state.index, t, self.scale[i])
        hint = 'JOYSTICK / ARROWS  CHOOSE      PUNCH / ENTER  PLAY      ESC  QUIT'
        self.ui.text(s, hint, W // 2, H - 52, 20, (200, 206, 220), center=True, bold=True, track=2)
        self.ui.text(s, 'IN GAME:  TAB  /  HOLD KEY0  =  BACK TO THIS MENU', W // 2, H - 26, 15, (150, 158, 176),
                     center=True, bold=True, track=1)
        if board_status:
            linked = board_status.endswith('LINKED')
            self.ui.text(s, board_status, W - 24, 14, 16, (110, 230, 150) if linked else (255, 196, 90),
                         right=True, bold=True)
        if state.message:
            self.ui.text(s, state.message, W // 2, H - 92, 20, (255, 140, 140), center=True, bold=True)

    def draw_transition(self, state, t, p):
        """The chosen card flies to the centre and grows, a flash, then a fade to black."""
        s = self.screen
        self.draw_background(s, t)
        i, choice = state.index, CHOICES[state.index]
        k = min(1.0, p / .55)
        ease = 1 - (1 - k) ** 3
        start = self.card_rect(i, self.scale[i]).center
        centre = (int(start[0] + (W // 2 - start[0]) * ease), int(start[1] + (H // 2 - start[1]) * ease))
        self.draw_card(s, i, choice, True, t, self.scale[i] + .5 * ease, centre)
        veil = pg.Surface((W, H))
        flash = max(0.0, 1 - abs(p - .45) / .15)
        if flash:
            veil.fill((255, 255, 255)); veil.set_alpha(int(200 * flash))
            s.blit(veil, (0, 0))
        dark = max(0.0, (p - .5) / .5)
        if dark:
            veil.fill((0, 0, 0)); veil.set_alpha(int(255 * dark))
            s.blit(veil, (0, 0))
            colour = tuple(int(c * min(1.0, dark * 1.5)) for c in choice['accent'])
            self.ui.text(s, 'LOADING  ' + choice['title'], W // 2, H // 2 - 20, 34, colour, center=True, bold=True,
                         track=4)


def _open_window(fullscreen=False):
    """Open the menu window.  pygame (and its slow-to-start audio mixer) is started once; when the
    menu comes back from a game only the window is reopened, so the return is near-instant."""
    if not pg.get_init():
        pg.init()
    else:
        pg.display.init()
        pg.font.init()
    pg.display.set_caption('UTAH ARCADE')
    flags = (pg.FULLSCREEN | pg.SCALED) if fullscreen else 0
    try:
        screen = pg.display.set_mode((W, H), flags)
    except pg.error:
        screen = pg.display.set_mode((W, H))
    _bring_to_front()
    return screen


def _bring_to_front():
    """Windows: ask for keyboard focus when the menu reopens after a game (best effort)."""
    if os.name != 'nt':
        return
    try:
        import ctypes
        hwnd = pg.display.get_wm_info().get('window')
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)          # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def _run_behind(run_game, chosen, options, menu, state, start, clock):
    """Run the game (its own process) while the fullscreen menu keeps showing the black LOADING
    frame and keeps handling events, so Windows never marks it 'Not responding'."""
    import threading
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)   # ASFW_ANY: the game may take focus
        except Exception:
            pass
    result = {}
    worker = threading.Thread(target=lambda: result.setdefault('code', run_game(chosen, **options)),
                              daemon=True)
    worker.start()
    # 2026-12-02: the LOADING frame never changes, so it is drawn once (and again only if Windows
    # asks for it).  Redrawing it 15x a second behind the fight used ~40 % of a CPU core.
    repaint = True
    while worker.is_alive():
        for event in pg.event.get():
            if event.type == pg.WINDOWEXPOSED:
                repaint = True
        if repaint:
            menu.draw_transition(state, time.monotonic() - start, 1.0)
            pg.display.flip()
            repaint = False
        clock.tick(10)
    worker.join()
    pg.event.clear()
    return result.get('code', 1)


def run_menu(options, run_game=None, max_frames=None, board_factory=None, transition=TRANSITION_SECONDS):
    """Show the menu; start the chosen game; come back when it exits.  Returns 0 on ESC."""
    # Fullscreen SDL windows minimise when they lose focus by default; with the menu staying up
    # behind the game that would drop to the desktop.  Inherited by the games, too.
    os.environ.setdefault('SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS', '0')
    from arcade_return import ENV
    if run_game is None:
        from launch import run_game
    os.environ[ENV] = '1'                     # games started from here offer TAB / KEY0 hold -> menu
    port = options.get('port')
    fullscreen = bool(options.get('fullscreen'))
    state = MenuState()
    screen = _open_window(fullscreen)
    menu = MenuScreen(screen)
    audio = MenuAudio(not options.get('mute'))
    board, board_error = open_board(port, board_factory)
    clock = pg.time.Clock()
    start = time.monotonic()
    frames = 0
    while True:
        chosen = None
        before = state.index
        for event in pg.event.get():
            if event.type == pg.QUIT:
                chosen = 'quit'
            elif event.type == pg.KEYDOWN:
                chosen = state.key(event.key) or chosen
        if board is not None and chosen is None:
            try:
                for key in board.poll(int((time.monotonic() - start) * 1000)):
                    chosen = state.key(key) or chosen
            except Exception as exc:          # unplugged while the menu is open
                board.close()
                board, board_error = None, f'FPGA {port}: {exc}'.split('\n')[0][:90]
        if state.index != before:
            audio.play('move')
        if chosen == 'quit':
            if board is not None:
                board.close()
            pg.quit()
            return 0
        if chosen:
            audio.play('play')
            audio.fade(int(transition * 1000))
            began = time.monotonic()
            while transition > 0 and time.monotonic() - began < transition:
                pg.event.pump()
                now = time.monotonic()
                menu.draw_transition(state, now - start, (now - began) / transition)
                pg.display.flip()
                clock.tick(60)
            if board is not None:
                board.close()                 # the game opens the COM port itself
                board = None
            if fullscreen:
                # Fullscreen: the menu window stays up (black LOADING screen) behind the game, so
                # the desktop / taskbar never flash while one process hands over to the other.
                code = _run_behind(run_game, chosen, options, menu, state, start, clock)
                _bring_to_front()
            else:
                # Windowed: one window at a time - close only the menu window.  pygame, the audio
                # mixer and every menu image stay loaded, so coming back is near-instant.
                pg.display.quit()
                code = run_game(chosen, **options)
                screen = _open_window(fullscreen)
                menu.screen = screen
            menu.last_t = None
            audio.resume()
            pg.event.clear()
            board, board_error = open_board(port, board_factory)
            if code:
                state.message = f'{CHOICES[state.index]["title"]} closed with an error (code {code}).'
            continue
        status = ''
        if port:
            status = board_error or (f'FPGA {port}  LINKED' if board.connected else f'FPGA {port}  CONNECTING...')
        menu.draw(state, time.monotonic() - start, status)
        pg.display.flip()
        clock.tick(60)
        frames += 1
        if max_frames is not None and frames >= max_frames:
            if board is not None:
                board.close()
            pg.quit()
            return 0


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(ROOT))
    raise SystemExit(run_menu({}))


