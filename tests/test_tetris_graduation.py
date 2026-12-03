"""Graduation theme: the professors' gown sheets are used there only, and the students wear no caps."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHECK = r'''
import sys
sys.path[:0] = [r"%s", r"%s"]
import pygame as pg
pg.init(); pg.display.set_mode((1280, 820))
import UAC_ECE_Tetris_Premium as T
g = vars(T)
caps = []
real = pg.draw.polygon
def polygon(surf, color, *a, **k):
    if tuple(color)[:3] == (30, 30, 38): caps.append(1)          # the code-drawn mortarboard
    return real(surf, color, *a, **k)
pg.draw.polygon = polygon
for theme, size in (("graduation", (1152, 1728)), ("christmas", None)):
    g["THEME"] = theme
    game = g["ArcadeGame"](); stage = g["LectureRenderer"]("KEYBOARD")
    stage.audio = type("A", (), {"music_player": None, "__getattr__": lambda s, n: lambda *a, **k: None})()
    for key, _ in g["PROF_CAST"]:
        sheet = stage.sheets["prof_" + key]
        assert sheet.ok
        assert (sheet.img.get_size() == (1152, 1728)) == (theme == "graduation"), (theme, key)
        if theme == "graduation":
            assert len(sheet.rects) == len(sheet.anch) == 54
            for anim in ("idle", "hold", "pass", "catch", "throw", "cheer", "coffee", "walk", g["PROF_WORK"][key]):
                assert anim in sheet.anims, (key, anim)
    game.hard_drop()
    for i in range(40):
        game.tick(16); events, game.events = game.events, []
        stage.handle(game, events); stage.update(game, 16)
        stage.render(pg.display.get_surface(), game, i * 16)
assert not caps, "a cap was drawn"
print("GRAD OK")
''' % (ROOT, ROOT / 'tetris_premium')


class GraduationTests(unittest.TestCase):
    def test_gowns_in_graduation_only_and_no_student_caps(self):
        env = dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        out = subprocess.run([sys.executable, '-c', CHECK], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        self.assertIn('GRAD OK', out.stdout, out.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
