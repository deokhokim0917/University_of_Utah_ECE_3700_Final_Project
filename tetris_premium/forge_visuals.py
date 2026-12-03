"""Cosmetic block skins and the shared Santa hammer animation."""
from pathlib import Path
import math
import pygame
ROOT=Path(__file__).resolve().parent

class BlockSkins:
    def __init__(self,g):
        self.g=g;self.original=g['marker_block'];self.style='snow';self.level=0;self.cache={}
        g['marker_block']=self.tile
    def equip(self,style,level):self.style=style;self.level=level
    def art_tile(self,color,size,style,level):
        """tiles drawn as pixel art in assets/blocks/<set>.png: 7 colours across, levels 1-3 down"""
        sheets=self.__dict__.setdefault('sheets',{})
        if style not in sheets:
            p=ROOT/'assets'/'blocks'/(style+'.png')
            try:sheets[style]=pygame.image.load(str(p)).convert_alpha() if p.is_file() else None
            except pygame.error:sheets[style]=None
        sheet=sheets[style]
        colors=[tuple(c) for c in self.g['COLORS'][1:]]
        if sheet is None or tuple(color) not in colors:return None
        n=sheet.get_width()//7;col=colors.index(tuple(color));row=min(3,max(1,level))-1
        cell=sheet.subsurface((col*n,row*n,n,n))
        return pygame.transform.smoothscale(cell,(size,size))
    def tile(self,color,size=31,style=None,level=None):
        style=self.style if style is None else style;level=self.level if level is None else level
        if style=='snow' or level<1:return self.original(color,size)
        size=max(1,int(size));key=(tuple(color),size,style,level)
        if style in ('candy','ginger','ornament','gift'):
            if key not in self.cache:
                art=self.art_tile(color,size,style,level)
                self.cache[key]=art if art is not None else self.original(color,size)
            return self.cache[key]
        if key not in self.cache:
            s=pygame.Surface((24,24),pygame.SRCALPHA);mix=self.g['mix'];scale=self.g['scale']
            dark=mix(color,(20,33,48),.65);body=mix(color,(221,243,248),.13)
            pygame.draw.rect(s,dark,(0,0,24,24),border_radius=4)
            pygame.draw.rect(s,body,(2,2,20,20),border_radius=3)
            pygame.draw.rect(s,scale(body,.70),(3,17,18,4),border_radius=2)
            if style=='frost':
                pygame.draw.polygon(s,mix(body,(245,254,255),.50),[(3,3),(20,3),(16,7),(6,7),(6,17),(3,20)])
                pygame.draw.polygon(s,mix(body,(215,237,255),.28),[(8,8),(18,7),(15,14),(7,16)])
            elif style=='ember':
                pygame.draw.rect(s,(200,155,86),(2,2,20,20),2,border_radius=3)
                for x,y in ((4,4),(18,4),(4,18),(18,18)):pygame.draw.rect(s,(250,219,138),(x,y,2,2))
                pygame.draw.line(s,mix(body,(255,209,107),.4),(7,7),(15,7),2)
            else:
                pygame.draw.line(s,(157,247,231),(4,3),(19,3),2)
                pygame.draw.line(s,(203,172,251),(20,5),(20,18),2)
                pygame.draw.line(s,mix(body,(214,232,255),.4),(5,16),(17,8),2)
            if level>=2:
                pygame.draw.line(s,(248,253,232),(8,7),(8,11))
                pygame.draw.line(s,(248,253,232),(6,9),(10,9))
            if level>=3:
                pygame.draw.rect(s,(255,234,160),(16,16,3,3))
                s.set_at((17,15),(255,252,223));s.set_at((17,19),(255,252,223))
            self.cache[key]=pygame.transform.scale(s,(size,size)).convert_alpha()
        return self.cache[key]

class ForgeVisual:
    """Four authored poses with aligned feet, hit-stop, recoil, sparks and contact light."""
    def __init__(self):
        sheet=pygame.image.load(str(ROOT/'assets/santa_smith_sheet.png')).convert_alpha()
        cw,ch=sheet.get_width()//2,sheet.get_height()//2
        self.scale=.78;self.frames=[]
        for i in range(4):
            cell=sheet.subsurface((i%2*cw,i//2*ch,cw,ch))
            self.frames.append(pygame.transform.scale(cell,(round(cw*self.scale),round(ch*self.scale))))
        # Authored foot pivots in the original 1312 x 1199 sheet (not independently resized crops).
        self.pivots=[(306.5,597),(325,597),(285.5,550),(294,550)]
        raw=pygame.image.load(str(ROOT/'assets/forge_anvil.png')).convert_alpha()
        raw=raw.subsurface(raw.get_bounding_rect(min_alpha=8))
        self.anvil=pygame.transform.scale(raw,(240,round(raw.get_height()*240/raw.get_width())))
        self.flash=pygame.Surface((160,160),pygame.SRCALPHA)
    @staticmethod
    def pose_at(swing):
        if swing is None:return 0
        if swing<200:return 1
        if swing<280:return 3
        if swing<395:return 2
        if swing<670:return 3
        return 0
    def draw(self,screen,now,tiles,style='frost',level=1,swing=None,quality=2):
        frame=self.pose_at(swing);s=self.scale;px,py=self.pivots[frame]
        impact=-1 if swing is None else swing-280
        shake=round(math.sin(impact*.16)*3*(1-impact/180)) if 0<=impact<180 else 0
        breathe=round(math.sin(now/750)*1.3) if swing is None else 0
        screen.blit(self.frames[frame],(round(305-px*s)+shake,round(672-py*s)+breathe+(4 if 0<=impact<90 else 0)))
        screen.blit(self.anvil,(444+shake,573))
        tile=tiles.tile((62,190,218),32,style,level)
        if 0<=impact<90:tile=pygame.transform.scale(tile,(35,28))
        screen.blit(tile,(502+shake,573-tile.get_height()))
        if swing is not None and 180<swing<280:
            for i in range(3):pygame.draw.line(screen,(252,212-i*25,125),(451+i*10,388),(488+i*9,472),2)
        if 0<=impact<75:
            self.flash.fill((0,0,0,0))
            pygame.draw.circle(self.flash,(255,219,120,round(105*(1-impact/75))),(80,80),60)
            screen.blit(self.flash,(438,461))
        if 0<=impact<540:
            t=impact/1000
            for i in range(12+quality*6):
                angle=.2+(i*2.399)%2.74;speed=70+(i*37)%180
                x=518+math.cos(angle)*speed*t;y=541-math.sin(angle)*speed*t+160*t*t
                color=(255,round(231-110*t),round(140-120*t))
                pygame.draw.rect(screen,color,(round(x),round(y),3 if i%3==0 else 2,3 if i%3==0 else 2))
            pygame.draw.circle(screen,(255,221,141),(518,541),max(1,round(5+impact*.065)),1)
