"""Easter egg (2026-12-02): "The C That Started It All".

When Professor Bhutta faces Junho or Deokho (either side, VERSUS or 2 PLAYERS), a short story
plays between the stage select and the VS screen: four illustrated scenes (assets/easter_egg/,
made by the image generator) with slow camera pans and typed subtitles, then a disclaimer card.
PUNCH / ENTER = next scene, KICK / ESC = skip to the VS screen.  Rematches do not replay it.

The story data (which matchups, how long each scene lasts) has no pygame dependency, so the
flow (flow.py) can use it; StoryRenderer draws it for screens.py.
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ART = ROOT / 'assets' / 'easter_egg'
BHUTTA = 'professor_bhutta'
STUDENTS = {'junho': 'junho', 'deokho_kim': 'deokho'}

# (image, camera, seconds, [(speaker, line, starts at s)])  -  '{student}' -> junho / deokho,
# '{NAME}' -> the challenger's display name.
SCENES = (
    ('scene1_exam.png', 'right', 4.6,
     [('PROFESSOR BHUTTA', 'Hmm... you two are below average students.', 0.5)]),
    ('scene2_training.png', 'left', 4.2,
     [('JUNHO & DEOKHO', 'Never again... We WILL get that A.', 0.5)]),
    ('scene3_challenge_{student}.png', 'right', 7.2,         # 2026-12-02: was 5.4 (Bhutta's reply held longer)
     [('{NAME}', "Professor Bhutta! This time, I'm getting an A!", 0.4),
      ('PROFESSOR BHUTTA', 'Heh. Cute.', 3.4)]),
    ('scene4_arena_{student}.png', 'up', 5.2,
     [('PROFESSOR BHUTTA', 'Then come, student. Show me your grade.', 1.4)]),
)
CARD_SECONDS = 9.0                # 2026-12-02: was 5.5 (too fast to read)
CARD_LINE_GAP = .8                # seconds between card lines appearing (was .45)
SCENE_SECONDS = tuple(s[2] for s in SCENES) + (CARD_SECONDS,)
CARD_LINES = (
    ('This story is a work of fiction.', 30, (236, 238, 245)),
    ('Any resemblance to real exam grades is purely coincidental.', 30, (236, 238, 245)),
    ('', 18, None),
    ('Professor Bhutta is the BEST.', 36, (255, 214, 120)),
    ('', 18, None),
    ('...Extra credit, please?', 30, (246, 120, 150)),
)
FADE = .35
MIN_SKIP_MS = 350                 # a held CONFIRM from the stage select never skips a scene
TYPE_SPEED = 38.0                 # subtitle characters per second
PAN = 1.075                       # images are scaled to 107.5 % of the screen and panned


def story_for(a, b):
    """'junho' / 'deokho' when Professor Bhutta faces that student, else None."""
    ids = {getattr(a, 'id', None), getattr(b, 'id', None)}
    if BHUTTA not in ids:
        return None
    for character_id, student in STUDENTS.items():
        if character_id in ids:
            return student
    return None


def scene_paths(student):
    return [ART / s[0].format(student=student) for s in SCENES]


def available(student):
    return all(p.is_file() for p in scene_paths(student))


class StoryRenderer:
    """Draws the current scene / the disclaimer card for a Flow in the EASTER_EGG state."""

    def __init__(self, ui):
        self.ui = ui
        self._images = {}
        self._veil = None

    def prefetch(self, student):
        from . import image_cache
        image_cache.prefetch(scene_paths(student))

    def image(self, path, size):
        import pygame as pg
        from . import image_cache
        key = (str(path), size)
        if key not in self._images:
            try:
                src = image_cache.load(path, alpha=False)
                w, h = size
                k = max(w * PAN / src.get_width(), h * PAN / src.get_height())
                self._images[key] = pg.transform.smoothscale(
                    src, (math.ceil(src.get_width() * k), math.ceil(src.get_height() * k)))
            except (OSError, Exception):
                self._images[key] = None
        return self._images[key]

    def draw(self, s, flow, elapsed):
        import pygame as pg
        w, h = s.get_size()
        index, t = flow.story_scene, flow.story_ms / 1000
        student = flow.story
        if self._veil is None or self._veil.get_size() != (w, h):
            self._veil = pg.Surface((w, h))
            self._veil.fill((0, 0, 0))
        if index >= len(SCENES):
            self.card(s, t)
            return
        name, camera, seconds, lines = SCENES[index]
        challenger = flow.player if getattr(flow.player, 'id', '') in STUDENTS else flow.cpu
        image = self.image(ART / name.format(student=student), (w, h))
        if index + 1 < len(SCENES):                                   # prepare the next one now
            self.image(ART / SCENES[index + 1][0].format(student=student), (w, h))
        s.fill((0, 0, 0))
        if image is not None:
            p = min(1.0, t / seconds)
            ease = p * p * (3 - 2 * p)
            ox, oy = image.get_width() - w, image.get_height() - h
            x, y = {'right': (ox * ease, oy / 2), 'left': (ox * (1 - ease), oy / 2),
                    'up': (ox / 2, oy * (1 - ease))}[camera]
            s.blit(image, (0, 0), (round(x), round(y), w, h))
        if camera == 'up' and t < .25:                                  # arena: a white flash
            self._veil.fill((255, 255, 255)); self._veil.set_alpha(int(200 * (1 - t / .25)))
            s.blit(self._veil, (0, 0)); self._veil.fill((0, 0, 0))
        self.subtitles(s, lines, t, getattr(challenger, 'name', 'STUDENT'))
        fade = max(0.0, 1 - t / FADE, (t - (seconds - FADE)) / FADE)
        if fade > 0:
            self._veil.set_alpha(int(255 * min(1.0, fade)))
            s.blit(self._veil, (0, 0))

    def subtitles(self, s, lines, t, challenger):
        import pygame as pg
        w, h = s.get_size()
        current = [line for line in lines if t >= line[2]]
        if not current:
            return
        speaker, text, start = current[-1]
        speaker = speaker.replace('{NAME}', challenger.upper())
        shown = text[:max(0, int((t - start) * TYPE_SPEED))]
        box = pg.Rect(60, h - 132, w - 120, 104)
        band = pg.Surface(box.size, pg.SRCALPHA)
        band.fill((6, 8, 18, 215))
        s.blit(band, box)
        accent = (255, 214, 120) if 'BHUTTA' in speaker else (120, 210, 255)
        pg.draw.rect(s, accent, (box.x, box.y, 6, box.h))
        self.ui.text(s, speaker, box.x + 26, box.y + 12, 22, accent, bold=True)
        size = 32
        while size > 20 and self.ui.measure(text, size, True) > box.w - 52:
            size -= 2
        if shown:
            self.ui.text(s, shown, box.x + 26, box.y + 46, size, (246, 246, 250), bold=True)

    def card(self, s, t):
        w, h = s.get_size()
        s.fill((4, 5, 10))
        total = sum(size + 14 for _, size, _ in CARD_LINES)
        y = h // 2 - total // 2
        for i, (text, size, color) in enumerate(CARD_LINES):
            appear = .3 + i * CARD_LINE_GAP
            if text and t >= appear:
                k = min(1.0, (t - appear) / .4)
                c = tuple(int(v * k) for v in color)
                self.ui.text(s, text, w // 2, y, size, c, True, True)
            y += size + 14
        if t >= .3 + len(CARD_LINES) * CARD_LINE_GAP:                    # a tiny pleading face
            import pygame as pg
            cx, cy = w // 2, y + 34
            bob = int(3 * math.sin(t * 6))
            pg.draw.circle(s, (255, 214, 120), (cx, cy + bob), 22)
            for dx in (-8, 8):
                pg.draw.circle(s, (30, 24, 20), (cx + dx, cy - 4 + bob), 5)
                pg.draw.circle(s, (255, 255, 255), (cx + dx - 2, cy - 6 + bob), 2)
            pg.draw.arc(s, (30, 24, 20), (cx - 7, cy + 4 + bob, 14, 8), 0, math.pi, 2)
        fade = max(0.0, (t - (CARD_SECONDS - FADE)) / FADE)
        if fade > 0:
            self._veil.set_alpha(int(255 * min(1.0, fade)))
            s.blit(self._veil, (0, 0))
