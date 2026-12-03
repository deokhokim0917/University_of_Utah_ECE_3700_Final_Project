"""Swap in a redrawn character sheet (same poses, same frame order, new drawing).

Every frame of the new sheet is found from the drawing itself, matched to the same
pose of the old sheet, and given a pivot (feet), hand/head anchors and scale so the
character stands in the same place at the same on-screen height as before.
The old sheet is kept as assets/<name>_old.png and the layout entry is updated.

usage: python tools/replace_sheet.py prof_bellows NEW_SHEET.png
"""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_xmas_sheets import ALPHA, bbox, feet_x, find_figures, match_cells   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')


def replace(name, new_path):
    layout_path = os.path.join(ASSETS, 'layout.json')
    layout = json.load(open(layout_path))
    meta = layout[name]
    old_path = os.path.join(ASSETS, name + '.png')
    orig = np.array(Image.open(old_path).convert('RGBA'))
    new = np.array(Image.open(new_path).convert('RGBA'))
    new[..., 3][new[..., 3] < 60] = 0
    ocw, och = meta['cell']
    cols = meta['cols']
    order = sorted(range(len(meta['rects'])), key=lambda j: meta['rects'][j][1] + meta['rects'][j][3])
    row_id, r, last = {}, 0, None
    for j in order:
        fy = meta['rects'][j][1] + meta['rects'][j][3]
        if last is not None and fy - last > och * .45:
            r += 1
        row_id[j] = r
        last = fy
    cells = [(int((rx + rw / 2) // ocw), row_id[j]) for j, (rx, ry, rw, rh) in enumerate(meta['rects'])]
    rows = r + 1
    ncw, nch = new.shape[1] / cols, new.shape[0] / rows
    assign = match_cells(cells, find_figures(new[..., 3] >= ALPHA), ncw, nch)
    rects, pivots, scales, anchors = [], [], [], []
    clean = np.zeros_like(new)
    missing = 0
    for i, (rx, ry, rw, rh) in enumerate(meta['rects']):
        omask = orig[ry:ry + rh, rx:rx + rw, 3] >= ALPHA
        ob = bbox(omask)
        fig = assign.get(i)
        sc = meta['scales'][i] if meta.get('scales') else 1.0
        if fig is None or ob is None:
            missing += 1
            rects.append([0, 0, 1, 1]); pivots.append([0, 0]); scales.append(sc); anchors.append(meta['anchors'][i])
            continue
        (gx, gy, gx1, gy1), m = fig
        nb = bbox(m)
        k = (nb[3] - nb[1]) / max(1, ob[3] - ob[1])            # same on-screen height as the old frame
        px, py = meta['pivots'][i]
        ofx, oby = feet_x(omask, ob), ob[3]
        nfx, nby = feet_x(m, nb), nb[3]
        rects.append([int(gx), int(gy), int(gx1 - gx), int(gy1 - gy)])
        pivots.append([round(nfx + (px - ofx) * k, 2), round(nby + (py - oby) * k, 2)])
        scales.append(round(sc / k, 6))
        anchors.append([[round(nfx + (ax - ofx) * k, 2), round(nby + (ay - oby) * k, 2)] for ax, ay in meta['anchors'][i]])
        region = new[gy:gy1, gx:gx1].copy()
        region[..., 3] = np.where(m, region[..., 3], 0)
        clean[gy:gy1, gx:gx1] = np.where(region[..., 3:4] > 0, region, clean[gy:gy1, gx:gx1])
    keep = os.path.join(ASSETS, name + '_old.png')
    if not os.path.isfile(keep):
        shutil.copy(old_path, keep)
        layout[name + '_old'] = meta
    Image.fromarray(clean).save(old_path)
    meta = dict(meta)
    meta.update(rects=rects, pivots=pivots, scales=scales, anchors=anchors, cell=[ncw, nch])
    layout[name] = meta
    json.dump(layout, open(layout_path, 'w'))
    print('%s: %d frames placed, %d missing' % (name, len(rects) - missing, missing))


if __name__ == '__main__':
    replace(sys.argv[1], sys.argv[2])
