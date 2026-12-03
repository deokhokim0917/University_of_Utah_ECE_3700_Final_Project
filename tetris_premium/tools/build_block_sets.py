"""Cut the generated block-set sheets into clean tiles.

Each source sheet has 7 columns (cyan, yellow, purple, green, pink-red, blue, orange)
and 3 rows (upgrade levels 1-3). Tiles are found from the drawing itself (the sheets are
not on an exact grid), trimmed, made square and written as a tidy 7 x 3 grid of
TILE x TILE pixels to assets/blocks/<set>.png.

usage: python tools/build_block_sets.py SOURCE_FOLDER
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = {'candy': 'blocks_candy.png', 'ginger': 'blocks_gingerbread.png',
        'ornament': 'blocks_ornament.png', 'gift': 'blocks_giftwrap.png'}
TILE = 96


def runs(profile, want):
    """the `want` widest stretches where the profile is filled"""
    on = profile > profile.max() * .25
    spans, start = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            spans.append((start, i)); start = None
    spans = sorted(sorted(spans, key=lambda s: s[1] - s[0], reverse=True)[:want])
    return spans


def build(src):
    out = os.path.join(ROOT, 'assets', 'blocks')
    os.makedirs(out, exist_ok=True)
    for key, name in SETS.items():
        path = os.path.join(src, name)
        if not os.path.isfile(path):
            print('skip', key); continue
        im = np.array(Image.open(path).convert('RGBA'))
        solid = im[..., 3] >= 160
        cols = runs(solid.sum(0).astype(float), 7)
        rows = runs(solid.sum(1).astype(float), 3)
        assert len(cols) == 7 and len(rows) == 3, (key, len(cols), len(rows))
        sheet = Image.new('RGBA', (TILE * 7, TILE * 3), (0, 0, 0, 0))
        for r, (y0, y1) in enumerate(rows):
            for c, (x0, x1) in enumerate(cols):
                cell = im[y0:y1, x0:x1].copy()
                m = cell[..., 3] >= 160
                ys, xs = np.nonzero(m)
                cell = cell[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
                cell[..., 3] = np.where(cell[..., 3] >= 100, 255, 0)    # crisp edges, no haze
                h, w = cell.shape[:2]
                side = max(h, w)
                sq = np.zeros((side, side, 4), np.uint8)
                sq[(side - h) // 2:(side - h) // 2 + h, (side - w) // 2:(side - w) // 2 + w] = cell
                tile = Image.fromarray(sq).resize((TILE, TILE), Image.LANCZOS)
                sheet.paste(tile, (c * TILE, r * TILE))
        sheet.save(os.path.join(out, key + '.png'))
        print('%-9s tiles from %d x %d sheet' % (key, im.shape[1], im.shape[0]))


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'art_source'))
