"""Small caches for drawing that repeats every frame.

Text, translucent panels and scratch layers used to be rebuilt 15-45 times per frame.
These helpers return the very same pixels, made once and reused, so screens look exactly
as before but cost far less to draw.
Rule: never draw onto a surface returned by text() or box(); they are shared.
"""
import pygame

_TEXT = {}
_BOX = {}
_SCRATCH = {}
TEXT_LIMIT = 1500


def text(font, msg, color, aa=True):
    """font.render(), cached by font, text and color"""
    key = (font, msg, aa, tuple(color))
    im = _TEXT.get(key)
    if im is None:
        if len(_TEXT) > TEXT_LIMIT:            # many changing numbers (timers, scores): start fresh
            _TEXT.clear()
        im = _TEXT[key] = font.render(msg, aa, color)
    return im


def box(size, rgba, radius=0):
    """a translucent rounded rectangle on a transparent surface"""
    key = (tuple(size), tuple(rgba), radius)
    s = _BOX.get(key)
    if s is None:
        s = pygame.Surface(size, pygame.SRCALPHA)
        if radius:
            pygame.draw.rect(s, rgba, s.get_rect(), border_radius=radius)
        else:
            s.fill(rgba)
        _BOX[key] = s
    return s


def scratch(name, size):
    """a reusable transparent layer, cleared before use (one per drawing spot)"""
    s = _SCRATCH.get(name)
    if s is None or s.get_size() != tuple(size):
        s = _SCRATCH[name] = pygame.Surface(size, pygame.SRCALPHA)
    else:
        s.fill((0, 0, 0, 0))
    return s
