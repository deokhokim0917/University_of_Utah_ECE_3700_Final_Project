"""Prepare the art for pop quizzes, circuit blocks, snow day, the story scenes and the cards.

Crops each drawing to its content, splits the icon/stamp rows into single images and
resizes everything to the size the game uses, writing assets/events/*.png.

usage: python tools/build_event_art.py SOURCE_FOLDER
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'events')
W, H = 1280, 820


def trim(im, alpha=24):
    a = np.array(im)[..., 3]
    ys, xs = np.nonzero(a >= alpha)
    return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def fit_width(im, width):
    return im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


def split_row(im, names, alpha=40):
    """split a row of separate drawings at the empty columns between them"""
    a = np.array(im)[..., 3] >= alpha
    on = a.any(0)
    spans, start = [], None
    for x, v in enumerate(list(on) + [False]):
        if v and start is None:
            start = x
        elif not v and start is not None:
            spans.append([start, x]); start = None
    # glue tiny gaps (a halo or a separate spark of the same icon) onto their neighbour
    while len(spans) > len(names):
        gaps = [spans[i + 1][0] - spans[i][1] for i in range(len(spans) - 1)]
        i = int(np.argmin(gaps))
        spans[i] = [spans[i][0], spans[i + 1][1]]
        del spans[i + 1]
    assert len(spans) == len(names), (names, spans)
    out = {}
    for name, (x0, x1) in zip(names, spans):
        out[name] = trim(im.crop((x0, 0, x1, im.height)), 20)
    return out


def cover(im, size):
    """fill size exactly (centre crop), like a full-screen background"""
    w, h = size
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def build(src):
    os.makedirs(OUT, exist_ok=True)
    load = lambda n: Image.open(os.path.join(src, n)).convert('RGBA')
    fit_width(trim(load('quiz_board.png')), 1040).save(os.path.join(OUT, 'quiz_board.png'))
    for name, im in split_row(load('quiz_stamps.png'), ['stamp_right', 'stamp_wrong', 'stamp_star']).items():
        fit_width(im, 220).save(os.path.join(OUT, name + '.png'))
    icons = split_row(load('circuit_icons.png'), ['resistor', 'capacitor', 'led', 'led_on', 'battery', 'spark'], 30)
    for name, im in icons.items():
        side = max(im.width, im.height)
        sq = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        sq.resize((96, 96), Image.LANCZOS).save(os.path.join(OUT, 'icon_' + name + '.png'))
    fit_width(trim(load('snow_day_sign.png')), 760).save(os.path.join(OUT, 'snow_sign.png'))
    for i, name in enumerate(('story_1_first_day', 'story_2_midterm_panic', 'story_3_lab_night', 'story_4_winter_break'), 1):
        cover(Image.open(os.path.join(src, name + '.png')).convert('RGB'), (W, H)).save(os.path.join(OUT, 'story_%d.png' % i))
    for key in ('benoit', 'bellows', 'bhutta', 'habtamu', 'fatemeh', 'deokho', 'junho', 'back'):
        fit_width(load('card_%s.png' % key), 520).save(os.path.join(OUT, 'card_%s.png' % key))
    print('event art written to', OUT)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'art_source'))
