"""Disk cache of SCALED animation frames for the large named-animation packs (Task 13).

Why: measured with game1/tools/measure_startup.py, building a character's visuals before a
fight took 1-3.5 s, ~70 % of it decoding the full-size (768-1024 px) source PNGs that are then
shrunk to ~1/3.4 of their size.  This cache keeps exactly what the renderer would have
produced (same smoothscale, same scale, optional crop to the visible pixels) as one small
PNG strip per animation, so later loads decode ~10x fewer pixels.

It is a derived, disposable cache of the existing artwork (no new artwork): it is created on
the first run (and warmed on a background thread while the menu is open), validated against
the source files' sizes, rebuilt automatically when a source changes, and can be deleted at
any time.  Location: $GAME1_FRAME_CACHE, else game1/.frame_cache, else the system temp
folder if the game folder is read-only.
"""
import json
import os
import tempfile
import threading
import zlib
from pathlib import Path
import pygame as pg

VERSION = 1
_lock = threading.Lock()
_index = {}            # pack root -> dict(key -> entry)
_dirs = {}             # pack root -> cache dir actually used
stats = {'hits': 0, 'builds': 0, 'warm_built': 0}
_gate = threading.Event()   # set while background warm-up may run (menus); see allow_background
_gate.set()


def disabled():
    return os.environ.get('GAME1_FRAME_CACHE', '').lower() == 'off'


def _base_dir():
    env = os.environ.get('GAME1_FRAME_CACHE')
    if env:
        return Path(env)
    return Path(__file__).resolve().parent / '.frame_cache'


def _pack_dir(root):
    root = Path(root)
    with _lock:
        cached = _dirs.get(str(root))
    if cached is not None:
        return cached
    for base in (_base_dir(), Path(tempfile.gettempdir()) / 'game1_frame_cache'):
        path = base / root.name
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / '.write_test'
            probe.write_text('ok'); probe.unlink()
            break
        except OSError:
            continue
    else:
        path = None
    with _lock:
        _dirs[str(root)] = path
    return path


def _load_index(root):
    key = str(root)
    with _lock:
        if key in _index:
            return _index[key]
    directory = _pack_dir(root)
    data = {}
    if directory is not None:
        try:
            data = json.loads((directory / 'index.json').read_text())
            if data.get('_version') != VERSION:
                data = {}
        except (OSError, ValueError):
            data = {}
    data['_version'] = VERSION
    with _lock:
        _index.setdefault(key, data)
        return _index[key]


def _save_index(root):
    directory = _pack_dir(root)
    if directory is None:
        return
    with _lock:
        text = json.dumps(_index[str(root)])
    tmp = directory / f'index.{os.getpid()}.{threading.get_ident()}.tmp'
    try:
        tmp.write_text(text)
        os.replace(tmp, directory / 'index.json')
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def _key(files, sx, sy, crop):
    digest = zlib.crc32('|'.join(files).encode())
    return f'{files[0]}|{len(files)}|{digest:08x}|{sx:.5f}|{sy:.5f}|{int(bool(crop))}'


def _sources(root, files):
    out = []
    for f in files:
        try:
            out.append(os.path.getsize(Path(root) / f))
        except OSError:
            out.append(-1)
    return out


def _build(root, files, sx, sy, crop):
    """Decode + scale (+ crop) exactly like the renderers did, on any thread (no convert)."""
    frames = []
    for f in files:
        image = pg.image.load(str(Path(root) / f))
        size = (max(1, round(image.get_width() * sx)), max(1, round(image.get_height() * sy)))
        if image.get_bitsize() not in (24, 32):
            full = pg.Surface(image.get_size(), pg.SRCALPHA, 32)
            full.blit(image, (0, 0))
            image = full
        image = pg.transform.smoothscale(image, size)
        offset = (0, 0)
        if crop:
            box = image.get_bounding_rect(min_alpha=1)
            if box.width and box.height:
                image = image.subsurface(box).copy()
                offset = (box.x, box.y)
        frames.append((image, offset))
    return frames


def _write_strip(root, key, frames, files):
    directory = _pack_dir(root)
    if directory is None:
        return
    width = sum(img.get_width() for img, _ in frames)
    height = max(img.get_height() for img, _ in frames)
    strip = pg.Surface((max(1, width), max(1, height)), pg.SRCALPHA, 32)
    rects, x = [], 0
    for img, _ in frames:
        strip.blit(img, (x, 0))
        rects.append((x, 0, img.get_width(), img.get_height()))
        x += img.get_width()
    name = f'{zlib.crc32(key.encode()):08x}.png'
    tmp = directory / f'{name}.{os.getpid()}.{threading.get_ident()}.tmp.png'
    try:
        pg.image.save(strip, str(tmp))
        os.replace(tmp, directory / name)
    except (OSError, pg.error):
        try:
            tmp.unlink()
        except OSError:
            pass
        return
    entry = {'strip': name, 'rects': rects, 'offsets': [list(o) for _, o in frames],
             'sources': _sources(root, files)}
    with _lock:
        _index[str(root)][key] = entry
    _save_index(root)


_strips = {}           # strip path -> decoded surface, filled by prefetch_root() (used once, then freed)


def prefetch_root(root):
    """Decode every cached strip of one pack on a background thread.

    Called when a fighter is picked, so building its visuals at the VS screen only converts
    ready surfaces instead of decoding ~70-160 PNG strips on the main thread (a visible freeze).
    """
    def work():
        if disabled():
            return
        index = _load_index(root)
        directory = _pack_dir(root)
        if directory is None:
            return
        with _lock:
            names = [e['strip'] for k, e in index.items() if k != '_version' and isinstance(e, dict)]
        for name in names:
            path = str(directory / name)
            with _lock:
                if path in _strips:
                    continue
            try:
                surface = pg.image.load(path)
            except (OSError, pg.error):
                continue
            with _lock:
                _strips.setdefault(path, surface)
    thread = threading.Thread(target=work, name='game1-frame-cache-prefetch', daemon=True)
    thread.start()
    return thread


def forget_prefetched():
    """Drop decoded strips that were never used (e.g. a pick that was cancelled)."""
    with _lock:
        _strips.clear()


def _read(root, key, files):
    index = _load_index(root)
    with _lock:
        entry = index.get(key)
    directory = _pack_dir(root)
    if entry is None or directory is None or entry.get('sources') != _sources(root, files):
        return None
    path = str(directory / entry['strip'])
    with _lock:
        strip = _strips.pop(path, None)
    if strip is None:
        try:
            strip = pg.image.load(path)
        except (OSError, pg.error):
            return None
    return strip, entry


def scaled_frames(root, files, sx, sy=None, crop=False, persist=True):
    """[(surface, (crop_x, crop_y))] for `files` (paths relative to `root`), converted for display.

    Identical pixels to ``smoothscale(load(file), round(size * scale))`` (+ crop to the visible
    rect); (crop_x, crop_y) is the surface's top-left inside the full scaled canvas.
    """
    sy = sx if sy is None else sy
    files = list(files)
    convert = pg.display.get_surface() is not None
    if not persist or disabled():
        frames = _build(root, files, sx, sy, crop)
        return [(img.convert_alpha(), o) for img, o in frames] if convert else frames
    key = _key(files, sx, sy, crop)
    cached = _read(root, key, files)
    if cached is not None:
        strip, entry = cached
        if convert:
            strip = strip.convert_alpha()
        stats['hits'] += 1
        return [(strip.subsurface(pg.Rect(r)).copy(), tuple(o)) for r, o in zip(entry['rects'], entry['offsets'])]
    frames = _build(root, files, sx, sy, crop)
    stats['builds'] += 1
    # A load that misses the cache costs exactly what it did before the cache existed: the
    # entry is NOT encoded here (PNG encoding on the main thread / during a fight would cost
    # more than it saves).  The menu-time warm-up thread (warm()) writes it instead.
    if convert:
        frames = [(img.convert_alpha(), o) for img, o in frames]
    return frames


def allow_background(allowed):
    """app.py: let the warm-up thread work only on menu screens (never during a fight)."""
    if allowed:
        _gate.set()
    else:
        _gate.clear()


def warm(plans):
    """Build missing cache entries on a background thread (plans: [(root, files, sx, sy, crop)])."""
    def work():
        if disabled():
            return
        for root, files, sx, sy, crop in plans:
            _gate.wait()
            key = _key(list(files), sx, sy if sy is not None else sx, crop)
            try:
                if _read(root, key, list(files)) is not None:
                    continue
                frames = _build(root, list(files), sx, sy if sy is not None else sx, crop)
                _write_strip(root, key, frames, list(files))
                stats['warm_built'] += 1
            except (OSError, pg.error, ValueError):
                continue
    thread = threading.Thread(target=work, name='game1-frame-cache-warm', daemon=True)
    thread.start()
    return thread
