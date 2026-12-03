"""Minimal player-versus-computer renderer; shapes match collision boxes."""
import pygame as pg
from common.ui import UI, WHITE, RED, MUTED
from common.settings import *

class Renderer(UI):
    def draw(self,s,arena,snap,elapsed,mode,message,debug):
        s.fill((21,29,41))
        for x in range(0,WIDTH,40):pg.draw.line(s,(29,38,51),(x,142),(x,640))
        for y in range(160,640,40):pg.draw.line(s,(29,38,51),(0,y),(WIDTH,y))
        self.text(s,'POCKET FIGHTER',640,166,40,WHITE,True,True)
        self.text(s,'ECE 3700 / TWO PLAYERS / ONE HARDWARE INTERFACE',640,204,21,MUTED,True)
        pg.draw.line(s,RED,(0,FLOOR),(WIDTH,FLOOR),4)
        for i,(f,hp,color) in enumerate(zip(arena.fighters,(snap.hp1,snap.hp2),(RED,WHITE))):
            body=pg.Rect(f.body)
            if hp==0:body=pg.Rect(f.x-65,FLOOR-35,130,35)
            pg.draw.rect(s,color,body,border_radius=9)
            if hp:
                pg.draw.rect(s,(21,29,41),(f.x-20,f.y-128,40,28),border_radius=5)
                pg.draw.circle(s,color,(int(f.x+f.facing*10),int(f.y-115)),4)
                self.text(s,'1' if i==0 else 'CPU',f.x,f.y-85,32,(21,29,41),True,True)
            if f.attack:
                pg.draw.rect(s,(255,189,75) if f.active else (103,84,60),f.hitbox,0 if f.active else 2,border_radius=5)
            if f.blocking:pg.draw.rect(s,(97,211,255),body.inflate(14,14),3,border_radius=10)
            action='KO' if hp==0 else 'BLOCK' if f.blocking else f.attack.upper() or ('JUMP' if not f.grounded else 'MOVE' if f.moving else 'IDLE')
            self.text(s,action,f.x,f.y-178,22,color,True)
        self.hud(s,snap,'POCKET FIGHTER',mode)
        self.footer(s,mode,debug)
        if debug:self.debug(s,arena,snap)
        self.overlays(s,snap,mode,message)
