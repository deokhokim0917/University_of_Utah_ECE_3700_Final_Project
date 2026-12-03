"""Shared text/HUD helpers: arcade-style fonts and slanted, animated HP bars.

No font or image files are bundled or downloaded. Fonts are picked from what is
installed on the machine (Impact / Bahnschrift on Windows) with safe fallbacks
to pygame's built-in font, so the game always runs.
"""
import math
import time
import pygame as pg
from .settings import *

INK=(14,17,25)
WHITE=(246,240,227)
RED=(218,40,67)
MUTED=(154,164,180)

# Display face: chunky, condensed, arcade/fighting-game look (names, numbers, headings).
DISPLAY_FONTS=('impact','anton','bebasneue','oswald','haettenschweiler','agencyfb','arialblack','bahnschrift')
# Technical face: clean and narrow, for small captions and key hints.
TECH_FONTS=('bahnschrift','segoeuisemibold','segoeui','dinalternate','helveticaneue','dejavusans','arial')
DISPLAY_SCALE=.84     # SysFont sizes are bigger than pygame's default font at the same number,
TECH_SCALE=.80        # so scale to keep the original HUD layout.
SLANT=14              # px of lean on the HP bars and plates

HP_HIGH=(58,236,168)
HP_MID=(255,196,52)
HP_LOW=(240,52,72)

def _lerp(a,b,t):
    t=max(0.0,min(1.0,t))
    return tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))

def _hp_color(hp):
    """Cyan-green when healthy, amber when hurt, red when critical."""
    if hp>=50: return _lerp(HP_MID,HP_HIGH,(hp-50)/50)
    return _lerp(HP_LOW,HP_MID,hp/50)

def _find_font(names):
    for name in names:
        try:
            path=pg.font.match_font(name)
        except Exception:
            path=None
        if path: return path
    return None

def _add(color,amount):
    return tuple(min(255,c+amount) for c in color)

class UI:
    def __init__(self):
        if not pg.font.get_init(): pg.font.init()
        self.fonts={}
        self.cache={}
        self.display_path=_find_font(DISPLAY_FONTS)
        self.tech_path=_find_font(TECH_FONTS)
        self.masks={}
        self.hud_bg=None
        # Per-side damage-trail state: displayed trail, hold-until time, last hp, last hit time.
        self.bars=[{'trail':100.0,'hold':0.0,'last':100,'hit':-9.0,'t':None} for _ in range(2)]

    # ------------------------------------------------------------------ text
    def font(self,size,bold):
        key=(size,bold)
        if key not in self.fonts:
            path=self.display_path if bold else self.tech_path
            if path:
                scale=DISPLAY_SCALE if bold else TECH_SCALE
                font=pg.font.Font(path,max(8,round(size*scale)))
                if bold: font.set_italic(True)       # fast, slanted fighting-game lettering
            else:
                font=pg.font.Font(None,size)
                font.set_bold(bold)
            self.fonts[key]=font
        return self.fonts[key]

    def measure(self,text,size=24,bold=False,track=0):
        font=self.font(size,bold)
        text=str(text)
        if track: return sum(font.size(ch)[0] for ch in text)+track*max(0,len(text)-1)
        return font.size(text)[0]

    def _render(self,text,size,color,bold,track):
        font=self.font(size,bold)
        if track:
            parts=[font.render(ch,True,color) for ch in text]
            h=max(p.get_height() for p in parts)
            image=pg.Surface((sum(p.get_width() for p in parts)+track*(len(parts)-1),h),pg.SRCALPHA)
            cx=0
            for p in parts:
                image.blit(p,(cx,0)); cx+=p.get_width()+track
            return image
        return font.render(text,True,color)

    def text_image(self,text,size,color,bold,track,fx):
        """Returns (image, pad, top). Display text gets a drop shadow and, when large, an outline.
        `top` is the first row of visible glyph pixels, so y can mean "top of the letters"
        regardless of which font the machine ended up with."""
        key=(text,size,color,bold,track,fx)
        hit=self.cache.get(key)
        if hit: return hit
        base=self._render(text,size,color,bold,track)
        top=base.get_bounding_rect().top if (bold and self.display_path) else 0
        if not (bold and fx):
            result=(base,0,top)
        else:
            outline=2 if size>=40 else 1
            pad=outline+3
            image=pg.Surface((base.get_width()+pad*2,base.get_height()+pad*2),pg.SRCALPHA)
            dark=self._render(text,size,(4,6,12),bold,track)
            for dx,dy in ((0,3),(2,3),(-2,3)):                 # soft drop shadow
                image.blit(dark,(pad+dx,pad+dy))
            for dx in range(-outline,outline+1):               # crisp outline
                for dy in range(-outline,outline+1):
                    if dx or dy: image.blit(dark,(pad+dx,pad+dy))
            image.blit(base,(pad,pad))
            result=(image,pad,top)
        if len(self.cache)>700: self.cache.clear()
        self.cache[key]=result
        return result

    def text(self,surface,text,x,y,size=24,color=WHITE,center=False,bold=False,track=0,fx=True,right=False):
        text=str(text)
        image,pad,top=self.text_image(text,size,color,bold,track,fx)
        w=image.get_width()-pad*2
        if center: left=x-w//2
        elif right: left=x-w
        else: left=x
        surface.blit(image,(left-pad,y-pad-top))

    # ------------------------------------------------------------- shapes
    @staticmethod
    def slant_poly(x,y,w,h,k=SLANT,mirror=False,grow=0):
        x-=grow; y-=grow; w+=grow*2; h+=grow*2
        if mirror: return [(x,y),(x+w-k,y),(x+w,y+h),(x+k,y+h)]
        return [(x+k,y),(x+w,y),(x+w-k,y+h),(x,y+h)]

    def mask(self,w,h,mirror):
        key=(w,h,mirror)
        if key not in self.masks:
            m=pg.Surface((w,h),pg.SRCALPHA)
            pg.draw.polygon(m,(255,255,255,255),self.slant_poly(0,0,w,h,SLANT,mirror))
            self.masks[key]=m
        return self.masks[key]

    def background(self):
        if self.hud_bg is None:
            bg=pg.Surface((WIDTH,142))
            for yy in range(142):
                bg.fill(_lerp((26,31,48),(9,11,18),yy/141),(0,yy,WIDTH,1))
            for sx in range(-142,WIDTH,26):                     # faint diagonal carbon pattern
                pg.draw.line(bg,(20,24,37),(sx,142),(sx+142,0),2)
            self.hud_bg=bg
        return self.hud_bg

    # ---------------------------------------------------------------- HP bar
    def track(self,side,hp,now):
        st=self.bars[side]
        dt=0.0 if st['t'] is None else min(.1,max(0.0,now-st['t']))
        st['t']=now
        if hp>st['last']:                        # new round / heal: snap
            st['trail']=float(hp)
        elif hp<st['last']:                      # took damage: flash and hold the ghost bar briefly
            st['hit']=now; st['hold']=now+.45
        st['last']=hp
        if now>st['hold'] and st['trail']>hp:
            st['trail']=max(float(hp),st['trail']-55*dt)
        if st['trail']<hp: st['trail']=float(hp)
        return st

    def hp_bar(self,s,side,x,y,w,h,hp,now):
        st=self.track(side,hp,now)
        mirror=side==1
        low=0<hp<=25
        pulse=.5+.5*math.sin(now*9)
        color=_hp_color(hp)

        # Frame: critical glow, steel rim, dark inner rim.
        if low:
            glow=pg.Surface((w+30,h+30),pg.SRCALPHA)
            pg.draw.polygon(glow,(255,40,60,int(40+70*pulse)),self.slant_poly(15,15,w,h,SLANT,mirror,9))
            s.blit(glow,(x-15,y-15))
        pg.draw.polygon(s,(88,98,124),self.slant_poly(x,y,w,h,SLANT,mirror,4))
        pg.draw.polygon(s,(8,10,16),self.slant_poly(x,y,w,h,SLANT,mirror,2))

        content=pg.Surface((w,h),pg.SRCALPHA)
        for yy in range(h):                                     # empty-trough gradient
            content.fill(_lerp((34,38,54),(12,14,22),yy/(h-1)),(0,yy,w,1))

        def span(frac):
            length=int(round(w*frac/100))
            return (w-length,length) if mirror else (0,length)

        # Ghost trail: the chunk of health that was just lost.
        tx,tl=span(st['trail'])
        if st['trail']>hp and tl>0:
            content.fill((255,236,196),(tx,0,tl,h//2))
            content.fill((255,150,70),(tx,h//2,tl,h-h//2))

        fx0,fl=span(hp)
        if fl>0:
            top=_add(color,22)
            bot=_lerp(color,(0,0,0),.45)
            for yy in range(h):
                content.fill(_lerp(top,bot,yy/(h-1)),(fx0,yy,fl,1))
            content.set_clip((fx0,0,fl,h))
            content.fill((24,24,24),(fx0,1,fl,h//2-1),special_flags=pg.BLEND_RGB_ADD)   # gloss
            sweep=pg.Surface((w,h)); sweep.fill((0,0,0))                              # moving shine
            px=((now*.45+side*.5)%1.7-.35)*w
            pg.draw.polygon(sweep,(52,52,52),[(px,0),(px+34,0),(px+34-SLANT,h),(px-SLANT,h)])
            pg.draw.polygon(sweep,(22,22,22),[(px+34,0),(px+48,0),(px+48-SLANT,h),(px+34-SLANT,h)])
            content.blit(sweep,(0,0),special_flags=pg.BLEND_RGB_ADD)
            if low:
                boost=int(18+50*pulse)
                content.fill((boost,boost//3,boost//3),(fx0,0,fl,h),special_flags=pg.BLEND_RGB_ADD)
            content.set_clip(None)
            edge=fx0 if mirror else fx0+fl-3                                          # bright leading edge
            content.fill((255,255,255),(max(0,edge),0,3,h))

        for i in range(1,10):                                   # 10 slanted segments
            tick=w*i/10
            half=SLANT//2
            a,b=(tick-half,tick+half) if mirror else (tick+half,tick-half)
            pg.draw.line(content,(9,11,17),(a,0),(b,h),2 if i!=5 else 3)
        for yy in range(1,h,3):                                 # scanlines
            content.fill((208,208,218),(0,yy,w,1),special_flags=pg.BLEND_RGB_MULT)

        flash=max(0.0,1-(now-st['hit'])/.16)                    # white hit flash
        if flash:
            v=int(120*flash)
            content.fill((v,v,v),special_flags=pg.BLEND_RGB_ADD)

        content.blit(self.mask(w,h,mirror),(0,0),special_flags=pg.BLEND_RGBA_MULT)
        s.blit(content,(x,y))
        top_edge=(x+SLANT,y,x+w,y) if not mirror else (x,y,x+w-SLANT,y)
        pg.draw.line(s,(200,214,238),(top_edge[0],top_edge[1]-3),(top_edge[2],top_edge[3]-3),1)
        return color,low,pulse

    def plate(self,s,x,y,w,h,mirror,color):
        pg.draw.polygon(s,(6,8,13),self.slant_poly(x,y,w,h,SLANT-4,mirror,2))
        pg.draw.polygon(s,color,self.slant_poly(x,y,w,h,SLANT-4,mirror))
        s.set_clip((x-SLANT,y,w+SLANT*2,h//2))
        pg.draw.polygon(s,_add(color,38),self.slant_poly(x,y,w,h,SLANT-4,mirror))
        s.set_clip(None)

    def diamond(self,s,cx,cy,r,color,filled):
        pts=[(cx,cy-r),(cx+r,cy),(cx,cy+r),(cx-r,cy)]
        if filled:
            pg.draw.polygon(s,_lerp(color,(0,0,0),.65),[(cx,cy-r-3),(cx+r+3,cy),(cx,cy+r+3),(cx-r-3,cy)])
            pg.draw.polygon(s,color,pts)
            pg.draw.polygon(s,(255,255,255),[(cx,cy-r+2),(cx+r-3,cy),(cx,cy),(cx-r+3,cy)])
        else:
            pg.draw.polygon(s,(61,63,74),pts,2)

    # ------------------------------------------------------------------- HUD
    def hud(self,s,snap,title,mode,*,show_timer=True):
        now=time.perf_counter()
        s.blit(self.background(),(0,0))
        self.text(s,'UTAH / '+title,40,18,25,WHITE,bold=True,track=2)
        self.text(s,'PLAYER VS COMPUTER  /  FIRST TO TWO',1240,23,20,MUTED,right=True,track=1)
        for i,(hp,wins,name,color) in enumerate(((snap.hp1,snap.wins1,'01  /  CRIMSON',RED),
                                                (snap.hp2,snap.wins2,'CPU / SUMMIT',WHITE))):
            x=40 if i==0 else 750
            mirror=i==1
            bar_w=490
            # Name plate.
            name_w=self.measure(name,24,True,1)+44
            plate_x=x+2 if not mirror else x+bar_w-name_w-2
            self.plate(s,plate_x,50,name_w,26,mirror,color)
            self.text(s,name,plate_x+name_w//2,56,24,INK,center=True,bold=True,track=1,fx=False)
            # Bar and HP numerals.
            hp_color,low,pulse=self.hp_bar(s,i,x,84,bar_w,24,hp,now)
            num_color=_lerp(WHITE,(255,90,100),pulse) if low else WHITE
            num_w=self.measure('000',34,True)
            if not mirror:
                self.text(s,f'{hp:03d}',x+bar_w-6,50,34,num_color,bold=True,right=True)
                self.text(s,'HP',x+bar_w-6-num_w-8,60,18,hp_color,bold=True,right=True,track=2)
            else:
                self.text(s,f'{hp:03d}',x+6,50,34,num_color,bold=True)
                self.text(s,'HP',x+6+num_w+8,60,18,hp_color,bold=True,track=2)
            # Round-win diamonds.
            for j in range(2):
                cx=x+14+j*26 if not mirror else x+bar_w-14-j*26
                self.diamond(s,cx,124,7,color,j<wins)
            label_x=x+62 if not mirror else x+bar_w-62
            self.text(s,'ROUND WINS',label_x,115,16,MUTED,right=mirror,track=2,fx=False)

        if show_timer:
            urgent=snap.state==FIGHT and snap.seconds<=10
            pulse=.5+.5*math.sin(now*8) if urgent else 0
            pts=[(588,36),(692,36),(716,58),(716,102),(692,126),(588,126),(564,102),(564,58)]
            def grow(p,g):
                cx,cy=640,81
                return [(px+(g if px>cx else -g),py+(g if py>cy else -g)) for px,py in p]
            if urgent:
                glow=pg.Surface((220,150),pg.SRCALPHA)
                pg.draw.polygon(glow,(255,40,60,int(50+90*pulse)),[(px-530,py-6) for px,py in grow(pts,9)])
                s.blit(glow,(530,6))
            pg.draw.polygon(s,(95,22,38) if not urgent else _lerp((95,22,38),(255,70,90),pulse),grow(pts,4))
            pg.draw.polygon(s,(7,9,14),grow(pts,2))
            pg.draw.polygon(s,_lerp(RED,(255,255,255),.15*pulse),pts)
            pg.draw.line(s,(255,175,190),(596,40),(684,40),2)
            self.text(s,f'{snap.seconds:02}',640,49,66,WHITE,True,True)
            self.text(s,'SECONDS',640,108,16,WHITE,True,True,track=3,fx=False)
        else:
            vs=[(640,43),(678,81),(640,119),(602,81)]
            pg.draw.polygon(s,(88,98,124),vs)
            pg.draw.polygon(s,(14,17,27),[(640,47),(674,81),(640,115),(606,81)])
            pg.draw.polygon(s,RED,[(640,47),(674,81),(640,115),(606,81)],2)
            self.text(s,'VS',640,67,38,WHITE,True,True)
        pg.draw.line(s,(120,20,38),(0,139),(WIDTH,139),3)
        pg.draw.line(s,RED,(0,141),(1280,141),2)

    def footer(self,s,mode,debug):
        pg.draw.rect(s,INK,(0,640,WIDTH,80))
        pg.draw.line(s,(60,20,32),(0,640),(WIDTH,640),2)
        if mode=='keyboard':
            self.text(s,'YOU  A / D  MOVE   W  JUMP   F / G  ATTACK   H / S  BLOCK',40,656,20,MUTED,track=1)
            self.text(s,'SUMMIT IS THE COMPUTER OPPONENT',40,685,20,MUTED,track=1)
            self.text(s,'ENTER  START    R  RESET',927,656,20,WHITE,track=1)
        else:
            self.text(s,'YOU  /  FPGA JOYSTICK + PUNCH + KICK + BLOCK',40,656,22,WHITE,track=1)
            self.text(s,'START  NEXT ROUND    MENU  RESET MATCH',40,685,20,MUTED,track=1)
            self.text(s,'DE10-LITE  /  UART 115200',925,656,20,WHITE,track=1)
        self.text(s,'F1  HITBOXES    ESC  EXIT',927,685,20,MUTED,track=1)

    def overlays(self,s,snap,mode,message):
        if message:
            self.panel(s,message,'The match resets after a serial interruption.',28)
        elif snap.state==READY:
            self.panel(s,'ENTER THE ARENA','PRESS ARCADE START' if mode=='fpga' else 'PRESS ENTER TO START',52)
        elif snap.state==COUNTDOWN:
            self.text(s,str(snap.countdown),640,236,158,WHITE,True,True)
            self.text(s,'GET READY',640,402,26,WHITE,True,True,track=3)
        elif snap.state in (ROUND_OVER,GAME_OVER):
            result='DRAW - REPLAY ROUND' if snap.winner==0 else ('CRIMSON' if snap.winner==1 else 'SUMMIT')+' WINS'
            suffix='MATCH COMPLETE' if snap.state==GAME_OVER else 'ROUND COMPLETE'
            start='ARCADE START' if mode=='fpga' else 'ENTER'
            self.panel(s,result,suffix+'  /  '+start+' TO '+('REMATCH' if snap.state==GAME_OVER else 'CONTINUE'),50)

    def panel(self,s,heading,sub,size):
        overlay=pg.Surface((WIDTH,HEIGHT),pg.SRCALPHA)
        pg.draw.rect(overlay,(8,12,20,217),(150,237,980,168),border_radius=8)
        pg.draw.rect(overlay,RED,(150,237,7,168))
        s.blit(overlay,(0,0))
        self.text(s,heading,640,271 if sub else 321-size//3,size,WHITE,True,True)     # alone: centred
        if sub: self.text(s,sub,640,348,22,MUTED,True,track=1)

    def debug(self,s,arena,snap):
        for f in arena.fighters:
            pg.draw.rect(s,(60,235,147),f.body,2)
            if f.attack: pg.draw.rect(s,(255,188,48),f.hitbox,2)
        self.text(s,f'{STATE_NAMES[snap.state]} | ROUND ID {snap.round_id} | ACK {snap.ack} | MASKS {snap.mask1:02X}/{snap.mask2:02X}',40,610,19,(91,246,179),track=0)
