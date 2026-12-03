"""Return to the UTAH ARCADE main menu from inside a game.

Only active when the game was started from the main menu (the menu sets UTAH_ARCADE_MENU=1 for
the game process).  Started directly (`launch.py tetris` / `launch.py fighter`) nothing changes.

  Keyboard   TAB                       -> main menu at once (any screen)
  FPGA       hold KEY0 (BACK) 1 second -> main menu (a short press keeps its existing BACK use)

"Back to the menu" simply ends the game process; the menu window reopens by itself.
No Verilog, pin, UART-protocol or button-mapping change: KEY0 is the board's existing BACK bit.
"""
import os

ENV = 'UTAH_ARCADE_MENU'
HOLD_SECONDS = 1.0
_FONT = {}


def enabled():
    return os.environ.get(ENV) == '1'


class BackHold:
    """True once the BACK level has been held continuously for HOLD_SECONDS."""

    def __init__(self, seconds=HOLD_SECONDS):
        self.seconds = seconds
        self.since = None
        self.now = 0.0

    def update(self, held, now):
        self.now = now
        if not held:
            self.since = None
            return False
        if self.since is None:
            self.since = now
        return now - self.since + 1e-9 >= self.seconds

    @property
    def progress(self):
        return 0.0 if self.since is None else max(0.0, min(1.0, (self.now - self.since) / self.seconds))


def _font(size):
    import pygame as pg
    font = _FONT.get(size)
    if font is None:
        if not pg.font.get_init():
            pg.font.init()
        font = None
        for name in ('bahnschrift', 'segoeuisemibold', 'arial'):
            try:
                path = pg.font.match_font(name, bold=True)
                if path:
                    font = pg.font.Font(path, size)
                    break
            except Exception:
                continue
        font = font or pg.font.Font(None, size + 4)
        _FONT[size] = font
    return font


def hint_text(fpga):
    return 'TAB  /  HOLD KEY0 : MAIN MENU' if fpga else 'TAB : MAIN MENU'


def draw_hint(surface, fpga=False, progress=0.0, text=None):
    """Small pill in the top-right corner; fills while KEY0 is being held."""
    import pygame as pg
    text = _font(14).render(text or hint_text(fpga), True, (236, 238, 245))
    w, h = text.get_width() + 20, text.get_height() + 8
    x, y = surface.get_width() - w - 8, 6
    pill = pg.Surface((w, h), pg.SRCALPHA)
    pg.draw.rect(pill, (8, 10, 20, 170), pill.get_rect(), border_radius=h // 2)
    if progress > 0:
        bar = pg.Rect(0, 0, max(h, int(w * progress)), h)
        pg.draw.rect(pill, (232, 52, 70, 210), bar, border_radius=h // 2)
    surface.blit(pill, (x, y))
    surface.blit(text, (x + 10, y + 4))
