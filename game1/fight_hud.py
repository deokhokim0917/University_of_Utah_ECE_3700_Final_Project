"""Fight HUD built from the art in assets/hud/ (2026-12-02).

Layout (1280x720), drawn over the full-screen stage:
  top corners   portrait frame (character face + name)
  top           slanted health bars, P1 left / P2 right (P2 = the P1 art mirrored)
  centre        timer emblem (seconds in FPGA mode, infinity when the round is untimed)
  under HP      5-cell skill gauge (cooldown / Fatemeh's arrow charges / Bellows's speakers)
                and the round-win diamonds next to the timer
  bottom        super (ultimate) gauge with a level digit and a MAX overlay

Every value comes from the snapshot / fighters (presentation only).  The "empty inside" of
each frame is found from its transparent pixels, so the fills always sit exactly inside the art.
If any piece is missing, Renderer keeps its old code-drawn HUD.
"""
import math
from pathlib import Path
import pygame as pg
from common.settings import WIDTH
from . import image_cache

ROOT = Path(__file__).resolve().parent
HUD_ROOT = ROOT / 'assets' / 'hud'
PIECES = ('hp_frame', 'hp_fill_p1', 'hp_fill_p2', 'portrait_frame', 'timer_emblem', 'skill_frame',
          'skill_cell', 'super_frame', 'super_fill_p1', 'super_fill_p2', 'super_max',
          'round_win_empty', 'round_win_full')

# Top-left positions for Player 1; Player 2 mirrors them around the screen centre.
PORTRAIT_POS = (20, 4)
PORTRAIT_SCALE = 1.3          # keep the expanded nameplate width at 416 px
PORTRAIT_HEIGHT = 66         # slimmer plate; portrait is fitted to its transparent window
HP_HEIGHT = 34               # keep health-bar width at 560 px
NAME_SIZE = 34                # full professor name inside the expanded dark strip
NAME_MIN = 18
NAME_TRACK = 1                # extra px between letters
# Condensed tech faces that suit the chrome HUD (first one installed wins).
NAME_FONTS = ('agencyfb', 'twcencondensedextra', 'bahnschrift')
HP_POS = (20, 74)
SKILL_POS = (52, 116)
SUPER_POS = (32, 654)
TIMER_CENTER = (640, 92)
WIN_X = (530, 556)            # P1 diamonds (outer first); P2 mirrored
WIN_Y = 116
TROUGH = (10, 12, 22, 235)    # empty part of a bar
TRAIL = (255, 238, 205)       # recent damage chunk
LOW_HP = .25


def available():
    return all((HUD_ROOT / (name + '.png')).is_file() for name in PIECES)


def _inner_parts(image):
    """Transparent regions fully enclosed by the art (the frame's 'empty inside'), largest first."""
    w, h = image.get_size()
    opaque = pg.mask.from_surface(image, 8)
    opaque.invert()
    parts = []
    for comp in opaque.connected_components(minimum=12):
        rects = comp.get_bounding_rects()
        box = rects[0].unionall(rects[1:]) if rects else pg.Rect(0, 0, 0, 0)
        if box.left <= 0 or box.top <= 0 or box.right >= w or box.bottom >= h:
            continue                                   # the outside of the frame
        surf = comp.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0)).convert_alpha()
        parts.append((comp.count(), box, surf))
    parts.sort(key=lambda p: -p[0])
    return [(box, surf) for _, box, surf in parts]


def _mirror_box(box, width):
    return pg.Rect(width - box.right, box.y, box.w, box.h)


def mirror_x(x, w):
    """Left edge of a piece of width w placed at x for P1, mirrored for P2."""
    return WIDTH - x - w


class Piece:
    """One frame image with its inner window(s); `flip` gives the mirrored P2 version."""

    def __init__(self, image):
        self.image = image
        self.size = image.get_size()
        self.parts = _inner_parts(image)

    def flipped(self):
        p = Piece.__new__(Piece)
        p.image = pg.transform.flip(self.image, True, False)
        p.size = self.size
        p.parts = [(_mirror_box(b, self.size[0]), pg.transform.flip(m, True, False)) for b, m in self.parts]
        return p


def skill_charges(f):
    """(charge count, charges ready incl. a partial one) for charge-based skills, else None."""
    if f is None:
        return None
    slots = getattr(f, 'slots', None)
    if slots:
        amount = 0.0
        for slot in slots:
            state = getattr(slot, 'state', '')
            if state == 'ready':
                amount += 1
            elif state == 'recharging':
                amount += max(0.0, min(1.0, getattr(slot, 'progress', 0.0)))
        return len(slots), amount
    charges = getattr(f, 'arrow_charges', None)
    if charges is not None and hasattr(f, 'arrow_slot_fill'):
        from .fatemeh import ARROW_MAX_CHARGES
        partial = f.arrow_slot_fill(charges) if charges < ARROW_MAX_CHARGES else 0.0
        return ARROW_MAX_CHARGES, min(float(ARROW_MAX_CHARGES), charges + partial)
    return None


def skill_fraction(f):
    """0..1 readiness of the fighter's skill (1 = ready), whatever its charge system."""
    slots = getattr(f, 'slots', None)
    if slots:
        total = 0.0
        for slot in slots:
            state = getattr(slot, 'state', '')
            if state == 'ready':
                total += 1
            elif state == 'recharging':
                total += max(0.0, min(1.0, getattr(slot, 'progress', 0.0)))
        return total / len(slots)
    charges = getattr(f, 'arrow_charges', None)
    if charges is not None and hasattr(f, 'arrow_slot_fill'):
        from .fatemeh import ARROW_MAX_CHARGES
        partial = f.arrow_slot_fill(charges) if charges < ARROW_MAX_CHARGES else 0.0
        return max(0.0, min(1.0, (charges + partial) / ARROW_MAX_CHARGES))
    spec = getattr(f, 'skill_spec', None)
    total = getattr(spec, 'cooldown', 0) or 0
    cooldown = getattr(f, 'skill_cooldown', 0) or 0
    if cooldown <= 0 or total <= 0:
        return 1.0
    return max(0.0, min(1.0, 1 - cooldown / total))


class FightHud:
    def __init__(self, ui):
        self.ui = ui
        self.ready = False
        self._faces = {}
        self._fills = {}
        self._bars = {}               # (piece, part) -> (what it shows, composed layer)
        self._plates = {}             # player -> (character id, composed face window)

    def load(self):
        if self.ready:
            return True
        try:
            img = {name: image_cache.load(HUD_ROOT / (name + '.png')) for name in PIECES}
        except (OSError, pg.error):
            return False
        self.img = img
        hp_frame = pg.transform.smoothscale(img['hp_frame'], (img['hp_frame'].get_width(), HP_HEIGHT))
        self.hp = Piece(hp_frame); self.hp2 = self.hp.flipped()
        wide_plate = HUD_ROOT / 'portrait_frame_wide.png'
        plate = image_cache.load(wide_plate) if wide_plate.is_file() else img['portrait_frame']
        plate = pg.transform.smoothscale(plate, (round(plate.get_width() * PORTRAIT_SCALE),
                                                 PORTRAIT_HEIGHT))
        self.portrait = Piece(plate); self.portrait2 = self.portrait.flipped()
        self._skill_frames = {}
        self.skill = Piece(img['skill_frame']); self.skill2 = self.skill.flipped()
        self.super = Piece(img['super_frame']); self.super2 = self.super.flipped()
        self.super_max = img['super_max']; self.super_max2 = pg.transform.flip(img['super_max'], True, False)
        self.ready = True
        return True

    # ---- pieces ---------------------------------------------------------------------------
    def _fill(self, name, size, flip=False):
        key = (name, size, flip)
        if key not in self._fills:
            tex = pg.transform.smoothscale(self.img[name], size)
            self._fills[key] = pg.transform.flip(tex, True, False) if flip else tex
        return self._fills[key]

    def bar(self, s, piece, pos, fill_name, frac, trail=0.0, outer_left=True, part=0, pulse=0.0):
        """A frame with its window filled `frac` from the outer side (and a damage trail)."""
        box, mask = piece.parts[part]
        fw = round(box.w * max(0.0, min(1.0, frac)))
        tw = round(box.w * max(0.0, min(1.0, max(frac, trail))))
        # 2026-12-02: keep the last composed bar; most frames nothing in it has changed.
        shown = (fill_name, fw, tw, int(70 * pulse) if pulse else None)
        cached = self._bars.get((id(piece), part))
        if cached is not None and cached[0] == shown:
            s.blit(cached[1], pos)
            s.blit(piece.image, pos)
            return
        layer = pg.Surface(piece.size, pg.SRCALPHA)
        layer.fill(TROUGH, box)
        if tw > fw:
            chunk = pg.Rect(box.x + fw, box.y, tw - fw, box.h) if outer_left else \
                pg.Rect(box.right - tw, box.y, tw - fw, box.h)
            layer.fill(TRAIL, chunk)
        if fw > 0:
            tex = self._fill(fill_name, box.size, not outer_left)
            if outer_left:
                layer.blit(tex, (box.x, box.y), (0, 0, fw, box.h))
            else:
                layer.blit(tex, (box.right - fw, box.y), (box.w - fw, 0, fw, box.h))
            if pulse:
                glow = pg.Surface(box.size, pg.SRCALPHA)
                v = int(70 * pulse); glow.fill((v, v, v, 0))          # additive brighten
                layer.blit(glow, box.topleft, special_flags=pg.BLEND_RGBA_ADD)
        layer.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        self._bars[(id(piece), part)] = (shown, layer)
        s.blit(layer, pos)
        s.blit(piece.image, pos)

    def face(self, character, box, flip):
        key = (getattr(character, 'id', None), box.size, flip)
        if key not in self._faces:
            image = None
            try:
                src = image_cache.load(ROOT / character.select_portrait)
                bounds = src.get_bounding_rect(min_alpha=64)
                if bounds.w and bounds.h:
                    src = src.subsurface(bounds)
                k = max(box.w / src.get_width(), box.h / src.get_height())
                scaled = pg.transform.smoothscale(src, (max(box.w, round(src.get_width() * k)),
                                                        max(box.h, round(src.get_height() * k))))
                crop = pg.Rect(0, 0, box.w, box.h)
                crop.centerx = scaled.get_width() // 2                       # keep the face: top aligned
                image = scaled.subsurface(crop).copy()
                if flip:
                    image = pg.transform.flip(image, True, False)
            except (OSError, pg.error, AttributeError, ValueError):
                image = None
            self._faces[key] = image
        return self._faces[key]

    def nameplate(self, s, i, character, name, tag=''):
        piece = self.portrait if i == 0 else self.portrait2
        x = PORTRAIT_POS[0] if i == 0 else mirror_x(PORTRAIT_POS[0], piece.size[0])
        pos = (x, PORTRAIT_POS[1])
        if piece.parts:
            box, mask = piece.parts[0]
            shown = getattr(character, 'id', None)
            cached = self._plates.get(i)
            if cached is None or cached[0] != shown:
                layer = pg.Surface(piece.size, pg.SRCALPHA)
                layer.fill((20, 24, 38, 255), box)
                face = self.face(character, box, i == 1) if character is not None else None
                if face is not None:
                    layer.blit(face, box.topleft)
                layer.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
                cached = self._plates[i] = (shown, layer)
            s.blit(cached[1], pos)
            window = box
        else:
            window = pg.Rect(0, 0, 0, 0)
        s.blit(piece.image, pos)
        # 2026-12-02: the full name alone (no P1 / P2 / CPU tag), in a condensed tech face that
        # matches the chrome HUD, centred in the dark strip with room for the slanted end caps.
        left = window.right + 18 if i == 0 else 32
        right = piece.size[0] - 32 if i == 0 else window.left - 18
        label = self.name_label(name, max(1, right - left - 8), round(piece.size[1] * .52))
        cx = pos[0] + (left + right) // 2
        s.blit(label, label.get_rect(center=(cx, pos[1] + piece.size[1] // 2 - 1)))

    def name_font(self, size):
        fonts = self.__dict__.setdefault('_name_fonts', {})
        if size not in fonts:
            path = None
            for family in NAME_FONTS:
                path = pg.font.match_font(family, bold=True)
                if path:
                    break
            font = pg.font.Font(path, size) if path else pg.font.Font(None, size + 6)
            if not path:
                font.set_bold(True)
            fonts[size] = font
        return fonts[size]

    def name_label(self, name, room, height=None):
        """Cached name fitted to both dimensions of the dark strip, including its shadow."""
        cache = self.__dict__.setdefault('_name_labels', {})
        key = (name, room, height)
        if key not in cache:
            text = name.upper()
            size = NAME_SIZE
            while True:
                font = self.name_font(size)
                glyphs = [font.render(c, True, (246, 247, 252)) for c in text]
                width = sum(g.get_width() for g in glyphs) + NAME_TRACK * max(0, len(glyphs) - 1)
                fits = width + 3 <= room and (height is None or font.get_height() + 3 <= height)
                if fits or size <= NAME_MIN:
                    break
                size -= 1
            h = font.get_height()
            label = pg.Surface((width + 3, h + 3), pg.SRCALPHA)
            x = 0
            for c, g in zip(text, glyphs):
                shadow = font.render(c, True, (0, 0, 0))
                label.blit(shadow, (x + 2, 2))
                label.blit(g, (x, 0))
                x += g.get_width() + NAME_TRACK
            cache[key] = label
        return cache[key]

    # ---- the whole HUD ----------------------------------------------------------------------
    def draw(self, s, snap, fighters, characters, names, hp_display, elapsed, timed, tags=('P1', 'P2')):
        """hp_display: [(display%, trail%), (display%, trail%)] from Renderer's HP animation."""
        if not self.load():
            return False
        pulse = .5 + .5 * math.sin(elapsed * 8)
        for i in (0, 1):
            character = characters[i] if characters else None
            self.nameplate(s, i, character, names[i] if names else '', tags[i])
            display, trail = hp_display[i]
            piece = self.hp if i == 0 else self.hp2
            x = HP_POS[0] if i == 0 else mirror_x(HP_POS[0], piece.size[0])
            low = 0 < display <= LOW_HP * 100
            self.bar(s, piece, (x, HP_POS[1]), 'hp_fill_p1' if i == 0 else 'hp_fill_p2',
                     display / 100, trail / 100, outer_left=i == 0, pulse=pulse * .8 if low else 0.0)
            f = fighters[i] if fighters and i < len(fighters) else None
            self.skill_gauge(s, i, f, pulse)
            self.super_gauge(s, i, f, pulse)
            wins = snap.wins1 if i == 0 else snap.wins2
            for j, wx in enumerate(WIN_X):
                wx = wx if i == 0 else WIDTH - wx - self.img['round_win_full'].get_width()
                s.blit(self.img['round_win_full' if j < wins else 'round_win_empty'], (wx, WIN_Y))
        emblem = self.img['timer_emblem']
        s.blit(emblem, emblem.get_rect(center=TIMER_CENTER))
        seconds = getattr(snap, 'seconds', 0)
        label = f'{max(0, int(seconds)):02d}' if timed else '∞'
        color = (250, 250, 255)
        if timed and seconds <= 10:                                     # last 10 s: red, pulsing
            color = (255, int(70 + 60 * pulse), int(80 + 60 * pulse))
        top = TIMER_CENTER[1] - (16 if timed else 8)                    # digits are 31 px tall, the infinity sign 15
        self.ui.text(s, label, TIMER_CENTER[0], top, 46, color, True, True)
        return True

    def skill_piece(self, count, mirror):
        """The 5-slot frame cut down to `count` slots (its end cap kept), P2 mirrored."""
        key = (count, mirror)
        if key not in self._skill_frames:
            base = self.skill
            cells = sorted(base.parts, key=lambda p: p[0].x)
            count = max(1, min(count, len(cells)))
            w, h = base.size
            if count < len(cells):
                cut = cells[count - 1][0].right + (cells[count][0].x - cells[count - 1][0].right) // 2
                cap = cells[-1][0].right + (cells[-1][0].right - cells[-2][0].right) // 2 - cells[-1][0].w // 2
                cap = min(cap, cells[-1][0].right + 2)
                image = pg.Surface((cut + (w - cap), h), pg.SRCALPHA)
                image.blit(base.image, (0, 0), (0, 0, cut, h))
                image.blit(base.image, (cut, 0), (cap, 0, w - cap, h))
            else:
                image = base.image.copy()
            piece = Piece(image)
            self._skill_frames[key] = piece.flipped() if mirror else piece
        return self._skill_frames[key]

    def skill_gauge(self, s, i, f, pulse):
        # 2026-12-02: only characters whose skill has charges show this gauge, one cell per
        # charge: Fatemeh's Thunder Arrow (3) and Bellows's speakers (2).
        charges = skill_charges(f)
        if charges is None:
            return
        count, amount = charges
        piece = self.skill_piece(count, i == 1)
        x = SKILL_POS[0] if i == 0 else mirror_x(SKILL_POS[0], piece.size[0])
        cells = sorted(piece.parts, key=lambda p: p[0].x, reverse=i == 1)   # outer cell first
        if not cells:
            s.blit(piece.image, (x, SKILL_POS[1]))
            return
        frac = amount / count
        for k, (box, mask) in enumerate(cells):
            level = max(0.0, min(1.0, amount - k))
            if level <= 0:
                continue
            cell = self._fill('skill_cell', box.size).copy()
            if level < 1:
                cell.set_alpha(int(60 + 120 * level))                       # charging cell, dimmed
            elif frac >= 1:
                glow = pg.Surface(box.size, pg.SRCALPHA)
                v = int(50 * pulse); glow.fill((v, v, v, 0))          # additive brighten
                cell.blit(glow, (0, 0), special_flags=pg.BLEND_RGBA_ADD)
            layer = pg.Surface(piece.size, pg.SRCALPHA)
            layer.blit(cell, box.topleft)
            layer.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
            s.blit(layer, (x, SKILL_POS[1]))
        s.blit(piece.image, (x, SKILL_POS[1]))

    def super_gauge(self, s, i, f, pulse):
        piece = self.super if i == 0 else self.super2
        x = SUPER_POS[0] if i == 0 else mirror_x(SUPER_POS[0], piece.size[0])
        gauge = getattr(f, 'special_gauge', 0) if f is not None else 0
        frac = max(0.0, min(1.0, gauge / 100))
        if piece.parts:
            self.bar(s, piece, (x, SUPER_POS[1]), 'super_fill_p1' if i == 0 else 'super_fill_p2',
                     frac, outer_left=i == 0)
        else:
            s.blit(piece.image, (x, SUPER_POS[1]))
        if len(piece.parts) > 1:                                             # level box
            box = piece.parts[1][0]
            self.ui.text(s, '1' if frac >= 1 else '0', x + box.centerx, SUPER_POS[1] + box.centery - 12,
                         22, (255, 236, 150) if frac >= 1 else (200, 206, 222), True, True)
        if frac >= 1:
            overlay = (self.super_max if i == 0 else self.super_max2).copy()
            overlay.set_alpha(int(150 + 105 * pulse))
            s.blit(overlay, (x, SUPER_POS[1]))
