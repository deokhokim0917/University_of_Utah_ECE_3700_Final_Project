"""Prepare the Santa's Forge 2.0 art: cut the sheets into single sprites and size the backgrounds.

Sprites are found from the drawing (not from fixed cells, the generated sheets drift), grouped
into the grid cell their centre falls in, trimmed, and saved to assets/forge2/ together with
forge2/layout.json (size and feet pivot of each sprite).

usage: python tools/build_forge_art.py SOURCE_FOLDER
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'forge2')
W, H = 1280, 820

# file, columns, rows, names (left-to-right, top-to-bottom), width to save each sprite at (None = keep)
SHEETS = [
    ('santa_smith_poses.png', 6, 3, ['pump1', 'pump2', 'pump3', 'tongs1', 'tongs2', 'wipe',
                                     'raise', 'down', 'hit', 'dunk1', 'dunk2', 'proud',
                                     'cheer', 'thumbs', 'laugh', 'soot', 'scratch', 'wave'], None),
    ('forge_elves.png', 4, 3, ['bellows_idle', 'bellows_work', 'bellows_cheer', 'bellows_sleep',
                               'hammer_idle', 'hammer_work', 'hammer_cheer', 'hammer_sleep',
                               'polish_idle', 'polish_work', 'polish_cheer', 'polish_sleep'], None),
    ('forge_block_heat.png', 5, 1, ['heat0', 'heat1', 'heat2', 'heat3', 'heat4'], 300),
    ('forge_bellows.png', 3, 1, ['bellows_open', 'bellows_half', 'bellows_shut'], 520),
    ('forge_materials.png', 6, 1, ['coal', 'iron', 'ice', 'copper', 'gold', 'mint'], 112),
    ('forge_quality_stars.png', 4, 1, ['star0', 'star1', 'star2', 'star3'], 140),
    ('forge_ui_parts.png', 4, 2, ['dial', 'needle', 'hammer', 'tongs', 'barrel', 'steam', 'spark', 'frost'], None),
]
BACKGROUNDS = ['forge_station_heat', 'forge_station_anvil', 'forge_station_quench', 'forge_station_wrap',
               'forge_workshop_1', 'forge_workshop_2', 'forge_workshop_3', 'forge_showcase']


def cover(im, size):
    w, h = size
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def cut(path, cols, rows, names):
    im = Image.open(path).convert('RGBA')
    a = np.array(im)
    a[..., 3][a[..., 3] < 40] = 0
    mask = a[..., 3] > 0
    lab, n = ndimage.label(mask)
    boxes = ndimage.find_objects(lab)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    cw, ch = im.width / cols, im.height / rows
    cells = {}
    for j, box in enumerate(boxes):
        if sizes[j] < 25:
            continue
        ys, xs = box
        cx, cy = (xs.start + xs.stop) / 2, (ys.start + ys.stop) / 2
        key = (min(cols - 1, int(cx // cw)), min(rows - 1, int(cy // ch)))
        cells.setdefault(key, []).append(j + 1)
    out = {}
    for idx, name in enumerate(names):
        key = (idx % cols, idx // cols)
        parts = cells.get(key)
        assert parts, (path, name)
        m = np.isin(lab, parts)
        ys, xs = np.nonzero(m)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        sub = a[y0:y1, x0:x1].copy()
        sub[..., 3] = np.where(m[y0:y1, x0:x1], sub[..., 3], 0)
        crop = m[y0:y1, x0:x1]
        h = crop.shape[0]
        band = crop[int(h * .3):int(h * .6)]                # torso band: steady centre line for characters
        cols_on = np.nonzero(band.any(0))[0]
        pivot_x = float(np.median(np.nonzero(band)[1])) if len(cols_on) else crop.shape[1] / 2
        out[name] = (Image.fromarray(sub), pivot_x)
    return out


def build(src):
    os.makedirs(OUT, exist_ok=True)
    layout = {}
    for file, cols, rows, names, width in SHEETS:
        for name, (im, px) in cut(os.path.join(src, file), cols, rows, names).items():
            key = ('santa_' + name) if file.startswith('santa') else ('elf_' + name) if file.startswith('forge_elves') else name
            if width and im.width != width:
                k = width / im.width
                im = im.resize((width, max(1, round(im.height * k))), Image.LANCZOS)
                px *= k
            im.save(os.path.join(OUT, key + '.png'))
            layout[key] = {'size': [im.width, im.height], 'pivot': [round(px, 1), im.height]}
    for name in BACKGROUNDS:
        cover(Image.open(os.path.join(src, name + '.png')).convert('RGB'), (W, H)).save(os.path.join(OUT, name + '.png'))
    board = Image.open(os.path.join(src, 'forge_order_board.png')).convert('RGBA')
    bb = board.getchannel('A').point(lambda v: 255 if v > 30 else 0).getbbox()
    board = board.crop(bb)
    board.resize((900, round(board.height * 900 / board.width)), Image.LANCZOS).save(os.path.join(OUT, 'order_board.png'))
    json.dump(layout, open(os.path.join(OUT, 'layout.json'), 'w'), indent=0)
    print('forge art written:', len(layout), 'sprites')


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'art_source'))
