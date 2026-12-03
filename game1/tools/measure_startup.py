"""Measure Game 1 startup and per-character loading with time.perf_counter() (Task 13).

Run from the project folder (one fresh process per measurement, so nothing is cached):
    py -3.12 -m game1.tools.measure_startup              # menu startup phases
    py -3.12 -m game1.tools.measure_startup --characters # + every character's fight loading
Add --headless to use SDL's dummy video/audio drivers (no window).
The scaled-frame cache (game1/frame_cache.py) is used when present: set
GAME1_FRAME_CACHE=off to measure without it, or point it at an empty folder to
measure a first (cold-cache) run.
"""
import argparse
import json
import os
import subprocess
import sys
import time


def phases(headless):
    t0 = time.perf_counter()
    out = {}
    if headless:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'; os.environ['SDL_AUDIODRIVER'] = 'dummy'
    os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

    def mark(name, start):
        out[name] = round((time.perf_counter() - start) * 1000, 1)
        return time.perf_counter()

    t = time.perf_counter()
    import pygame as pg
    t = mark('import pygame', t)
    from common import settings as S
    from game1 import app as _app                          # noqa: F401  (game modules)
    from game1 import image_cache
    from game1.audio import Audio
    from game1.screens import Screens
    from game1.training_stage import TrainingView
    from game1.renderer import Renderer, asset_paths
    from game1.roster import ROSTER
    from common.authority import LocalAuthority
    from game1.app import Session
    t = mark('import game modules', t)
    pg.display.init(); pg.font.init()
    window = pg.display.set_mode((S.WIDTH, S.HEIGHT))
    canvas = pg.Surface((S.WIDTH, S.HEIGHT))
    t = mark('pygame init + window', t)
    paths = asset_paths([c for c in ROSTER if c.enabled])
    thread = image_cache.prefetch(paths)
    t = mark('asset discovery + start prefetch', t)
    renderer = Renderer()
    t = mark('renderer (backgrounds, fonts)', t)
    audio = Audio(True)
    t = mark('audio init', t)
    session = Session(LocalAuthority(round_timer=False), 'keyboard', None, main_menu=True)
    screens = Screens(session.flow.roster, renderer)
    training = TrainingView(renderer)
    t = mark('session + screens + training view', t)
    screens.draw(canvas, session.flow, 0.0, '')
    window.blit(canvas, (0, 0)); pg.display.flip()
    t = mark('first main-menu frame', t)
    out['TOTAL until main menu usable'] = round((time.perf_counter() - t0) * 1000, 1)
    warm = None
    try:                                                    # Task 13 build: same as app.run
        from game1 import frame_cache
        from game1.renderer import frame_cache_plans
        warm = frame_cache.warm(frame_cache_plans([c for c in ROSTER if c.enabled]))
    except ImportError:
        pass
    t = time.perf_counter()
    if thread is not None:
        thread.join()
    out['background prefetch finished (+ after menu)'] = round((time.perf_counter() - t) * 1000, 1)
    out['prefetched files'] = len(paths)
    t = time.perf_counter()
    for key in list(screens.portraits):                     # what the select / VS screens use
        screens.portraits[key]
    out['all portraits ready for character select'] = round((time.perf_counter() - t) * 1000, 1)
    if warm is not None:
        t = time.perf_counter()
        warm.join()
        out['background frame-cache warm-up (+ after menu)'] = round((time.perf_counter() - t) * 1000, 1)
    pending = len(getattr(audio, '_pending', []))
    t = time.perf_counter()
    while getattr(audio, '_pending', None):
        audio.pump()
    out[f'audio cues built in background frames ({pending})'] = round((time.perf_counter() - t) * 1000, 1)
    return out


def character(cid, headless):
    if headless:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'; os.environ['SDL_AUDIODRIVER'] = 'dummy'
    os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
    import pygame as pg
    from common import settings as S
    from game1.renderer import Renderer
    from game1.roster import ROSTER
    pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
    c = next(c for c in ROSTER if c.id == cid)
    r = Renderer()
    t = time.perf_counter()
    r.preload((c,))
    return round((time.perf_counter() - t) * 1000, 1)



def main():
    p = argparse.ArgumentParser()
    p.add_argument('--characters', action='store_true')
    p.add_argument('--headless', action='store_true')
    p.add_argument('--child', help=argparse.SUPPRESS)
    p.add_argument('--json', action='store_true')
    a = p.parse_args()
    if a.child == 'menu':
        print(json.dumps(phases(a.headless))); return
    if a.child:
        print(json.dumps({a.child: character(a.child, a.headless)})); return
    base = [sys.executable, '-m', 'game1.tools.measure_startup'] + (['--headless'] if a.headless else [])
    results = json.loads(subprocess.check_output(base + ['--child', 'menu']).decode().strip().splitlines()[-1])
    if a.characters:
        from game1.roster import ROSTER
        for c in ROSTER:
            if c.enabled:
                line = subprocess.check_output(base + ['--child', c.id]).decode().strip().splitlines()[-1]
                ms = json.loads(line)[c.id]
                results[f'fight loading: {c.id}'] = ms
    if a.json:
        print(json.dumps(results, indent=1)); return
    for k, v in results.items():
        print(f'{k:52s} {v:>9} {"ms" if not isinstance(v, int) or "files" not in k else ""}')


if __name__ == '__main__':
    main()
