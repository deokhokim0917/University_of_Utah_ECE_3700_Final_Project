"""Professor sprite fighters, cached arena artwork, and combat HUD."""
import math
from pathlib import Path
import pygame as pg
from common.ui import UI, INK, WHITE, RED, MUTED
from common.settings import *
from importlib import import_module
from .roster import ROSTER
from .fx_render import ImpactRenderer
from .cutin_render import CutInRenderer
from .special_render import SpecialRenderer
from .health import MAX_HP
from .school_stage import SchoolStage
from . import showdown_art

# Visible versus-stage trim (columns, pillar caps, balustrade, lower panels) where
# cosmetic chips may appear; (x, y, size).  Presentation only, never collision.
STAGE_TRIM = ([(60,345,5),(1220,345,5),(290,385,5),(990,385,5)]
              + [(x,405,4) for x in range(130,1180,95)]
              + [(x,470,3) for x in (180,430,650,860,1100)])

# ---- Top-HUD health bar styling -------------------------------------------------
BAR_W, BAR_H, BAR_SHEAR = 476, 24, 9      # fill window size and its diagonal lean (px)
HP_STOPS = ((0,(236,58,72)),              # critical red
            (22,(247,104,80)),            # red-orange
            (42,(245,158,62)),            # orange
            (60,(216,208,74)),            # yellow
            (78,(148,210,90)),            # lime
            (100,(58,226,174)))           # bright mint / turquoise

def _mix(a,b,t):
    t = max(0.0,min(1.0,t))
    return tuple(int(round(a[i]+(b[i]-a[i])*t)) for i in range(3))

def _hp_color(hp):
    """Smooth mint -> lime -> yellow -> orange -> red ramp as health drops."""
    hp = max(0.0,min(100.0,hp))
    for (h0,c0),(h1,c1) in zip(HP_STOPS,HP_STOPS[1:]):
        if hp <= h1:
            return _mix(c0,c1,(hp-h0)/(h1-h0))
    return HP_STOPS[-1][1]

class LazyVisuals(dict):
    """Character visuals built on first use (sheets are slow to decode and slice).

    Only *built* visuals appear in values()/items(), so per-frame loops touch just the
    characters that are actually on screen; ``visuals[id]`` / ``get(id)`` build on demand.
    """
    def __init__(self, factory):
        super().__init__()
        self._factory = factory
        self._known = {}

    def register(self, character):
        self._known.setdefault(character.id, character)

    def __contains__(self, key):
        return dict.__contains__(self, key) or key in self._known

    def __getitem__(self, key):
        if not dict.__contains__(self, key):
            if key not in self._known:
                raise KeyError(key)
            dict.__setitem__(self, key, self._factory(self._known[key]))
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def built(self, key):
        return dict.__contains__(self, key)


# Extra top-level art folders a character's visuals load at build time (prefetched with it).
EXTRA_ASSETS = {'deokho_kim': 'assets/deokho_commands'}
# Frame-cache pack folder of each character (decoded in the background once the fighter is picked).
PACK_ROOTS = {'professor_bhutta': 'bhutta', 'professor_benoit': 'benoit', 'professor_habtamu': 'habtamu',
              'professor_bellows': 'bellows', 'professor_fatemeh': 'fatemeh', 'junho': 'junho'}


def asset_paths(characters):
    """Every PNG a roster character's visuals may load (portraits first), for prefetching."""
    root = Path(__file__).resolve().parent
    first, rest = [], []
    # Select portraits first (the main menu's roster cards need them), then VS portraits.
    first += [root / c.select_portrait for c in characters if c.select_portrait]
    first += [root / c.vs_portrait for c in characters if c.vs_portrait]
    for c in characters:
        folder = (root / c.sprite_sheet).parent if c.sprite_sheet else None
        if folder is not None and folder.is_dir():
            rest.extend(sorted(folder.glob('*.png')))
        extra = EXTRA_ASSETS.get(c.id)
        if extra is not None and (root / extra).is_dir():
            rest.extend(sorted((root / extra).glob('*.png')))       # e.g. Deokho's command art
    rest.extend(sorted((root / 'assets' / 'showdown_ui').glob('*.png')))
    seen, ordered = set(), []
    for path in first + rest:
        if path not in seen:
            seen.add(path); ordered.append(path)
    return ordered


def frame_cache_plans(characters):
    """Scaled-frame cache plans of the characters whose visuals module provides cache_plans()
    (the large named-animation packs: Bhutta, Bellows, Fatemeh, Habtamu)."""
    plans = []
    for c in characters:
        module = c.visual_class.split(':')[0] if c.visual_class else None
        if not module:
            continue
        try:
            plans.extend(import_module(module).cache_plans())
        except (AttributeError, ImportError, OSError, ValueError, KeyError):
            continue
    return plans


def _cutin_profile(character):
    """The cut-in profile the fight really uses (registered one: e.g. with the VS portrait filled in).

    2026-12-02: preloading character.cinematic missed profiles whose portrait is filled in at
    registration, so their cut-in art was still read from disk on the first ultimate (up to
    ~110 ms hitch).
    """
    from .cinematics import profile_for
    return profile_for(character.id) or getattr(character,'cinematic',None)


class Renderer(UI):
    def __init__(self):
        super().__init__()
        self.background=self.make_background()
        self._hud_round = None
        self._hud_time = None
        self._hud_hp = []
        self._name_images = {}
        self._hp_frames = {}
        self._hp_fill_cache = {}
        self.names = ('PROFESSOR BHUTTA', 'PROFESSOR BENOIT')
        # 2026-12-02: art-based fight HUD (assets/hud).  Falls back to the drawn HUD if missing.
        from .fight_hud import FightHud, available as hud_available
        self.art_hud = FightHud(self) if hud_available() else None
        self.colors = (RED, WHITE)
        self.accents = ((246,80,112),(117,214,245))
        # Visuals are registered for every enabled professor but only *built* when a fight /
        # training session selects them (preload) or something draws them (see LazyVisuals).
        self.visuals=LazyVisuals(self.build_visual)
        for character in ROSTER:
            if character.enabled:self.register_visual(character)
        # Shared presentation systems for every registered character.
        self.impacts=ImpactRenderer({c.id:(c.cinematic.accent if c.cinematic else c.accent) for c in ROSTER})
        self.specials=SpecialRenderer(self)
        self.cutins=CutInRenderer(self,self.visuals)
        self._shake_scratch=None
        # World clock stops idle loops and stage motion during freezing sequences.
        self._freeze_offset=0.0
        self._frozen_at=None
        # School scenery has no destructible courtyard trim.
        self.scenery=()
        self.scenery_surface=self.background

    # Compatibility aliases for existing screenshots/tests; drawing uses the registry.
    @property
    def benoit_visuals(self):return self.visuals['professor_benoit']

    @property
    def bhutta_visuals(self):return self.visuals['professor_bhutta']

    def build_visual(self,character):
        module,name=character.visual_class.split(':')
        return getattr(import_module(module),name)(self)

    def register_visual(self,character):
        """Make a character drawable (built lazily on first use)."""
        self.visuals.register(character)
        if hasattr(self,'impacts'):
            self.impacts.accents.setdefault(character.id,character.cinematic.accent if character.cinematic else character.accent)

    def prefetch(self,characters):
        """A fighter was picked: decode its art in the background before the VS screen builds it."""
        from . import image_cache, frame_cache
        chars=[c for c in characters if c is not None]
        image_cache.prefetch(asset_paths(chars))
        for c in chars:
            if c.id in PACK_ROOTS:
                frame_cache.prefetch_root(Path(__file__).resolve().parent/'assets'/PACK_ROOTS[c.id])

    def preload(self,characters):
        """Build the selected characters' visuals before combat (not during it)."""
        for owner,character in enumerate(characters):
            if character is not None:
                self.register_visual(character)
                self.visuals[character.id]
                profile=_cutin_profile(character)                # cut-in portrait too (was at fight start)
                if profile is not None:
                    try:
                        self.cutins.assets(profile)
                        self._warm_cutin(profile,owner)
                    except Exception:pass
        # Opponent-specific art too (Deokho's push-up frames), still on the VS screen.
        if len(characters)==2 and None not in characters:
            for mine,other in (characters,characters[::-1]):
                prepare=getattr(self.visuals[mine.id],'prepare_opponent',None)
                if prepare:prepare(other.id)

    def _name_image(self, name, dark=False):
        """Cache outlined, tracked lettering using Pygame's bundled font."""
        key = (name,dark)
        if key not in self._name_images:
            font = pg.font.Font(None,38)
            font.set_bold(True)
            font.set_italic(True)
            width = sum(font.size(c)[0]+2 for c in name)+12
            result = pg.Surface((width,font.get_height()+12),pg.SRCALPHA)
            x = 5
            for char in name:
                outline = font.render(char,True,(5,10,19))
                glyph = font.render(char,True,(12,14,23) if dark else (245,242,231))
                result.blit(outline,(x+3,8))
                for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                    result.blit(outline,(x+dx,3+dy))
                result.blit(glyph,(x,3))
                x += font.size(char)[0]+2
            self._name_images[key] = result
        return self._name_images[key]

    # ---- HP bar drawing ------------------------------------------------------
    @staticmethod
    def _bar_poly(x,grow,mirror):
        """Parallelogram around the fill window; `grow` expands it outward (px)."""
        k = BAR_SHEAR/(BAR_H-1)
        top,bot = 84-grow,84+BAR_H+grow
        out = grow*1.07
        left = lambda y: x+14-k*(y-84)-out
        right = lambda y: x+14+BAR_W-k*(y-84)+out
        pts = [(left(top),top),(right(top),top),(right(bot),bot),(left(bot),bot)]
        if mirror:
            pts = [(2*x+490-px,py) for px,py in pts]
        return pts

    def _hp_frame(self,x,mirror):
        """Static dark-metal frame with thin light outline and soft glow (cached)."""
        key = (x,mirror)
        if key not in self._hp_frames:
            ox,oy = x-16,64
            surf = pg.Surface((524,66),pg.SRCALPHA)
            P = lambda g: [(px-ox,py-oy) for px,py in self._bar_poly(x,g,mirror)]
            for g,a in ((10,10),(8,18),(6.5,30)):                # subtle outer glow
                pg.draw.polygon(surf,(120,175,235,a),P(g))
            pg.draw.polygon(surf,(5,8,15),P(5))                   # outer dark body
            pg.draw.polygon(surf,(34,46,70),P(4.3))               # metallic band
            top = P(4.3)
            pg.draw.line(surf,(78,98,130),top[0],top[1])          # bevel highlight (top)
            pg.draw.line(surf,(14,20,33),top[3],top[2])           # bevel shade (bottom)
            pg.draw.polygon(surf,(160,180,210),P(5),1)            # thin light outline
            pg.draw.polygon(surf,(3,6,12),P(1.7))                 # inner dark rim
            self._hp_frames[key] = (surf,ox,oy)
        return self._hp_frames[key]

    def _hp_fill(self,display,trail,now,side):
        """Segmented, striped fill for a LEFT-anchored bar (right bar is flipped)."""
        bw,bh = BAR_W,BAR_H
        fl = int(round(bw*display/100))
        tl = int(round(bw*trail/100))
        color = _hp_color(display)
        c = pg.Surface((bw,bh),pg.SRCALPHA)
        for r in range(bh):                                      # empty trough: dark navy/black
            c.fill(_mix((16,24,40),(5,8,15),r/(bh-1)),(0,r,bw,1))
        if tl > fl:                                              # delayed-damage chunk
            for r in range(bh):
                c.fill(_mix((255,228,176),(224,130,52),r/(bh-1)),(fl,r,tl-fl,1))
        if fl > 0:
            key = (color,fl)
            base = self._hp_fill_cache.get(key)
            if base is None:
                base = pg.Surface((fl,bh),pg.SRCALPHA)
                top = tuple(min(255,v+42) for v in color)
                bot = _mix(color,(0,14,24),.55)
                for r in range(bh):
                    t = r/(bh-1)
                    col = _mix(top,color,t/.4) if t < .4 else _mix(color,bot,(t-.4)/.6)
                    base.fill(col,(0,r,fl,1))
                stripes = pg.Surface((fl,bh),pg.SRCALPHA)        # drawn apart so alpha blends
                for i in range(20):                              # diagonal stripe detail
                    u = bw*i/20+10
                    pg.draw.line(stripes,(255,255,255,70),(u+14,0),(u,bh),2)
                    pg.draw.line(stripes,(255,255,255,34),(u+22,0),(u+8,bh),1)
                base.blit(stripes,(0,0))
                if len(self._hp_fill_cache) > 300: self._hp_fill_cache.clear()
                self._hp_fill_cache[key] = base
            c.blit(base,(0,0))
            sheen = pg.Surface((fl,bh),pg.SRCALPHA)              # slow moving glint
            px = ((now*.30+side*.5)%1.8-.4)*bw
            pg.draw.polygon(sheen,(255,255,255,40),[(px,0),(px+38,0),(px+26,bh),(px-12,bh)])
            c.blit(sheen,(0,0))
            if fl < bw-1:                                        # bright leading edge
                pg.draw.line(c,(238,255,250),(fl-1,0),(fl-1,bh),2)
        limit = max(fl,tl)
        for i in range(1,10):                                    # 10 segments
            u = round(bw*i/10)
            if u < limit: pg.draw.line(c,(4,7,13),(u,0),(u,bh),3)
            else:         pg.draw.line(c,(30,42,64),(u,0),(u,bh),1)
        out = pg.Surface((bw+BAR_SHEAR,bh),pg.SRCALPHA)          # lean the bar to match the frame
        for r in range(bh):
            out.blit(c,(round(BAR_SHEAR*(bh-1-r)/(bh-1)),r),(0,r,bw,1))
        return out

    def _hp_bar(self,s,i,x,display,trail,hp,now):
        mirror = i == 1
        low = 0 < hp <= 25
        pulse = .5+.5*math.sin(now*9)
        if low:                                                  # critical-health red glow
            glow = pg.Surface((524,66),pg.SRCALPHA)
            gx,gy = x-16,64
            for g,a in ((10,int(20+50*pulse)),(7,int(40+70*pulse))):
                pg.draw.polygon(glow,(255,40,60,a),[(px-gx,py-gy) for px,py in self._bar_poly(x,g,mirror)])
            s.blit(glow,(gx,gy))
        frame,fx,fy = self._hp_frame(x,mirror)
        s.blit(frame,(fx,fy))
        if low:
            pg.draw.polygon(s,_mix((150,170,200),(255,70,90),.55+.45*pulse),self._bar_poly(x,5,mirror),1)
        fill = self._hp_fill(display,trail,now,i)
        if mirror:
            s.blit(pg.transform.flip(fill,True,False),(x,84))
        else:
            s.blit(fill,(x+5,84))

    def _plate_label(self, text, color):
        """Clean, wide-tracked italic lettering (no shadow or outline) for the name plates."""
        key = ('plate',text,color)
        if key not in self._name_images:
            path = None
            for name in ('bahnschrift','segoeuisemibold','segoeui','helveticaneue','arial','dejavusans'):
                path = pg.font.match_font(name,bold=True)
                if path: break
            font = pg.font.Font(path,21) if path else pg.font.Font(None,30)
            font.set_bold(True)
            font.set_italic(True)
            glyphs = [font.render(c,True,color) for c in text]
            track = 2
            width = sum(g.get_width() for g in glyphs)+track*(len(glyphs)-1)
            image = pg.Surface((width,font.get_height()),pg.SRCALPHA)
            x = 0
            for g in glyphs:
                image.blit(g,(x,0)); x += g.get_width()+track
            self._name_images[key] = image
        return self._name_images[key]

    def _animate_hp(self,snap,elapsed):
        """Displayed HP (%) drains smoothly; a lighter 'trail' marks the recent damage."""
        values = (snap.hp1*100/MAX_HP,snap.hp2*100/MAX_HP)
        reset = (self._hud_round != snap.round_id or self._hud_time is None
                 or elapsed < self._hud_time)
        dt = 0 if reset else max(0,elapsed-self._hud_time)
        if reset:
            self._hud_hp = [[float(hp),float(hp),hp,elapsed] for hp in values]
        self._hud_round, self._hud_time = snap.round_id, elapsed
        out = []
        for i,hp in enumerate(values):
            display,trail,previous,hold = self._hud_hp[i]
            if hp > previous:
                display = trail = float(hp)
                hold = elapsed
            elif hp < previous:
                hold = elapsed+.35
            display = max(float(hp),display-180*dt)
            trail_dt = max(0,elapsed-max(elapsed-dt,hold))
            trail = max(display,trail-65*trail_dt)
            self._hud_hp[i] = [display,trail,hp,hold]
            out.append((display,trail))
        return out

    def fighter_hud(self,s,snap,elapsed,arena=None,mode='keyboard'):
        """Presentation only: authoritative HP and round state are never changed."""
        if self.art_hud is not None:
            hp = self._animate_hp(snap,elapsed)
            fighters = getattr(arena,'fighters',None)
            tags=('P1','CPU' if getattr(self,'versus_cpu',True) else 'P2')
            if self.art_hud.draw(s,snap,fighters,getattr(self,'characters',None),self.names,hp,elapsed,
                                 timed=mode=='fpga' or getattr(self,'round_timer',False),tags=tags):
                return True
        # Bars are drawn in percent of MAX_HP (200 HP per professor).
        values = (snap.hp1*100/MAX_HP,snap.hp2*100/MAX_HP)
        reset = (self._hud_round != snap.round_id or self._hud_time is None
                 or elapsed < self._hud_time)
        dt = 0 if reset else max(0,elapsed-self._hud_time)
        if reset:
            self._hud_hp = [[float(hp),float(hp),hp,elapsed] for hp in values]
        self._hud_round, self._hud_time = snap.round_id, elapsed
        for y in range(142):
            t=y/141
            pg.draw.line(s,(int(26-16*t),int(30-17*t),int(45-24*t)),(0,y),(WIDTH,y))
        for x in range(-142,WIDTH,28):
            pg.draw.line(s,(28,32,43),(x,138),(x+85,53))
        for i,(hp,wins,name,color) in enumerate(zip(values,
                (snap.wins1,snap.wins2),self.names,self.accents)):
            display,trail,previous,hold = self._hud_hp[i]
            if hp > previous:
                display = trail = float(hp)
                hold = elapsed
            elif hp < previous:
                hold = elapsed+.35
            display = max(float(hp),display-180*dt)
            # Integrate only time after the hold, including across slow frames.
            trail_dt = max(0,elapsed-max(elapsed-dt,hold))
            trail = max(display,trail-65*trail_dt)
            self._hud_hp[i] = [display,trail,hp,hold]
            x = 40 if i == 0 else 750
            # Segmented, striped, symmetric HP bar (drains toward its own outer edge).
            self._hp_bar(s,i,x,display,trail,hp,elapsed)
            plate = [(42,77),(53,49),(277,49),(266,77)]
            if i: plate=[(WIDTH-px,py) for px,py in plate]
            pg.draw.polygon(s,(2,5,10),[(px,py+2) for px,py in plate])
            pg.draw.polygon(s,(230,53,83) if i==0 else (244,241,229),plate)
            pg.draw.line(s,(255,132,152) if i==0 else (255,255,249),
                         (53 if i==0 else 1014,51),(275 if i==0 else 1227,51))
            label = self._plate_label('01 / '+name if i==0 else ('CPU / ' if getattr(self,'versus_cpu',True) else 'P2 / ')+name,
                                      (255,255,255) if i==0 else (10,14,26))
            if label.get_width() > 210:
                label = pg.transform.smoothscale(label,(210,max(1,round(label.get_height()*210/label.get_width()))))
            s.blit(label,(163-label.get_width()//2 if i==0 else 1117-label.get_width()//2,
                          63-label.get_height()//2))
            for j in range(2):
                cx = x+8+j*24 if i==0 else x+482-j*24
                diamond = [(cx,119),(cx+6,125),(cx,131),(cx-6,125)]
                pg.draw.polygon(s,color if j<wins else (61,73,90),diamond,
                                0 if j<wins else 1)
            self.text(s,'ROUND WINS',x+61 if i==0 else x+338,119,16,MUTED)
        badge=[(586,33),(695,33),(720,56),(720,104),(695,130),(586,130),(560,104),(560,56)]
        pg.draw.polygon(s,(50,17,29),badge)
        pg.draw.polygon(s,(234,45,78),badge,2)
        inner=[(589,38),(692,38),(714,59),(714,101),(692,124),(589,124),(566,101),(566,59)]
        pg.draw.polygon(s,(210,32,65),inner)
        pg.draw.line(s,(255,151,169),(592,42),(686,42),2)
        vs=self._name_image('VS')
        s.blit(pg.transform.smoothscale(vs,(88,72)),(596,42))
        pg.draw.line(s,RED,(0,141),(WIDTH,141),2)
        return False

    def make_background(self):
        self.school_stage = SchoolStage()
        return self.school_stage.frame

    def set_stage(self,stage_id):
        """Stage-select choice for the next arena (None = random rotation)."""
        self.school_stage.forced=stage_id

    def draw_background(self,s,elapsed):
        self.school_stage.draw(s)

    @staticmethod
    def world_frozen(arena):
        director=getattr(arena,'cinematics',None)
        return bool(director is not None and getattr(director,'freezes_world',False))

    def world_clock(self,arena,elapsed):
        """Elapsed time for world animation; it does not advance during a frozen sequence."""
        if self.world_frozen(arena):
            if self._frozen_at is None:self._frozen_at=elapsed
            return self._frozen_at-self._freeze_offset
        if self._frozen_at is not None:
            self._freeze_offset+=max(0.0,elapsed-self._frozen_at)
            self._frozen_at=None
        return elapsed-self._freeze_offset

    def draw_sequences(self,s,arena,elapsed):
        for visual in self.visuals.values():
            sequence=getattr(visual,'draw_sequence',None)
            if sequence:sequence(s,arena,elapsed)

    def draw(self,s,arena,snap,elapsed,mode,message,debug):
        real=elapsed
        elapsed=self.world_clock(arena,real)
        self.school_stage.update(arena,snap.round_id,elapsed,self.world_frozen(arena))
        # The previous courtyard's pillar/debris anchors do not exist in these rooms.
        self.scenery,self.scenery_surface=(),self.background
        self.draw_background(s,elapsed)
        self.specials.backdrop(s,arena)
        for visual in self.visuals.values():
            visual.backdrop(s,arena)
            visual.draw_companions(s,arena,elapsed)
        for index,(f,hp) in enumerate(zip(arena.fighters,(snap.hp1,snap.hp2))):
            victory=snap.state in (ROUND_OVER,GAME_OVER) and snap.winner==index+1
            self.impacts.knockback_streaks(s,f)
            visual=self.visuals[f.character_id]
            if hp<=0 and snap.state==FIGHT and getattr(f,'defeated',False):
                hp=1                     # KO pending: show the real hit reaction / knockdown
            elif hp<=0 and getattr(f,'reaction','') in ('down','getup'):
                # Already lying when the KO lands: start the KO pose at its final (lying) frame.
                times=getattr(visual,'ko_times',None)
                if times is not None and id(f) not in times:times[id(f)]=elapsed-10
            # Optional claim (Task 16, Junho's Hydro Prison): another character's renderer may
            # draw this fighter itself - still through the fighter's OWN renderer - e.g. clipped
            # inside a giant bottle.  No claim (every other case) keeps the normal call.
            claim=self.claimed_by(arena,f)
            if claim is not None:
                claim.draw_claimed(s,arena,f,lambda surface,f=f,hp=hp,visual=visual,victory=victory:
                                   visual.draw_fighter(surface,f,hp,elapsed,victory),elapsed)
            else:
                visual.draw_fighter(s,f,hp,elapsed,victory)
        # Optional pass drawn over every fighter (e.g. Habtamu's human shield).
        for visual in self.visuals.values():
            foreground=getattr(visual,'draw_foreground',None)
            if foreground:foreground(s,arena,elapsed)
        self.draw_hit_rings(s,arena)
        for visual in self.visuals.values():visual.draw_effects(s,arena,elapsed)
        self.draw_presentation_fx(s,arena)
        self.draw_sequences(s,arena,real)
        if not self.fighter_hud(s,snap,real,arena,mode):
            # Old drawn HUD only: ability panels, per-character notes and the key-help footer.
            self.visuals[arena.fighters[0].character_id].hud(s,arena)     # shared HUD (Visuals.hud)
            for visual in self.visuals.values():visual.extra_hud(s,arena)
            self.footer(s,mode,debug)
        if debug:self.debug(s,arena,snap)
        self.draw_cutin(s,arena,real)
        self._overlay_clock=real
        self.overlays(s,snap,mode,message)

    def claimed_by(self,arena,f):
        """The built renderer that draws fighter f itself this frame (claims_fighter), or None."""
        for key in {x.character_id for x in arena.fighters}:
            visual=self.visuals[key]
            claims=getattr(visual,'claims_fighter',None)
            if claims is not None and claims(arena,f):return visual
        return None

    def draw_hit_rings(self,s,arena):
        for x,y,t in getattr(arena,'parries',()):
            # 2026-12-02 parry popup: rises and fades over PARRY_POPUP seconds.
            k=max(0.,min(1.,t/.6))
            self.text(s,'PARRY!',int(x),int(y-(1-k)*30),34,(255,232,120) if k>.5 else (142,226,255),True,True)
        for x,y,blocked,t in arena.effects:
            color=(142,226,255) if blocked else (255,207,123)
            radius=int(8+(1-t/.25)*19)
            pg.draw.circle(s,color,(int(x),int(y)),max(1,radius),2)
            for i in range(8):
                a=i*math.pi/4
                pg.draw.line(s,color,(x+math.cos(a)*radius*.5,y+math.sin(a)*radius*.5),
                             (x+math.cos(a)*radius,y+math.sin(a)*radius),3)

    def draw_presentation_fx(self,s,arena):
        """Impact bursts, landing dust, flash and playfield shake (HUD stays steady)."""
        fx=getattr(arena,'fx',None)
        if fx is None:return
        self.impacts.draw(s,fx)
        self.impacts.draw_flash(s,fx)
        self.specials.contacts(s,fx)
        if not self.world_frozen(arena):
            self._shake_scratch=self.impacts.apply_shake(s,fx,self._shake_scratch)

    def draw_cutin(self,s,arena,elapsed):
        director=getattr(arena,'cinematics',None)
        if director is not None and director.active is not None:
            self.cutins.draw(s,director.active,elapsed)

    def _warm_cutin(self,profile,owner):
        """Draw this fighter's cut-in once off screen (2026-12-02): first-use font rasterising and
        theme text cost up to ~45 ms on the frame the ULTIMATE started (e.g. Benoit's satellite)."""
        if getattr(profile,'kind','cutin')!='cutin':return
        warmed=self.__dict__.setdefault('_warmed_cutins',set())
        if (profile.character_id,owner) in warmed:return          # once per fighter and side
        warmed.add((profile.character_id,owner))
        from .cinematics import CutIn
        scratch=self.__dict__.get('_warm_surface')
        if scratch is None:scratch=self._warm_surface=pg.Surface((WIDTH,720))
        for p in (.05,.3,.55,.9):
            cut=CutIn(owner,profile,0,'warm')
            cut.age=p*cut.duration
            self.cutins.draw(scratch,cut,p)

    def set_characters(self, characters):
        # Everything heavy (visuals, cut-in art and text, opponent art) is prepared in preload(),
        # which the app already ran on the VS screen; here it only fills in what is missing.
        self.preload(characters)
        self.names = tuple(c.name for c in characters)
        self.characters = tuple(characters)
        self.colors = tuple(c.color for c in characters)
        self.accents = tuple(c.accent for c in characters)
        self._hud_round = self._hud_time = None

    def footer(self,s,mode,debug):
        pg.draw.rect(s,INK,(0,640,WIDTH,80))
        pg.draw.line(s,(60,20,32),(0,640),(WIDTH,640),2)
        self.text(s,('CPU: ' if getattr(self,'versus_cpu',True) else 'P2: ')+self.names[1],1240,656,20,WHITE,right=True)

    def victory_screen(self,s,snap,mode,kind,age):
        """End-of-match screen: winner portrait, YOU WIN / YOU LOSE, a winner quote (no key help)."""
        fade=min(1.0,age/.35)
        backdrop=showdown_art.victory_background()
        veil=pg.Surface((WIDTH,HEIGHT),pg.SRCALPHA)
        if backdrop is not None:                                   # opaque: hides the fight HUD
            image=backdrop.copy(); image.set_alpha(int(255*fade)); s.blit(image,(0,0))
            veil.fill((0,0,0,int(60*fade)))
        else:
            veil.fill((6,8,16,int(200*fade)))
        s.blit(veil,(0,0))
        if fade<1: return
        winner=self.characters[snap.winner-1] if snap.winner in (1,2) else None
        if winner is not None:
            accent=winner.accent
            card=pg.Rect(70,145,470,440)
            pg.draw.rect(s,(14,16,28),card,border_radius=10)
            portrait=self._victory_portrait(winner,(card.width-40,card.height-80))
            if portrait is not None:
                s.blit(portrait,portrait.get_rect(midbottom=(card.centerx,card.bottom-62)))
            band=pg.Rect(card.x,card.bottom-62,card.width,62)
            pg.draw.rect(s,(8,10,18),band,border_bottom_left_radius=10,border_bottom_right_radius=10)
            pg.draw.line(s,accent,band.topleft,band.topright,3)
            name_size=40
            while name_size>22 and self.measure(winner.name,name_size,True)>card.width-30: name_size-=2
            self.text(s,winner.name,card.centerx,band.y+10,name_size,WHITE,True,True)
            pg.draw.rect(s,accent,card,4,border_radius=10)
            heading=(kind if kind else None)
            if not (heading and showdown_art.draw_announce(s,heading,(900,230),560,age-.35)):
                self.text(s,'YOU WIN' if kind=='you_win' else 'YOU LOSE' if kind=='you_lose' else winner.name+' WINS',
                          900,190,58,accent,True,True)
            quote='"'+showdown_art.win_quote(winner.id,snap.round_id)+'"'
            box=pg.Rect(600,340,600,120)
            pg.draw.rect(s,(10,12,22),box,border_radius=8)
            pg.draw.rect(s,accent,(box.x,box.y,6,box.height))
            size=30
            while size>18 and self.measure(quote,size,True)>box.width-40: size-=2
            self.text(s,quote,box.centerx+3,box.y+box.height//2-size//2-4,size,WHITE,True,True)
        elif not (kind and showdown_art.draw_announce(s,kind,(640,250),560,age-.35)):
            self.text(s,'DRAW',640,200,80,WHITE,True,True)

    def _victory_portrait(self,character,size):
        key=('victory',character.id,size)
        cache=self.__dict__.setdefault('_victory_cache',{})
        if key not in cache:
            try:
                image=pg.image.load(str(Path(__file__).resolve().parent/character.vs_portrait)).convert_alpha()
                box=image.get_bounding_rect(min_alpha=16)
                if box.width and box.height: image=image.subsurface(box)
                k=min(size[0]/image.get_width(),size[1]/image.get_height())
                cache[key]=pg.transform.scale(image,(max(1,round(image.get_width()*k)),max(1,round(image.get_height()*k))))
            except (pg.error,OSError):
                cache[key]=None
        return cache[key]

    def announce_age(self,snap):
        """Seconds since this round entered its current state (drives the announcement art)."""
        now=getattr(self,'_overlay_clock',0.0)
        key=(snap.round_id,snap.state)
        if key!=getattr(self,'_announce_key',None) or now<self._announce_since:   # new state or clock reset
            self._announce_key,self._announce_since=key,now
        return now-self._announce_since

    def overlays(self,s,snap,mode,message):
        age=self.announce_age(snap)
        if message:
            self.panel(s,message,'',28)
        elif snap.state == READY:
            self.panel(s,'FIGHTERS READY','',48)
        elif snap.state == COUNTDOWN:
            # Generated ROUND 1 / ROUND 2 / FINAL ROUND banner (assets/showdown_ui) above the count.
            # Kept narrow (x 400-880) so it clears Deokho's parachute entrance on the left.
            if showdown_art.draw_announce(s,showdown_art.round_kind(snap),(640,205),480,age):
                self.text(s,str(snap.countdown),640,298,96,WHITE,True,True)
                self.text(s,'GET READY',640,412,26,WHITE,True,True,track=3)
            else:
                self.text(s,str(snap.countdown),640,236,158,WHITE,True,True)
                self.text(s,'GET READY',640,402,26,WHITE,True,True,track=3)
        elif snap.state == FIGHT:
            if age<.9:
                showdown_art.draw_announce(s,'fight',(640,300),620,age,.9)
        elif snap.state in (ROUND_OVER,GAME_OVER):
            knockout=snap.hp1<=0 or snap.hp2<=0
            if knockout and age<1.3 and showdown_art.has_announce('ko'):
                showdown_art.draw_announce(s,'ko',(640,320),560,age,1.3)       # K.O. first, then the result
                return
            versus_cpu=getattr(self,'versus_cpu',True)
            kind='draw' if snap.winner==0 else ('you_win' if snap.winner==1 else 'you_lose') if versus_cpu else None
            if snap.state==GAME_OVER and getattr(self,'characters',None):
                self.victory_screen(s,snap,mode,kind,age)                     # end of the match
                return
            if kind:                                                       # between the HUD and the panel
                showdown_art.draw_announce(s,kind,(640,190),300)
            result = 'DRAW - REPLAY ROUND' if snap.winner==0 else self.names[snap.winner-1]+' WINS'
            # Keyboard mode is timed too since 2026-12-02 (renderer.round_timer); a time-out shows TIME UP.
            timed = mode == 'fpga' or getattr(self,'round_timer',False)
            timed_out = timed and snap.seconds == 0 and snap.hp1 > 0 and snap.hp2 > 0
            if timed_out:
                self.panel(s,'TIME UP',result,42)
            else:
                self.panel(s,result,'',42)
