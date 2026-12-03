"""Original circuit-themed menus. Portraits/fonts/backgrounds are cached once."""
import math
from collections.abc import Mapping
from pathlib import Path
import pygame as pg
from . import image_cache
from . import showdown_art
from common.ui import UI, WHITE, MUTED, RED
from common.settings import WIDTH, HEIGHT
from .flow import (CHARACTER_SELECT, CPU_SELECTION_MS, GRID_COLUMNS, VS_DURATION_MS,
                   MAIN_MENU, MENU_ITEMS, TRAINING_LOCK_MS, STAGE_SELECT, RANDOM_STAGE, EASTER_EGG)
from . import easter_egg
from .school_stage import ASSET_ROOT as STAGE_ROOT, STAGE_NAMES, STAGES

ROOT = Path(__file__).resolve().parent


class LazyPortraits(Mapping):
    """(character id, 'select'|'vs') -> portrait surface, decoded on first access."""

    def __init__(self, roster, fighter_renderer, fallback):
        self._paths = {}
        self._chars = {}
        for c in roster:
            for kind, path in (('select', c.select_portrait), ('vs', c.vs_portrait)):
                self._paths[c.id, kind] = path
                self._chars[c.id, kind] = c
        self._renderer = fighter_renderer
        self._fallback = fallback
        self._loaded = {}

    def __getitem__(self, key):
        if key not in self._loaded:
            path = self._paths[key]
            try:
                portrait = image_cache.load(ROOT / path) if path else None
            except (OSError, pg.error):
                portrait = None
            if portrait is None:
                portrait = self._fallback(self._chars[key], self._renderer)
            self._loaded[key] = portrait
        return self._loaded[key]

    def __iter__(self):
        return iter(self._paths)

    def __len__(self):
        return len(self._paths)

class Screens(UI):
    def __init__(self, roster, fighter_renderer):
        super().__init__()
        self.roster = roster
        # Task 13: portraits load on first use through the shared image cache (the background
        # prefetch thread has usually decoded them already), instead of 14 synchronous decodes
        # (~0.5 s measured) before the main menu could appear.
        self.portraits = LazyPortraits(roster, fighter_renderer, self.fallback)
        self.scaled = {}
        self.background_image = self.make_background()
        self.overlay = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        # 2026-12-02: stage-select art is decoded on the prefetch thread from the start and its
        # scaled copies are built one stage per frame on the fighter-select screen (warm_stages),
        # so browsing maps never reads or rescales a 1672x941 PNG mid-frame.
        self.stage_paths = {stage_id: STAGE_ROOT / (stage_id + '.png') for stage_id in STAGES}
        self.stage_art_cache = {}
        self.story = easter_egg.StoryRenderer(self)
        image_cache.prefetch(self.stage_paths.values())

    def fallback(self, c, renderer):
        if c.id in renderer.visuals:
            return renderer.visuals[c.id].portrait.copy()
        s = pg.Surface((240, 240), pg.SRCALPHA)
        if c.initials or not c.enabled:
            pg.draw.circle(s, (39, 46, 61), (120, 85), 42)
            pg.draw.polygon(s, (39, 46, 61), [(36,220),(52,151),(92,132),(148,132),(188,151),(204,220)])
            self.text(s, c.initials or '?', 120, 84, 72, c.accent, True, True)
            self.text(s, 'PLACEHOLDER', 120, 205, 22, MUTED, True)
        else:
            # Reuse the actual existing artwork, facing inward after blitting.
            fighter = c.factory(100, 1)
            fighter.y = 207
            self.text(s,c.initials or '?',120,84,72,c.accent,True,True)
        return s

    def portrait(self, s, character, kind, rect, flip=False):
        key = (character.id, kind, rect.width, rect.height, flip)
        if key not in self.scaled:
            original = self.portraits[character.id, kind]
            bounds = original.get_bounding_rect(min_alpha=128)
            if bounds.width and bounds.height:
                original = original.subsurface(bounds)
            ratio = min(rect.width / original.get_width(), rect.height / original.get_height())
            size = (max(1, round(original.get_width()*ratio)), max(1, round(original.get_height()*ratio)))
            # Nearest-neighbor preserves pixel art; no distorted aspect ratios.
            result = pg.transform.scale(original, size)
            self.scaled[key] = pg.transform.flip(result, flip, False)
        image = self.scaled[key]
        s.blit(image, image.get_rect(midbottom=rect.midbottom))

    def make_background(self):
        s = pg.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = y / HEIGHT
            pg.draw.line(s, (round(19-10*t),round(24-13*t),round(35-17*t)), (0,y),(WIDTH,y))
        for x in range(-HEIGHT, WIDTH, 100):
            pg.draw.line(s, (29,35,47), (x,HEIGHT),(x+HEIGHT,0), 1)
        for i in range(18):
            x, y = (i*173) % WIDTH, 98+(i*71) % (HEIGHT-160)
            pg.draw.lines(s, (49,32,45), False, [(x,y),(x+48,y),(x+82,y-34),(x+190,y-34)], 2)
            pg.draw.circle(s, (91,43,57), (x,y), 3, 1)
        for y in range(0, HEIGHT, 4):
            pg.draw.line(s, (8,12,20), (0,y),(WIDTH,y))
        return s

    def base(self, s, elapsed, art=None):
        """Menu background: generated art (assets/showdown_ui) when present, else the circuit pattern."""
        image = art if art is not None else showdown_art.title_background()
        if image is not None:
            s.blit(image, (0, 0))
            if art is None:                                   # keep menu text readable
                self.overlay.fill((6, 8, 16, 120))
                s.blit(self.overlay, (0, 0))
            return
        s.blit(self.background_image, (0,0))
        for i in range(8):
            x = int((elapsed*85+i*193) % (WIDTH+100))-50
            y = 100+i*71
            pg.draw.line(s, (120,35,56), (x,y),(x+28,y), 2)

    def plate(self, s, rect, accent, selected=False):
        x,y,w,h = rect
        points = [(x+16,y),(x+w,y),(x+w,y+h-16),(x+w-16,y+h),(x,y+h),(x,y+16)]
        pg.draw.polygon(s,(23,29,40),points)
        pg.draw.polygon(s,accent if selected else (62,70,85),points,3 if selected else 1)
        pg.draw.line(s, (106,113,128), (x+20,y+4),(x+w-5,y+4),1)

    def name(self, s, name, x, y, max_width, size=42, color=WHITE):
        while size > 18 and self.measure(name,size,True) > max_width:
            size -= 2
        self.text(s,name,x,y,size,color,True,True)

    def epithet(self, s, character, x, y, max_width, size=18):
        """Optional roster title (e.g. Deokho Kim's BLACK DRAGON COMMANDO) on a dark band."""
        title = getattr(character, 'title', '')
        if not title:
            return
        while size > 12 and self.measure(title, size, True) > max_width - 24:
            size -= 1
        w = min(max_width, self.measure(title, size, True) + 28)
        band = pg.Rect(0, 0, w, size + 10)
        band.center = (x, y + size // 2 + 1)
        pg.draw.rect(s, (14, 6, 8), band)
        pg.draw.rect(s, character.accent, band, 1)
        pg.draw.rect(s, character.accent, (band.x, band.y, 5, band.height))
        self.text(s, title, x, y, size, character.accent, True, True)

    def main_menu(self, s, flow, elapsed):
        """Title menu: VERSUS keeps the existing match flow, TRAINING opens practice."""
        self.base(s,elapsed)
        fade = self.menu_fade()
        s.blit(fade,(0,0))
        # Every enabled roster professor, laid out from the roster (no hardcoded count/names).
        self.roster_cards(s,[c for c in self.roster if c.enabled],elapsed)
        logo = showdown_art.logo(470)
        if logo is not None:                                  # generated ECE SHOWDOWN logo
            s.blit(logo, (48, max(18, 150 - logo.get_height())))
            self.text(s,'WHO IS THE STRONGEST PROFESSOR?',70,178,22,(255,210,90),bold=True)
        else:
            self.text(s,'ECE SHOWDOWN',62,108,55,WHITE,bold=True,track=1)
            self.text(s,'WHO IS THE STRONGEST PROFESSOR?',70,170,22,(255,210,90),bold=True)
        descriptions = {'versus':'FIGHT THE CPU PROFESSOR','training':'PRACTICE ON THE STRAW DUMMY','two_player':'PLAY AGAINST A FRIEND','exit':'LEAVE THE GAME'}
        for i,(label,key) in enumerate(MENU_ITEMS):
            y = 280+i*78
            active = i == flow.menu_index
            x = 60+(18 if active else 0)
            rect = (x,y,430,70)
            self.plate(s,rect,RED if key!='training' else (255,195,72),active)
            if active:
                pulse = int(4+3*math.sin(elapsed*8))
                pg.draw.polygon(s,WHITE,[(x-28-pulse,y+27),(x-12-pulse,y+39),(x-28-pulse,y+51)])
                pg.draw.rect(s,RED if key!='training' else (255,195,72),(x+3,y+20,6,40))
            self.text(s,label,x+30,y+14,40,WHITE if active else (160,168,182),bold=True,track=3)
            self.text(s,descriptions[key],x+32,y+52,17,(255,195,72) if active and key=='training' else MUTED,track=2)
        if flow.exit_prompt:
            self.panel(s,'EXIT GAME?','',50)

    @staticmethod
    def card_layout(count, area=pg.Rect(572,112,684,520), gap=16):
        """Non-overlapping card rects for `count` portraits: 1 row up to 3, then 2 rows, then 3."""
        if count <= 0:
            return []
        rows = 1 if count <= 3 else 2 if count <= 8 else 3
        cols = math.ceil(count / rows)
        w = min(260, (area.width - gap * (cols - 1)) // cols)
        h = min(int(w * 1.25), (area.height - gap * (rows - 1)) // rows)
        rects = []
        for r in range(rows):
            n = min(cols, count - r * cols)
            if n <= 0:
                break
            span = n * w + (n - 1) * gap
            x0 = area.centerx - span // 2
            y0 = area.centery - (rows * h + (rows - 1) * gap) // 2 + r * (h + gap)
            rects.extend(pg.Rect(x0 + i * (w + gap), y0, w, h) for i in range(n))
        return rects

    def roster_cards(self, s, characters, elapsed):
        for i, (c, rect) in enumerate(zip(characters, self.card_layout(len(characters)))):
            bob = int(3 * math.sin(elapsed * 1.6 + i * 1.1))
            card = rect.move(0, bob)
            self.plate(s, card, c.accent, True)
            inner = card.inflate(-14, -48).move(0, -14)
            self.portrait(s, c, 'select', inner, flip=False)
            pg.draw.rect(s, c.accent, (card.x + 10, card.bottom - 34, card.width - 20, 3))
            self.name(s, c.name, card.centerx, card.bottom - 18, card.width - 24, 20)

    def menu_fade(self):
        if not hasattr(self,'_menu_fade'):
            fade = pg.Surface((WIDTH,HEIGHT),pg.SRCALPHA)
            for x in range(0,WIDTH,4):
                a = max(0,min(235,int(255*(1-(x-430)/520)))) if x>430 else 235
                pg.draw.rect(fade,(10,13,21,a),(x,0,4,HEIGHT))
            for y in range(HEIGHT-140,HEIGHT,2):
                pg.draw.line(fade,(10,13,21,int(220*(y-(HEIGHT-140))/140)),(0,y),(WIDTH,y))
            self._menu_fade = fade
        return self._menu_fade

    # 2 PLAYERS select (2026-12-02): P1's pick stays in the left panel, P2's in the right one.
    P1_COLOR, P2_COLOR = (255, 92, 104), (96, 176, 255)
    P1_PANEL, P2_PANEL = pg.Rect(40, 163, 330, 420), pg.Rect(910, 163, 330, 420)

    def player_panel(self, s, rect, number, character, locked, elapsed):
        color = self.P1_COLOR if number == 1 else self.P2_COLOR
        active = character is not None and not locked
        self.plate(s, rect, color, character is not None)
        self.text(s, f'PLAYER {number}', rect.x + 24, rect.y + 16, 27, color, bold=True, track=2)
        if character is None:                                 # P2 waits for P1's pick
            card = showdown_art.fit_height('cpu_mystery.png', 210)
            if card is not None:
                s.blit(card, card.get_rect(center=(rect.centerx, rect.y + 190)))
            else:
                self.text(s, '?', rect.centerx, rect.y + 120, 130, color, True, True)
            self.text(s, 'WAITING FOR PLAYER 1', rect.centerx, rect.bottom - 68, 22, MUTED, True)
            return
        self.portrait(s, character, 'select', pg.Rect(rect.x + 20, rect.y + 60, rect.width - 40, 250), number == 2)
        self.name(s, character.name, rect.centerx, rect.y + 318, rect.width - 30, 36)
        self.epithet(s, character, rect.centerx, rect.y + 358, rect.width - 30, 16)
        if locked:
            pg.draw.rect(s, color, (rect.x + 20, rect.bottom - 36, rect.width - 40, 26))
            self.text(s, 'LOCKED', rect.centerx, rect.bottom - 34, 22, WHITE, True, True, track=3)
        elif active and math.sin(elapsed * 6) > -.4:
            self.text(s, 'SELECTING...', rect.centerx, rect.bottom - 34, 22, color, True, True)

    def select_two_player(self, s, flow, elapsed):
        self.base(s, elapsed)
        second = flow.selecting_player == 2
        color = self.P2_COLOR if second else self.P1_COLOR
        self.text(s, 'SELECT YOUR FIGHTER', 60, 89, 48, WHITE, bold=True)
        self.player_panel(s, self.P1_PANEL, 1, flow.player if second else flow.highlighted, second, elapsed)
        self.player_panel(s, self.P2_PANEL, 2, flow.highlighted if second else None, False, elapsed)
        start = max(0, flow.index // GRID_COLUMNS - 1) * GRID_COLUMNS
        for visible, c in enumerate(flow.roster[start:start + GRID_COLUMNS * 2]):
            box = pg.Rect(390 + visible % GRID_COLUMNS * 127, 163 + visible // GRID_COLUMNS * 158, 119, 148)
            active = start + visible == flow.index
            picked = second and c == flow.player
            self.plate(s, box, color if active else self.P1_COLOR if picked else c.accent, active or picked)
            self.portrait(s, c, 'select', pg.Rect(box.centerx - 48, box.y + 26, 96, 88))
            self.name(s, c.name.replace('PROFESSOR ', ''), box.centerx, box.y + 118, 108, 22)
            if not c.enabled:
                self.text(s, 'LOCKED', box.x + 12, box.y + 12, 18, c.accent, bold=True)
            if picked:
                self.text(s, 'P1', box.x + 18, box.y + 7, 23, self.P1_COLOR, bold=True)
            if active:
                self.text(s, 'P2' if second else 'P1', box.right - 34, box.y + 7, 23, color, bold=True)
                pulse = 4 + int(3 * (.5 + .5 * math.sin(elapsed * 7)))
                pg.draw.line(s, WHITE, (box.x + 10, box.bottom - pulse), (box.x + 68, box.bottom - pulse), 3)
        turn = pg.Rect(390, 489, 500, 94)
        self.plate(s, turn, color, True)
        self.text(s, f'PLAYER {flow.selecting_player}', turn.centerx, turn.y + 14, 34, color, True, True, track=3)
        self.text(s, 'SELECT YOUR FIGHTER', turn.centerx, turn.y + 56, 23, WHITE, True)
        if flow.exit_prompt:
            self.panel(s, 'EXIT GAME?', '', 50)

    def select(self, s, flow, elapsed):
        if getattr(flow, 'mode', '') == 'two_player':
            self.select_two_player(s, flow, elapsed)
            return
        self.base(s,elapsed)
        training = getattr(flow,'training',False)
        self.text(s, 'TRAINING  /  SELECT YOUR PROFESSOR' if training else 'SELECT YOUR FIGHTER', 60,89,48,WHITE,bold=True)
        selected = flow.highlighted
        left = pg.Rect(55,163,435,407)
        self.plate(s,left,selected.accent,True)
        self.text(s,'PLAYER 1',78,180,25,selected.accent,bold=True,track=2)
        self.portrait(s,selected,'select',pg.Rect(116,222,310,267))
        self.name(s,selected.name,272,494 if getattr(selected,'title','') else 509,390,42)
        self.epithet(s,selected,272,541,390,17)
        # A scrolling grid supports additional roster entries without layout edits.
        row = flow.index // GRID_COLUMNS
        start = max(0,row-1)*GRID_COLUMNS
        for visible,c in enumerate(flow.roster[start:start+GRID_COLUMNS*2]):
            index = start+visible
            box = pg.Rect(530+(visible%GRID_COLUMNS)*170,163+(visible//GRID_COLUMNS)*157,160,141)
            active = index == flow.index
            self.plate(s,box,c.accent,active)
            self.portrait(s,c,'select',pg.Rect(box.centerx-45,box.y+12,90,88))
            self.name(s,c.name,box.centerx,box.y+105,146,22)
            if not c.enabled:
                self.text(s,'LOCKED',box.x+12,box.y+12,18,c.accent,bold=True)
            if active:
                pulse = 4+int(3*(.5+.5*math.sin(elapsed*7)))
                pg.draw.line(s,WHITE,(box.x+10,box.bottom-pulse),(box.x+68,box.bottom-pulse),3)
                self.text(s,'P1',box.right-35,box.y+12,23,WHITE,bold=True)
        cpu_box = pg.Rect(530,489,670,81)
        if training:
            self.plate(s,cpu_box,(255,195,72))
            self.text(s,'PARTNER',550,503,23,(255,195,72),bold=True)
            self.text(s,'STRAW PRACTICE DUMMY',680,514,31,WHITE,bold=True)
            if flow.lock_ms is not None:
                pg.draw.rect(s,(255,195,72),(530,580,int(670*min(1,flow.lock_ms/TRAINING_LOCK_MS)),4))
                self.text(s,'READY TO TRAIN',272,585,25,selected.accent,True,True)
        else:
            self.plate(s,cpu_box,(117,214,245))
            self.text(s,'CPU',550,503,23,(117,214,245),bold=True)
        if training:
            pass
        elif flow.lock_ms is None:
            self.cpu_thumb(s,None,elapsed)
        else:
            pool = [c for c in flow.roster if c.enabled]
            cpu = flow.cpu if flow.lock_ms > CPU_SELECTION_MS*.7 else pool[int(flow.lock_ms/90)%len(pool)]
            self.text(s,cpu.name,630,514,31,WHITE,bold=True)
            self.cpu_thumb(s,cpu,elapsed)
            pg.draw.rect(s,RED,(530,580,int(670*min(1,flow.lock_ms/CPU_SELECTION_MS)),4))
            self.text(s,'FIGHTER LOCKED',272,585,25,selected.accent,True,True)
        if flow.exit_prompt:
            self.panel(s,'EXIT GAME?','',50)

    CPU_THUMB = pg.Rect(1112,493,76,73)

    def cpu_thumb(self, s, character, elapsed):
        """Small CPU portrait at the right of the CPU box; a '?' mystery card before the pick."""
        rect = self.CPU_THUMB
        pg.draw.rect(s,(12,16,26),rect,border_radius=6)
        if character is not None:
            self.portrait(s,character,'select',rect.inflate(-6,-4))
        else:
            card = showdown_art.fit_height('cpu_mystery.png',rect.height-4)
            if card is not None:
                s.blit(card,card.get_rect(center=rect.center))
            else:                                             # code-drawn silhouette fallback
                shade = (40+int(18*(.5+.5*math.sin(elapsed*4))),)*3
                pg.draw.circle(s,shade,(rect.centerx,rect.y+28),13)
                pg.draw.ellipse(s,shade,(rect.centerx-24,rect.y+44,48,26))
                self.text(s,'?',rect.centerx,rect.y+10,34,(117,214,245),True,True)
        pg.draw.rect(s,(117,214,245),rect,2,border_radius=6)

    STAGE_ACCENT = (255, 195, 72)

    PREVIEW_SIZE = (640, 360)
    THUMB_SIZE = (168, 94)

    @staticmethod
    def cover(source, size, smooth):
        """`source` scaled to cover `size`, centre-cropped."""
        k = max(size[0] / source.get_width(), size[1] / source.get_height())
        dims = (max(size[0], round(source.get_width() * k)), max(size[1], round(source.get_height() * k)))
        scaled = (pg.transform.smoothscale if smooth else pg.transform.scale)(source, dims)
        rect = pg.Rect((0, 0), size)
        rect.center = scaled.get_rect().center
        return scaled.subsurface(rect).copy()

    STAGE_STEPS = 4

    def build_step(self, stage_id, art):
        """One slice of a stage's stage-select surfaces (each a few ms); returns False on failure."""
        step = art['_step']
        try:
            if step == 0:
                source = image_cache.load(self.stage_paths[stage_id], alpha=False)
                art['_full'] = self.cover(source, (WIDTH, HEIGHT), False)   # nearest: crisp pixel art
            elif step == 1:
                backdrop = art['_full'].copy()
                shade = pg.Surface((WIDTH, HEIGHT)); shade.fill((6, 8, 16)); shade.set_alpha(205)
                backdrop.blit(shade, (0, 0))
                art['backdrop'] = backdrop
            elif step == 2:
                art[self.PREVIEW_SIZE] = pg.transform.smoothscale(art['_full'], self.PREVIEW_SIZE)
            else:
                thumb = pg.transform.smoothscale(art[self.PREVIEW_SIZE], self.THUMB_SIZE)
                dim = thumb.copy()
                veil = pg.Surface(self.THUMB_SIZE); veil.fill((6, 8, 16)); veil.set_alpha(140)
                dim.blit(veil, (0, 0))
                art['thumb'], art['thumb_dim'] = thumb, dim
                del art['_full']
        except (OSError, pg.error, KeyError):
            return False
        art['_step'] = step + 1
        return True

    def build_stage(self, stage_id):
        """All stage-select surfaces of one stage: dimmed backdrop, preview, thumbnail (bright/dim)."""
        art = self.stage_art_cache.get(stage_id, {'_step': 0})
        if art is None or art['_step'] >= self.STAGE_STEPS:
            return art
        self.stage_art_cache[stage_id] = art
        while art['_step'] < self.STAGE_STEPS:
            if not self.build_step(stage_id, art):
                self.stage_art_cache[stage_id] = None
                return None
        return art

    def warm_stages(self):
        """Do one small slice of stage-select preparation per call (never waits on the disk).

        Every stage is built in STAGE_STEPS slices once its PNG is decoded, then the screen's
        text is rendered once off-screen, so the first stage-select frame is as fast as the rest.
        """
        for stage_id, path in self.stage_paths.items():
            art = self.stage_art_cache.get(stage_id, {'_step': 0})
            if art is None or art['_step'] >= self.STAGE_STEPS:
                continue
            if art['_step'] == 0 and not image_cache.ready(path):
                return
            self.stage_art_cache[stage_id] = art
            if not self.build_step(stage_id, art):
                self.stage_art_cache[stage_id] = None
            return
        if not hasattr(self, '_stage_text_jobs'):
            self._stage_text_jobs, self._stage_record = [], 0
            self._stage_scratch = pg.Surface((WIDTH, HEIGHT))
        jobs = self._stage_text_jobs
        stages = (RANDOM_STAGE,) + tuple(self.stage_paths)
        if self._stage_record < len(stages):
            # Record (without rendering) the text calls of one highlighted stage per frame...
            dummy = type('StageWarm', (), {})()
            dummy.stages, dummy.player, dummy.cpu, dummy.mode = stages, None, None, ''
            dummy.stage_index = self._stage_record
            dummy.highlighted_stage = stages[self._stage_record]
            self._stage_record += 1
            self.text = lambda s, *args, **kw: jobs.append((args, kw))
            base, self.base = self.base, lambda *args: None   # the backdrop is not needed here
            try:
                self.stage_select(pg.Surface((1, 1)), dummy, 0.0)
            finally:
                del self.text, self.base                    # back to the class methods
            return
        for _ in range(1):                                  # ...then render one per frame (a new font size costs ~20 ms)
            if not jobs:
                return
            args, kw = jobs.pop()
            self.text(self._stage_scratch, *args, **kw)

    def stage_image(self, stage_id, size):
        """Prebuilt stage surface: (WIDTH, HEIGHT) dimmed backdrop, preview or thumbnail size."""
        art = self.build_stage(stage_id) if stage_id != RANDOM_STAGE else None
        if art is None:
            return None
        if size == (WIDTH, HEIGHT):
            return art['backdrop']
        if size == self.THUMB_SIZE:
            return art['thumb']
        if size not in art:
            art[size] = pg.transform.smoothscale(art[self.PREVIEW_SIZE], size)
        return art[size]

    def stage_art(self, s, stage_id, rect, elapsed, dim=False):
        image = self.stage_image(stage_id, rect.size)
        if image is not None and dim and rect.size == self.THUMB_SIZE:
            image = self.stage_art_cache[stage_id]['thumb_dim']
        if image is not None:
            s.blit(image, rect)
            return
        pg.draw.rect(s, (14, 18, 30), rect)                   # RANDOM: pulsing '?' card
        for i in range(0, rect.width + rect.height, 28):
            pg.draw.line(s, (26, 32, 48), (rect.x + i, rect.y), (rect.x + i - rect.height, rect.bottom), 2)
        glow = int(170 + 60 * math.sin(elapsed * 5))
        size = max(28, rect.height // 2)
        self.text(s, '?', rect.centerx, rect.centery - size // 2 - 4, size, (glow, glow // 2 + 60, 60), True, True)

    @staticmethod
    def stage_label(stage_id):
        return 'RANDOM' if stage_id == RANDOM_STAGE else STAGE_NAMES.get(stage_id, stage_id.replace('_', ' ').upper())

    def stage_select(self, s, flow, elapsed):
        """Map choice after both fighters are locked; LEFT/RIGHT browse, CONFIRM picks."""
        current = flow.highlighted_stage
        backdrop = self.stage_image(current, (WIDTH, HEIGHT))
        if backdrop is not None:
            s.blit(backdrop, (0, 0))                         # pre-dimmed copy
        else:
            self.base(s, elapsed)
        self.text(s, 'SELECT STAGE', 60, 40, 48, WHITE, bold=True)
        if flow.player is not None and flow.cpu is not None:
            self.text(s, f'{flow.player.name}   VS   {flow.cpu.name}', WIDTH - 60 - self.measure(
                f'{flow.player.name}   VS   {flow.cpu.name}', 22, True), 58, 22, MUTED, bold=True)
        # Large preview of the highlighted stage.
        preview = pg.Rect(0, 0, 640, 360)
        preview.midtop = (WIDTH // 2, 104)
        frame = preview.inflate(12, 12)
        pg.draw.rect(s, (10, 12, 20), frame)
        self.stage_art(s, current, preview, elapsed)
        pg.draw.rect(s, self.STAGE_ACCENT, frame, 3)
        band = pg.Rect(preview.x, preview.bottom - 54, preview.width, 54)
        if getattr(self, '_stage_band', None) is None or self._stage_band.get_size() != band.size:
            self._stage_band = pg.Surface(band.size); self._stage_band.fill((6, 8, 16))
            self._stage_band.set_alpha(200)
        s.blit(self._stage_band, band)
        self.name(s, self.stage_label(current), preview.centerx, band.y + 9, preview.width - 40, 36)
        # Arrows either side of the preview.
        pulse = int(4 + 3 * math.sin(elapsed * 8))
        cy = preview.centery
        pg.draw.polygon(s, WHITE, [(preview.x - 30 - pulse, cy), (preview.x - 12 - pulse, cy - 18), (preview.x - 12 - pulse, cy + 18)])
        pg.draw.polygon(s, WHITE, [(preview.right + 30 + pulse, cy), (preview.right + 12 + pulse, cy - 18), (preview.right + 12 + pulse, cy + 18)])
        # Thumbnail strip.
        count = len(flow.stages)
        w, gap = self.THUMB_SIZE[0], 16
        w = min(w, (WIDTH - 120 - gap * (count - 1)) // count)
        h = self.THUMB_SIZE[1] if w == self.THUMB_SIZE[0] else round(w * 9 / 16)
        x0 = WIDTH // 2 - (count * w + (count - 1) * gap) // 2
        for i, stage_id in enumerate(flow.stages):
            rect = pg.Rect(x0 + i * (w + gap), 492, w, h)
            active = i == flow.stage_index
            self.stage_art(s, stage_id, rect, elapsed, dim=not active)
            pg.draw.rect(s, self.STAGE_ACCENT if active else (62, 70, 85), rect.inflate(6, 6), 3 if active else 1)
            self.name(s, self.stage_label(stage_id), rect.centerx, rect.bottom + 8, w, 17,
                      WHITE if active else MUTED)

    def vs(self, s, flow, elapsed):
        self.base(s,elapsed,showdown_art.vs_background())
        t = flow.elapsed_ms / 1000
        progress = min(1,t/.55)
        slide = int((1-progress)**3 * WIDTH*.6)
        impact = max(0,1-abs(t-.6)/.14)
        shake = int(math.sin(t*140)*impact*7)
        left = pg.Rect(65-slide+shake,143,440,427)
        right = pg.Rect(WIDTH-505+slide+shake,143,440,427)
        for c,rect,label,flip in ((flow.player,left,'PLAYER 1',False),(flow.cpu,right,'PLAYER 2' if getattr(flow, 'mode', '') == 'two_player' else 'CPU',True)):
            self.plate(s,rect,c.accent,True)
            pg.draw.polygon(s,tuple(v//5 for v in c.accent),[(rect.x+5,rect.y+85),(rect.right-5,rect.y+20),(rect.right-5,rect.bottom-5),(rect.x+5,rect.bottom-5)])
            self.text(s,label,rect.x+24,rect.y+20,29,c.accent,bold=True,track=3)
            self.portrait(s,c,'vs',pg.Rect(rect.x+65,rect.y+67,310,287),flip)
            self.name(s,c.name,rect.centerx,rect.bottom-(68 if getattr(c,'title','') else 52),400,40)
            self.epithet(s,c,rect.centerx,rect.bottom-27,400,17)
        if t >= .4:
            center = (WIDTH//2+shake,HEIGHT//2)
            radius = 74+int(impact*20)
            for r in (radius+18,radius+9,radius):
                pg.draw.polygon(s,(95+(r%3)*20,28,49),[(center[0],center[1]-r),(center[0]+r,center[1]),(center[0],center[1]+r),(center[0]-r,center[1])],2)
            self.text(s,'VS',center[0],center[1]-40,110,WHITE,True,True)
            for i in range(12):
                angle = i*math.tau/12+t*.15
                r = 110+((t*120+i*29)%120)
                pg.draw.line(s,(221,72,92),(center[0]+math.cos(angle)*r,center[1]+math.sin(angle)*r),
                             (center[0]+math.cos(angle)*(r+16),center[1]+math.sin(angle)*(r+16)),2)
        self.text(s,'MATCHUP CONFIRMED',WIDTH//2,603,29,WHITE,True,True,track=3)
        if impact:
            self.overlay.fill((255,234,223,int(impact*45)))
            s.blit(self.overlay,(0,0))
        fade = max(0,(flow.elapsed_ms-(VS_DURATION_MS-250))/250)
        if fade:
            self.overlay.fill((0,0,0,min(255,int(fade*255))))
            s.blit(self.overlay,(0,0))

    def draw(self,s,flow,elapsed,message=''):
        if flow.state == MAIN_MENU:
            self.main_menu(s,flow,elapsed)
        elif flow.state == CHARACTER_SELECT:
            self.select(s,flow,elapsed)
            self.warm_stages()                                # stage select comes next
        elif flow.state == STAGE_SELECT:
            self.stage_select(s,flow,elapsed)
            student = easter_egg.story_for(getattr(flow,'player',None), getattr(flow,'cpu',None))
            if student and getattr(flow,'easter_egg',False):
                self.story.prefetch(student)                  # decode the story art meanwhile
        elif flow.state == EASTER_EGG:
            self.story.draw(s,flow,elapsed)
        else:
            self.vs(s,flow,elapsed)
        if message:
            pg.draw.rect(s,(15,19,28),(0,HEIGHT-37,WIDTH,37))
            self.text(s,message,WIDTH//2,HEIGHT-29,22,(255,183,109),True)
