"""Cached pixel-art sprites and separate effects; no collision geometry is scaled."""
import json
import math
from pathlib import Path
import pygame as pg
from . import image_cache
from common.settings import FLOOR, WIDTH, HEIGHT, ATTACKS, DOWN, ROUND_OVER, GAME_OVER
from .professor import ProfessorFighter, STANDING_HEIGHT
from .benoit import (Benoit, BICYCLE_WIDTH, BICYCLE_HEIGHT, BICYCLE_DRAW_WIDTH, BICYCLE_DRAW_HEIGHT, BENOIT_LASER_WIDTH,
                    BENOIT_LASER_WARNING_MS, BENOIT_LASER_CHARGE_MS,
                    BENOIT_LASER_LOCK_DELAY_MS, BENOIT_LASER_BEAM_DURATION_MS,
                    BICYCLE_SUMMON_SECONDS, LASER_TOP)

ROOT=Path(__file__).resolve().parent/'assets'/'benoit'
CYAN=(88,233,244)
CREAM=(245,253,234)
BIKE_ORANGE=(255,138,24)
# Bicycle geometry inside the shared row crop (330 x 198 source px), measured on effects.png.
BIKE_WHEELS=((68,128),(263,128))
BIKE_WHEEL_R=63
BIKE_CHAINRING=((150,137),22)
BIKE_TUBES=(((118,48),(68,128),11),((68,128),(146,136),11),((236,52),(262,126),13))   # stays + fork
BIKE_HEADLIGHT=(248,52)                     # front of the head tube (source px, facing right)


def recolor_bicycle(frame):
    """Programmatic orange repaint of the supplied bicycle frame (no new artwork).

    Frame tubes (silver/teal, any non-dark pixel outside the wheels, plus the stays and fork
    inside them) become bright orange with their original shading; tyres, spokes, rims, the
    chainring and dark outlines are kept.  Per-pixel alpha is preserved.
    """
    w,h=frame.get_size()
    gray=pg.transform.grayscale(frame)
    orange=gray.copy()
    orange.fill((70,70,70),special_flags=pg.BLEND_RGB_ADD)          # lift shadows before tinting
    orange.fill(BIKE_ORANGE,special_flags=pg.BLEND_RGB_MULT)
    bright=pg.mask.from_threshold(gray,(255,255,255,255),(196,196,196,255))   # luminance >= ~60
    wheels=pg.Surface((w,h),pg.SRCALPHA)
    for c in BIKE_WHEELS:pg.draw.circle(wheels,(255,255,255,255),c,BIKE_WHEEL_R)
    pg.draw.circle(wheels,(255,255,255,255),*BIKE_CHAINRING)
    tubes=pg.Surface((w,h),pg.SRCALPHA)
    for a,b,width in BIKE_TUBES:pg.draw.line(tubes,(255,255,255,255),a,b,width)
    pg.draw.circle(tubes,(0,0,0,0),*BIKE_CHAINRING)
    region=bright.copy()
    # dark teal edge shading of the original tubes (R ~0, G/B 20-100) also becomes orange
    region.draw(pg.mask.from_threshold(frame,(0,60,64,255),(26,41,41,255)),(0,0))
    region.erase(pg.mask.from_surface(wheels,1),(0,0))
    region.draw(bright.overlap_mask(pg.mask.from_surface(tubes,1),(0,0)),(0,0))
    colours=region.to_surface(setsurface=orange,unsetsurface=frame)
    # clearer wheels: a thin light rim on each tyre (colour only; alpha comes from the original)
    for c in BIKE_WHEELS:pg.draw.circle(colours,(150,156,170,255),c,BIKE_WHEEL_R-6,2)
    # Exact original transparency: start from the supplied frame, zero its RGB, add new RGB.
    out=frame.copy()
    out.fill((0,0,0),special_flags=pg.BLEND_RGB_MULT)
    out.blit(colours,(0,0),special_flags=pg.BLEND_RGB_ADD)
    return out

class Visuals:
    def __init__(self,ui,root=ROOT):
        self.ui=ui
        self.sheet=image_cache.load(root/'fighter.png')
        self.fx=image_cache.load(ROOT/'effects.png')
        self.portrait=image_cache.load(root/'portrait.png')
        self.frames=[]
        self.fx_frames=[]
        self.facing_frames={}
        self.ko_times={}
        self.tint=pg.Surface((WIDTH,HEIGHT),pg.SRCALPHA)
        self.shake_surface=pg.Surface((WIDTH,720))   # full screen (2026-12-02 HUD overlay)
        # Metadata maps poses to equal atlas cells; frames share a fixed scale.
        self.animation_map=json.loads((root/'animations.json').read_text())
        cw,ch=self.sheet.get_width()//6,self.sheet.get_height()//6
        first=self.sheet.subsurface((0,0,cw,ch)).get_bounding_rect(min_alpha=128)
        self.scale=STANDING_HEIGHT/max(1,first.height)
        for i in range(36):
            cell=self.sheet.subsurface(((i%6)*cw,(i//6)*ch,cw,ch)).copy()
            bounds=cell.get_bounding_rect(min_alpha=128)
            size=(max(1,round(cw*self.scale)),max(1,round(ch*self.scale)))
            image=pg.transform.scale(cell,size)
            anchor=(round(cw/2*self.scale),round(bounds.bottom*self.scale))
            self.frames.append((image,anchor))
        fw,fh=self.fx.get_width()//4,self.fx.get_height()//3
        cells=[self.fx.subsurface(((i%4)*fw,(i//4)*fh,fw,fh)).copy() for i in range(12)]
        for row in range(3):
            group=cells[row*4:row*4+4]
            bounds=group[0].get_bounding_rect(min_alpha=128)
            for cell in group[1:]: bounds=bounds.union(cell.get_bounding_rect(min_alpha=128))
            # Shared row bounds keep wheels registered, panels unfolding and bursts expanding.
            self.fx_frames.extend(cell.subsurface(bounds).copy() for cell in group)
        self.fx_cache={}
        self.portrait_cache={}
        self.bike_frames=[recolor_bicycle(frame) for frame in self.fx_frames[:4]]
        self.bike_cache={}
        self.headlight=self.make_headlight()

    @staticmethod
    def make_headlight():
        """Additive glow (RGB on black): a bright lamp core and a short forward beam."""
        glow=pg.Surface((150,70))
        glow.fill((0,0,0))
        for r in range(30,0,-3):
            k=(1-r/30)**1.6
            pg.draw.circle(glow,(int(255*k),int(246*k),int(190*k)),(20,35),r)
        for i in range(18):                                       # forward cone
            k=(1-i/18)**1.3
            pg.draw.polygon(glow,(int(120*k),int(116*k),int(84*k)),
                            [(20+i*7,35-4-i*1.2),(27+i*7,35-5-i*1.25),(27+i*7,35+5+i*1.25),(20+i*7,35+4+i*1.2)])
        return glow,pg.transform.flip(glow,True,False)

    def bicycle_image(self,phase,flip):
        key=phase,flip
        if key not in self.bike_cache:
            image=pg.transform.smoothscale(self.bike_frames[phase],(BICYCLE_DRAW_WIDTH,BICYCLE_DRAW_HEIGHT))
            if flip:image=pg.transform.flip(image,True,False)
            self.bike_cache[key]=image
        return self.bike_cache[key]

    def draw_bicycle(self,s,bike):
        x=int(bike.x);d=bike.direction
        top=FLOOR-BICYCLE_DRAW_HEIGHT
        if bike.active:
            for i in range(1,4):                                   # speed lines behind it
                pg.draw.line(s,(255,170-i*25,60),(x-d*(96+i*26),FLOOR-30-i*13),(x-d*(140+i*26),FLOOR-30-i*13),3)
        # Wheel phase is proportional to actual distance, reversing with direction.
        phase=int(bike.distance/26)%4
        image=self.bicycle_image(phase,d<0)
        s.blit(image,(x-BICYCLE_DRAW_WIDTH//2,top))
        # Headlight: lamp on the head tube, mirrored with the direction of travel.
        k=BICYCLE_DRAW_WIDTH/330
        lx=x+d*(BIKE_HEADLIGHT[0]-165)*k
        ly=top+BIKE_HEADLIGHT[1]*BICYCLE_DRAW_HEIGHT/198
        pg.draw.rect(s,(40,40,46),(round(lx)-5,round(ly)-4,10,8),border_radius=2)
        pg.draw.circle(s,(255,252,214),(round(lx+d*4),round(ly)),4)
        glow,flipped=self.headlight
        g=glow if d>0 else flipped
        s.blit(g,(round(lx-20) if d>0 else round(lx-g.get_width()+20),round(ly-35)),special_flags=pg.BLEND_RGB_ADD)
        return image

    def portrait_image(self,size):
        if size not in self.portrait_cache:
            box=self.portrait.get_bounding_rect(min_alpha=128)
            crop=self.portrait.subsurface(box)
            scale=min(size[0]/box.width,size[1]/box.height)
            self.portrait_cache[size]=pg.transform.scale(crop,(max(1,round(box.width*scale)),max(1,round(box.height*scale))))
        return self.portrait_cache[size]

    def sprite(self,s,index,x,y,facing):
        key=index,facing
        if key not in self.facing_frames:
            image,anchor=self.frames[index]
            if facing<0:
                image=pg.transform.flip(image,True,False)
                anchor=(image.get_width()-anchor[0],anchor[1])
            self.facing_frames[key]=image,anchor
        image,anchor=self.facing_frames[key]
        s.blit(image,(round(x-anchor[0]),round(y-anchor[1])))

    def frame_index(self,f,hp,elapsed,victory=False):
        key=id(f)
        if hp<=0:
            if key not in self.ko_times:
                if len(self.ko_times)>8:self.ko_times.clear()
                self.ko_times[key]=elapsed
            index=30+min(2,int((elapsed-self.ko_times[key])/.15))
        elif f.reaction=='hit':index=26+int(f.anim_time*8)%2
        elif f.reaction=='fall':
            index=30 if f.reaction_age<.15 else 31
        elif f.reaction=='down':index=32
        elif f.reaction=='getup':
            index=f.getup_frames[0 if f.reaction_age<.15 else 1]
        elif victory:
            index=33+int(elapsed*3)%3
        elif f.guard_stun:
            index=11 if getattr(f,'crouching',False) else 10
        elif f.stun:
            index=(28 if f.stun>.3 else 26)+int(f.anim_time*8)%2
        elif f.ability:index=f.ability_frame()
        elif f.attack:index=f.normal_attack_frame()
        elif not f.grounded:index=6 if f.vy<0 else 7
        elif f.blocking:index=11 if getattr(f,'crouching',False) else 10
        elif getattr(f,'crouching',False):index=8+int(f.anim_time*3)%2
        elif f.moving:
            step=int(f.anim_time*9)%3
            index=3+(step if f.moving*f.facing>0 else 2-step)
        else:index=int(f.anim_time*4)%3
        return index

    def draw_fighter(self,s,f,hp,elapsed,victory=False):
        index=self.frame_index(f,hp,elapsed,victory)
        pg.draw.ellipse(s,(10,16,24),(int(f.x)-46,FLOOR-8,92,17))
        self.sprite(s,index,f.x,f.y,f.facing)

    def effect_image(self,index,size,flip=False):
        key=index,size,flip
        if key not in self.fx_cache:
            image=self.fx_frames[index]
            # Bicycle dimensions intentionally match its body footprint.
            image=pg.transform.scale(image,size)
            if flip:image=pg.transform.flip(image,True,False)
            self.fx_cache[key]=image
        return self.fx_cache[key]

    def draw_companions(self,s,arena,elapsed):pass
    def extra_hud(self,s,arena):pass

    def backdrop(self,s,arena):
        if any(b.age<.55 for b in getattr(arena,'orbitals',[])):
            self.tint.fill((5,10,28,100))
            s.blit(self.tint,(0,0))

    def draw_effects(self,s,arena,elapsed):
        for bike in getattr(arena,'bicycles',[]):
            x=int(bike.x)
            self.draw_bicycle(s,bike)
            if not bike.active:
                pulse=1-bike.age/BICYCLE_SUMMON_SECONDS
                radius=int(65+30*pulse)
                pg.draw.ellipse(s,CYAN,(x-radius,FLOOR-15,radius*2,25),2)
                for i in range(8):
                    px=x+int(math.cos(i*math.tau/8)*radius)
                    py=FLOOR-int((bike.age*190+i*13)%100)
                    pg.draw.rect(s,CREAM,(px,py,3,5))
        shake=0
        for beam in getattr(arena,'orbitals',[]):
            if not hasattr(beam,'preview_x'):continue          # Task 14 satellites: benoit_pack_visuals
            x=int(beam.locked_x if beam.locked_x is not None else beam.preview_x)
            t=beam.age
            deploy=4+min(3,max(0,int((t-.3)*6)))
            charging=0 <= beam.fire_time-t <= BENOIT_LASER_CHARGE_MS/1000
            if beam.locked_x is not None: deploy=7 if charging or beam.active else 6
            sat=self.effect_image(deploy,(192,92))
            rise=int(max(0,.4-t)*150)
            beam_end=beam.fire_time+BENOIT_LASER_BEAM_DURATION_MS/1000
            if t>beam_end:rise=int((t-beam_end)*180)
            s.blit(sat,(x-96,LASER_TOP-92-rise))
            if t<beam.fire_time:
                radius=BENOIT_LASER_WIDTH//2
                pulse=int(10+8*math.sin(t*18))
                pg.draw.ellipse(s,CYAN,(x-radius,FLOOR-14,radius*2,28),3)
                pg.draw.line(s,CREAM,(x-radius-12,FLOOR),(x+radius+12,FLOOR),2)
                pg.draw.line(s,CREAM,(x,FLOOR-24),(x,FLOOR+16),2)
                for side in (-1,1):
                    pg.draw.line(s,CYAN,(x+side*radius,FLOOR-160),(x+side*radius,FLOOR-135),3)
                    pg.draw.line(s,CYAN,(x+side*radius,FLOOR-160),(x+side*(radius-18),FLOOR-160),3)
                self.ui.text(s,'TARGET LOCKED' if beam.locked_x is not None else '',
                             max(125,min(WIDTH-125,x)),FLOOR-199,27,CREAM,True,True)
                for i in range(10 if charging else 2):
                    a=i*math.tau/10+t*4
                    r=18+(i*9+int(t*90))%40
                    pg.draw.rect(s,CYAN,(int(x+math.cos(a)*r),int(LASER_TOP-22+math.sin(a)*r),4,4))
            if beam.active:
                left=x-BENOIT_LASER_WIDTH//2
                # The bright outer column is exactly the damaging hitbox.
                pg.draw.rect(s,(26,126,161),(left,LASER_TOP,BENOIT_LASER_WIDTH,FLOOR-LASER_TOP))
                pg.draw.rect(s,CYAN,(left+9,LASER_TOP,BENOIT_LASER_WIDTH-18,FLOOR-LASER_TOP))
                pg.draw.rect(s,CREAM,(x-18,LASER_TOP,36,FLOOR-LASER_TOP))
                for y in range(LASER_TOP,FLOOR,18):
                    pg.draw.line(s,(187,255,255),(left+5,y),(left+BENOIT_LASER_WIDTH-5,y),2)
                phase=min(3,int((t-beam.fire_time)*8))
                explosion=self.effect_image(8+phase,(180,115))
                s.blit(explosion,(x-90,FLOOR-92))
                wave=int((t-beam.fire_time)*290)
                pg.draw.ellipse(s,CYAN,(x-wave,FLOOR-10,wave*2+1,25),3)
                if t-beam.fire_time<.12:
                    shake=int(math.sin(elapsed*95)*5)
                    self.tint.fill((200,253,255,30));s.blit(self.tint,(0,0))
            # The old text banner was replaced by the shared cinematic cut-in (cutin_render.py).
        fx=getattr(arena,'fx',None)
        for event in (fx.sprite_events if fx is not None else ()):
            if event.kind=='bike_hit' and event.character_id=='professor_benoit':
                k=event.progress                                  # bright impact flash + ring
                r=int(26+70*k)
                pg.draw.circle(s,(255,236,170),(int(event.x),int(event.y)),max(2,int(30*(1-k))))
                pg.draw.circle(s,BIKE_ORANGE,(int(event.x),int(event.y)),r,max(1,int(6*(1-k))))
                for i in range(8):
                    a=i*math.tau/8+.3
                    pg.draw.line(s,(255,250,220),(event.x+math.cos(a)*r*.55,event.y+math.sin(a)*r*.55),
                                 (event.x+math.cos(a)*r*1.05,event.y+math.sin(a)*r*1.05),3)
        for x,y,kind,life in getattr(arena,'ability_impacts',[]):
            phase=min(3,int((.35-life)*12))
            size=(104,80) if kind=='skill' else (160,110)
            s.blit(self.effect_image(8+phase,size),(int(x)-size[0]//2,int(y)-size[1]//2))
        if shake:
            self.shake_surface.blit(s,(0,0),(0,0,WIDTH,720))
            s.blit(self.shake_surface,(shake,0))

    def hud(self,s,arena):
        for i,f in enumerate(arena.fighters):
            if not isinstance(f,ProfessorFighter):continue
            x=40 if i==0 else WIDTH-365
            pg.draw.rect(s,(12,20,31),(x,590,325,44),border_radius=4)
            status=getattr(f,'skill_status',None)
            if status is not None:
                label,ready=status()          # charge-slot characters (e.g. Bellows)
            else:
                ready=f.skill_cooldown<=0
                label=f.skill_label+'  '+('READY' if ready else f'{f.skill_cooldown:.1f}s')
            # Quantize text cache to tenths; at most 51 cooldown strings.
            self.ui.text(s,label,x+8,594,20,CYAN if ready else (182,190,205))
            pg.draw.rect(s,(36,48,62),(x+8,620,210,8))
            fill=round(210*f.special_gauge/100)
            pg.draw.rect(s,CYAN,(x+8,620,fill,8))
            self.ui.text(s,'READY' if f.special_gauge>=100 else f'{f.special_gauge:02}/100',x+240,617,20,CREAM if f.special_gauge>=100 else (167,184,202))
