"""Helmeted cyclist sprite animation and short, distance-driven skid trails."""
import math
from pathlib import Path
import pygame as pg
from . import image_cache
from .benoit_cycling import MOUNT


class CyclingVisuals:
    def __init__(self):
        sheet=image_cache.load(Path(__file__).parent/'assets'/'benoit'/'rider_sheet.png')
        w,h=sheet.get_size()
        self.frames={}
        for index in range(4):
            cell=sheet.subsurface((index%2*(w//2),index//2*(h//2),w//2,h//2))
            rect=cell.get_bounding_rect(min_alpha=16)
            source=cell.subsurface(rect)
            image=pg.transform.smoothscale(source,(220,round(220*rect.height/rect.width)))
            for facing in (1,-1):
                base=image if facing==1 else pg.transform.flip(image,True,False)
                self.frames[index,facing,False]=base
                self.frames[index,facing,True]=pg.transform.rotate(base, -facing*7)
        self.dust=pg.Surface((240,90),pg.SRCALPHA)

    def draw(self,s,f):
        ride=f.ride
        direction=ride.direction
        frame=int(ride.distance/28)%4
        image=self.frames[frame,direction,ride.turning]
        bob=0 if ride.turning else round(math.sin(ride.distance*.09))
        rect=image.get_rect(midbottom=(round(f.x),round(f.y+bob)))
        pg.draw.ellipse(s,(14,16,23),(f.x-102,f.y-7,204,14))
        if ride.leg>=0:
            self.dust.fill((0,0,0,0))
            if ride.turning:
                for i in range(9):
                    k=(ride.age*4+i/9)%1
                    cx=120-direction*(18+70*k)
                    cy=72-35*k-(i%3)*7
                    pg.draw.circle(self.dust,(220,225,228,int(130*(1-k))),
                                   (round(cx),round(cy)),8+i%4*3)
                pg.draw.line(s,(30,30,35),(f.x-direction*30,f.y-1),(f.x-direction*110,f.y-1),3)
            else:
                for i in range(4):
                    k=(ride.distance/110+i/4)%1
                    pg.draw.circle(self.dust,(190,184,175,int(70*(1-k))),
                                   (round(120-direction*(40+55*k)),round(78-15*k)),5+i*2)
            s.blit(self.dust,(round(f.x)-120,round(f.y)-80))
        image.set_alpha(min(255,round(255*max(.3,ride.age/MOUNT))))
        s.blit(image,rect)
        image.set_alpha(255)

    def skid_residue(self,s,event):
        p=event.progress
        self.dust.fill((0,0,0,0))
        for i in range(7):
            x=120-event.direction*(i*13+35*p)
            y=76-32*p-(i%3)*8
            pg.draw.circle(self.dust,(210,215,220,int(100*(1-p))),
                           (round(x),round(y)),round(7+12*p+i%3*3))
        s.blit(self.dust,(round(event.x)-120,round(event.y)-80))
