"""Frosted tiles, gentle effects and an occasional Santa flyby."""
from pathlib import Path
import math
import random
import pygame

ROOT=Path(__file__).resolve().parent

class FlybyTimer:
    """Uses its own random generator, so surprises cannot change the piece bag."""
    duration=9500.0
    def __init__(self,rng=None):
        self.rng=rng or random.Random()
        self.delay=self.rng.uniform(25000,40000)
        self.elapsed=None
        self.direction=1
    def trigger(self):
        if self.elapsed is not None:return False
        self.elapsed=0.0
        self.direction=self.rng.choice((-1,1))
        return True
    def update(self,dt,paused=False,over=False):
        if paused or over:return False
        if self.elapsed is not None:
            self.elapsed+=dt
            if self.elapsed>=self.duration:
                self.elapsed=None
                self.delay=self.rng.uniform(65000,110000)
            return False
        self.delay-=dt
        return self.trigger() if self.delay<=0 else False

class SantaFlyby:
    def __init__(self):
        self.timer=FlybyTimer()
        self.sprite=None
        path=ROOT/'assets/santa_sleigh.png'
        if path.is_file():
            raw=pygame.image.load(str(path)).convert_alpha()
            # The asset is stored intact. Crop transparent margins only at runtime.
            rect=raw.get_bounding_rect(min_alpha=8)
            if rect.w and rect.h:
                raw=raw.subsurface(rect)
                sc=min(276/raw.get_width(),78/raw.get_height())
                self.sprite=pygame.transform.scale(raw,(max(1,round(raw.get_width()*sc)),max(1,round(raw.get_height()*sc))))
                self.reverse=pygame.transform.flip(self.sprite,True,False)
    def draw(self,screen):
        timer=self.timer
        if self.sprite is None or timer.elapsed is None:return
        p=timer.elapsed/timer.duration
        w,h=self.sprite.get_size();width=screen.get_width()
        x=-w+(width+2*w)*p
        if timer.direction<0:x=width-x-w
        y=12+6*math.sin(p*math.pi*3)
        # Trail stays in the header: its lowest pixel is above the board at y=125.
        tail=x if timer.direction>0 else x+w
        for i in range(13):
            life=(p*8+i*.073)%1
            xx=tail-timer.direction*(10+i*8)
            yy=y+h*.65+math.sin(i*2+p*16)*6+life*7
            col=tuple(int(c*(1-i/17)) for c in (255,224,156))
            pygame.draw.rect(screen,col,(int(xx),int(yy),2,2))
            if i%4==0:pygame.draw.line(screen,col,(int(xx)-2,int(yy)),(int(xx)+3,int(yy)))
        screen.blit(self.sprite if timer.direction>0 else self.reverse,(int(x),int(y)))

def install(g):
    cache={}
    def snow_block(color,size=g['CELL']):
        size=max(1,int(size));key=(tuple(color),size)
        if key not in cache:
            s=pygame.Surface((16,16),pygame.SRCALPHA)
            edge=g['mix'](color,(27,44,59),.65)
            body=g['mix'](color,(224,241,245),.16)
            pygame.draw.rect(s,edge,(0,0,16,16),border_radius=3)
            pygame.draw.rect(s,body,(1,1,14,13),border_radius=3)
            pygame.draw.rect(s,g['scale'](body,.74),(3,10,11,4),border_radius=2)
            pygame.draw.rect(s,g['lighten'](body,.22),(3,5,9,5),border_radius=2)
            pygame.draw.rect(s,(227,243,247),(1,1,14,3),border_radius=2)
            pygame.draw.rect(s,(246,252,249),(3,1,8,2),border_radius=1)
            pygame.draw.rect(s,(227,243,247),(3,3,3,2),border_radius=1)
            pygame.draw.rect(s,(227,243,247),(10,3,3,2),border_radius=1)
            s.set_at((4,6),(245,252,251))
            cache[key]=pygame.transform.scale(s,(size,size)).convert_alpha()
        return cache[key]
    g['marker_block']=snow_block
    audio_cls=g['Audio']
    def build(self):
        self.sfx={}
        for path in (ROOT/'assets/sfx').glob('*.wav'):
            try:self.sfx[path.stem]=pygame.mixer.Sound(str(path))
            except (pygame.error,OSError) as exc:print('Sound unavailable:',path.name,exc)
        self.music=None
    def play(self,name):
        if self.ok and not self.muted:
            sound=self.sfx.get(name)
            if sound:
                sound.set_volume(.36 if name=='move' else .48 if name in ('rotate','santa') else .65)
                sound.play()
    audio_cls._build=build
    audio_cls.play=play
    cls=g['LectureRenderer']
    old_init=cls.__init__;old_update=cls.update;old_render=cls.render
    def init(self,*args,**kwargs):
        old_init(self,*args,**kwargs)
        self.santa_flyby=SantaFlyby()
    def update(self,game,dt):
        old_update(self,game,dt)
        if self.santa_flyby.timer.update(dt,game.paused,game.over):
            if hasattr(self,'audio'):self.audio.play('santa')
    def render(self,screen,game,elapsed):
        old_render(self,screen,game,elapsed)
        self.santa_flyby.draw(screen)
    cls.__init__=init;cls.update=update;cls.render=render
    old_clear=cls.on_clear
    def clear(self,event):
        start=len(self.particles);old_clear(self,event)
        for p in self.particles[start:]:p.color=g['mix'](p.color,(235,248,255),.55)
    cls.on_clear=clear
