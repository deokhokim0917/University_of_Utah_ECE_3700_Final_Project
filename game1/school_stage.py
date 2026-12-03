"""Pixel-art campus stages with bounded, presentation-only camera movement."""
import math
import random
from pathlib import Path

import pygame as pg
from common.settings import WIDTH, HEIGHT


ASSET_ROOT = Path(__file__).resolve().parent / 'assets' / 'school_stages' / 'pixel'
# Optional extra locations join the random rotation when their PNG exists
# (tools/install_showdown_art.py copies rooftop.png here).
OPTIONAL_STAGES = ('rooftop', 'christmas')
STAGES = ('classroom', 'ece_lab', 'ece_department') + tuple(
    name for name in OPTIONAL_STAGES if (ASSET_ROOT / (name + '.png')).is_file())
# Names shown on the stage-select screen.
STAGE_NAMES = {'classroom': 'CLASSROOM', 'ece_lab': 'ECE LAB', 'ece_department': 'ECE DEPARTMENT',
               'rooftop': 'ROOFTOP', 'christmas': 'CHRISTMAS'}
# Stages cropped from the top instead of the centre, so their signs stay visible under the HUD
# (the Christmas plaza floor still starts above the fighters' feet).
TOP_ANCHORED = ('christmas',)
PAN_LIMIT = 72
PAN_MARGIN = 96
FOLLOW_AMOUNT = 0.20
FOLLOW_SPEED = 7.0


class SchoolStage:
    """One random location per arena, shared by both players and all its rounds.

    Fighters, hitboxes and HUD retain their original coordinates. Only the
    pixel-art backdrop moves, giving a subtle parallax response without
    changing combat distances. The room stays rigid (no sliced furniture).
    """

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.images = {}
        self.frame = pg.Surface((WIDTH, HEIGHT)).convert()
        self.stage_id = STAGES[0]
        self.forced = None            # stage-select choice; None keeps the random rotation
        self._arena = None
        self._round = None
        self._last_time = None
        self.offset = 0.0
        self._painted = None
        # Decode/scale before gameplay, including locations selected on rematch.
        for stage_id in STAGES:
            self.stage_id = stage_id
            self._image()
        self.stage_id = STAGES[0]
        self._paint()

    def _image(self):
        if self.stage_id not in self.images:
            source = pg.image.load(str(ASSET_ROOT / (self.stage_id + '.png'))).convert()
            # Cover with extra horizontal room; nearest-neighbor keeps pixel edges crisp.
            w, h = source.get_size()
            scale = max((WIDTH + 2 * PAN_MARGIN) / w, HEIGHT / h)
            scaled = pg.transform.scale(source, (math.ceil(w * scale), math.ceil(h * scale)))
            rect = pg.Rect(0, 0, WIDTH + 2 * PAN_MARGIN, HEIGHT)
            rect.center = scaled.get_rect().center
            if self.stage_id in TOP_ANCHORED:
                rect.top = 0
            self.images[self.stage_id] = scaled.subsurface(rect).copy()
        return self.images[self.stage_id]

    def _paint(self):
        crop_x = PAN_MARGIN + round(self.offset)
        key = self.stage_id, crop_x
        if key != self._painted:
            self.frame.blit(self._image(), (0, 0), (crop_x, 0, WIDTH, HEIGHT))
            self._painted = key

    def update(self, arena, round_id, elapsed, frozen=False):
        if arena is not self._arena:
            if self.forced in STAGES:
                self.stage_id = self.forced
            else:
                choices = STAGES if self._arena is None else tuple(s for s in STAGES if s != self.stage_id)
                self.stage_id = self.rng.choice(choices)
            self._arena = arena
            self._round = None
        if round_id != self._round:
            self._round = round_id
            self.offset = 0.0
            self._last_time = elapsed
        dt = 0.0 if self._last_time is None else max(0.0, min(elapsed - self._last_time, 0.1))
        self._last_time = elapsed
        if not frozen and arena.fighters:
            center = sum(f.x for f in arena.fighters) / len(arena.fighters)
            target = max(-PAN_LIMIT, min(PAN_LIMIT, (center - WIDTH / 2) * FOLLOW_AMOUNT))
            self.offset += (target - self.offset) * (1.0 - math.exp(-FOLLOW_SPEED * dt))
        self._paint()

    def draw(self, surface):
        surface.blit(self.frame, (0, 0))
