"""Optional generated art for the ECE SHOWDOWN screens (assets/showdown_ui/, see tools/install_showdown_art.py).

Every image is optional: when a file is missing, the caller keeps drawing its original look, so the
game never depends on these files.  Images are decoded and scaled once and cached.  Presentation only.
"""
from pathlib import Path
import pygame as pg
from common.settings import WIDTH, HEIGHT

ROOT = Path(__file__).resolve().parent / 'assets' / 'showdown_ui'
ANNOUNCE = {'round1': 'announce_round1.png', 'round2': 'announce_round2.png', 'final_round': 'announce_final_round.png',
            'fight': 'announce_fight.png', 'ko': 'announce_ko.png', 'you_win': 'announce_you_win.png',
            'you_lose': 'announce_you_lose.png', 'draw': 'announce_draw.png'}

_cache = {}


def _load(name):
    if name not in _cache:
        path = ROOT / name
        try:
            from . import image_cache                  # shares the background prefetch
            image = image_cache.load(path) if path.is_file() else None
        except (pg.error, OSError):
            image = None
        _cache[name] = image
    return _cache[name]


def _scaled(name, size):
    key = (name, size)
    if key not in _cache:
        image = _load(name)
        _cache[key] = None if image is None else pg.transform.smoothscale(image, size)
    return _cache[key]


def cover(name, size=(WIDTH, HEIGHT)):
    """The image scaled and centre-cropped to fill `size`, or None."""
    key = (name, 'cover', size)
    if key not in _cache:
        image = _load(name)
        if image is None:
            _cache[key] = None
        else:
            w, h = size
            k = max(w / image.get_width(), h / image.get_height())
            big = pg.transform.smoothscale(image, (max(w, round(image.get_width() * k)),
                                                   max(h, round(image.get_height() * k))))
            x, y = (big.get_width() - w) // 2, (big.get_height() - h) // 2
            _cache[key] = big.subsurface((x, y, w, h)).copy()
    return _cache[key]


def fit_width(name, width):
    """The image scaled to `width` (aspect kept), trimmed to its visible pixels, or None."""
    key = (name, 'width', width)
    if key not in _cache:
        image = _load(name)
        if image is None:
            _cache[key] = None
        else:
            box = image.get_bounding_rect(min_alpha=8)
            if box.width and box.height:
                image = image.subsurface(box)
            k = width / image.get_width()
            _cache[key] = pg.transform.smoothscale(image, (width, max(1, round(image.get_height() * k))))
    return _cache[key]


def fit_height(name, height):
    """The image scaled to `height` (aspect kept), trimmed to its visible pixels, or None."""
    key = (name, 'height', height)
    if key not in _cache:
        image = _load(name)
        if image is None:
            _cache[key] = None
        else:
            box = image.get_bounding_rect(min_alpha=8)
            if box.width and box.height:
                image = image.subsurface(box)
            k = height / image.get_height()
            _cache[key] = pg.transform.smoothscale(image, (max(1, round(image.get_width() * k)), height))
    return _cache[key]


def title_background():
    return cover('showdown_title_bg.png')


def vs_background():
    return cover('vs_background.png')


def logo(width):
    return fit_width('ece_showdown_logo.png', width)


def has_announce(kind):
    return _load(ANNOUNCE[kind]) is not None


def draw_announce(s, kind, center, width, age=None, life=None):
    """Blit an announcement (ROUND 1, FIGHT!, K.O. ...) centred at `center`.

    With `age`/`life` it slams in (scale 1.35 -> 1.0 over 0.18 s) and fades out over the last
    0.25 s.  Returns False when the image is missing so the caller can draw its text instead.
    """
    base = fit_width(ANNOUNCE[kind], width)
    if base is None:
        return False
    scale, alpha = 1.0, 255
    if age is not None:
        age = max(0.0, age)                     # never negative: a negative age blew the scale up
        k = min(1.0, age / .18)
        scale = 1.35 - .35 * (1 - (1 - k) ** 3)
        if life is not None and age > life - .25:
            alpha = int(255 * max(0.0, (life - age) / .25))
    image = base
    if scale != 1.0:
        image = pg.transform.smoothscale(base, (round(base.get_width() * scale), round(base.get_height() * scale)))
    if alpha < 255:
        image = image.copy()
        image.set_alpha(alpha)
    s.blit(image, image.get_rect(center=center))
    return True


# One-line winner quotes on the end-of-match victory screen (cosmetic).
WIN_QUOTES = {
    'professor_bhutta': ("Check your logic next time.", "No syntax errors in that fight."),
    'professor_benoit': ("I'd rather be riding my bicycle... but this was fun.", "Three strikes. Class dismissed."),
    'professor_habtamu': ("Talk to your partner next time, guys!", "ALLLL~~right, that's the lesson for today!"),
    'professor_bellows': ("Now, back to my research.", "That concept was very difficult... for you."),
    'professor_fatemeh': ("When in doubt, use KCL and KVL!", "Did you check the voltages?"),
    'deokho_kim': ("ATTENTION! Drop and give me twenty!", "Wrong answer. Again."),
    'junho': ("Always stay hydrated!", "I need some rest... after that win."),
}


def win_quote(character_id, seed=0):
    quotes = WIN_QUOTES.get(character_id, ("Good fight!",))
    return quotes[seed % len(quotes)]


def victory_background():
    return cover('victory_bg.png')


def round_kind(snapshot):
    """'round1', 'round2' or 'final_round' from the match score (first to two wins)."""
    w1, w2 = getattr(snapshot, 'wins1', 0), getattr(snapshot, 'wins2', 0)
    if w1 == 1 and w2 == 1:
        return 'final_round'
    return 'round2' if w1 + w2 >= 1 else 'round1'
