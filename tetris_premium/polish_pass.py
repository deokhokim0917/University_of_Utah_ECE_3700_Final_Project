"""Polish pass: one font family everywhere.

The lecture hall used system fonts (Consolas for labels, Comic Sans for speech bubbles,
Georgia for the grade stamp), which look different on every PC. Labels and bubbles now use the
game's own UAC Snow Round; the red grade stamp keeps its serif ink look.
"""
import os

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(ROOT, 'assets', 'fonts')
_CACHE = {}


def _font(path, size):
    key = (path, size)
    if key not in _CACHE:
        full = os.path.join(FONTS, path)
        _CACHE[key] = pygame.font.Font(full, size) if os.path.isfile(full) else pygame.font.SysFont('arial', size, True)
    return _CACHE[key]


def body(size, bold=True):
    return _font('UACSnowRound-Bold.ttf' if bold else 'UACSnowRound-Regular.ttf', size)


def heading(size):
    if size >= 24 and os.path.isfile(os.path.join(FONTS, 'UACPixel-Regular.ttf')):
        return _font('UACPixel-Regular.ttf', max(28, int(size / 14 + .5) * 14))
    return body(size)


def install(g):
    g['load_font'] = lambda size, bold=True: body(size, bold)       # labels, HUD numbers
    g['load_hand'] = lambda size: body(size, True)                   # speech bubbles
    LR = g['LectureRenderer']
    old_init = LR.__init__

    def init(self, *a, **k):
        old_init(self, *a, **k)
        if hasattr(self, 'power_font'):
            self.power_font = heading(28)
            self.power_small = body(13)
    LR.__init__ = init
