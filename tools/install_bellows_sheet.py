"""Put the tall-proportion Dr. Bellows drawing into the partner's Tetris (2026-12-02).

The earlier sheet had a much bigger head than the other professors.  The new one has the same 54
poses in the same order (6 x 9).  Rebuilds tetris_premium/assets/prof_bellows.png and his entry in
layout.json from the files in arcade_assets/incoming:
  prof_bellows_new.webp                        the new drawing
  prof_bellows_old.png, tetris_layout_old.json the partner's originals (copy back to undo)

usage: py -3.12 tools/install_bellows_sheet.py
"""
import json
import os
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame as pg

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'arcade_assets' / 'incoming'
ASSETS = ROOT / 'tetris_premium' / 'assets'
ALPHA = 110
HEIGHT = 165.0                       # on-screen standing height of every professor at scale 1
# How tall he stands in each row of the drawing (the rows were not all drawn at one size).
STANDING = (165, 162.5, 152, 154, 153, 152, 148, 148, 140.5)


def figures(sheet):
    boxes = []
    for blob in pg.mask.from_surface(sheet, ALPHA).connected_components(1500):
        rects = blob.get_bounding_rects()
        boxes.append((rects[0].unionall(rects[1:]), blob))
    boxes.sort(key=lambda b: b[0].bottom)
    rows = [sorted(boxes[i:i + 6], key=lambda b: b[0].x) for i in range(0, len(boxes), 6)]
    assert len(boxes) == 54, len(boxes)
    return [b for row in rows for b in row]


def feet_x(mask, box):
    """Middle of the shoes, in sheet pixels."""
    band = [x for x in range(box.x, box.right)
            if any(mask.get_at((x, y)) for y in range(box.bottom - max(3, box.h // 14), box.bottom))]
    return (band[0] + band[-1] + 1) / 2


def main():
    pg.init()
    pg.display.set_mode((8, 8))
    new = pg.image.load(str(SOURCE / 'prof_bellows_new.webp')).convert_alpha()
    new = pg.mask.from_surface(new, 31).to_surface(setsurface=new, unsetcolor=(0, 0, 0, 0))   # no faint haze
    old = pg.image.load(str(SOURCE / 'prof_bellows_old.png')).convert_alpha()
    old_meta = json.loads((SOURCE / 'tetris_layout_old.json').read_text())['prof_bellows']
    old_mask = pg.mask.from_surface(old, ALPHA)
    clean = pg.Surface(new.get_size(), pg.SRCALPHA)
    rects, pivots, scales, anchors = [], [], [], []
    for i, (box, blob) in enumerate(figures(new)):
        ox, oy, ow, oh = old_meta['rects'][i]
        opx, opy = old_meta['pivots'][i]
        scale = HEIGHT / STANDING[i // 6]
        ratio = old_meta['scales'][i] / scale                  # old sheet pixels -> new sheet pixels
        offset = opx - (feet_x(old_mask, pg.Rect(ox, oy, ow, oh)) - ox)
        frame = box.inflate(2, 2).clip(new.get_rect())         # keep the soft outline
        dx, dy = box.x - frame.x, box.y - frame.y
        clean.blit(new, frame, frame)
        rects.append(list(frame))
        scales.append(round(scale, 6))
        pivots.append([round(feet_x(blob, box) - frame.x + offset * ratio, 2), round(box.h + dy + (opy - oh) * ratio, 2)])
        fractions = [(ax / ow, ay / oh) for ax, ay in old_meta['anchors'][i]]
        anchors.append([[round(dx + fx * box.w, 2), round(dy + fy * box.h, 2)] for fx, fy in fractions])
    pg.image.save(clean, str(ASSETS / 'prof_bellows.png'))
    layout = json.loads((ASSETS / 'layout.json').read_text())
    layout['prof_bellows'] = dict(old_meta, rects=rects, pivots=pivots, scales=scales, anchors=anchors,
                                  cell=[new.get_width() / 6, new.get_height() / 9])
    (ASSETS / 'layout.json').write_text(json.dumps(layout))
    print('installed', len(rects), 'frames')


if __name__ == '__main__':
    main()
