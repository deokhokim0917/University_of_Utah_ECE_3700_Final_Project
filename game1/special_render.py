"""Cosmetic special staging. Reads live cast timelines; never writes combat state.

All geometry is original, resolution-independent within the game's logical canvas,
and clipped to the arena. Fixed particle counts and reusable surfaces bound costs.
"""
import math
import pygame as pg
from common.settings import WIDTH, HEIGHT, FLOOR
from .fx_render import PLAYFIELD


COLORS = {'professor_bhutta': (186, 120, 255), 'professor_benoit': (80, 220, 255),
          'professor_bellows': (205, 245, 85), 'professor_fatemeh': (130, 200, 255),
          'professor_habtamu': (255, 194, 65), 'deokho_kim': (255, 65, 75),
          'junho': (90, 205, 255)}


class SpecialRenderer:
    def __init__(self, ui):
        self.ui = ui
        self.layer = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        self.labels = {}
        self.dirty = False            # the layer holds last frame's staging

    def label(self, s, text, x, y, size, color, alpha=255):
        # Pygame font.render ignores color alpha. Fade our own cached image instead.
        key = (text, size, color)
        if key not in self.labels:
            if len(self.labels) >= 64:
                self.labels.clear()
            self.labels[key] = self.ui.text_image(text, size, color, True, 0, True)[0].copy()
        image = self.labels[key]
        image.set_alpha(alpha)
        s.blit(image, (int(x-image.get_width()/2), int(y)))

    @staticmethod
    def bolt(s, a, b, color, phase=0, width=2):
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = max(1, math.hypot(dx, dy))
        points = [a]
        for i in range(1, 9):
            offset = math.sin(i*7.31 + phase)*13
            points.append((a[0]+dx*i/9-dy/length*offset,
                           a[1]+dy*i/9+dx/length*offset))
        pg.draw.lines(s, color, False, points+[b], width)

    def backdrop(self, s, arena):
        layer = self.layer
        if self.dirty:
            layer.fill((0, 0, 0, 0))
            self.dirty = False
        active = False
        for f in arena.fighters:
            spec = getattr(f, 'ability_spec', None)
            if spec is None or spec.category != 'special':
                continue
            active = True
            cid, t, x = f.character_id, f.ability_age, f.x
            color = COLORS.get(cid, (220, 220, 255))
            if cid == 'deokho_kim':
                # Behind the actors and speech bubbles, so the question stays readable.
                pg.draw.rect(layer, (5, 3, 10, 105), PLAYFIELD)
                pg.draw.polygon(layer, (*color, 20),
                                [(x-45, 142), (x+45, 142), (x+170, FLOOR), (x-170, FLOOR)])
                pg.draw.ellipse(layer, (*color, 80), (x-125, FLOOR-20, 250, 32), 2)
            elif cid == 'professor_habtamu' and f.ability == 'muscle':
                from .habtamu import MUSCLE_CAST
                charge = min(1, t/MUSCLE_CAST)
                pg.draw.rect(layer, (15, 8, 1, int(45+45*charge)), PLAYFIELD)
                for i in range(18):
                    phase = (t*(.8+charge)+i/18) % 1
                    px = x + math.sin(i*8.3)*100*(1-.35*charge)
                    py = FLOOR-phase*(150+180*charge)
                    pg.draw.line(layer, (*color, int(150*(1-phase))), (px, py), (px, py+25+30*charge), 3)
                for i in range(3):
                    r = 45+((t*120+i*40) % 130)
                    pg.draw.ellipse(layer, (*color, 120), (x-r, FLOOR-r*.16, r*2, r*.32), 2)
            elif cid == 'junho' and f.ability == 'prison':
                from .junho import PRISON_TIMES
                if t < PRISON_TIMES['capture']:
                    obj = next((e for e in arena.ability_objects if e.owner == arena.fighters.index(f)
                                and hasattr(e, 'planned_x')), None)
                    cx = obj.planned_x if obj else x+f.facing*120
                    for i in range(4):
                        r = 35+(1-(t*1.6+i/4) % 1)*130
                        pg.draw.ellipse(layer, (*color, 150), (cx-r, FLOOR-8-r*.12, r*2, 16+r*.24), 2)
            elif cid == 'professor_bhutta':
                for i in range(4):
                    px = (x-160+i*105) % WIDTH
                    py = 200+(t*75+i*58) % 300
                    self.label(layer, ('01', '10', '11', '00')[i], px, py, 22, color, 90)

        # Read the actual locked positions / danger zones, never suggest a false hitbox.
        for orbital in arena.orbitals:
            for strike in getattr(orbital, 'strikes', ()):
                if strike.locked_x is None:
                    continue
                age = orbital.age-strike.fire_time
                if age > .28:
                    continue
                active = True
                x = strike.locked_x
                color = COLORS['professor_benoit']
                if age < 0:
                    cy = min(FLOOR-90, 145+max(0, orbital.age-strike.lock_time)*1000)
                    pg.draw.line(layer, (*color, 100), (x, 145), (x, FLOOR), 1)
                    pg.draw.circle(layer, (*color, 195), (int(x), int(cy)), 26, 2)
                    for dx, dy in ((-40,0),(40,0),(0,-40),(0,40)):
                        pg.draw.line(layer, (*color, 220), (x+dx*.65, cy+dy*.65), (x+dx, cy+dy), 2)
                else:
                    strength = max(0, 1-age/.28)
                    w = strike.width*(1.35 if strike.index == 2 else 1.08)
                    pg.draw.rect(layer, (*color, int(55*strength)), (x-w/2, 142, w, FLOOR-142))
        for obj in arena.ability_objects:
            if getattr(obj, 'expired', False):
                continue
            if hasattr(obj, 'zones') and getattr(obj.caster, 'ability', '') == 'overload':
                from .fatemeh import FINAL_TIME, OVERLOAD_END
                if obj.time >= OVERLOAD_END:
                    continue
                active = True
                color = COLORS['professor_fatemeh']
                charge = max(0, min(1, (obj.time-(FINAL_TIME-.3))/.3))
                for left, right in obj.zones:
                    pg.draw.rect(layer, (*color, int(25+45*charge)), (left, FLOOR-12, right-left, 18))
                    # Trace each real danger zone.
                    for k in range(3):
                        y = FLOOR-24-k*17
                        pg.draw.lines(layer, (*color, 125), False,
                                      [(left,y),(left+22,y-10),(right-22,y-10),(right,y)], 2)
                    if FINAL_TIME-.3 < obj.time < FINAL_TIME:
                        self.bolt(layer, (left,FLOOR-15), ((left+right)/2,FLOOR-140*charge), (*color, 190), obj.time*25)
                        self.bolt(layer, (right,FLOOR-15), ((left+right)/2,FLOOR-140*charge), (*color, 190), obj.time*25+2)
            elif hasattr(obj, 'emit_x') and hasattr(obj, 'pressure'):
                from .bellows import WAVE_START, EMIT_HEIGHT
                active = True
                color = COLORS['professor_bellows']
                cx, cy = obj.emit_x, FLOOR-EMIT_HEIGHT
                if obj.time < WAVE_START:
                    r = 24+4*math.sin(obj.time*90)
                    pg.draw.circle(layer, (*color, 180), (int(cx),int(cy)), int(r), 3)
                elif obj.pressure:
                    for i in range(4):
                        r = 25+(obj.time*250+i*50) % 210
                        pg.draw.ellipse(layer, (*color, int(150*(1-r/250))),
                                        (cx+obj.direction*r-r*.24, cy-r, r*.48, 2*r), 3)
        if active:
            self.dirty = True
            old = s.get_clip(); s.set_clip(PLAYFIELD)
            s.blit(layer, (0, 0)); s.set_clip(old)

    def contacts(self, s, fx):
        if not fx.special_contacts:
            return
        layer = self.layer
        layer.fill((0, 0, 0, 0))
        for e in fx.special_contacts:
            p = min(1, e.age/e.life)
            color = COLORS.get(e.character_id, (220, 220, 255))
            alpha = int(220*(1-p)**1.2)
            x, y = e.x, e.y
            if e.final:
                radius = 22+190*(1-(1-p)**3)
                pg.draw.ellipse(layer, (*color, alpha), (x-radius,FLOOR-18-radius*.12,2*radius,36+radius*.24), 3)
                for i in range(24):
                    angle = i*math.tau/24 + .13*math.sin(i*2.3)
                    speed = 125+(i*71 % 240)
                    px = x+math.cos(angle)*speed*e.age
                    py = y+math.sin(angle)*speed*e.age+140*e.age**2
                    if e.character_id == 'professor_bhutta':
                        pg.draw.rect(layer, (*color, alpha), (px,py,9 if i%3==0 else 4,4))
                    elif e.character_id == 'junho':
                        pg.draw.circle(layer, (*color, alpha), (int(px),int(py)), 3+i%4)
                        pg.draw.line(layer, (*color, alpha//2), (px,py), (px-e.direction*8,py-12), 2)
                    elif e.character_id == 'professor_fatemeh':
                        if i%3 == 0 and p < .55:
                            self.bolt(layer, (x,y), (px,py), (*color, alpha), i+e.age*25, 3)
                    elif e.character_id == 'professor_benoit':
                        # Cooling laser vapour, rising after the initial burst.
                        pg.draw.circle(layer, (*color, alpha//4), (int(px*.35+x*.65),int(y-130*p-i*3)), 12+i%12)
                    else:
                        pg.draw.line(layer, (*color, alpha), (px,py), (px-math.cos(angle)*20,py-math.sin(angle)*20), 3)
                if e.character_id == 'professor_bellows':
                    for k in range(3):
                        pg.draw.circle(layer, (*color, alpha//(k+1)), (int(x),int(y)), int(radius*(1+k*.2)), 3)
                if e.character_id == 'professor_fatemeh' and e.age < .18:
                    for k in range(5):
                        self.bolt(layer, (x,y), (k*WIDTH/4,150 if k%2 else FLOOR-10),
                                  (*color,int(140*(1-e.age/.18))), k+int(e.age*30), 2)
                # Deokho's existing, enlarged stamp supplies the verdict lettering;
                # a second caption here would compete with it and the damage amount.
            final_visible = any(c.final and c.character_id == e.character_id and c.age < .5
                                for c in fx.special_contacts)
            if e.damage and (e.final or (not final_visible and e.age < .38)):
                # Per-contact amount, never the entire combo total or guessed damage.
                px = max(55,min(WIDTH-55,x+e.direction*46))
                py = max(150,y-72-e.age*60)
                self.label(layer, f'-{e.damage}', px, py, 48 if e.final else 32, (255,248,228), alpha)
        old = s.get_clip(); s.set_clip(PLAYFIELD)
        s.blit(layer, (0, 0)); s.set_clip(old)

    def cutin_motif(self, s, cut):
        """An expanding signature surrounds, rather than covers, the portrait band."""
        p = cut.progress
        if p > .85:
            return
        layer = self.layer; layer.fill((0,0,0,0))
        color = COLORS.get(cut.profile.character_id, cut.profile.accent)
        alpha = int(150*min(1,p/.1)*min(1,(.85-p)/.18))
        cx = WIDTH*.25 if cut.owner == 0 else WIDTH*.75
        r = 130+230*p
        for k in range(12):
            a = k*math.tau/12+cut.age*.8
            pg.draw.line(layer, (*color,alpha), (cx+math.cos(a)*r,365+math.sin(a)*r),
                         (cx+math.cos(a)*(r+65),365+math.sin(a)*(r+65)), 3)
        pg.draw.circle(layer, (*color,alpha//2), (int(cx),365), int(r), 2)
        old=s.get_clip(); s.set_clip(PLAYFIELD)
        s.blit(layer,(0,0)); s.set_clip(old)
