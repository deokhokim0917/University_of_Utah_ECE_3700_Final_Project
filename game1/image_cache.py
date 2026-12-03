"""Shared image loading for Game 1: each PNG is read from disk once per run.

* ``load(path)`` returns one converted surface per file, shared by every caller.  Callers
  slice/scale/flip into their own surfaces and never draw into or re-alpha the shared one.
* ``prefetch(paths)`` decodes files on a background thread (pygame releases the GIL while
  decoding PNGs), so character sheets are ready before a fight without blocking the menu.
  Conversion (``convert_alpha``) always happens on the main thread inside ``load``.
"""
import threading
from pathlib import Path
import pygame as pg

_lock = threading.Lock()
_raw = {}            # path -> decoded (unconverted) surface from the prefetch thread
_events = {}         # path -> Event set when its prefetch finished
_converted = {}      # path -> converted shared surface
stats = {'disk_reads': 0, 'hits': 0, 'prefetched': 0}


def _key(path):
    return str(Path(path).resolve())


def prefetch(paths):
    """Start decoding `paths` in the background (files already queued/loaded are skipped)."""
    todo = []
    with _lock:
        for path in paths:
            key = _key(path)
            if key in _converted or key in _raw or key in _events or not Path(key).is_file():
                continue
            _events[key] = threading.Event()
            todo.append(key)
    if not todo:
        return None

    def work():
        for key in todo:
            try:
                surface = pg.image.load(key)
            except (OSError, pg.error):
                surface = None
            with _lock:
                _raw[key] = surface
                if surface is not None:
                    stats['disk_reads'] += 1
                    stats['prefetched'] += 1
            _events[key].set()

    thread = threading.Thread(target=work, name='game1-asset-prefetch', daemon=True)
    thread.start()
    return thread


def ready(path):
    """True when load(path) will not touch the disk or wait on the prefetch thread."""
    key = _key(path)
    if key in _converted:
        return True
    event = _events.get(key)
    return event is not None and event.is_set()


def load(path, alpha=True):
    """The shared converted surface for `path` (raises OSError/pygame.error like image.load)."""
    key = _key(path)
    hit = _converted.get(key)
    if hit is not None:
        stats['hits'] += 1
        return hit
    event = _events.get(key)
    if event is not None:
        event.wait()                      # the prefetch thread is decoding it right now
    with _lock:
        raw = _raw.pop(key, None)
        _events.pop(key, None)
    if raw is None:
        raw = pg.image.load(key)
        stats['disk_reads'] += 1
    if pg.display.get_surface() is not None:
        raw = raw.convert_alpha() if alpha else raw.convert()
    _converted[key] = raw
    return raw


def clear():
    """Testing helper: forget every cached surface."""
    with _lock:
        _raw.clear()
        _converted.clear()
        for event in _events.values():
            event.set()
        _events.clear()
