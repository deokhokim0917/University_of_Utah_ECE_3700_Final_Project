"""One reusable special-ability cut-in renderer driven by CinematicProfile data.

Layout: a diagonal portrait band sweeps in from the caster's side, a large
face close-up (cropped from the existing VS portrait) rides inside it over speed
lines and a theme layer, the professor's name and ability title slam in, then the
band shutters closed.  Themes are small functions keyed by name; a new professor
reuses one (or registers another) without touching this engine.

Optional hook: a character visual class may define
``cinematic_overlay(surface, cut, band_rect)`` to add its own flourish.
"""
import math
import random
from pathlib import Path
import pygame as pg
from . import image_cache
from common.settings import WIDTH, HEIGHT

ROOT = Path(__file__).resolve().parent
BAND_TOP, BAND_H, SKEW = 214, 312, 86
PORTRAIT_H = 300
CLONE_TINTS = ((76, 225, 255), (198, 117, 255), (255, 195, 72), (95, 244, 142))


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = max(0.0, min(1.0, t))
    return t * t * t


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class CutInRenderer:
    themes = {}

    @classmethod
    def register_theme(cls, name, function):
        """function(renderer, layer, cut, state) draws into the band layer."""
        cls.themes[name] = function

    def __init__(self, ui, visuals=None):
        self.ui = ui
        self.visuals = visuals if visuals is not None else {}
        self.cache = {}
        # Plain surfaces with surface-alpha: much cheaper than per-pixel alpha at 1280x720.
        self.dim = pg.Surface((WIDTH, HEIGHT))
        self.layer = pg.Surface((WIDTH, BAND_H), pg.SRCALPHA)
        self.mask = pg.Surface((WIDTH, BAND_H), pg.SRCALPHA)
        rng = random.Random(41)
        # Long horizontal speed-line strip, scrolled every frame.
        # RGB-on-black, blitted with BLEND_RGB_ADD (several times cheaper than alpha-on-alpha).
        self.streaks = pg.Surface((WIDTH, BAND_H))
        self.streaks.fill((0, 0, 0))
        for _ in range(70):
            y = rng.randrange(0, BAND_H)
            x = rng.randrange(0, WIDTH)
            length = rng.randrange(80, 420)
            v = rng.randrange(40, 140)
            pg.draw.line(self.streaks, (v, v, v), (x, y), (x + length, y), rng.choice((1, 1, 2)))
            if x + length > WIDTH:
                pg.draw.line(self.streaks, (v, v, v), (x - WIDTH, y), (x + length - WIDTH, y), 1)

    # ---- per-profile assets ----------------------------------------------
    def assets(self, profile):
        key = profile.character_id, profile.portrait, profile.face_box
        hit = self.cache.get(key)
        if hit:
            return hit
        image = None
        if profile.portrait:
            try:
                image = image_cache.load(ROOT / profile.portrait)
            except (OSError, pg.error):
                image = None
        if image is None and profile.character_id in self.visuals:
            image = self.visuals[profile.character_id].portrait
        if image is None:
            image = pg.Surface((240, 300), pg.SRCALPHA)
            pg.draw.circle(image, (60, 66, 84), (120, 100), 70)
            pg.draw.rect(image, (60, 66, 84), (40, 180, 160, 120), border_radius=30)
        w, h = image.get_size()
        fx, fy, fw, fh = profile.face_box
        crop = pg.Rect(int(fx * w), int(fy * h), max(1, int(fw * w)), max(1, int(fh * h))).clip(image.get_rect())
        face = image.subsurface(crop).copy()
        scale = PORTRAIT_H / face.get_height()
        face = pg.transform.smoothscale(face, (max(1, int(face.get_width() * scale)), PORTRAIT_H))
        mask = pg.mask.from_surface(face, 60)
        accent = profile.accent
        silhouette = mask.to_surface(setcolor=(*accent, 255), unsetcolor=(0, 0, 0, 0))
        outline = pg.Surface((face.get_width() + 12, face.get_height() + 12), pg.SRCALPHA)
        for dx, dy in ((-5, 0), (5, 0), (0, -5), (0, 5), (-4, -4), (4, 4), (-4, 4), (4, -4)):
            outline.blit(silhouette, (6 + dx, 6 + dy))
        clones = []
        for c in CLONE_TINTS:
            # Recognisable tinted duplicates of the real portrait, not flat blobs.
            ghost = face.copy()
            ghost.fill((*c, 255), special_flags=pg.BLEND_RGBA_MULT)
            ghost.fill((c[0] // 3, c[1] // 3, c[2] // 3, 0), special_flags=pg.BLEND_RGBA_ADD)
            clones.append(ghost)
        # Band background: dark diagonal gradient leaning into the accent colour.
        back = pg.Surface((WIDTH, BAND_H))
        dark = tuple(max(0, v // 3) for v in profile.secondary)
        for x in range(0, WIDTH, 4):
            t = x / WIDTH
            pg.draw.rect(back, mix(mix(dark, profile.secondary, .55), dark, t), (x, 0, 4, BAND_H))
        for y in range(0, BAND_H, 3):
            pg.draw.line(back, tuple(max(0, v - 8) for v in mix(dark, profile.secondary, .3)), (0, y), (WIDTH, y))
        name = self.ui.text_image(profile.display_name, 34, (250, 248, 240), True, 4, True)[0]
        title = self.ui.text_image(profile.ability_title, 96, (255, 255, 255), True, 2, True)[0]
        if title.get_width() > 760:
            title = pg.transform.smoothscale(title, (760, int(title.get_height() * 760 / title.get_width())))
        glyphs = self.ui.text_image(profile.ability_title, 96, accent, True, 2, False)[0]
        # Additive glow must be RGB-on-black (BLEND_ADD ignores per-pixel alpha).
        title_glow = pg.Surface(title.get_size())
        title_glow.fill((0, 0, 0))
        glyphs = pg.transform.smoothscale(glyphs, (max(1, title.get_width() - 10), max(1, title.get_height() - 10)))
        title_glow.blit(glyphs, (5, 5))
        for factor in (5, 3):
            small = pg.transform.smoothscale(title_glow, (max(1, title.get_width() // factor), max(1, title.get_height() // factor)))
            title_glow = pg.transform.smoothscale(small, title.get_size())
        subtitle = self.ui.text_image(profile.subtitle, 20, accent, False, 3, False)[0] if profile.subtitle else None
        glows = []
        for level in range(9):          # pre-dimmed glow levels: no per-frame copy/fill
            g = title_glow.copy()
            k = int(255 * level / 8)
            g.fill((k, k, k), special_flags=pg.BLEND_MULT)
            glows.append(g)
        hit = dict(face=face, outline=outline, clones=clones, back=back, name=name, title=title,
                   glow=title_glow, glows=glows, subtitle=subtitle, flipped={})
        self.cache[key] = hit
        return hit

    # ---- main entry ---------------------------------------------------------
    def draw(self, s, cut, elapsed=0.0):
        if cut is None or getattr(cut.profile, 'kind', 'cutin') != 'cutin':
            return      # 'sequence' presentations are drawn by the owning character's visuals
        profile = cut.profile
        a = self.assets(profile)
        p, t = cut.progress, cut.age
        intro = ease_out(p / .22)
        outro = ease_in((p - .8) / .2)
        mirror = cut.owner == 1
        # 1) dim the arena so the cut-in becomes the focus (temporary only)
        dim_alpha = int(170 * min(1.0, p / .1) * (1 - outro))
        # 2026-12-02: while the band is fully open the diagonal clip mask covers all of it, so
        # clipping is skipped (the dim stays: some themes leave the band partly see-through).
        is_open = intro >= 1.0 and outro <= 0.0
        if dim_alpha:
            self.dim.fill(tuple(v // 6 for v in profile.secondary))
            self.dim.set_alpha(dim_alpha)
            s.blit(self.dim, (0, 0))
        specials = getattr(self.ui, 'specials', None)
        if specials is not None:
            specials.cutin_motif(s, cut)
        # 2) band geometry: sweeps in from the caster side, shutters closed at the end
        height = BAND_H * (1 - outro)
        if height < 2:
            return
        top = BAND_TOP + (BAND_H - height) / 2
        reach = -SKEW + (WIDTH + 2 * SKEW) * intro
        if mirror:
            xs = (WIDTH - reach, WIDTH + SKEW)
        else:
            xs = (-SKEW, reach)
        local_top = top - BAND_TOP
        poly = [(xs[0] + SKEW, local_top), (xs[1] + SKEW, local_top), (xs[1], local_top + height), (xs[0], local_top + height)]
        state = dict(p=p, t=t, intro=intro, outro=outro, mirror=mirror, elapsed=elapsed)
        # 3) compose the band layer
        layer = self.layer
        layer.blit(a['back'], (0, 0))
        scroll = int(t * 2900) % WIDTH
        direction = 1 if mirror else -1
        sx = scroll if mirror else -scroll
        layer.blit(self.streaks, (sx, 0), special_flags=pg.BLEND_RGB_ADD)
        layer.blit(self.streaks, (sx - direction * WIDTH, 0), special_flags=pg.BLEND_RGB_ADD)
        theme = self.themes.get(profile.theme, self.themes['energy'])
        face = a['face']
        drift = 22 * p
        if mirror:
            fx_ = WIDTH - 120 - face.get_width() + int((1 - intro) * 260) - drift
        else:
            fx_ = 120 - int((1 - intro) * 260) + drift
        face_rect = pg.Rect(int(fx_), BAND_H - PORTRAIT_H + 6, face.get_width(), PORTRAIT_H)
        state['face_rect'] = face_rect
        theme(self, layer, cut, state, 'back')
        image = self.flipped(a, 'face') if mirror else face
        outline = self.flipped(a, 'outline') if mirror else a['outline']
        glow_pulse = .55 + .45 * math.sin(t * 30)
        outline.set_alpha(int(150 + 90 * glow_pulse))
        layer.blit(outline, (face_rect.x - 6, face_rect.y - 6))
        layer.blit(image, face_rect)
        theme(self, layer, cut, state, 'front')
        # 4) clip the layer to the diagonal band
        if not is_open:
            self.mask.fill((0, 0, 0, 0))
            pg.draw.polygon(self.mask, (255, 255, 255, 255), poly)
            layer.blit(self.mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        s.blit(layer, (0, BAND_TOP))
        # 5) band edges: accent rails + thin highlight
        world = [(x, y + BAND_TOP) for x, y in poly]
        accent = profile.accent
        pg.draw.line(s, accent, world[0], world[1], 7)
        pg.draw.line(s, accent, world[3], world[2], 7)
        pg.draw.line(s, (255, 255, 255), (world[0][0], world[0][1] - 9), (world[1][0], world[1][1] - 9), 2)
        pg.draw.line(s, (255, 255, 255), (world[3][0], world[3][1] + 9), (world[2][0], world[2][1] + 9), 2)
        # 6) typography (slams in just after the band arrives)
        self.typography(s, a, profile, state, top)
        hook = getattr(self.visuals.get(profile.character_id), 'cinematic_overlay', None)
        if hook:
            hook(s, cut, pg.Rect(0, int(top), WIDTH, int(height)))
        # 7) quick flashes: activation flash and title-impact flash
        flash = 0
        if p < .09:
            flash = int(235 * (1 - p / .09))
        elif .2 <= p < .27:
            flash = int(70 * (1 - (p - .2) / .07))
        if flash:
            self.dim.fill((255, 255, 255))
            self.dim.set_alpha(flash)
            s.blit(self.dim, (0, 0))

    @staticmethod
    def flipped(a, key, index=None):
        cache_key = (key, index)
        if cache_key not in a['flipped']:
            source = a[key] if index is None else a[key][index]
            a['flipped'][cache_key] = pg.transform.flip(source, True, False)
        return a['flipped'][cache_key]

    def typography(self, s, a, profile, state, top):
        p, mirror = state['p'], state['mirror']
        if p < .16:
            return
        slam = min(1.0, (p - .16) / .08)
        scale = 1.0 + .55 * (1 - ease_out(slam))
        alpha = int(255 * min(1.0, slam * 1.6) * (1 - state['outro']))
        level = max(0, min(8, round(8 * (alpha / 255) * (.7 + .3 * math.sin(state['t'] * 22)))))
        title, glow = a['title'], a['glows'][level]
        if scale != 1.0:
            size = (int(title.get_width() * scale), int(title.get_height() * scale))
            title = pg.transform.smoothscale(title, size)
            glow = pg.transform.smoothscale(glow, size)
        anchor_x = 470 if mirror else WIDTH - 60
        slide = int(30 * (1 - ease_out(slam))) * (1 if mirror else -1)
        cy = int(top + 160)
        rect = title.get_rect()
        if mirror:
            rect.midleft = (60 + slide, cy)
        else:
            rect.midright = (anchor_x + slide, cy)
        if level:
            for dx, dy in ((-3, -2), (3, 2)):
                s.blit(glow, rect.move(dx, dy), special_flags=pg.BLEND_ADD)
        title.set_alpha(alpha)
        s.blit(title, rect)
        name = a['name']
        name.set_alpha(alpha)
        nrect = name.get_rect()
        if mirror:
            nrect.bottomleft = (rect.left + 6, rect.top + 8)
        else:
            nrect.bottomright = (rect.right - 6, rect.top + 8)
        bar = pg.Rect(nrect.x - 14, nrect.y + 6, nrect.width + 28, nrect.height - 8)
        pg.draw.rect(s, (*profile.accent,), bar.inflate(0, -4), 0)
        s.blit(name, nrect)
        if a['subtitle'] is not None:
            sub = a['subtitle']
            sub.set_alpha(alpha)
            srect = sub.get_rect()
            if mirror:
                srect.topleft = (rect.left + 8, rect.bottom - 2)
            else:
                srect.topright = (rect.right - 8, rect.bottom - 2)
            s.blit(sub, srect)


# ---- built-in themes ------------------------------------------------------------
def theme_energy(r, layer, cut, state, stage):
    """Generic theme for any professor: rotating light rays behind the portrait."""
    accent = cut.profile.accent
    face = state['face_rect']
    cx, cy = face.centerx, face.y + face.height // 3
    if stage == 'back':
        spin = state['t'] * 1.8
        for i in range(16):
            ang = spin + i * math.tau / 16
            x2, y2 = cx + math.cos(ang) * 900, cy + math.sin(ang) * 900
            x3, y3 = cx + math.cos(ang + .07) * 900, cy + math.sin(ang + .07) * 900
            pg.draw.polygon(layer, (*accent, 46), [(cx, cy), (x2, y2), (x3, y3)])
    else:
        for i in range(10):
            k = (state['t'] * 3 + i / 10) % 1
            ang = i * 2.3
            pg.draw.circle(layer, (255, 255, 255, int(200 * (1 - k))),
                           (int(cx + math.cos(ang) * 260 * k), int(cy + math.sin(ang) * 160 * k)), 3)


def theme_satellite(r, layer, cut, state, stage):
    """Benoit: cyan targeting interface, scanlines, reticle lock and digital interference."""
    accent = cut.profile.accent
    face = state['face_rect']
    t, p = state['t'], state['p']
    if stage == 'back':
        for x in range(0, WIDTH, 48):
            pg.draw.line(layer, (*accent, 34), (x, 0), (x, BAND_H))
        for y in range(0, BAND_H, 48):
            pg.draw.line(layer, (*accent, 34), (0, y), (WIDTH, y))
        # Orbit arc and satellite glyph sweeping across the band
        ox = int((t * 520) % (WIDTH + 200)) - 100
        ox = WIDTH - ox if state['mirror'] else ox
        pg.draw.arc(layer, (*accent, 90), (-200, -380, WIDTH + 400, 640), math.pi * 1.05, math.pi * 1.95, 2)
        pg.draw.rect(layer, (*accent, 200), (ox - 9, 34, 18, 10))
        pg.draw.rect(layer, (220, 250, 255, 200), (ox - 30, 36, 18, 6))
        pg.draw.rect(layer, (220, 250, 255, 200), (ox + 12, 36, 18, 6))
        return
    # Scan line sweeping the band
    sy = int((t * 980) % BAND_H)
    pg.draw.line(layer, (*accent, 210), (0, sy), (WIDTH, sy), 2)
    pg.draw.line(layer, (*accent, 70), (0, sy - 4), (WIDTH, sy - 4), 1)
    # Reticle closing on the face, then locking
    cx, cy = face.centerx, face.y + int(face.height * .40)
    lock = ease_out(min(1.0, p / .55))
    radius = int(150 - 82 * lock)
    spin = t * (6 if lock < 1 else 1.5)
    col = (255, 90, 90) if p > .55 and int(t * 16) % 2 == 0 else accent
    pg.draw.circle(layer, (*col, 230), (cx, cy), radius, 2)
    pg.draw.circle(layer, (*col, 140), (cx, cy), max(6, radius - 18), 1)
    for i in range(4):
        ang = spin + i * math.pi / 2
        x1, y1 = cx + math.cos(ang) * (radius - 10), cy + math.sin(ang) * (radius - 10)
        x2, y2 = cx + math.cos(ang) * (radius + 22), cy + math.sin(ang) * (radius + 22)
        pg.draw.line(layer, (*col, 240), (x1, y1), (x2, y2), 3)
    b = radius + 34
    for sx, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        px, py = cx + sx * b, cy + sy_ * b
        pg.draw.line(layer, (*accent, 220), (px, py), (px - sx * 20, py), 3)
        pg.draw.line(layer, (*accent, 220), (px, py), (px, py - sy_ * 20), 3)
    label = 'TARGET LOCKED' if p > .55 else 'ACQUIRING TARGET'
    img = r.ui.text_image(label, 18, accent, False, 3, False)[0]
    layer.blit(img, (cx - img.get_width() // 2, max(4, cy - b - 30)))
    coords = r.ui.text_image(f'SAT-07  AZ {int(120 + 40 * math.sin(t * 3)):03d}  EL {int(64 + 9 * math.cos(t * 4)):02d}',
                             16, (200, 245, 255), False, 2, False)[0]
    layer.blit(coords, (face.right + 18, BAND_H - 34) if not state['mirror'] else (face.x - coords.get_width() - 18, BAND_H - 34))
    # Brief digital interference: displaced slices with a chromatic ghost
    if .30 < p < .35 or .62 < p < .65:
        rng = random.Random(int(t * 60))
        for _ in range(5):
            y = rng.randrange(0, BAND_H - 20)
            h = rng.randrange(6, 22)
            dx = rng.randrange(-40, 40)
            slice_ = layer.subsurface((0, y, WIDTH, h)).copy()
            layer.blit(slice_, (dx, y))
            pg.draw.line(layer, (255, 70, 90, 160), (0, y), (WIDTH, y), 1)


def theme_clone(r, layer, cut, state, stage):
    """Bhutta: digital duplication with four coloured afterimages and glowing outline."""
    face = state['face_rect']
    t, p = state['t'], state['p']
    a = r.assets(cut.profile)
    if stage == 'back':
        # Circuit traces fanning into four outputs
        accent = cut.profile.accent
        for i, color in enumerate(CLONE_TINTS):
            y = 50 + i * 62
            x0 = face.right - 60 if not state['mirror'] else face.left + 60
            x1 = WIDTH if not state['mirror'] else 0
            pg.draw.line(layer, (*color, 120), (x0, BAND_H // 2), (x0 + (x1 - x0) * .25, y), 2)
            pg.draw.line(layer, (*color, 120), (x0 + (x1 - x0) * .25, y), (x1, y), 2)
            pk = (t * 1.6 + i * .17) % 1
            px = x0 + (x1 - x0) * pk
            pg.draw.rect(layer, (*color, 230), (int(px) - 5, y - 3, 10, 6))
        # Four afterimages that split away from the original
        spread = 26 + 96 * ease_out(min(1.0, p / .5))
        for i, ghost in enumerate(a['clones']):
            g = r.flipped(a, 'clones', i) if state['mirror'] else ghost
            offset = (i - 1.5) * spread
            bob = int(6 * math.sin(t * 20 + i))
            g.set_alpha(int(120 + 60 * math.sin(t * 25 + i * 1.3)))
            layer.blit(g, (face.x + int(offset), face.y + bob))
        return
    # Rapid duplication flicker over the original during the entrance
    if p < .3 and int(t * 40) % 2 == 0:
        index = int(t * 40) // 2 % 4
        ghost = r.flipped(a, 'clones', index) if state['mirror'] else a['clones'][index]
        ghost.set_alpha(110)
        layer.blit(ghost, (face.x + 8, face.y))
    tag = r.ui.text_image('X4', 64, (255, 255, 255), True, 2, True)[0]
    tag.set_alpha(int(120 + 100 * abs(math.sin(t * 9))))
    if state['mirror']:
        layer.blit(tag, (face.x - tag.get_width() - 10, 18))
    else:
        layer.blit(tag, (face.right + 10, 18))
    for i, color in enumerate(CLONE_TINTS):
        pg.draw.rect(layer, (*color, 220), (face.x + 10 + i * 30, 14, 22, 6))


CutInRenderer.register_theme('energy', theme_energy)
CutInRenderer.register_theme('satellite', theme_satellite)
CutInRenderer.register_theme('clone', theme_clone)
