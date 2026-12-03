"""Line up the Santa-hat character sheets with the original animation sheets.

The generated sheets keep the same grid and frame order as the originals but the
characters are drawn a little smaller (to leave room for the hats) and the canvas
size differs. For every frame this script
  * finds the frame's grid cell from the original atlas rectangle,
  * crops the matching cell of the Christmas sheet to its drawing,
  * measures how much smaller the character is (from the body below the head, so the
    hat does not count),
  * moves the feet pivot, hand/head anchors and per-frame scale so the character stands
    in exactly the same place and size as before.
Output: assets/xmas/<name>.png (cleaned alpha) and assets/xmas/layout.json.

usage: python tools/build_xmas_sheets.py SOURCE_FOLDER
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')
NAMES = ('prof_bellows', 'prof_benoit', 'prof_bhutta', 'prof_fatemeh', 'prof_habtamu', 'me', 'junho', 'students')
ALPHA = 110          # pixels at least this opaque count as the drawing


def bbox(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def feet_x(mask, b):
    x0, y0, x1, y1 = b
    band = mask[max(y0, y1 - max(3, (y1 - y0) // 14)):y1, x0:x1]
    xs = np.nonzero(band.any(0))[0]
    return x0 + (xs.min() + xs.max() + 1) / 2.0 if len(xs) else (x0 + x1) / 2.0


def lower_width(mask, b, height):
    x0, y0, x1, y1 = b
    top = int(max(y0, y1 - height))
    region = mask[top:y1, x0:x1]
    cols = np.nonzero(region.sum(0) >= 2)[0]
    return (cols.max() - cols.min() + 1) if len(cols) else (x1 - x0)


def biggest_blob(mask):
    """keep the character: the largest drawing in the cell plus pieces right next to it
    (pom-poms, held items); drops slivers of the neighbouring frames along the cell edges"""
    from scipy import ndimage
    lab, n = ndimage.label(mask)
    if n == 0:
        return mask
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    main = int(np.argmax(sizes)) + 1
    keep = lab == main
    mb = bbox(keep)
    h, w = mask.shape
    for j, box in enumerate(ndimage.find_objects(lab), start=1):
        if j == main or sizes[j - 1] < 12:
            continue
        ys, xs = box
        touches_edge = ys.start == 0 or xs.start == 0 or ys.stop == h or xs.stop == w
        near = (xs.start < mb[2] + 8 and xs.stop > mb[0] - 8 and ys.start < mb[3] + 8 and ys.stop > mb[1] - 8)
        if near and not touches_edge:
            keep |= lab == j
    return keep


def match_scale(omask, ob, nmask, nb, ofx, nfx, guess):
    """size of the new drawing relative to the original, found by overlaying the body
    below the head (the part the hat cannot change) at many sizes"""
    oh, ow = ob[3] - ob[1], ob[2] - ob[0]
    y0 = int(ob[3] - oh * .66)
    m = ow // 2 + 4                                   # look beside the body too, so "too big" is penalised
    padded = np.pad(omask, ((0, 0), (m, m)))
    ys, xs = np.mgrid[y0:ob[3], ob[0] - m:ob[2] + m]
    target = padded[y0:ob[3], ob[0]:ob[2] + 2 * m]
    best, best_k = -1, guess
    for k in np.arange(guess * .7, guess * 1.3, .005):
        sx = np.round(nfx + (xs + .5 - ofx) * k).astype(int)
        sy = np.round(nb[3] - 1 + (ys + .5 - ob[3]) * k).astype(int)
        ok = (sx >= 0) & (sy >= 0) & (sx < nmask.shape[1]) & (sy < nmask.shape[0])
        got = np.zeros_like(target)
        got[ok] = nmask[sy[ok], sx[ok]]
        inter = (got & target).sum()
        union = (got | target).sum()
        iou = inter / max(1, union)
        if iou > best:
            best, best_k = iou, k
    return float(best_k), best


def find_figures(mask):
    """every character drawing on the sheet: big blobs, with small pieces (pom-poms, bells,
    held cups) joined to the nearest big blob"""
    from scipy import ndimage
    lab, n = ndimage.label(mask)
    boxes = ndimage.find_objects(lab)
    sizes = np.array(ndimage.sum(mask, lab, range(1, n + 1)))
    big_cut = np.median(sorted(sizes)[-60:]) * .12 if n else 0
    big = [j for j in range(n) if sizes[j] >= big_cut]
    owner = {j: [j] for j in big}
    for j in range(n):
        if j in owner or sizes[j] < 6:
            continue
        ys, xs = boxes[j]
        best, dist = None, 1e9
        for k in big:
            ky, kx = boxes[k]
            dx = max(0, kx.start - xs.stop, xs.start - kx.stop)
            dy = max(0, ky.start - ys.stop, ys.start - ky.stop)
            d = max(dx, dy)
            if d < dist:
                best, dist = k, d
        if best is not None and dist <= 18:
            owner[best].append(j)
    figs = []
    for k, parts in owner.items():
        x0 = min(boxes[j][1].start for j in parts); x1 = max(boxes[j][1].stop for j in parts)
        y0 = min(boxes[j][0].start for j in parts); y1 = max(boxes[j][0].stop for j in parts)
        sub = np.isin(lab[y0:y1, x0:x1], [j + 1 for j in parts])
        figs.append(((x0, y0, x1, y1), sub))
    return figs


def match_cells(cells, figures, ncw, nch):
    """give every original frame the drawing in the same row/column of the new sheet;
    rows are found from the drawings themselves because generated rows drift"""
    if not figures:
        return {}
    feet = sorted(((f[0][3], idx) for idx, f in enumerate(figures)))
    rows, current = [], [feet[0]]
    for y, idx in feet[1:]:
        if y - current[-1][0] > nch * .45:
            rows.append(current); current = []
        current.append((y, idx))
    rows.append(current)
    orig_rows = sorted(set(cy for cx, cy in cells))
    if len(rows) != len(orig_rows):
        # fall back to the plain grid position of the feet
        print('    note: %d rows drawn, %d expected; using grid rows' % (len(rows), len(orig_rows)))
        row_of = {idx: int(figures[idx][0][3] // nch) for idx in range(len(figures))}
        row_map = {r: r for r in orig_rows}
    else:
        row_of = {idx: r for r, grp in zip(orig_rows, rows) for _, idx in grp}
        row_map = {r: r for r in orig_rows}
    by_cell = {}
    for idx, f in enumerate(figures):
        (x0, y0, x1, y1), _ = f
        col = int(((x0 + x1) / 2) // ncw)
        by_cell.setdefault((col, row_of[idx]), []).append(idx)
    out = {}
    for i, (cx, cy) in enumerate(cells):
        cand = by_cell.get((cx, row_map[cy]))
        if cand:
            idx = max(cand, key=lambda j: figures[j][1].sum())
            out[i] = figures[idx]
    return out


def build(src_dir):
    layout = json.load(open(os.path.join(ASSETS, 'layout.json')))
    out_dir = os.path.join(ASSETS, 'xmas')
    os.makedirs(out_dir, exist_ok=True)
    result = {}
    for name in NAMES:
        path = os.path.join(src_dir, name + '_xmas.png')
        if not os.path.isfile(path):
            print('skip', name, '(no file)')
            continue
        meta = layout[name]
        orig = np.array(Image.open(os.path.join(ASSETS, name + '.png')).convert('RGBA'))
        new = np.array(Image.open(path).convert('RGBA'))
        new[..., 3][new[..., 3] < 60] = 0                      # remove the faint haze
        ocw, och = meta['cell']
        cols = meta['cols']
        rows = round(orig.shape[0] / och)
        ncw, nch = new.shape[1] / cols, new.shape[0] / rows
        figures = find_figures(new[..., 3] >= ALPHA)
        # which grid cell does each original frame sit in?
        # rows from the feet of the original frames (a lying-down frame sits low in its cell)
        order = sorted(range(len(meta['rects'])), key=lambda j: meta['rects'][j][1] + meta['rects'][j][3])
        row_id, r, last = {}, 0, None
        for j in order:
            fy = meta['rects'][j][1] + meta['rects'][j][3]
            if last is not None and fy - last > och * .45:
                r += 1
            row_id[j] = r
            last = fy
        cells = [(int((rx + rw / 2) // ocw), row_id[j]) for j, (rx, ry, rw, rh) in enumerate(meta['rects'])]
        assign = match_cells(cells, figures, ncw, nch)
        frames = []
        for i, (rx, ry, rw, rh) in enumerate(meta['rects']):
            omask = orig[ry:ry + rh, rx:rx + rw, 3] >= ALPHA
            ob = bbox(omask)
            fig = assign.get(i)
            if fig is None:
                frames.append((i, ob, omask, None, None, (0, 0)))
                continue
            (x0, y0, x1, y1), m = fig
            frames.append((i, ob, omask, bbox(m), m, (x0, y0)))
        # first guess: how much smaller the whole drawing is, ignoring height (hats add height)
        guess = np.median([(f[3][2] - f[3][0]) / max(1, f[1][2] - f[1][0]) for f in frames if f[1] and f[3]])
        rects, pivots, scales, anchors = [], [], [], []
        canvas_rects = []
        ks, fits = [], []
        for i, ob, omask, nb, nmask, origin in frames:
            k, fit = guess, 0
            if ob and nb:
                k, fit = match_scale(omask, ob, nmask, nb, feet_x(omask, ob), feet_x(nmask, nb), guess)
            ks.append(k); fits.append(fit)
        # The overlay gives the sheet's overall size. Per frame, follow the drawn height so every frame
        # keeps the on-screen height the original frame had (the hat adds a similar share in every frame).
        ks = np.array(ks)
        sheet_k = float(np.median(ks))
        ratio = np.array([((f[3][3] - f[3][1]) / max(1, f[1][3] - f[1][1])) if f[1] and f[3] else np.nan for f in frames])
        med = float(np.nanmedian(ratio))
        # Every frame is drawn so that the character WITH the hat stands 12% taller than the original
        # frame did: the body ends up the same size and the hat sits on top.
        # The overlay of the body (below the head) sets the size, so the body matches the original
        # and the hat simply sits on top. Per frame, follow the drawn height so poses keep their size.
        overlay_k = sheet_k
        ks = np.where(np.isnan(ratio), med, ratio) * overlay_k / med
        sheet_k = float(np.median(ks))
        ks = np.clip(ks, sheet_k * .8, sheet_k * 1.2)     # lying-down frames etc. must not jump in size
        for (i, ob, omask, nb, nmask, origin), k in zip(frames, ks):
            rx, ry, rw, rh = meta['rects'][i]
            px, py = meta['pivots'][i]
            sc = meta['scales'][i] if meta.get('scales') else 1.0
            if not (ob and nb):
                rects.append([0, 0, 1, 1]); pivots.append([0, 0]); scales.append(sc); anchors.append(meta['anchors'][i])
                continue
            ofx, oby = feet_x(omask, ob), ob[3]
            nfx, nby = feet_x(nmask, nb), nb[3]
            pad = 2
            x0, y0 = max(0, nb[0] - pad), max(0, nb[1] - pad)
            x1, y1 = min(nmask.shape[1], nb[2] + pad), min(nmask.shape[0], nb[3] + pad)
            gx, gy = origin[0] + x0, origin[1] + y0
            rects.append([int(gx), int(gy), int(x1 - x0), int(y1 - y0)])
            canvas_rects.append((gx, gy, x1 - x0, y1 - y0, nmask[y0:y1, x0:x1]))
            # same feet position and size as the original frame
            pivots.append([round(nfx + (px - ofx) * k - x0, 2), round(nby + (py - oby) * k - y0, 2)])
            scales.append(round(sc / k, 6))
            anchors.append([[round(nfx + (ax - ofx) * k - x0, 2), round(nby + (ay - oby) * k - y0, 2)]
                            for ax, ay in meta['anchors'][i]])
        # write a clean sheet: only the kept drawing of every frame
        clean = np.zeros_like(new)
        for gx, gy, w, h, m in canvas_rects:
            region = new[gy:gy + h, gx:gx + w].copy()
            region[..., 3] = np.where(m, region[..., 3], 0)
            clean[gy:gy + h, gx:gx + w] = np.where(region[..., 3:4] > 0, region, clean[gy:gy + h, gx:gx + w])
        # The generated sheets have fewer pixels per character than the originals. Enlarge them once
        # here with a high-quality filter (plus light sharpening) so the game does not have to blow
        # them up with nearest-neighbour scaling, which looks blocky.
        from PIL import ImageFilter
        f = float(np.median(scales)) / float(np.median(meta['scales']))
        f = f if f > 1.03 else 1.0
        if f > 1.0:
            img = Image.fromarray(clean)
            big = img.resize((round(img.width * f), round(img.height * f)), Image.LANCZOS)
            r, g_, b, a = big.split()
            rgb = Image.merge('RGB', (r, g_, b)).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
            a = a.point(lambda v: 0 if v < 40 else v)
            big = Image.merge('RGBA', (*rgb.split(), a))
            big.save(os.path.join(out_dir, name + '.png'))
            rects = [[round(v * f) for v in rc] for rc in rects]
            pivots = [[round(v * f, 2) for v in pv] for pv in pivots]
            anchors = [[[round(v * f, 2) for v in pt] for pt in an] for an in anchors]
            scales = [round(v / f, 6) for v in scales]
            ncw, nch = ncw * f, nch * f
        else:
            Image.fromarray(clean).save(os.path.join(out_dir, name + '.png'))
        print('    enlarged x%.2f' % f)
        entry = dict(meta)
        entry.update(rects=rects, pivots=pivots, scales=scales, anchors=anchors, cell=[ncw, nch], xmas=True)
        result[name] = entry
        print('%-14s frames %2d   size vs original %.2f (min %.2f, max %.2f)  overlap %.2f' % (name, len(rects), sheet_k, ks.min(), ks.max(), float(np.median(fits))))
    json.dump(result, open(os.path.join(out_dir, 'layout.json'), 'w'))


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'art_source'))
