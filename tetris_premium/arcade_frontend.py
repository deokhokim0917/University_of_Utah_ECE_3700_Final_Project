"""Intro, controller-first menus and Tower Builder for UAC Tetris."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import math
import os
import pygame
import render_cache as _rc
from forge_game import ForgeGame, STYLES, COSTS, INTRO_SCENES, INTRO_DURATION, load_progress, clear_reward, clear_ingredients, ING_NAME, ELVES
from forge_screen import ForgeScreen
from forge_visuals import BlockSkins, ForgeVisual
import random
import campus_events as CE
from arcade_extras import (ACHIEVEMENTS, ACH_BY_ID, SECRETS, SECRET_HINTS, LEADERBOARD_SIZE, GARBAGE, HOOK, Bot,
                           load_records, qualifies, insert_score, today, class_year)

ROOT=Path(__file__).resolve().parent
PIXEL_FONT=ROOT/'assets/fonts/UACPixel-Regular.ttf'
W,H=1280,820

class ControllerEdges:
    def __init__(self):self.previous=set();self.repeat={}
    def feed(self,x,y,buttons,now,playing=False):
        active=set()
        if x<300:active.add('left')
        elif x>700:active.add('right')
        if y<300:active.add('up')
        elif y>700:active.add('down')
        for i,key in enumerate('ABCD'):
            if i<len(buttons) and buttons[i]=='1':active.add(key)
        events=[]
        for key in ('up','down','left','right','A','B','C','D'):
            if key not in active:continue
            if key not in self.previous:
                events.append(key);self.repeat[key]=now+240
            elif key in ('up','down','left','right') and now>=self.repeat.get(key,now+240):
                # Up is a single rotate gesture during Tetris, not continuous spin.
                if not (playing and key=='up'):events.append(key)
                self.repeat[key]=now+(75 if playing else 145)
        self.previous=active
        return events

INITIAL_CHARS='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 '
# result screen: (Deokho anim, Junho anim), (Deokho line, Junho line)
RESULT_CAST={'A+':(('cheer','clap'),('VALEDICTORIAN!!','Respect.')),
             'A':(('cheer','clap'),("DEAN'S LIST!",'Not bad.')),
             'B':(('clap','smug'),('WE PASSED!','Solid B.')),
             'C':(('shrug','shrug'),("C's get degrees!",'Barely.')),
             'D':(('facepalm','shrug'),('Office hours...?','Told you to study.')),
             'F':(('panic','facepalm'),('NEXT SEMESTER!!','I did study.'))}

def ease(u):
    return 1-(1-u)**3

VCELL=27
GARBAGE_COLOR=(122,126,136)

class Versus:
    """Two boards side by side. Clearing 2/3/4 lines sends 1/2/4 grey rows to the other player."""
    def __init__(self,app):
        self.app=app;g=app.g;self.g=g
        seed=random.randrange(1,10**9)
        self.games=[]
        for _ in range(2):
            game=g['ArcadeGame']();game.seed=seed;game.is_demo=True;game.powers_on=False;game.restart();game.events=[]
            self.games.append(game)
        self.countdown=2400;self.winner=None;self.end_ms=0
        self.held={};self.flash=[0,0];self.react=[None,None]
        self.boards=[(150,140),(860,140)]
        if not hasattr(app,'vs_wins'):app.vs_wins=[0,0]
    # ---- input
    def action(self,player,key):
        if key in ('D','back'):self.app.pause();return
        if self.countdown>0 or self.winner is not None:return
        mapping={'left':'left','right':'right','down':'down','up':'rotate','A':'rotate','B':'drop','C':'hold'}
        if key in mapping:self.games[player].action(mapping[key])
    def key_down(self,player,cmd):
        self.action(player,cmd)
        if cmd in ('left','right','down'):self.held[(player,cmd)]=self.app.now+190
    def key_up(self,player,cmd):self.held.pop((player,cmd),None)
    # ---- update
    def update(self,dt):
        app=self.app
        if self.countdown>0:
            before=self.countdown;self.countdown-=dt
            for mark in (1600,800,0):
                if before>mark>=self.countdown:app.audio.play('move' if mark else 'levelup')
            return
        for (player,cmd),t in list(self.held.items()):
            if app.now>=t:self.action(player,cmd);self.held[(player,cmd)]=app.now+70
        for i,game in enumerate(self.games):
            if self.winner is None:game.tick(dt)
            events,game.events=game.events,[]
            app.audio.handle(events)
            other=self.games[1-i]
            for ev in events:
                if ev[0]=='clear':
                    sent=GARBAGE.get(ev[2],0)
                    if sent:other.pending_garbage+=sent;self.react[i]=('cheer',900);self.flash[1-i]=1.0
                elif ev[0]=='garbage':self.react[i]=('panic',900)
        self.flash=[max(0,f-dt/500) for f in self.flash]
        self.react=[(r[0],r[1]-dt) if r and r[1]>0 else None for r in self.react]
        if self.winner is None:
            dead=[g.over for g in self.games]
            if any(dead):
                self.winner=1 if dead[0] and not dead[1] else 0 if dead[1] and not dead[0] else -1
                if self.winner>=0:app.vs_wins[self.winner]+=1
                st=app.records['stats'];st['versus']+=1;app.unlock('versus');app.save()
        else:
            self.end_ms+=dt
            if self.end_ms>1600 and app.state=='versus':app.change('versus_result')
    # ---- drawing
    def draw_board(self,i):
        app=self.app;g=self.g;scr=app.screen;game=self.games[i];bx,by=self.boards[i]
        w,h=g['COLS']*VCELL,g['ROWS']*VCELL
        frame=pygame.Rect(bx-10,by-10,w+20,h+20)
        pygame.draw.rect(scr,(14,10,10),frame.move(4,6),border_radius=8)
        pygame.draw.rect(scr,(120,82,50),frame,border_radius=8)
        pygame.draw.rect(scr,(198,150,96),frame,2,border_radius=8)
        pygame.draw.rect(scr,(14,34,30),(bx,by,w,h))
        for x in range(1,g['COLS']):pygame.draw.line(scr,(26,52,44),(bx+x*VCELL,by),(bx+x*VCELL,by+h))
        for y in range(1,g['ROWS']):pygame.draw.line(scr,(26,52,44),(bx,by+y*VCELL),(bx+w,by+y*VCELL))
        tile=app.skins.tile
        for y,row in enumerate(game.board):
            for x,v in enumerate(row):
                if v:
                    col=GARBAGE_COLOR if v==8 else g['COLORS'][v]
                    scr.blit(tile(col,VCELL),(bx+x*VCELL,by+y*VCELL))
        if not game.over:
            gy=game.y
            while game.valid(game.cells,game.x,gy+1):gy+=1
            col=g['COLORS'][game.kind+1]
            for dx,dy in game.cells:
                if gy+dy>=0:pygame.draw.rect(scr,col,(bx+(game.x+dx)*VCELL+3,by+(gy+dy)*VCELL+3,VCELL-6,VCELL-6),2,border_radius=4)
            for dx,dy in game.cells:
                if game.y+dy>=0:scr.blit(tile(col,VCELL),(bx+(game.x+dx)*VCELL,by+(game.y+dy)*VCELL))
        if game.pending_garbage:
            gh=min(h,game.pending_garbage*VCELL)
            pygame.draw.rect(scr,(220,60,60),(bx-8,by+h-gh,5,gh))
        if self.flash[i]>0:
            s=pygame.Surface((w,h),pygame.SRCALPHA);s.fill((255,80,80,int(70*self.flash[i])));scr.blit(s,(bx,by))
        if game.over:
            s=pygame.Surface((w,h),pygame.SRCALPHA);s.fill((0,0,0,150));scr.blit(s,(bx,by))
            app.text('TOPPED OUT',(bx+w//2,by+h//2-20),28,(255,150,150),center=True,bold=True)
    def draw_side(self,i):
        app=self.app;g=self.g;game=self.games[i]
        x=440 if i==0 else 712
        bx,_=self.boards[i]
        app.text('PLAYER %d'%(i+1),(bx+g['COLS']*VCELL//2,72),28,(255,232,174),center=True,bold=True)
        app.text('Team Deokho' if i==0 else 'Team Junho',(bx+g['COLS']*VCELL//2,106),15,(200,214,200),center=True,bold=True)
        for label,kind,y in (('NEXT',game.next_id,150),('HOLD',game.hold,290)):
            r=pygame.Rect(x,y,128,118)
            pygame.draw.rect(app.screen,(16,34,28),r,border_radius=8);pygame.draw.rect(app.screen,(158,127,74),r,2,border_radius=8)
            app.text(label,(r.centerx,r.y+6),16,(220,184,113),center=True,bold=True)
            if kind is not None:
                cells=g['SHAPES'][kind];sz=22
                xs=[c[0] for c in cells];ys=[c[1] for c in cells]
                ox=r.centerx-(max(xs)-min(xs)+1)*sz/2-min(xs)*sz;oy=r.centery+10-(max(ys)-min(ys)+1)*sz/2-min(ys)*sz
                for dx,dy in cells:app.screen.blit(app.skins.tile(g['COLORS'][kind+1],sz),(int(ox+dx*sz),int(oy+dy*sz)))
        app.text('SCORE',(x+64,428),16,(220,184,113),center=True,bold=True)
        app.text(format(game.score,','),(x+64,450),28,(255,244,214),center=True,bold=True)
        app.text('LINES',(x+64,494),16,(220,184,113),center=True,bold=True)
        app.text(str(game.lines),(x+64,516),28,(255,244,214),center=True,bold=True)
    def draw_cast(self):
        app=self.app;stage=app.stage
        if stage is None or not getattr(stage,'sheets',None):return
        for i,key in enumerate(('me','junho')):
            sh=stage.sheets.get(key)
            if not sh or not sh.ok:continue
            r=self.react[i];game=self.games[i]
            if self.winner is not None and self.winner>=0:anim='cheer' if self.winner==i else 'facepalm'
            elif r:anim=r[0]
            else:anim='idle'
            x=576 if i==0 else 704
            sh.draw(app.screen,sh.frame_of(anim,app.now+i*400,True),x,790,1.05)
    def render(self):
        app=self.app;g=self.g
        app.backdrop('christmas_hall' if app.records['theme']!='graduation' or 'graduation_hall' not in app.assets else 'graduation_hall')
        app.dim(150)
        for i in (0,1):self.draw_board(i);self.draw_side(i)
        app.text('VS',(640,170),56,(255,214,110),center=True,bold=True)
        w=app.vs_wins;app.text('%d  -  %d'%(w[0],w[1]),(640,250),42,(255,244,214),center=True,bold=True)
        app.text('wins',(640,300),16,(200,214,200),center=True,bold=True)
        self.draw_cast()
        app.text('P1: joystick 1 or W A S D, F drop, G hold      P2: joystick 2 or arrows, Space drop, Enter hold      P: pause',
                 (640,H-28),15,(228,224,207),center=True,bold=True)
        if self.countdown>0:
            n=math.ceil(self.countdown/800);label=str(n) if n>0 else 'GO!'
            app.text(label,(640,380),56,(255,244,214),center=True,bold=True)
        if self.winner is not None:
            msg='DRAW!' if self.winner<0 else 'PLAYER %d WINS!'%(self.winner+1)
            app.text(msg,(640,380),42,(255,214,110),center=True,bold=True)

GRAD_SCENES=(4200,8000)

class LazyBackdrops:
    """full-screen backgrounds, loaded (and scaled to the window) the first time they are used"""
    SMOOTH=('intro_delivery','thanks_card')
    NAMES=('intro_campus','menu_room','forge_room','forge_exterior','christmas_hall','graduation_hall','graduation_menu',
           'graduation_campus','intro_delivery','thanks_card')
    def __init__(self):
        self.loaded={}
        self.files={n:ROOT/'assets'/(n+'.png') for n in self.NAMES if (ROOT/'assets'/(n+'.png')).is_file()}
    def __contains__(self,name):return name in self.files
    def __getitem__(self,name):
        im=self.get(name)
        if im is None:raise KeyError(name)
        return im
    def get(self,name,default=None):
        if name not in self.files:return default
        if name not in self.loaded:
            raw=pygame.image.load(str(self.files[name])).convert()
            scale=pygame.transform.smoothscale if name in self.SMOOTH else pygame.transform.scale
            self.loaded[name]=scale(raw,(W,H))
        return self.loaded[name]

class ArcadeApp:
    def __init__(self,g,screen,muted=False,link='KEYBOARD MODE'):
        self.g=g;self.screen=screen;self.link=link
        self.state='intro';self.fade_ms=0;self.selection=0;self.intro_t=0;self.now=0;self.input_until=0
        self.active_mode='tetris';self.help_page=0;self.help_return='menu';self.running=True
        self.game=None;self.stage=None;self.forge=None;self.run_materials=0
        self.clicks=[];self.keys_repeat={};self.edge=ControllerEdges()
        self.assets={};self.fonts={};self.zoom_key=None;self.zoom_surface=None
        self.records={'tetris_best':0,'muted':False};saved={}
        try:
            saved=json.loads((ROOT/'save_data.json').read_text())
            if not isinstance(saved,dict):saved={}
            self.records['tetris_best']=max(0,int(saved.get('tetris_best',0)))
            self.records['muted']=bool(saved.get('muted',False))
        except (OSError,ValueError,TypeError,OverflowError):pass
        self.progress=load_progress(saved.get('forge'))
        load_records(saved,self.records);g['THEME']=self.records['theme']
        if isinstance(saved.get('events'),dict):self.records['events']=saved['events']   # cards, story, quiz stats
        self.ev=CE.load_event_records(self.records)
        self.event_queue=[];self.run_cards=[];self.quiz=None;self.story=None
        self.quiz_used=set();self.card_cache={};self.records_sel=0;self.card_view=0;self.card_rng=random.Random()
        self.countdown=None;self.xfade=None;self.confirm_quit=False;self.last_interrupt=-10**9;self.ach_page=0
        HOOK['secret']=self.on_secret
        self.toasts=[];self.run_achievements=0;self.idle_ms=0;self.records_page=0;self.run_mode='normal'
        self.demo_game=None;self.demo_stage=None;self.versus=None;self.edge2=ControllerEdges()
        self.initials=None;self.result_rank=None;self.result_t=0;self.result_grade='F';self.new_best=False;self.best_before=0
        self.skins=BlockSkins(g);self.forge_visual=ForgeVisual();self.forge_screen=ForgeScreen(self);self.run_ings={}
        self.audio=g['Audio'](muted=muted or self.records['muted'])
        self.assets=LazyBackdrops()
        # load now only what the intro and the first menu show; the rest loads the first time it is needed
        grad=self.records['theme']=='graduation'
        for name in (('graduation_campus','intro_campus','graduation_menu') if grad else
                     ('forge_exterior','forge_room','intro_delivery','intro_campus','menu_room')):
            self.assets.get(name)
        # transparent UI art (assets/ui): cropped to the drawing and pre-shrunk to the largest size the game uses
        self.ui={}
        for name,width in (('intro_caption_plate',1120),('best_plaque',300),('report_card',480),('material_icon',96),('pause_cocoa',300)):
            p=ROOT/'assets'/'ui'/(name+'.png')
            if p.is_file():
                try:
                    raw=pygame.image.load(str(p)).convert_alpha();raw=raw.subsurface(raw.get_bounding_rect(min_alpha=16)).copy()
                    self.ui[name]=pygame.transform.smoothscale(raw,(width,round(raw.get_height()*width/raw.get_width())))
                except Exception as exc:print(name,'skipped:',exc)
        self.ui_cache={}
        raw=pygame.image.load(str(ROOT/'assets/title_pixel.png')).convert_alpha()
        self.logo_source=raw.subsurface(raw.get_bounding_rect(min_alpha=8)).copy()
        self.logo_cache={};self.button_cache={}
        p=ROOT/'assets/menu_button.png'
        self.button_source=pygame.image.load(str(p)).convert_alpha() if p.is_file() else None
        if self.button_source:
            self.button_source=self.button_source.subsurface(self.button_source.get_bounding_rect(min_alpha=8)).copy()
        # Cache the quiet central backdrop rather than recreating a gradient each frame.
        self.menu_shade=pygame.Surface((W,H),pygame.SRCALPHA)
        for x in range(W):
            alpha=round(35+95*max(0,1-abs(x-W/2)/560))
            pygame.draw.line(self.menu_shade,(5,16,21,alpha),(x,0),(x,H))
        # Controls belong in help/pause screens, not on top of gameplay.
        g['LectureRenderer'].draw_footer=lambda *a:None
        g['LectureRenderer'].draw_overlays=lambda *a:None

    def font(self,size,bold=False):
        # Big text (24 px and up) uses UAC Pixel, the game's own pixel font. It is drawn on a
        # 14-pixel grid, so it is snapped to 28/42/56... where every font pixel lands on whole
        # screen pixels and stays crisp. Small text keeps the softer UAC Snow Round.
        pixel=size>=24 and PIXEL_FONT.is_file()
        if pixel:size=max(28,int(size/14+.5)*14)
        k=(size,bold,pixel)
        if k not in self.fonts:
            path=PIXEL_FONT if pixel else ROOT/'assets/fonts'/('UACSnowRound-Bold.ttf' if bold else 'UACSnowRound-Regular.ttf')
            self.fonts[k]=pygame.font.Font(str(path),size) if path.is_file() else pygame.font.SysFont('arial,dejavusans',size,bold=bold)
            self.__dict__.setdefault('font_units',{})[id(self.fonts[k])]=size//14 if pixel else 0
        return self.fonts[k]
    def ink(self,text,size,color,bold=False,outline=(6,17,13)):
        """Rendered text. Pixel-font text gets a one-pixel dark outline and a drop shadow, like
        the title, so it stays readable on busy art. Returns (surface, offset of the letters)."""
        font=self.font(size,bold);u=self.font_units.get(id(font),0)
        if not u:return _rc.text(font,str(text),color),(0,0)
        k=(str(text),font.get_height(),tuple(color),tuple(outline))
        cache=self.__dict__.setdefault('ink_cache',{})
        if k not in cache:
            fg=font.render(str(text),True,color);bg=font.render(str(text),True,outline)
            out=pygame.Surface((fg.get_width()+2*u,fg.get_height()+3*u),pygame.SRCALPHA)
            for dx,dy in ((u,3*u),(2*u,3*u),(0,u),(2*u,u),(u,0),(u,2*u),(0,0),(2*u,0),(0,2*u),(2*u,2*u)):
                out.blit(bg,(dx,dy))
            out.blit(fg,(u,u))
            if len(cache)>400:cache.clear()
            cache[k]=out
        return cache[k],(u,u)
    def draw_logo(self,center,width):
        if width not in self.logo_cache:
            raw=self.logo_source
            self.logo_cache[width]=pygame.transform.scale(raw,(width,round(raw.get_height()*width/raw.get_width())))
        logo=self.logo_cache[width]
        self.screen.blit(logo,logo.get_rect(center=(round(center[0]),round(center[1]))))
    def centered_label(self,label,rect,size=30,color=(255,244,217),margin=100):
        while size>14 and self.font(size,True).size(label)[0]>rect.w-margin:size-=1
        font=self.font(size,True)
        if self.font_units.get(id(font),0):
            im,(ox,oy)=self.ink(label,size,color,True)
            target=im.get_rect(center=(rect.centerx,rect.centery+1+oy//2));self.screen.blit(im,target);return
        shadow=_rc.text(font,label,(6,17,13));ink=_rc.text(font,label,color)
        target=ink.get_rect(center=(rect.centerx,rect.centery+1))
        self.screen.blit(shadow,target.move(0,2));self.screen.blit(ink,target)
    def button_image(self,width,height,selected):
        key=(width,height,selected)
        if key not in self.button_cache:
            raw=self.button_source
            if raw is None:return None
            # Three-slice scaling keeps the snow, holly and corner bevels proportional.
            source_w,source_h=raw.get_size();cap=round(source_h*.62)
            target_cap=min(width//3,round(height*.62))
            surface=pygame.Surface((width,height),pygame.SRCALPHA)
            parts=((0,cap,0,target_cap),(cap,source_w-2*cap,target_cap,width-2*target_cap),(source_w-cap,cap,width-target_cap,target_cap))
            for sx,sw,dx,dw in parts:
                strip=raw.subsurface((sx,0,sw,source_h))
                surface.blit(pygame.transform.scale(strip,(dw,height)),(dx,0))
            if not selected:surface.fill((174,191,183,255),special_flags=pygame.BLEND_RGBA_MULT)
            self.button_cache[key]=surface
        return self.button_cache[key]
    def menu_hint(self,y=776):
        self.text('JOYSTICK / ARROWS   Move     A / ENTER   Select     B / ESC   Back',
                  (W//2,y),17,(228,224,207),center=True,bold=True)
    def text(self,text,pos,size=22,color=(244,234,206),center=False,bold=False):
        im,(ox,oy)=self.ink(text,size,color,bold)
        w=im.get_width()-2*ox
        self.screen.blit(im,(int(pos[0]-w/2-ox) if center else int(pos[0]-ox),int(pos[1]-oy)))
    def paper(self,text,pos,size=22,color=(40,36,52),center=False,bold=False):
        """plain ink for writing on light paper (no outline or shadow)"""
        im=_rc.text(self.font(size,bold),str(text),color)
        self.screen.blit(im,(int(pos[0]-im.get_width()/2) if center else int(pos[0]),int(pos[1])))
    def fit_text(self,text,pos,max_width,size=22,color=(244,234,206)):
        while size>12 and self.font(size).size(str(text))[0]>max_width:size-=1
        self.text(text,pos,size,color)
    def dim(self,alpha=160):
        if not hasattr(self,'shade'):self.shade=pygame.Surface((W,H),pygame.SRCALPHA)
        self.shade.fill((5,14,18,alpha));self.screen.blit(self.shade,(0,0))
    def backdrop(self,name):
        image=self.assets.get(name,self.assets.get('christmas_hall'))
        if image:self.screen.blit(image,(0,0))
        else:self.screen.fill((15,33,39))
    def snow(self,count=44):
        t=self.now/1000
        for i in range(count):
            x=int((i*103+math.sin(t*.4+i)*16)%W);y=int((i*73+t*(12+i%16))%H)
            pygame.draw.rect(self.screen,(151+i%60,179+i%50,190+i%45),(x,y,2,2))
    def change(self,state,selection=0):
        if state!=getattr(self,'state',None) and getattr(self,'state',None) not in (None,'intro') and hasattr(self,'xfade'):
            self.begin_xfade(380)                  # one short cross-fade for every screen change
        if state!='pause':self.confirm_quit=False
        self.state=state;self.selection=selection;self.fade_ms=200;self.input_until=self.now+170;self.keys_repeat.clear()
    def save(self):
        if self.game:self.records['tetris_best']=max(self.records['tetris_best'],self.game.best)
        self.records['forge']=self.progress
        self.records['muted']=self.audio.muted
        try:
            temp=ROOT/'save_data.json.tmp';temp.write_text(json.dumps(self.records,indent=2));os.replace(temp,ROOT/'save_data.json')
        except OSError:pass
    def toggle_sound(self):
        self.audio.toggle()
        if self.stage:self.stage.muted=self.audio.muted
        self.save()
    def controller_input(self,x,y,buttons,now):
        playing=self.state=='tetris'
        for key in self.edge.feed(x,y,buttons,now,playing):self.action(key)
    def start_tetris(self,mode=None):
        if mode is not None:self.run_mode=mode
        self.active_mode='tetris';self.run_materials=0;self.run_achievements=0;self.run_ings={}
        style=self.progress['equipped'];self.skins.equip(style,self.progress['levels'].get(style,0))
        if self.game is None:
            self.game=self.g['ArcadeGame']();self.game.best=self.records['tetris_best']
            self.stage=self.g['LectureRenderer'](self.link);self.stage.audio=self.audio
        self.game.seed=int(today().strftime('%Y%m%d')) if self.run_mode=='daily' else None
        self.game.restart()
        self.stage.link_label='DAILY CHALLENGE  '+today().strftime('%b %d') if self.run_mode=='daily' else self.link
        self.best_before=self.records['tetris_best']
        self.stage.muted=self.audio.muted
        self.event_queue=[];self.run_cards=[];self.quiz_used=set();self.quiz=None;self.story=None;self.last_interrupt=-10**9
        self.drain_tetris();self.begin_xfade();self.change('tetris')
        self.start_countdown(3000)
        self.queue_story('start')
    def start_forge(self):
        self.active_mode='forge'
        if self.forge is None:self.forge=ForgeGame(self.progress,today().isoformat())
        self.forge.day_key=today().isoformat()
        self.forge.paused=False;self.change('forge')
    def add_ings(self,ings):
        """Tetris events drop forge ingredients"""
        inv=self.progress.setdefault('inv',{})
        for k,n in ings.items():
            inv[k]=inv.get(k,0)+n;self.run_ings[k]=self.run_ings.get(k,0)+n
    def drain_tetris(self):
        events,self.game.events=self.game.events,[]
        self.stage.handle(self.game,events);self.audio.handle(events);self.track_events(events);self.campus(events)
        earned=sum(clear_reward(ev[2]) for ev in events if ev[0]=='clear')
        for ev in events:
            if ev[0]=='clear':
                self.add_ings(clear_ingredients(ev[2]))
                if ev[2]==4 and self.card_rng.random()<.25:self.add_ings({'gold':1})
            elif ev[0]=='circuit':self.add_ings({'copper':1})
            elif ev[0]=='snow_end':self.add_ings({'mint':1})
        if earned:
            self.progress['materials']+=earned;self.run_materials+=earned;self.save()
    def pause(self):
        if self.state=='tetris':self.game.action('pause');self.drain_tetris()
        elif self.state=='forge':self.forge.paused=True
        elif self.state=='versus':self.versus.held.clear()
        else:return
        self.change('pause')
    def resume(self):
        if self.active_mode=='tetris':
            if self.game.paused:self.game.action('pause');self.drain_tetris()
        elif self.active_mode=='forge':self.forge.paused=False
        self.change(self.active_mode)
    def open_help(self):
        self.help_return=self.state
        self.help_page=4 if self.active_mode=='forge' and self.state=='pause' else 2 if self.active_mode=='versus' and self.state=='pause' else 0
        self.change('help')
    def items(self):
        if self.state=='menu':return ['Play Tetris','Daily Challenge','2-Player Versus',"Santa's Forge",'Records',
                                      'How to Play','Theme: '+('Grad' if self.records['theme']=='graduation' else 'Xmas'),
                                      'Sound: '+('Off' if self.audio.muted else 'On'),'Exit']
        if self.state=='pause' and self.confirm_quit:return ['Keep playing','Quit this run']
        if self.state=='pause':return ['Resume','How to Play','Main Menu'] if self.active_mode=='forge' else ['Resume','Restart','How to Play','Main Menu']
        if self.state=='result':return ['Try Again','Main Menu']
        if self.state=='versus_result':return ['Rematch','Main Menu']
        if self.state=='quit':return ['Back','Exit Game']
        return []
    def activate(self):
        self.audio.play('hold')
        if self.state=='menu':
            if self.selection==0:self.start_tetris('normal')
            elif self.selection==1:self.start_daily()
            elif self.selection==2:self.start_versus()
            elif self.selection==3:self.start_forge()
            elif self.selection==4:self.records_page=0;self.change('records')
            elif self.selection==5:self.open_help()
            elif self.selection==6:self.set_theme('christmas' if self.records['theme']=='graduation' else 'graduation')
            elif self.selection==7:self.toggle_sound()
            else:self.change('quit')
        elif self.state=='pause' and self.confirm_quit:
            self.confirm_quit=False
            if self.selection==0:self.selection=3
            else:self.save();self.change('menu')
        elif self.state=='pause':
            if self.active_mode=='forge':
                if self.selection==0:self.resume()
                elif self.selection==1:self.open_help()
                else:self.forge.cancel();self.save();self.change('menu')
                return
            if self.selection==0:self.resume()
            elif self.selection==1:
                self.save()
                if self.active_mode=='tetris':self.start_tetris()
                elif self.active_mode=='versus':self.start_versus()
                else:self.start_forge()
            elif self.selection==2:self.open_help()
            else:self.confirm_quit=True;self.selection=0
        elif self.state=='result':
            if self.selection==0:self.start_tetris() if self.active_mode=='tetris' else self.start_forge()
            else:self.change('menu')
        elif self.state=='versus_result':
            if self.selection==0:self.start_versus()
            else:self.change('menu')
        elif self.state=='quit':
            if self.selection==1:self.running=False
            else:self.change('menu')
    def action(self,key):
        self.idle_ms=0
        if self.state=='attract':
            self.change('menu');self.input_until=self.now+300;return
        if self.now<self.input_until:return
        if self.state=='intro':
            # The story plays in full the first time; after that it can be skipped.
            if key=='C':self.toggle_sound()
            elif self.records.get('intro_seen') and key in ('A','B','confirm','back'):self.end_intro()
            return
        if self.state=='initials':self.initials_action(key);return
        if self.state=='quiz':self.quiz_action(key);return
        if self.state=='story':self.story_action(key);return
        if self.state=='card_view':
            if key in ('left','up'):self.card_view=(self.card_view-1)%len(CE.CARDS);self.audio.play('move')
            elif key in ('right','down'):self.card_view=(self.card_view+1)%len(CE.CARDS);self.audio.play('move')
            elif key in ('B','D','back','A','confirm'):self.change('records');self.records_page=3
            return
        if self.state=='records':
            pages=5
            if key=='left':self.records_page=(self.records_page-1)%pages;self.records_sel=0;self.audio.play('move')
            elif key=='right':self.records_page=(self.records_page+1)%pages;self.records_sel=0;self.audio.play('move')
            elif key in ('up','down') and self.records_page==1:
                self.ach_page+=1 if key=='down' else -1;self.audio.play('move')
            elif key in ('up','down') and self.records_page in (3,4):
                n=len(CE.CARDS) if self.records_page==3 else len(CE.STORY)
                step=1 if key=='down' else -1
                if self.records_page==4:step*=1
                self.records_sel=(self.records_sel+step)%n;self.audio.play('move')
            elif key in ('A','confirm'):
                if self.records_page==3:self.card_view=self.records_sel%len(CE.CARDS);self.change('card_view')
                elif self.records_page==4:
                    i=self.records_sel%len(CE.STORY)
                    if CE.STORY[i][0] in self.ev['story_seen']:self.start_story(i,'records')
                    else:self.audio.play('lock')
                else:self.records_page=(self.records_page+1)%pages;self.audio.play('move')
            elif key in ('B','D','back'):self.change('menu',4)
            return
        if self.state=='versus':self.versus.action(0,key);return
        if self.state=='help':
            if key in ('left','up'):self.help_page=(self.help_page-1)%len(HELP_PAGES);self.audio.play('move')
            elif key in ('right','down','A','confirm'):self.help_page=(self.help_page+1)%len(HELP_PAGES);self.audio.play('move')
            elif key in ('B','D','back'):self.change(self.help_return)
            elif key=='C':self.toggle_sound()
            return
        if self.state in ('menu','pause','result','quit','versus_result'):
            options=self.items()
            if key in ('up','left'):self.selection=(self.selection-1)%len(options);self.audio.play('move')
            elif key in ('down','right'):self.selection=(self.selection+1)%len(options);self.audio.play('move')
            elif key in ('A','confirm'):self.activate()
            elif key=='C':self.toggle_sound()
            elif key in ('B','D','back'):
                if self.state=='pause' and self.confirm_quit:self.confirm_quit=False;self.selection=3
                elif self.state=='pause':self.resume()
                elif self.state in ('result','quit','versus_result'):self.change('menu')
                else:self.change('quit')
            return
        if key in ('D','back'):self.pause();return
        if self.state=='tetris' and self.countdown is not None:return
        if self.state=='tetris':
            mapping={'left':'left','right':'right','down':'down','up':'rotate','A':'rotate','B':'drop','C':'hold'}
            if key in mapping:self.game.action(mapping[key])
        elif self.state=='forge':self.forge_screen.action(key)
    def update(self,dt):
        self.now+=dt
        self.fade_ms=max(0,self.fade_ms-dt)
        if self.state=='intro':
            previous=self.intro_t;self.intro_t+=dt
            scenes=self.intro_scenes()
            if scenes is INTRO_SCENES:
                for hit in (9680,11080,12480):
                    if previous<hit<=self.intro_t:self.audio.play('forge_hit')
                if previous<15000<=self.intro_t:self.audio.play('forge_success')
            elif previous<GRAD_SCENES[0]+650<=self.intro_t:self.audio.play('levelup')
            if self.intro_t>=sum(scenes):self.end_intro()
        elif self.state=='tetris':
            if self.event_queue and not self.game.over and self.countdown is not None and self.countdown['t']==0:
                self.run_event_queue()                     # a story before the first piece
            elif self.countdown is not None:
                self.update_countdown(dt);self.stage.update(self.game,dt)
            else:
                self.game.tick(dt);self.drain_tetris();self.stage.update(self.game,dt)
                if self.game.over:self.finish_run()
                elif self.event_queue:self.run_event_queue()
        elif self.state=='quiz':self.update_quiz(dt)
        elif self.state=='story':self.story['t']+=dt;self.story['lt']+=dt
        elif self.state=='versus':self.versus.update(dt)
        elif self.state=='attract':self.update_attract(dt)
        elif self.state=='menu':
            self.idle_ms+=dt
            if self.idle_ms>60000:self.idle_ms=0;self.start_attract()
        if self.state in ('result','versus_result'):self.result_t+=dt
        elif self.state=='forge':
            self.forge.tick(dt)
            events,self.forge.events=self.forge.events,[]
            for event in events:
                self.forge_screen.on_event(event);k=event[0]
                if k=='impact':self.audio.play('forge_perfect' if event[1]==3 else 'forge_hit' if event[1] else 'lock')
                elif k=='finished':
                    self.audio.play('forge_success' if event[1] else 'forge_fail');self.forge_screen.result_at=self.now
                    if any(v>=3 for v in self.progress['levels'].values()):self.unlock('forge_master')
                    if len(event)>2 and event[2]==3:self.unlock('gold_star')
                    self.save()
                elif k=='equip':self.audio.play('hold');self.save()
                elif k=='hire':
                    self.audio.play('levelup')
                    if all(self.progress['elves'].values()):self.unlock('elves_all')
                    self.save()
                elif k=='order':
                    self.toasts.append({'kind':'ORDER DELIVERED','title':self.forge.orders()['list'][event[1]]['who'],'sub':'reward added','t':0})
                    if self.progress['orders_done']>=5:self.unlock('orders_5')
                elif k=='pump':self.audio.play('hold')
                elif k=='overheat':self.audio.play('lock')
                elif k=='quench':self.audio.play('snow_splat')
                elif k=='wrap':self.audio.play('rotate' if event[1] else 'lock')
                elif k=='station':self.audio.play('pause')
                elif k=='station_done':self.audio.play('combo' if event[2]>=(9 if event[1]=='hammer' else 3) else 'move')
                elif k in ('tab','denied'):self.audio.play('move' if k=='tab' else 'lock')
        proxy=SimpleNamespace(paused=self.state not in ('tetris','forge','intro','versus','attract','quiz','story'),over=self.state=='result')
        self.audio.update(proxy,dt)
    def ui_img(self,name,width):
        src=self.ui.get(name)
        if src is None:return None
        if width==src.get_width():return src
        key=(name,width)
        if key not in self.ui_cache:
            self.ui_cache[key]=pygame.transform.smoothscale(src,(width,round(src.get_height()*width/src.get_width())))
        return self.ui_cache[key]
    def material_line(self,label,pos,size,color,center=False,icon=34):
        """'12 materials' with the frosty ore icon in front of it"""
        img=self.ui_img('material_icon',icon)
        w=self.font(size,True).size(label)[0]+(icon+8 if img else 0)
        x=pos[0]-w//2 if center else pos[0]
        if img:self.screen.blit(img,(x,pos[1]+self.font(size,True).get_height()//2-img.get_height()//2));x+=icon+8
        self.text(label,(x,pos[1]),size,color,bold=True)
    def end_intro(self):
        self.records['intro_seen']=True;self.save();self.change('menu')
    def panel(self,rect,color=(19,40,34)):
        pygame.draw.rect(self.screen,(10,22,19),rect.move(4,5),border_radius=7)
        pygame.draw.rect(self.screen,color,rect,border_radius=7)
        pygame.draw.rect(self.screen,(158,127,74),rect,2,border_radius=7)
    def buttons(self,x,y,width,step=90,height=82):
        self.clicks=[]
        for i,label in enumerate(self.items()):
            r=pygame.Rect(x,y+i*step,width,height)
            if self.state=='menu':
                r=(pygame.Rect(380,250,520,88) if i==0 else pygame.Rect(410,350+(i-1)*68,460,60) if i<5
                   else pygame.Rect(328+(i-5)*158,634,150,52))
            selected=i==self.selection
            visual=r.inflate(12,4) if selected else r
            sprite=self.button_image(visual.w,visual.h,selected)
            if selected:
                # A stationary hit target, brighter artwork and two pointers make focus obvious.
                gold=(255,round(210+20*math.sin(self.now/320)),139)
                cy=r.centery
                pygame.draw.polygon(self.screen,gold,[(r.left-24,cy),(r.left-36,cy-8),(r.left-36,cy+8)])
                pygame.draw.polygon(self.screen,gold,[(r.right+24,cy),(r.right+36,cy-8),(r.right+36,cy+8)])
            if sprite:self.screen.blit(sprite,visual)
            else:self.panel(visual,(48,70,48) if selected else (20,40,34))
            small=self.state=='menu' and i>=5
            self.centered_label(label,r,20 if small else 36 if self.state=='menu' and i==0 else 31 if selected else 29,
                                (255,239,186) if selected else (237,240,226),margin=34 if small else 100)
            self.clicks.append((r,i))
    # ---------------------------------------------------------------- intro (story captions, title reveal)
    def intro_scenes(self):
        return GRAD_SCENES if self.records['theme']=='graduation' else INTRO_SCENES
    def caption(self,lines,local,y=640):
        """a ribbon plate with lines that type out letter by letter"""
        plate=self.ui.get('intro_caption_plate')
        r=pygame.Rect(0,0,940,124);r.center=(640,y)
        if plate:
            pr=plate.get_rect(center=(640,y));self.screen.blit(plate,pr)
            r=pygame.Rect(pr.x,pr.y+int(pr.h*.29),pr.w,int(pr.h*.43))   # the empty green middle of the ribbon
            heights=[self.font(size,True).get_height() for _,size,_ in lines]
            top=r.y+(r.h-sum(heights)-4*(len(lines)-1))//2
            tops=[top+sum(heights[:i])+4*i for i in range(len(lines))]
        else:
            s=pygame.Surface((r.w+80,r.h),pygame.SRCALPHA)
            for side in (0,1):
                x0=0 if side==0 else r.w+80
                d=1 if side==0 else -1
                pygame.draw.polygon(s,(14,44,32,235),[(x0,18),(x0+d*58,18),(x0+d*58,r.h-6),(x0,r.h-6),(x0+d*22,r.h//2+6)])
            pygame.draw.rect(s,(18,54,40,240),(40,4,r.w,r.h-16),border_radius=10)
            pygame.draw.rect(s,(214,176,96,255),(40,4,r.w,r.h-16),3,border_radius=10)
            pygame.draw.rect(s,(214,176,96,120),(48,12,r.w-16,r.h-32),1,border_radius=7)
            for k in range(0,r.w,26):pygame.draw.circle(s,(240,244,250,230),(44+k,6),5)
            self.screen.blit(s,(r.x-40,r.y))
            tops=[r.y+(18 if len(lines)>1 else 38)+i*48 for i in range(len(lines))]
        start=250
        for i,(msg,size,col) in enumerate(lines):
            n=int(max(0,local-start)/42)
            shown=msg[:n]
            if shown:self.text(shown,(640,tops[i]),size,col,center=True,bold=True)
            if n<len(msg) and n>0 and n%4==0 and getattr(self,'_tick',None)!=(i,n):
                self._tick=(i,n);self.audio.play('move')
            start+=len(msg)*42+220
    def render_intro(self):
        scenes=self.intro_scenes()
        offset=0;idx=0
        for i,duration in enumerate(scenes):
            idx=i
            if self.intro_t<offset+duration:break
            offset+=duration
        duration=scenes[idx];local=max(0,self.intro_t-offset);p=min(1,local/duration)
        if scenes is GRAD_SCENES:
            self.render_grad_intro(idx,local,p)
        else:
            name='forge_exterior' if idx==0 else 'forge_room' if idx in (1,2) else 'intro_campus'
            self.backdrop(name)
            if idx==0:
                zoom=1+.045*p;base=self.assets[name];size=(round(W*zoom),round(H*zoom))
                key=(name,size)
                if key!=self.zoom_key:self.zoom_surface=pygame.transform.scale(base,size);self.zoom_key=key
                self.screen.blit(self.zoom_surface,((W-size[0])//2,(H-size[1])//2));self.dim(45);self.snow(48)
                self.caption((('Every Christmas...',42,(255,238,192)),('a little workshop stays awake.',28,(236,234,220))),local)
            elif idx in (1,2):
                swing=None
                if idx==2:
                    for start in (400,1800,3200):
                        if start<=local<start+800:swing=local-start
                self.forge_visual.draw(self.screen,self.now,self.skins,'frost',min(3,1+int(local/1800)) if idx==2 else 1,swing,3)
                lines=(('Santa lights the forge.','There is one more gift to make.') if idx==1 else
                       ('A little care. A little magic.','Blocks for everyone to play.'))
                self.caption(((lines[0],28,(255,229,171)),(lines[1],28,(236,234,220))),local)
            elif 'intro_delivery' in self.assets:
                # Santa's sleigh drops tetromino gifts over campus (art from assets/intro_delivery.png)
                zoom=1.06-.06*p;base=self.assets['intro_delivery'];size=(round(W*zoom),round(H*zoom))
                if ('delivery',size)!=self.zoom_key:self.zoom_surface=pygame.transform.scale(base,size);self.zoom_key=('delivery',size)
                self.screen.blit(self.zoom_surface,((W-size[0])//2,(H-size[1])//2-int(20*(1-p))))
                self.dim(40);self.snow(36)
                self.title_reveal(local)
                if local>1100:
                    self.caption((('Welcome to the home of ECE',42,(255,238,192)),
                                  ('Utah Asia Campus  /  Electrical & Computer Engineering',28,(236,234,220))),local-1100,y=660)
            else:
                self.dim(95);self.snow(50)
                colors=self.g['COLORS'][1:]
                for i in range(7):
                    x=(i*207+p*640)%1480-100;y=170+math.sin(p*3+i)*55
                    tile=self.skins.tile(colors[i],30,'frost',3)
                    for dx,dy in self.g['SHAPES'][i]:self.screen.blit(tile,(round(x+dx*30),round(y+dy*30)))
                self.title_reveal(local)
                if local>1100:
                    self.caption((('Welcome to the home of ECE',42,(255,238,192)),
                                  ('Utah Asia Campus  /  Electrical & Computer Engineering',28,(236,234,220))),local-1100,y=640)
        pygame.draw.rect(self.screen,(5,12,17),(0,0,W,42))
        pygame.draw.rect(self.screen,(5,12,17),(0,H-42,W,42))
        if self.records.get('intro_seen'):
            self.text('A / ENTER  skip',(W-24-self.font(15,True).size('A / ENTER  skip')[0],H-32),15,(190,196,186),bold=True)
        fade=max(0,1-local/450,(local-duration+450)/450)
        if fade>0:self.dim(round(min(1,fade)*255))
    def title_reveal(self,local,center=(640,420),width=1040):
        """the logo drops in, the screen shakes, snow bursts and a glint sweeps across the letters"""
        u=min(1.0,local/650)
        scale=1.35-.35*(1-(1-u)**3) if u<1 else 1.0
        shake=0
        if 650<=local<950:shake=int(math.sin(local*.25)*7*(1-(local-650)/300))
        w=round(width*scale)
        if w not in self.logo_cache:
            raw=self.logo_source;self.logo_cache[w]=pygame.transform.scale(raw,(w,round(raw.get_height()*w/raw.get_width())))
        logo=self.logo_cache[w]
        if u<1:
            logo=logo.copy();logo.set_alpha(int(255*u))
        rect=logo.get_rect(center=(center[0]+shake,center[1]+shake//2))
        self.screen.blit(logo,rect)
        if 900<=local<1900 and w==width:
            k=(local-900)/1000.0
            if not hasattr(self,'logo_white') or self.logo_white.get_size()!=logo.get_size():
                self.logo_white=logo.copy();self.logo_white.fill((255,255,255),special_flags=pygame.BLEND_RGB_ADD)
            band=pygame.Surface(logo.get_size(),pygame.SRCALPHA)
            bx=int(-200+k*(logo.get_width()+400))
            pygame.draw.polygon(band,(255,255,255,150),[(bx,0),(bx+70,0),(bx-60,logo.get_height()),(bx-130,logo.get_height())])
            glint=self.logo_white.copy();glint.blit(band,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
            self.screen.blit(glint,rect)
        if 650<=local<2400:
            k=(local-650)/1750.0
            for i in range(60):
                a=i*2.4;sp=180+(i*37)%260
                x=center[0]+math.cos(a)*sp*k*1.6;y=center[1]+math.sin(a)*sp*k+260*k*k
                c=(240,246,255) if i%3 else (255,226,150)
                pygame.draw.rect(self.screen,c,(int(x),int(y),3,3))
    def render_grad_intro(self,idx,local,p):
        name='graduation_campus' if 'graduation_campus' in self.assets else 'intro_campus'
        self.backdrop(name);self.dim(80);self.draw_confetti()
        if idx==0:
            self.caption((('Four years of lectures...',42,(255,238,192)),('...and one last exam.',28,(236,234,220))),local)
        else:
            self.title_reveal(local,(640,330),980)
            for i in range(16):
                u=min(1.0,local/2600.0);x=140+i*68+math.sin(i*1.9)*20
                y=760-math.sin(u*math.pi)*(380+(i%5)*40)
                self.g['mortarboard'](self.screen,x,y,20,tilt=u*8+i)
            if local>1100:
                self.caption((('Congratulations, Class of %d!'%class_year(),42,(255,238,192)),
                              ('Utah Asia Campus  /  Electrical & Computer Engineering',28,(236,234,220))),local-1100,y=620)
    def render_menu(self):
        grad=self.records['theme']=='graduation'
        self.backdrop(self.theme_backdrop());self.screen.blit(self.menu_shade,(0,0))
        if grad:self.draw_confetti()
        else:self.snow(30)
        self.draw_logo((640,128),960)
        self.text('Congratulations, Class of %d!'%class_year() if grad else 'Welcome to the home of ECE',(640,208),20,(242,211,151),center=True,bold=True)
        self.buttons(400,278,480,90,82)
        # Secondary information stays outside the central action column.
        found=len(self.records['stats']['secrets'])
        plaque=self.ui_img('best_plaque',290)
        score=format(self.records['tetris_best'],',')
        if plaque:
            pr=plaque.get_rect(topleft=(18,598));self.screen.blit(plaque,pr)
            cx=pr.x+pr.w//2;felt=pr.y+int(pr.h*.36)
            self.text('PERSONAL BEST',(cx,felt+2),16,(232,201,138),center=True,bold=True)
            self.text(score,(cx,felt+26),42,(255,231,164),center=True,bold=True)
            self.text('Secrets found  %d / %d'%(found,len(SECRETS)),(cx,pr.y-24),16,(206,222,207),center=True,bold=True)
        else:
            self.text('Secrets found  %d / %d'%(found,len(SECRETS)),(54,748),16,(190,205,190),bold=True)
            self.text('Personal best',(54,632),24,(232,201,138),bold=True)
            self.text('Tetris',(54,676),20,(203,213,205),bold=True)
            self.text(score,(56,708),38,(19,36,29),bold=True)
            self.text(score,(54,705),38,(255,231,164),bold=True)
        self.text("Santa's Forge",(998,632),24,(232,201,138),bold=True)
        self.material_line(str(self.progress['materials'])+' materials',(998,676),25,(255,231,164))
        equipped=next(name for key,name,desc in STYLES if key==self.progress['equipped'])
        self.fit_text(equipped,(998,716),236,20,(203,213,205))
        self.menu_hint()
    def render_help(self):
        self.backdrop(self.theme_backdrop());self.dim(140);self.panel(pygame.Rect(95,65,1090,690))
        title,tips,rows=HELP_PAGES[self.help_page]
        self.text('HOW TO PLAY  /  '+title,(130,90),28,bold=True)
        self.text('%d / %d'%(self.help_page+1,len(HELP_PAGES)),(1130,98),16,(220,184,113),bold=True)
        for i,line in enumerate(tips):self.fit_text(line,(130,150+i*34),1010,19)
        y0=150+len(tips)*34+22
        self.text('CONTROLLER',(130,y0),16,(220,184,113));self.text('ACTION',(440,y0),16,(220,184,113));self.text('KEYBOARD',(905,y0),16,(220,184,113))
        for i,(control,act,key) in enumerate(rows):
            y=y0+36+i*40
            pygame.draw.line(self.screen,(51,75,55),(130,y+32),(1140,y+32))
            self.fit_text(control,(130,y),290,18);self.fit_text(act,(440,y),450,18);self.fit_text(key,(905,y),240,17)
        self.text('M: sound   N: next track   R: restart Tetris   F11: fullscreen',(130,666),15,(175,192,170))
        self.text('LEFT / RIGHT: other page     B / ESC: back',(130,704),17,(218,201,155))
    def ui_button(self,rect,label,action,selected=False,size=26):
        sprite=self.button_image(rect.w,rect.h,selected)
        if sprite:self.screen.blit(sprite,rect)
        else:self.panel(rect)
        self.centered_label(label,rect,size)
        self.clicks.append((rect,action))
    def render_forge(self):
        self.forge_screen.render()
    def render_modal(self):
        if self.state=='result' and 'report_card' in self.ui:return self.render_report_card()
        if self.state=='quit' and 'thanks_card' in self.assets:return self.render_thanks()
        if self.state=='quit':self.backdrop(self.theme_backdrop())
        elif self.active_mode=='versus' and self.versus:self.versus.render()
        elif self.active_mode=='tetris' and self.stage:self.stage.render(self.screen,self.game,self.now)
        elif self.forge:self.render_forge()
        self.clicks=[];self.dim(195)
        r=pygame.Rect(310,118,660,614 if self.state=='pause' else 560)
        self.panel(r)
        title=('QUIT THIS RUN?' if self.state=='pause' and self.confirm_quit else 'PAUSED' if self.state=='pause' else 'LEAVE THE ARCADE?' if self.state=='quit' else 'MATCH OVER'
               if self.state=='versus_result' else 'DAILY CHALLENGE' if self.run_mode=='daily' else 'RUN COMPLETE')
        self.text(title,(640,162),36,(255,232,174),center=True,bold=True)
        pygame.draw.line(self.screen,(130,110,66),(465,222),(815,222),2)
        if self.state=='result':
            points=self.game.score
            self.text('SCORE  '+str(points),(640,250),32,center=True,bold=True)
            detail='Grade '+self.g['grade_for'](points)+'  /  +'+str(self.run_materials)+' materials'
            self.text(detail,(640,299),23,(207,224,211),center=True,bold=True)
            notes=[]
            if self.new_best:notes.append('NEW PERSONAL BEST!')
            if self.result_rank:notes.append("Rank #%d on the Dean's List"%self.result_rank)
            if self.run_mode=='daily' and getattr(self,'daily_new',False):notes.append("Today's best daily score!")
            if self.run_achievements:notes.append('%d achievement%s unlocked'%(self.run_achievements,'s' if self.run_achievements>1 else ''))
            if notes:self.text('   /   '.join(notes[:2]),(640,334),18,(255,214,110),center=True,bold=True)
        elif self.state=='versus_result':
            v=self.versus;msg='DRAW!' if v.winner is None or v.winner<0 else 'PLAYER %d WINS!'%(v.winner+1)
            self.text(msg,(640,250),42,(255,222,150),center=True,bold=True)
            self.text('Series  %d - %d'%tuple(self.vs_wins),(640,310),23,(207,224,211),center=True,bold=True)
        elif self.state=='quit':
            self.text('Your personal bests are saved.',(640,258),21,(207,224,211),center=True)
        elif self.confirm_quit:
            what='match' if self.active_mode=='versus' else 'run'
            self.text('This %s ends and its score is not saved.'%what,(640,240),20,(255,190,170),center=True)
        else:
            self.text('Take a breath. The blocks can wait.',(640,240),20,(207,224,211),center=True)
            cocoa=self.ui_img('pause_cocoa',260)
            if cocoa:self.screen.blit(cocoa,cocoa.get_rect(midbottom=(1120,700+int(4*math.sin(self.now/600)))))
        y=366 if self.state in ('result','quit','versus_result') else 292
        self.buttons(400,y,480,90,82)
        self.text('A / ENTER  Select     B / ESC  Back',(640,r.bottom-47),18,(221,213,190),center=True,bold=True)
        if self.state=='result':self.draw_result_cast()
    def render_report_card(self):
        """game over: the run is written up on a Christmas report card"""
        self.stage.render(self.screen,self.game,self.now);self.clicks=[];self.dim(185)
        u=min(1.0,self.result_t/450.0);card=self.ui_img('report_card',480)
        cr=card.get_rect(midtop=(640,int(28+(1-ease(u))*60)));self.screen.blit(card,cr)
        ink=(40,36,52);red=(170,24,34);cx=cr.centerx
        band=cr.y+int(cr.h*.135)                     # middle of the crimson header band
        title='DAILY CHALLENGE' if self.run_mode=='daily' else 'REPORT CARD'
        self.text(title,(cx,band-14),28,(255,244,222),center=True,bold=True)
        points=self.game.score;grade=self.g['grade_for'](points)
        y=cr.y+int(cr.h*.23)
        self.paper('Student: %s'%(self.records.get('last_name') or '_____'),(cr.x+70,y),18,ink,bold=True)
        self.paper(today().strftime('%b %d, %Y'),(cr.right-60-self.font(16,True).size(today().strftime('%b %d, %Y'))[0],y+2),16,ink,bold=True)
        rows=(('Score',format(points,',')),('Lines',str(self.game.lines)),('Week',str(self.game.level)),
              ('Materials','+%d'%self.run_materials))
        for i,(k,v) in enumerate(rows):
            ry=y+42+i*36
            self.paper(k,(cr.x+70,ry+4),19,ink,bold=True)
            if k=='Materials':
                img=self.ui_img('material_icon',26)
                vx=cr.x+300-self.font(28,True).size(v)[0]
                if img:self.screen.blit(img,(vx-32,ry+2))
                self.paper(v,(vx,ry),28,ink,bold=True)
            else:self.paper(v,(cr.x+300-self.font(28,True).size(v)[0],ry),28,ink,bold=True)
        # the grade, circled in red pen
        gx,gy=cr.right-104,y+100
        pygame.draw.circle(self.screen,red,(gx,gy),48,4);pygame.draw.circle(self.screen,red,(gx+2,gy-1),44,2)
        self.paper(grade,(gx,gy-28),56 if len(grade)==1 else 42,red,center=True,bold=True)
        notes=[]
        if self.new_best:notes.append('NEW PERSONAL BEST!')
        if self.result_rank:notes.append("Rank #%d on the Dean's List"%self.result_rank)
        if self.run_mode=='daily' and getattr(self,'daily_new',False):notes.append("Today's best daily score!")
        if self.run_achievements:notes.append('%d achievement%s unlocked'%(self.run_achievements,'s' if self.run_achievements>1 else ''))
        if self.run_ings and len(notes)<2:
            notes.append('Forge: '+', '.join('+%d %s'%(n,ING_NAME[k].lower()) for k,n in self.run_ings.items()))
        if not notes:notes.append({'A+':'Outstanding work!','A':'Excellent work.','B':'Good progress.',
                                   'C':'Study harder.','D':'See me after class.'}.get(grade,'See you again next semester.'))
        for i,n in enumerate(notes[:2]):
            self.paper(n,(cx,y+184+i*23),17,red,center=True,bold=True)
        by=cr.y+int(cr.h*.655)
        self.buttons(cx-165,by,270,68,56)
        self.text('A / ENTER  Select     B / ESC  Back',(cx,cr.bottom+10),16,(228,224,207),center=True,bold=True)
        self.draw_result_cast()
        self.draw_gift_cards()
    def draw_gift_cards(self):
        """Secret Santa cards from this run, unwrapped one after another next to the report card"""
        cards=self.run_cards[:4]
        if not cards:return
        t=self.result_t
        self.text('SECRET SANTA',(1110,26),18,(255,222,150),center=True,bold=True)
        for i,(key,dup) in enumerate(cards):
            start=700+i*700;u=(t-start)/450.0
            if u<0:continue
            if i==0 and getattr(self,'_gift_sound',None)!=id(self.run_cards):
                self._gift_sound=id(self.run_cards);self.audio.play('santa')
            cx,cy=1040+(i%2)*140,170+(i//2)*230
            sq=math.cos(min(1.0,u)*math.pi)
            rect=self.draw_card(key,(cx,cy),190,front=sq<0,squash=max(.03,abs(sq)))
            if u>1:
                rare=CE.CARD_BY_KEY[key][4]=='rare'
                label='+3 materials' if dup else ('RARE!' if rare else 'NEW!')
                self.text(label,(cx,rect.bottom+4),15,(255,214,110) if rare and not dup else (226,232,222),center=True,bold=True)
        if len(self.run_cards)>4:self.text('+%d more in Records'%(len(self.run_cards)-4),(1110,H-40),15,(226,232,222),center=True,bold=True)
    def render_thanks(self):
        """leaving: the fireplace room with stockings, and a thank-you on the calm left side"""
        self.backdrop('thanks_card');self.snow(20);self.clicks=[]
        shade=pygame.Surface((560,H),pygame.SRCALPHA)
        for x in range(560):pygame.draw.line(shade,(4,14,10,int(170*(1-max(0,x-380)/180))),(x,0),(x,H))
        self.screen.blit(shade,(0,0))
        self.text('THANKS FOR PLAYING!',(280,110),42,(255,232,174),center=True,bold=True)
        self.text('Your scores and progress are saved.',(280,176),18,(207,224,211),center=True,bold=True)
        gold,white=(232,201,138),(226,232,222)
        credits=(('Professors:',gold),('Dr. Benoit, Dr. Bellows, Dr. Bhutta,',white),('Dr. Fatemeh and Dr. Habtamu',white),
                 ('Students:',gold),('Deokho and Junho',white),(None,None),
                 ('University of Utah Asia Campus',(196,210,200)),('Electrical & Computer Engineering',(196,210,200)))
        y=214
        for line,col in credits:
            if line is None:y+=10;continue
            self.text(line,(280,y),17,col,center=True,bold=True);y+=(25 if col==gold else 28)
        self.text('Leave the arcade?',(280,y+16),28,(255,244,214),center=True,bold=True)
        self.buttons(100,y+66,360,86,72)
        self.text('A / ENTER  Select     B / ESC  Back',(280,H-70),16,(221,213,190),center=True,bold=True)
    # ================================================================ smooth starts: cross-fade and countdown
    def begin_xfade(self,ms=600):
        """keep the last frame and fade it out over the next screen"""
        if self.xfade is not None and self.xfade['t']<60:ms=max(ms,self.xfade['dur'])
        self.xfade={'surf':self.screen.copy(),'t':0,'last':self.now,'dur':ms}
    def start_countdown(self,ms):
        self.countdown={'ms':ms,'total':ms,'t':0,'label':None}
    def countdown_label(self):
        c=self.countdown;left=c['ms']
        if left<=450:return 'GO!',450,left
        if c['total']>=2500:
            span=(c['total']-450)/3.0;n=int((left-450)//span)+1
            return str(min(3,n)),span,(left-450)-(n-1)*span
        return 'READY?',c['total']-450,left-450
    def update_countdown(self,dt):
        c=self.countdown;c['t']+=dt;c['ms']-=dt
        if c['ms']<=0:self.countdown=None;return
        label=self.countdown_label()[0]
        if label!=c['label']:
            c['label']=label;self.audio.play('levelup' if label=='GO!' else 'move')
    def draw_countdown(self):
        c=self.countdown;g=self.g
        cx,cy=g['OX']+g['BW']//2,g['OY']+g['BH']//2-40
        shade=pygame.Surface((g['BW'],g['BH']),pygame.SRCALPHA);shade.fill((0,0,0,100));self.screen.blit(shade,(g['OX'],g['OY']))
        if c['total']>=2500 and self.game.pieces==0:heading='Week %d  /  class starts in'%self.game.level
        else:heading='Back to class!'
        self.text(heading,(cx,cy-110),18,(230,236,224),center=True,bold=True)
        label,span,left=self.countdown_label()
        u=1-max(0.0,left)/max(1.0,span)
        im,_=self.ink(label,42 if label=='READY?' else 56,(255,244,214),True)
        k=(1.35 if label=='READY?' else 1.6)-(.35 if label=='READY?' else .6)*ease(min(1.0,u*2.2))
        im=pygame.transform.scale(im,(max(1,int(im.get_width()*k)),max(1,int(im.get_height()*k))))
        self.screen.blit(im,im.get_rect(center=(cx,cy)))
    # ================================================================ campus events: quiz, story, cards
    def campus(self,events):
        """react to game events: queue quizzes/story scenes, drop Secret Santa cards"""
        if self.game is None or getattr(self.game,'is_demo',False):return
        ev=self.ev
        for e in events:
            k=e[0]
            if k=='levelup':
                week=e[1]
                if week==3:self.queue_story('week3')
                if week==5:self.queue_story('week5')
                if week in CE.QUIZ_WEEKS and ('quiz',) not in self.event_queue:
                    self.event_queue.append(('quiz',))   # waits its turn (see run_event_queue)
            elif k=='exam_pass' and e[1]=='MIDTERM':self.queue_story('midterm')
            elif k=='clear' and e[2]==4:self.maybe_card(.35)
            elif k=='circuit':
                ev['circuits']+=1;self.unlock('circuit_1');self.maybe_card(.25);self.audio.play('combo')
            elif k=='part':self.audio.play('hold')
            elif k=='snow_day':self.audio.play('santa')
            elif k=='snow_end':
                ev['snow_days']+=1;self.unlock('snow_day');self.give_card()
    def queue_story(self,trigger):
        i=CE.STORY_TRIGGER.get(trigger)
        if i is None or CE.STORY[i][0] in self.ev['story_seen']:return
        if CE.art(CE.STORY[i][2][:-4]) is None:return
        self.event_queue.append(('story',i))
    def run_event_queue(self):
        if not self.event_queue or self.game.over:return
        if getattr(self.game,'exam',None) or self.game.play_ms-self.last_interrupt<CE.EVENT_GAP:
            return                                   # at most one quiz or story every EVENT_GAP ms of play
        item=self.event_queue.pop(0)
        self.last_interrupt=self.game.play_ms
        if item[0]=='story':self.start_story(item[1],'tetris')
        else:self.start_quiz()
    # ---------------------------------------------------------------- Secret Santa cards
    def maybe_card(self,chance):
        if self.card_rng.random()<chance:self.give_card()
    def give_card(self):
        owned=self.ev['cards'];key=CE.pick_card(self.card_rng,owned)
        owned[key]=owned.get(key,0)+1;dup=owned[key]>1
        if dup:self.progress['materials']+=3;self.run_materials+=3
        self.run_cards.append((key,dup))
        self.toasts.append({'kind':'SECRET SANTA','title':'A gift for you!','sub':'see it on your report card','t':0})
        if all(c[0] in owned for c in CE.CARDS):self.unlock('cards_all')
        self.save()
    def card_surface(self,key,width,front=True):
        """a finished card (art plus the printed name, HP, moves and flavour text), cached"""
        k=(key,width,front)
        if k in self.card_cache:return self.card_cache[k]
        base=CE.art('card_back' if not front else 'card_'+key)
        if base is None:
            surf=pygame.Surface((width,round(width*1.37)),pygame.SRCALPHA);surf.fill((120,30,40))
        else:
            surf=base.copy() if front else base.copy()
            if front:self.print_card(surf,key)
            if width!=surf.get_width():
                surf=pygame.transform.smoothscale(surf,(width,round(surf.get_height()*width/surf.get_width())))
        self.card_cache[k]=surf
        return surf
    def print_card(self,surf,key):
        _,name,kind,hp,rarity,m1,m2,flavour=CE.CARD_BY_KEY[key]
        W_,H_=surf.get_size();ink=(48,36,30)
        def box(region):
            x0,y0,x1,y1=CE.REGIONS[region];return pygame.Rect(int(x0*W_),int(y0*H_),int((x1-x0)*W_),int((y1-y0)*H_))
        def put(text,size,color,rect,align='left',dy=0,bold=True):
            f=self.font(size,bold)
            while f.size(text)[0]>rect.w and size>11:size-=1;f=self.font(size,bold)
            im=f.render(text,True,color)
            x=rect.x if align=='left' else rect.right-im.get_width() if align=='right' else rect.centerx-im.get_width()//2
            surf.blit(im,(x,rect.y+dy))
            return im
        r=box('name');im=self.font(28,True).render(name,True,ink)
        if im.get_width()>r.w-8:im=self.font(22,True).render(name,True,ink)
        surf.blit(im,(r.x+10,r.centery-im.get_height()//2))
        r=box('badge')
        put('HP',11,(150,40,40),r,'center',-2)
        n=self.font(22,True).render(str(hp),True,(150,40,40));surf.blit(n,n.get_rect(center=(r.centerx,r.centery+6)))
        for region,(move,dmg,desc) in (('move1',m1),('move2',m2)):
            r=box(region).inflate(-16,0)
            put(move,19,ink,r,'left',0)
            d=self.font(28,True).render(dmg,True,(150,40,40));surf.blit(d,(r.right-d.get_width(),r.y-2))
            put(desc,14,(92,74,60),pygame.Rect(r.x,r.y,r.w-60,r.h),'left',22,bold=False)
        r=box('flavour').inflate(-16,0)
        put(flavour,14,(112,90,70),r,'center',4,bold=False)
        r=box('footer')
        no=[c[0] for c in CE.CARDS].index(key)+1
        put('%s type  /  UAC ECE %d  /  No. %d of %d'%(kind,today().year,no,len(CE.CARDS)),12,(70,56,44),
            r.inflate(-110,0) if rarity=='rare' else r,'center',0)
        if rarity=='rare':
            for i in range(3):
                cx,cy=r.right-12-i*16,r.centery+1
                pts=[(cx+math.cos(a*math.pi/5-math.pi/2)*(7 if a%2==0 else 3),cy+math.sin(a*math.pi/5-math.pi/2)*(7 if a%2==0 else 3)) for a in range(10)]
                pygame.draw.polygon(surf,(230,170,40),pts)
    def draw_card(self,key,center,height,front=True,shine=0.0,squash=1.0):
        width=round(height/1.366)
        card=self.card_surface(key,width,front)
        if front and CE.CARD_BY_KEY[key][4]=='rare':
            card=card.copy();band=pygame.Surface(card.get_size(),pygame.SRCALPHA)
            off=int((self.now/6)%(card.get_width()*2))-card.get_width()
            cols=((60,10,40),(10,50,60),(50,50,10),(40,10,60))
            for i,c in enumerate(cols):
                x=off+i*40
                pygame.draw.polygon(band,c,[(x,0),(x+40,0),(x+40-card.get_height()//2,card.get_height()),(x-card.get_height()//2,card.get_height())])
            card.blit(band,(0,0),special_flags=pygame.BLEND_RGB_ADD)
        if squash!=1.0:
            card=pygame.transform.smoothscale(card,(max(2,int(card.get_width()*abs(squash))),card.get_height()))
        rect=card.get_rect(center=center)
        shadow=_rc.box((rect.w,rect.h),(0,0,0,90))
        self.screen.blit(shadow,rect.move(6,8));self.screen.blit(card,rect)
        return rect
    # ---------------------------------------------------------------- pop quiz
    def start_quiz(self):
        game=self.game;rng=game.event_rng or random.Random()
        seen=set(self.ev['quiz']['seen'])
        pool=[q for q in CE.QUESTIONS if q[1] not in self.quiz_used]
        fresh=[q for q in pool if q[1] not in seen] if self.run_mode!='daily' else pool
        q=rng.choice(fresh or pool or CE.QUESTIONS)
        prof,question,answers,why=q
        opts=list(range(4));rng.shuffle(opts)
        self.quiz_used.add(question)
        self.quiz={'prof':prof,'q':question,'opts':[answers[i] for i in opts],'answer':opts.index(0),'why':why,
                   'sel':0,'t':0,'limit':20000,'result':None,'rt':0,'points':0}
        self.audio.play('pause');self.change('quiz')
    def quiz_answer(self,i):
        qz=self.quiz
        if qz is None or qz['result'] is not None:return
        qz['sel']=i if i is not None else qz['sel']
        right=i==qz['answer'];stats=self.ev['quiz'];game=self.game
        stats['total']+=1
        if qz['q'] not in stats['seen']:stats['seen'].append(qz['q'])
        if right:
            stats['right']+=1;qz['points']=250*game.level;self.add_ings({'gold':1})
            game.score+=qz['points'];game.best=max(game.best,game.score)
            self.audio.play('combo')
            if stats['right']>=5:self.unlock('quiz_5')
            self.maybe_card(.25)
        else:
            game.pending_garbage=getattr(game,'pending_garbage',0)+1
            self.audio.play('lock')
        qz['result']='right' if right else ('late' if i is None else 'wrong');qz['rt']=0
        self.save()
    def end_quiz(self):
        qz=self.quiz;self.quiz=None
        right=qz['result']=='right'
        self.stage.prof_say(qz['prof'],(CE.QUIZ_RIGHT if right else CE.QUIZ_WRONG)[qz['prof']],2600)
        if right:self.stage.group('clap',1200)
        else:self.stage.cbub('junho','Called it.',1400)
        self.begin_xfade();self.change('tetris');self.input_until=self.now+350;self.start_countdown(1600)
    def update_quiz(self,dt):
        qz=self.quiz;qz['t']+=dt
        if qz['result'] is None:
            if qz['t']>=qz['limit']:self.quiz_answer(None)
        else:
            qz['rt']+=dt
            if qz['rt']>3200:self.end_quiz()
    def quiz_action(self,key):
        qz=self.quiz
        if qz['result'] is not None:
            if key in ('A','B','confirm') and qz['rt']>600:self.end_quiz()
            return
        if key in ('up','left'):qz['sel']=(qz['sel']-1)%4;self.audio.play('move')
        elif key in ('down','right'):qz['sel']=(qz['sel']+1)%4;self.audio.play('move')
        elif key in ('A','B','confirm'):self.quiz_answer(qz['sel'])
    def chalk(self,text,pos,size,color=(238,240,228),center=False):
        f=self.font(size,True);im=_rc.text(f,text,color)
        im.set_alpha(235)                       # same alpha every time, so the shared copy stays correct
        x=pos[0]-im.get_width()//2 if center else pos[0]
        self.screen.blit(im,(x,pos[1]))
        return im.get_width()
    def wrap(self,text,size,width):
        words=text.split();lines=[];cur=''
        for w in words:
            test=(cur+' '+w).strip()
            if self.font(size,True).size(test)[0]<=width:cur=test
            else:lines.append(cur);cur=w
        if cur:lines.append(cur)
        return lines
    def render_quiz(self):
        qz=self.quiz
        self.stage.render(self.screen,self.game,self.now);self.dim(175)
        wob=int(math.sin(self.now/160)*3)
        self.text('POP QUIZ!',(640,22+wob),56,(255,214,110),center=True,bold=True)
        board=CE.art_scaled('quiz_board',900)
        br=pygame.Rect(0,0,900,530) if board is None else board.get_rect()
        br.midtop=(690,110)
        if board is not None:self.screen.blit(board,br)
        else:pygame.draw.rect(self.screen,(22,58,42),br,border_radius=10)
        slate=pygame.Rect(br.x+int(br.w*.115),br.y+int(br.h*.1),int(br.w*.80),int(br.h*.72))
        name=dict(self.g['PROF_CAST']).get(qz['prof'],qz['prof']).title()
        self.chalk('%s asks:'%name,(slate.x+40,slate.y+4),18,(255,226,150))
        y=slate.y+34
        for line in self.wrap(qz['q'],28,slate.w-20)[:3]:
            self.chalk(line,(slate.x+8,y),28);y+=34
        y+=10
        for i,opt in enumerate(qz['opts']):
            row=pygame.Rect(slate.x+4,y+i*48,slate.w-8,42)
            sel=i==qz['sel'];res=qz['result']
            if res is not None and i==qz['answer']:
                pygame.draw.rect(self.screen,(120,210,140),row,3,border_radius=8)
            elif res is not None and sel and i!=qz['answer']:
                pygame.draw.rect(self.screen,(230,110,100),row,3,border_radius=8)
            elif sel and res is None:
                pulse=200+int(55*math.sin(self.now/150))
                pygame.draw.rect(self.screen,(pulse,pulse,240),row,3,border_radius=8)
            self.chalk(str(i+1),(row.x+14,row.y+7),28,(255,226,150))
            self.chalk(opt,(row.x+56,row.y+7),28)
        # timer chalk line
        left=max(0.0,1-qz['t']/qz['limit']) if qz['result'] is None else 0
        bar=pygame.Rect(slate.x+8,slate.bottom-8,int((slate.w-16)*left),5)
        pygame.draw.rect(self.screen,(240,240,228) if left>.25 else (240,140,120),bar,border_radius=3)
        if qz['result'] is not None:
            right=qz['result']=='right'
            u=min(1.0,qz['rt']/220.0);size=int(300-130*ease(u))
            stamp=CE.art_scaled('stamp_right' if right else 'stamp_wrong',size)
            if stamp is not None:self.screen.blit(stamp,stamp.get_rect(center=(slate.right-100,slate.bottom-105)))
            if right and qz['rt']>350:
                star=CE.art_scaled('stamp_star',90)
                if star is not None:self.screen.blit(star,star.get_rect(center=(slate.right-30,slate.y+40)))
            msg=('+%d points!'%qz['points']) if right else ("Time's up!  +1 row" if qz['result']=='late' else 'See me after class.  +1 row')
            self.text(msg,(br.centerx,br.bottom+6),28,(150,230,160) if right else (255,150,140),center=True,bold=True)
            self.text(qz['why'],(br.centerx,br.bottom+50),18,(230,226,206),center=True,bold=True)
        else:
            self.text('UP / DOWN  choose     A / ENTER  answer     1-4  quick answer',(br.centerx,br.bottom+12),17,(221,213,190),center=True,bold=True)
        sheets=getattr(self.stage,'sheets',None) or {}
        sh=sheets.get('prof_'+qz['prof'])
        if sh is not None and getattr(sh,'ok',False):
            anim='cheer' if qz['result']=='right' else 'facepalm' if qz['result'] else 'talk'
            sh.draw(self.screen,sh.frame_of(anim,self.now,True),130,780,1.35)
    # ---------------------------------------------------------------- story scenes
    def start_story(self,i,back):
        sid=CE.STORY[i][0]
        if sid not in self.ev['story_seen']:self.ev['story_seen'].append(sid)
        if len(self.ev['story_seen'])>=len(CE.STORY):self.unlock('story_all')
        self.story={'i':i,'line':0,'t':0,'lt':0,'back':back};self.save()
        self.change('story')
    def story_line_done(self):
        s=self.story;who,line=CE.STORY[s['i']][5][s['line']]
        return s['lt']>=len(line)*32+150
    def story_action(self,key):
        s=self.story
        if key in ('B','back','D'):self.end_story();return
        if key in ('A','confirm','right','down'):
            if not self.story_line_done():s['lt']=10**6;return
            s['line']+=1;s['lt']=0;self.audio.play('move')
            if s['line']>=len(CE.STORY[s['i']][5]):self.end_story()
    def end_story(self):
        back=self.story['back'];self.story=None
        if back=='tetris':
            first=self.countdown is not None and self.countdown['t']==0
            self.begin_xfade();self.change('tetris');self.input_until=self.now+350
            self.start_countdown(3000 if first else 1600)
        else:self.change('records',0)
    def render_story(self):
        s=self.story;sid,_,img,week,title,lines=CE.STORY[s['i']]
        pic=CE.art(img[:-4])
        if pic is not None:
            z=1.0+.05*min(1.0,s['t']/14000.0);size=(round(W*z),round(H*z))
            key=('story',s['i'],size)
            if getattr(self,'story_key',None)!=key:self.story_surf=pygame.transform.smoothscale(pic,size);self.story_key=key
            self.screen.blit(self.story_surf,((W-size[0])//2,(H-size[1])//2))
        else:self.screen.fill((10,20,18))
        top=pygame.Surface((W,92),pygame.SRCALPHA)
        for y in range(92):pygame.draw.line(top,(4,10,12,int(210*(1-y/92))),(0,y),(W,y))
        self.screen.blit(top,(0,0))
        self.text(week,(40,16),28,(255,214,110),bold=True)
        self.text(title,(40+self.font(28,True).size(week)[0]+24,22),22,(244,234,206),bold=True)
        who,line=lines[min(s['line'],len(lines)-1)]
        plate=self.ui.get('intro_caption_plate')
        if plate:
            pr=plate.get_rect(center=(640,724));self.screen.blit(plate,pr)
            inner=pygame.Rect(pr.x+int(pr.w*.1),pr.y+int(pr.h*.29),int(pr.w*.8),int(pr.h*.43))
        else:
            inner=pygame.Rect(140,660,1000,100);pygame.draw.rect(self.screen,(18,54,40),inner.inflate(30,20),border_radius=10)
        tag_col=(70,130,220) if who=='Deokho' else (90,90,100)
        tag=self.font(18,True).render(who,True,(255,255,255))
        tr=pygame.Rect(inner.x,inner.y-tag.get_height()-22,tag.get_width()+24,tag.get_height()+8)
        pygame.draw.rect(self.screen,tag_col,tr,border_radius=8);pygame.draw.rect(self.screen,(240,220,160),tr,2,border_radius=8)
        self.screen.blit(tag,(tr.x+12,tr.y+4))
        n=int(s['lt']/32);shown=line[:n]
        size=28 if self.font(28,True).size(line)[0]<=inner.w else 22
        rows=self.wrap(shown,size,inner.w) if shown else []
        for j,row in enumerate(rows[:2]):
            self.text(row,(inner.centerx,inner.y+(4 if len(self.wrap(line,size,inner.w))>1 else 18)+j*32),size,(255,244,222),center=True,bold=True)
        self.text('%d / %d     A: next     B: skip'%(s['line']+1,len(lines)),(W-24-self.font(15,True).size('%d / %d     A: next     B: skip'%(s['line']+1,len(lines)))[0],H-28),15,(230,226,206),bold=True)
    # ---------------------------------------------------------------- records: cards + story pages
    def records_cards(self):
        owned=self.ev['cards']
        self.text('Collected  %d / %d      (gifts drop from Tetrises, quizzes, circuits and snow days)'%(sum(1 for c in CE.CARDS if c[0] in owned),len(CE.CARDS)),
                  (640,152),18,(179,218,205),center=True,bold=True)
        for i,c in enumerate(CE.CARDS):
            key=c[0];cx=200+i*147;cy=330
            have=key in owned
            rect=self.draw_card(key,(cx,cy),190,front=have)
            if not have:
                self.text('?',(cx,cy-26),56,(255,226,150),center=True,bold=True)
            elif owned[key]>1:
                self.text('x%d'%owned[key],(rect.right-30,rect.bottom-26),16,(255,244,214),bold=True)
            if i==self.records_sel%len(CE.CARDS):
                pygame.draw.rect(self.screen,(255,214,110),rect.inflate(10,10),4,border_radius=12)
        sel=CE.CARDS[self.records_sel%len(CE.CARDS)]
        if sel[0] in owned:
            self.text(sel[1],(640,460),42,(255,236,190),center=True,bold=True)
            self.text('%s type   /   HP %d   /   %s'%(sel[2],sel[3],'RARE' if sel[4]=='rare' else 'common'),(640,520),20,(206,222,207),center=True,bold=True)
            self.text('"%s"'%sel[7],(640,560),18,(220,200,160),center=True)
        else:
            self.text('Not found yet',(640,470),28,(150,160,150),center=True,bold=True)
        self.text('UP / DOWN: choose a card      A: look at it',(640,640),17,(218,201,155),center=True,bold=True)
    def records_story(self):
        seen=self.ev['story_seen']
        need={'start':'Play your first game','week3':'Reach week 3','week5':'Reach week 5','midterm':'Pass the midterm (week 10)'}
        for i,(sid,trig,img,week,title,lines) in enumerate(CE.STORY):
            x=200+(i%2)*480;y=160+(i//2)*262
            r=pygame.Rect(x,y,400,228)
            pic=CE.art_scaled(img[:-4],400)
            if pic is not None:self.screen.blit(pic.subsurface(pygame.Rect(0,max(0,(pic.get_height()-228)//2),400,min(228,pic.get_height()))),r)
            if sid not in seen:
                shade=pygame.Surface(r.size,pygame.SRCALPHA);shade.fill((6,12,10,215));self.screen.blit(shade,r)
                self.text('LOCKED',(r.centerx,r.centery-30),28,(150,160,150),center=True,bold=True)
                self.text(need[trig],(r.centerx,r.centery+10),18,(200,190,160),center=True,bold=True)
            band=pygame.Surface((r.w,34),pygame.SRCALPHA);band.fill((4,10,12,200));self.screen.blit(band,(r.x,r.bottom-34))
            self.text('%s  %s'%(week,title),(r.x+12,r.bottom-28),17,(255,236,190),bold=True)
            col=(255,214,110) if i==self.records_sel%len(CE.STORY) else (120,96,60)
            pygame.draw.rect(self.screen,col,r.inflate(8,8),4 if col[0]==255 else 2,border_radius=8)
        self.text('UP / DOWN: choose      A: watch again',(640,694),17,(218,201,155),center=True,bold=True)
    def render_card_view(self):
        self.backdrop(self.theme_backdrop());self.dim(170)
        key=CE.CARDS[self.card_view][0];have=key in self.ev['cards']
        self.draw_card(key,(640,400),660,front=have)
        if not have:self.text('Not found yet',(640,390),42,(255,226,150),center=True,bold=True)
        self.text('<',(250,380),56,(255,214,110),center=True,bold=True);self.text('>',(1030,380),56,(255,214,110),center=True,bold=True)
        self.text('%d / %d      LEFT / RIGHT: next card      B: back'%(self.card_view+1,len(CE.CARDS)),(640,H-34),16,(221,213,190),center=True,bold=True)
    # ================================================================ extras: records, secrets, achievements
    def on_secret(self,name):
        st=self.records['stats']
        if self.state!='tetris' or name in st['secrets']:return
        st['secrets'].append(name)
        label=dict(SECRETS)[name]
        self.toasts.append({'kind':'SECRET FOUND','title':label,'sub':'%d / %d secrets'%(len(st['secrets']),len(SECRETS)),'t':0})
        if len(st['secrets'])>=3:self.unlock('secrets_3')
        if len(st['secrets'])>=len(SECRETS):self.unlock('secrets_all')
        self.save()
    def unlock(self,aid):
        if aid in self.records['achievements'] or aid not in ACH_BY_ID:return
        _,title,desc,reward=ACH_BY_ID[aid]
        self.records['achievements'].append(aid)
        self.progress['materials']+=reward;self.run_achievements+=1
        self.toasts.append({'kind':'ACHIEVEMENT UNLOCKED','title':title,'sub':'+%d materials'%reward,'t':0})
        self.audio.play('levelup');self.save()
    def track_events(self,events):
        st=self.records['stats'];cast=self.g['PROF_CAST']
        for ev in events:
            k=ev[0]
            if k=='lock' and self.stage:
                who=cast[self.stage.order[4]][0];st['throws'][who]=st['throws'].get(who,0)+1
            elif k=='clear':
                st['lines']+=ev[2];self.unlock('first_clear')
                if ev[2]==4:st['tetrises']+=1;self.unlock('first_tetris')
                st['best_combo']=max(st['best_combo'],ev[5]+1)
                if ev[5]>=3:self.unlock('combo_4')
                if st['lines']>=100:self.unlock('lines_100')
                if st['lines']>=1000:self.unlock('lines_1000')
            elif k=='power':
                st['powers']+=1
                if st['powers']>=5:self.unlock('power_5')
            elif k=='exam_pass':
                st['exams']+=1;self.unlock('midterm' if ev[1]=='MIDTERM' else 'final')
        s=self.game.score
        for limit,aid in ((2500,'score_2500'),(10000,'score_10000'),(30000,'score_30000')):
            if s>=limit:self.unlock(aid)
    def finish_run(self):
        st=self.records['stats'];game=self.game
        st['games']+=1;st['pieces']+=game.pieces;st['play_ms']+=game.play_ms
        if st['games']>=25:self.unlock('games_25')
        grade=self.g['grade_for'](game.score)
        if grade in ('A','A+'):self.unlock('grade_a')
        self.new_best=game.score>self.best_before and game.score>0
        self.result_rank=None;self.result_t=0;self.result_grade=grade
        if self.run_mode=='daily':
            st['daily']+=1;self.unlock('daily')
            d=self.records['daily'];key=today().isoformat()
            if d.get('date')!=key:d.update(date=key,best=0,name='')
            self.daily_new=game.score>d['best']
            if self.daily_new:d['best']=game.score
        self.save()
        nxt='result'
        if qualifies(self.records['leaderboard'],game.score):
            self.initials={'letters':list((self.records.get('last_name','UAC')+'AAA')[:3]),'pos':0}
            nxt='initials'
        self.change(nxt)
    def type_initial(self,ch):
        it=self.initials;it['letters'][it['pos']]=ch.upper()
        if it['pos']<2:it['pos']+=1
        self.audio.play('move')
    def commit_initials(self):
        name=''.join(self.initials['letters']).strip() or '???'
        game=self.game
        entry={'name':name,'score':game.score,'lines':game.lines,'grade':self.g['grade_for'](game.score),'mode':self.run_mode}
        self.result_rank=insert_score(self.records['leaderboard'],entry)
        self.records['last_name']=name
        if self.run_mode=='daily' and getattr(self,'daily_new',False):self.records['daily']['name']=name
        self.save();self.audio.play('levelup');self.change('result')
    def initials_action(self,key):
        it=self.initials;chars=INITIAL_CHARS;c=it['letters'][it['pos']]
        i=chars.index(c) if c in chars else 0
        if key=='up':it['letters'][it['pos']]=chars[(i+1)%len(chars)];self.audio.play('move')
        elif key=='down':it['letters'][it['pos']]=chars[(i-1)%len(chars)];self.audio.play('move')
        elif key=='left':it['pos']=max(0,it['pos']-1)
        elif key=='right':it['pos']=min(2,it['pos']+1)
        elif key in ('A','confirm'):
            if it['pos']<2:it['pos']+=1;self.audio.play('move')
            else:self.commit_initials()
        elif key in ('B','back'):
            if it['pos']>0:it['pos']-=1
        elif key=='D':self.commit_initials()
    def render_initials(self):
        self.stage.render(self.screen,self.game,self.now);self.dim(200)
        r=pygame.Rect(300,130,680,560);self.panel(r)
        self.text('NEW HIGH SCORE!',(640,170),42,(255,222,150),center=True,bold=True)
        board=self.records['leaderboard'];rank=1+sum(1 for e in board if e['score']>=self.game.score)
        self.text('Rank #%d on the Dean\'s List  /  %s points'%(rank,format(self.game.score,',')),(640,240),22,(206,222,207),center=True,bold=True)
        self.text('Enter your initials',(640,300),28,center=True,bold=True)
        it=self.initials
        for i,ch in enumerate(it['letters']):
            box=pygame.Rect(470+i*120,360,100,120);sel=i==it['pos']
            pygame.draw.rect(self.screen,(8,24,20),box,border_radius=10)
            pygame.draw.rect(self.screen,(255,214,110) if sel else (120,110,80),box,4 if sel else 2,border_radius=10)
            self.text(ch if ch!=' ' else '_',(box.centerx,box.y+24),56,(255,244,214) if sel else (210,214,200),center=True,bold=True)
            if sel and int(self.now/300)%2==0:
                gold=(255,214,110)
                pygame.draw.polygon(self.screen,gold,[(box.centerx,box.y-26),(box.centerx-12,box.y-12),(box.centerx+12,box.y-12)])
                pygame.draw.polygon(self.screen,gold,[(box.centerx,box.bottom+26),(box.centerx-12,box.bottom+12),(box.centerx+12,box.bottom+12)])
        self.text('Joystick up/down: letter    left/right: move    A: next / done',(640,540),18,(221,213,190),center=True,bold=True)
        self.text('Keyboard: type letters, Enter to confirm',(640,572),18,(190,200,190),center=True)
    # ---------------------------------------------------------------- records screens
    def render_records(self,page=None,attract=False):
        page=self.records_page if page is None else page
        self.backdrop(self.theme_backdrop());self.dim(150)
        r=pygame.Rect(95,58,1090,700);self.panel(r)
        titles=("DEAN'S LIST",'ACHIEVEMENTS','STATS & SECRETS','CARDS','STORY')
        for i,t in enumerate(titles):
            col=(255,222,150) if i==page else (140,150,135)
            cx=232+i*204
            self.text(t,(cx,92),20,col,center=True,bold=True)
            if i==page:pygame.draw.line(self.screen,(255,214,110),(cx-70,122),(cx+70,122),3)
        pygame.draw.line(self.screen,(130,110,66),(130,136),(1150,136),2)
        if page==0:self.records_board()
        elif page==1:self.records_achievements()
        elif page==2:self.records_stats()
        elif page==3:self.records_cards()
        else:self.records_story()
        if not attract:self.text('LEFT / RIGHT: other page      B / ESC: back',(640,722),17,(218,201,155),center=True,bold=True)
    def records_board(self):
        board=self.records['leaderboard']
        heads=(('RANK',150),('NAME',290),('SCORE',470),('GRADE',700),('LINES',850),('MODE',1000))
        for h,x in heads:self.text(h,(x,158),16,(220,184,113),bold=True)
        for i in range(LEADERBOARD_SIZE):
            y=190+i*44;e=board[i] if i<len(board) else None
            if i%2==0:pygame.draw.rect(self.screen,(24,48,40),(130,y-4,1020,40),border_radius=6)
            gold=(255,222,150) if i==0 else (236,236,222)
            self.text('#%d'%(i+1),(150,y),28,gold,bold=True)
            if e:
                self.text(e['name'],(290,y),28,gold,bold=True);self.text(format(e['score'],','),(470,y),28,gold,bold=True)
                self.text(e['grade'],(700,y),28,gold,bold=True);self.text(str(e['lines']),(850,y),28,gold,bold=True)
                self.text('Daily' if e['mode']=='daily' else 'Classic',(1000,y+4),18,(190,205,190),bold=True)
            else:self.text('---',(290,y),28,(110,120,110),bold=True)
        d=self.records['daily']
        if d.get('date')==today().isoformat() and d.get('best'):
            msg="Today's daily challenge: %s points%s"%(format(d['best'],','),'  by '+d['name'] if d.get('name') else '')
        else:msg="Today's daily challenge: nobody has played yet. Be the first!"
        self.text(msg,(640,640),20,(179,218,205),center=True,bold=True)
    def records_achievements(self):
        got=self.records['achievements']
        self.text('%d / %d unlocked'%(len(got),len(ACHIEVEMENTS)),(640,152),20,(179,218,205),center=True,bold=True)
        per_page=14;pages=(len(ACHIEVEMENTS)+per_page-1)//per_page;self.ach_page%=pages
        items=ACHIEVEMENTS[self.ach_page*per_page:(self.ach_page+1)*per_page]
        for i,(aid,title,desc,reward) in enumerate(items):
            col,row=i//7,i%7;x=140+col*510;y=184+row*62;on=aid in got
            pygame.draw.rect(self.screen,(30,58,46) if on else (20,34,30),(x,y,490,56),border_radius=10)
            c=(255,206,96) if on else (80,90,84)
            pts=[(x+30+math.cos(a*math.pi/5-math.pi/2)*(17 if a%2==0 else 8),y+28+math.sin(a*math.pi/5-math.pi/2)*(17 if a%2==0 else 8)) for a in range(10)]
            pygame.draw.polygon(self.screen,c,pts)
            self.text(title,(x+60,y+5),20,(255,236,190) if on else (150,160,150),bold=True)
            self.fit_text(desc,(x+60,y+31),340,16,(200,214,200) if on else (120,130,124))
            self.text('+%d'%reward,(x+436,y+16),18,(255,214,110) if on else (110,120,110),bold=True)
        self.text('Page %d / %d   (up / down)'%(self.ach_page+1,pages),(640,628),16,(218,201,155),center=True,bold=True)
    def records_stats(self):
        st=self.records['stats']
        mins=st['play_ms']//60000
        rows=[('Games played',st['games']),('Lines cleared',st['lines']),('Tetrises',st['tetrises']),('Pieces placed',st['pieces']),
              ('Time played','%dh %02dm'%(mins//60,mins%60)),('Best streak',st['best_combo']),('Professor powers',st['powers']),
              ('Exams passed',st['exams']),('Versus matches',st['versus']),('Daily challenges',st['daily']),
              ('Pop quizzes right','%d / %d'%(self.ev['quiz']['right'],self.ev['quiz']['total'])),('Circuits built',self.ev['circuits']),
              ('Snow days',self.ev['snow_days']),('Cards collected','%d / %d'%(len(self.ev['cards']),len(CE.CARDS)))]
        for i,(k,v) in enumerate(rows):
            y=154+i*30
            self.text(k,(140,y),19,(206,222,207),bold=True);self.text(format(v,',') if isinstance(v,int) else v,(470,y-6),28,(255,236,190),bold=True)
        found=st['secrets']
        self.text('SECRETS  %d / %d'%(len(found),len(SECRETS)),(640,160),28,(255,222,150),bold=True)
        for i,(sid,label) in enumerate(SECRETS):
            y=210+i*34;on=sid in found
            pygame.draw.circle(self.screen,(255,206,96) if on else (70,80,74),(652,y+11),7)
            if on:self.text(label,(672,y),19,(236,236,222),bold=True)
            else:self.fit_text('???   hint: '+SECRET_HINTS[sid],(672,y+2),470,15,(130,140,132))
        throws=st['throws'];total=max(1,max(throws.values()) if throws else 1)
        self.text('Blocks thrown by each professor',(140,580),17,(220,184,113),bold=True)
        for i,(key,name) in enumerate(self.g['PROF_CAST']):
            x=140+i*204;n=throws.get(key,0)
            pygame.draw.rect(self.screen,(20,34,30),(x,608,190,22),border_radius=6)
            pygame.draw.rect(self.screen,(255,196,90),(x,608,max(6,int(190*n/total)),22),border_radius=6)
            self.text(name.split()[-1].title(),(x,636),15,(206,222,207),bold=True);self.text(str(n),(x+150,636),15,(255,236,190),bold=True)
    # ---------------------------------------------------------------- toasts
    def draw_toasts(self,dt=0):
        if not self.toasts:return
        t=self.toasts[0];t['t']+=dt
        if t['t']>3400:self.toasts.pop(0);return
        k=t['t']
        if self.state in ('tetris','versus','quiz','story','initials'):
            x=W+10-ease(min(1,k/350))*(400) if k<3000 else W-390+ease(min(1,(k-3000)/400))*400
            r=pygame.Rect(int(x),20,380,78)
        else:
            y=-90+ease(min(1,k/350))*110 if k<3000 else 20-ease(min(1,(k-3000)/400))*110
            r=pygame.Rect(W//2-230,int(y),460,78)
        pygame.draw.rect(self.screen,(8,18,14),r.move(3,4),border_radius=10)
        pygame.draw.rect(self.screen,(22,52,40),r,border_radius=10)
        pygame.draw.rect(self.screen,(255,206,96),r,3,border_radius=10)
        pts=[(r.x+40+math.cos(a*math.pi/5-math.pi/2)*(20 if a%2==0 else 9),r.centery+math.sin(a*math.pi/5-math.pi/2)*(20 if a%2==0 else 9)) for a in range(10)]
        pygame.draw.polygon(self.screen,(255,206,96),pts)
        self.text(t['kind'],(r.x+78,r.y+8),15,(220,184,113),bold=True)
        self.fit_text(t['title'],(r.x+78,r.y+24),r.w-210,28,(255,244,214))
        sw=self.font(16,True).size(t['sub'])[0]
        self.text(t['sub'],(r.right-14-sw,r.y+50),16,(255,214,110),bold=True)
        icon=self.ui_img('material_icon',20) if 'materials' in t['sub'] else None
        if icon:self.screen.blit(icon,(r.right-40-sw,r.y+50))
    # ---------------------------------------------------------------- attract mode
    def start_attract(self):
        if self.demo_game is None:
            self.demo_game=self.g['ArcadeGame']();self.demo_game.is_demo=True
            self.demo_stage=self.g['LectureRenderer']('DEMO PLAY');self.demo_stage.is_demo=True
            self.bot=Bot(self.g)
        self.demo_game.restart();events,self.demo_game.events=self.demo_game.events,[]
        self.demo_stage.handle(self.demo_game,events);self.demo_stage.update(self.demo_game,0)
        self.attract_t=0;self.change('attract')
    def update_attract(self,dt):
        self.attract_t+=dt
        if self.attract_t%42000<32000:
            g=self.demo_game;self.bot.update(g,dt);g.tick(dt)
            events,g.events=g.events,[]
            self.demo_stage.handle(g,events);self.demo_stage.update(g,dt)
            if g.over and self.demo_stage.go_t>2500:
                g.restart();events,g.events=g.events,[];self.demo_stage.handle(g,events);self.demo_stage.update(g,0)
    def render_attract(self):
        if self.attract_t%42000<32000:
            # the demo board may not have been positioned yet (first frame, or right after a restart)
            if getattr(self.demo_stage,'vx',0) is None:self.demo_stage.update(self.demo_game,0)
            self.demo_stage.render(self.screen,self.demo_game,self.now)
        else:self.render_records(0,attract=True)
        band=pygame.Surface((W,58),pygame.SRCALPHA);band.fill((5,14,18,200));self.screen.blit(band,(0,H-70))
        if int(self.now/650)%2==0:
            self.text('DEMO  /  PRESS ANY BUTTON TO PLAY',(640,H-58),28,(255,232,174),center=True,bold=True)
    # ---------------------------------------------------------------- results: Deokho and Junho react
    def draw_result_cast(self):
        if not self.stage or not getattr(self.stage,'sheets',None):return
        t=self.result_t;grade=self.result_grade
        anims,lines=RESULT_CAST.get(grade,RESULT_CAST['F'])
        for side,key in ((0,'me'),(1,'junho')):
            sh=self.stage.sheets.get(key)
            if not sh or not sh.ok:continue
            target=180 if side==0 else 1100
            start=-160 if side==0 else W+160
            u=min(1.0,max(0.0,(t-side*250)/900));x=start+(target-start)*ease(u)
            walking=u<1
            anim='wave' if walking else anims[side]
            i=sh.frame_of(anim,t,True)
            bob=-abs(math.sin(t/140))*14 if walking or anim=='cheer' else 0
            hl,hr,head=sh.draw(self.screen,i,x,800+bob,1.35)
            if not walking and t>1300+side*500:
                self.bubble(lines[side],(head[0]+(60 if side==0 else -60),head[1]-70))
    def bubble(self,msg,pos):
        im=self.font(19,True).render(msg,True,(40,34,30))
        r=im.get_rect(center=pos).inflate(26,18)
        r.clamp_ip(pygame.Rect(8,8,W-16,H-16))
        pygame.draw.rect(self.screen,(250,248,238),r,border_radius=12)
        pygame.draw.rect(self.screen,(40,34,30),r,2,border_radius=12)
        self.screen.blit(im,im.get_rect(center=r.center))
    # ---------------------------------------------------------------- themes
    def theme_backdrop(self):
        return 'graduation_menu' if self.records['theme']=='graduation' and 'graduation_menu' in self.assets else 'menu_room'
    def set_theme(self,theme):
        self.records['theme']=theme;self.g['THEME']=theme
        self.game=None;self.stage=None                    # rebuilt with the new hall next time
        folder=ROOT/'music'/'graduation'
        player=getattr(self.audio,'music_player',None)
        if player is not None:
            try:
                from music_player import MusicPlayer
                tracks=[p for p in folder.glob('*') if p.suffix.lower() in ('.mp3','.ogg','.wav')] if folder.is_dir() else []
                if theme=='graduation' and tracks:self.audio.music_player=MusicPlayer(folder,enabled=player.enabled)
                elif theme=='christmas' and player.directory!=ROOT/'music':self.audio.music_player=MusicPlayer(ROOT/'music',enabled=player.enabled)
            except Exception as exc:print('music switch skipped:',exc)
        self.save()
    def draw_confetti(self):
        t=self.now/1000
        cols=((200,30,45),(250,250,250),(240,196,90))
        for i in range(46):
            x=int((i*131+math.sin(t*.7+i)*30)%W);y=int((i*67+t*(40+i%20))%H)
            w=2+int(3*abs(math.sin(t*3+i)))
            pygame.draw.rect(self.screen,cols[i%3],(x,y,w,6))
    # ---------------------------------------------------------------- daily challenge
    def start_daily(self):
        self.start_tetris(mode='daily')
    # ---------------------------------------------------------------- versus
    def start_versus(self):
        self.active_mode='versus';self.versus=Versus(self);self.change('versus')
    def action2(self,key):
        if self.state=='versus':self.versus.action(1,key)
    def controller_input2(self,x,y,buttons,now):
        for key in self.edge2.feed(x,y,buttons,now,self.state=='versus'):self.action2(key)
    def render(self):
        self.clicks=[]
        if self.state=='intro':self.render_intro()
        elif self.state=='menu':self.render_menu()
        elif self.state=='help':self.render_help()
        elif self.state=='tetris':
            self.stage.render(self.screen,self.game,self.now)
            if self.countdown is not None:self.draw_countdown()
        elif self.state=='forge':self.render_forge()
        elif self.state=='records':self.render_records()
        elif self.state=='initials':self.render_initials()
        elif self.state=='versus':self.versus.render()
        elif self.state=='attract':self.render_attract()
        elif self.state=='quiz':self.render_quiz()
        elif self.state=='story':self.render_story()
        elif self.state=='card_view':self.render_card_view()
        else:self.render_modal()
        if self.xfade is not None:
            self.xfade['t']+=self.now-self.xfade['last'];self.xfade['last']=self.now
            a=int(255*(1-min(1.0,self.xfade['t']/float(self.xfade['dur']))))
            if a<=0:self.xfade=None
            else:self.xfade['surf'].set_alpha(a);self.screen.blit(self.xfade['surf'],(0,0))
        elif self.state!='intro' and self.fade_ms>0:self.dim(int(110*self.fade_ms/200))
        self.draw_toasts(self.now-getattr(self,'_toast_clock',self.now));self._toast_clock=self.now


VERSUS_KEYS={pygame.K_a:(0,'left'),pygame.K_d:(0,'right'),pygame.K_s:(0,'down'),pygame.K_w:(0,'up'),pygame.K_f:(0,'B'),pygame.K_g:(0,'C'),
             pygame.K_LEFT:(1,'left'),pygame.K_RIGHT:(1,'right'),pygame.K_DOWN:(1,'down'),pygame.K_UP:(1,'up'),
             pygame.K_SPACE:(1,'B'),pygame.K_RETURN:(1,'C'),pygame.K_RSHIFT:(1,'C'),pygame.K_RCTRL:(1,'A')}

HELP_PAGES=[
    ('TETRIS',['Fit pieces together and complete horizontal rows. Clear four at once for a Tetris.',
               'Keep the stack below the top. The outline shows where a hard drop will land.',
               'Daily Challenge: everyone gets the same pieces today. Records: high scores, achievements, secrets.'],
     [('Joystick left/right','Move piece','Left / Right'),('Joystick down','Soft drop','Down'),('A / joystick up','Rotate','Up / X'),
      ('B','Hard drop','Space'),('C','Hold piece','Shift'),('D','Pause / restart / menu','P / Esc')]),
    ('POWERS & EXAMS',['Every 8 lines fill the PROFESSOR POWER meter. The professor throwing blocks fires it automatically:',
                       'Dr. Benoit: Antenna Beam (perfect pieces)     Dr. Bellows: Shockwave (bottom 2 rows shatter)',
                       'Dr. Bhutta: Interrupt (gravity pauses 8 s)     Dr. Habtamu: Prediction (gold hint outline)',
                       'Dr. Fatemeh: Amplifier (line points x2 for 15 s)',
                       'Week 10 is the MIDTERM and week 15 the FINAL: survive 30 seconds at 1.5x speed for a big bonus.',
                       'Class gets harder as you score: 1,500 faster, 4,000 no landing outline, 8,000 rising rows.'],
     [('Joystick / A / B / C','Play as usual','Arrows / X / Space / Shift'),('(automatic)','Professor power fires when the meter is full','-'),
      ('D','Pause','P / Esc')]),
    ('2-PLAYER VERSUS',['Two boards, the same pieces. Clear 2, 3 or 4 lines to push 1, 2 or 4 grey rows onto your rival.',
                        'The first player to top out loses. Player 1 is Team Deokho, player 2 is Team Junho.',
                        'Two joysticks: --arduino COMx --arduino2 COMy, or one board that sends X2/Y2/Buttons2 too.'],
     [('Player 1 joystick','Move / soft drop / rotate','W A S D'),('Player 1 B / C','Hard drop / hold','F / G'),
      ('Player 2 joystick','Move / soft drop / rotate','Arrow keys'),('Player 2 B / C','Hard drop / hold','Space / Enter'),
      ('D (either)','Pause the match','P / Esc')]),
    ('CAMPUS EVENTS',['POP QUIZ: in weeks 2, 4, 7 and 12 a professor asks an ECE question. Right: bonus points. Wrong: +1 grey row.',
                      'CIRCUIT BLOCKS: some pieces carry a part. Clear its line to put it on the breadboard (top left).',
                      'Battery + resistor + capacitor + LED = circuit complete: the LED lights up for a big bonus.',
                      'SNOW DAY: sometimes class is cancelled. Gravity slows down and every line earns a snowball bonus.',
                      'SECRET SANTA: Tetrises, quizzes, circuits and snow days can drop professor cards. See them in Records.'],
     [('Joystick up/down','Choose a quiz answer','Up / Down'),('A','Answer / next line of the story','Enter / X'),
      ('(keyboard)','Quick answer','1 2 3 4'),('B','Skip a story scene','Esc / Backspace')]),
    ("SANTA'S FORGE",['Earn materials and ingredients in Tetris: coal (lines), iron (3+ lines), ice (Tetris), copper (circuit),',
                      'gold (right quiz answer), peppermint (snow day). Then forge a block set in 4 stations:',
                      'HEAT: pump the bellows   HAMMER: three timed strikes   QUENCH: dunk at the orange glow',
                      'WRAP: press the arrows in order. 7+ points = bronze, 11+ silver, 15+ gold (gold gives materials back).',
                      'Tabs: Orders (3 daily letters, extra rewards), Elves (helpers to hire), Showcase (all your sets).'],
     [('Joystick up/down','Switch tabs (in the workshop)','Up / Down'),('Joystick left/right','Choose a set / order / elf','Left / Right'),
      ('A','Forge, pump, strike, dunk','Enter / Space / X'),('Joystick','Wrap: press the arrows shown','Arrow keys'),
      ('C','Equip a set','Shift'),('B','Back to the arcade menu','Backspace'),('D','Pause','P / Esc')]),
]


def run(g):
    ap=argparse.ArgumentParser()
    ap.add_argument('--arduino',metavar='COM_PORT');ap.add_argument('--mute',action='store_true')
    ap.add_argument('--arduino2',metavar='COM_PORT',help='second joystick board for player 2 (versus)')
    ap.add_argument('--lecture',action='store_true',help=argparse.SUPPRESS)
    ap.add_argument('--port',help='Legacy FPGA port (requires external common package)')
    args=ap.parse_args()
    pygame.mixer.pre_init(22050,-16,2,512);pygame.init()
    try:screen=pygame.display.set_mode((W,H),pygame.SCALED|pygame.RESIZABLE)
    except pygame.error:screen=pygame.display.set_mode((W,H))
    pygame.display.set_caption('UAC Tetris')
    screen.fill((16,33,29))
    f=pygame.font.Font(str(PIXEL_FONT),28) if PIXEL_FONT.is_file() else pygame.font.SysFont('consolas',28)
    loading=f.render('UAC TETRIS  /  LOADING...',True,(236,219,172))
    screen.blit(loading,loading.get_rect(center=(W//2,H//2)));pygame.display.flip()
    arduino=None;legacy=None
    if args.arduino:
        try:
            from arduino_controller import ArduinoControls
            arduino=ArduinoControls(args.arduino)
        except (ImportError,OSError) as exc:print('Arduino unavailable; using keyboard:',exc)
    arduino2=None
    if args.arduino2:
        try:
            from arduino_controller import ArduinoControls
            arduino2=ArduinoControls(args.arduino2,player=2)
        except (ImportError,OSError) as exc:print('Second Arduino unavailable:',exc)
    app=ArcadeApp(g,screen,args.mute,'ARDUINO '+args.arduino if arduino else 'KEYBOARD MODE')
    if args.port:
        try:legacy=g['SerialControls'](args.port)
        except (ImportError,OSError) as exc:print('FPGA support unavailable:',exc)
    clock=pygame.time.Clock();show_fps=False
    keymap={pygame.K_LEFT:'left',pygame.K_RIGHT:'right',pygame.K_UP:'up',pygame.K_DOWN:'down',pygame.K_x:'A',pygame.K_SPACE:'B',pygame.K_LSHIFT:'C',pygame.K_RSHIFT:'C',pygame.K_p:'D',pygame.K_ESCAPE:'back',pygame.K_BACKSPACE:'B',pygame.K_RETURN:'confirm'}
    try:
        while app.running:
            dt=min(clock.tick(60),100)
            for ev in pygame.event.get():
                if ev.type==pygame.QUIT:app.running=False
                elif ev.type==pygame.KEYDOWN and app.state=='quiz' and ev.unicode in ('1','2','3','4') and ev.unicode:
                    app.idle_ms=0;app.quiz_answer(int(ev.unicode)-1) if app.quiz and app.quiz['result'] is None else None
                elif ev.type==pygame.KEYDOWN and app.state=='initials' and ev.unicode and ev.unicode.isalnum() and ev.unicode.isascii():
                    app.idle_ms=0;app.type_initial(ev.unicode)
                elif ev.type==pygame.KEYDOWN and app.state=='versus' and ev.key in VERSUS_KEYS:
                    player,cmd=VERSUS_KEYS[ev.key];app.idle_ms=0;app.versus.key_down(player,cmd)
                elif ev.type==pygame.KEYUP and app.state=='versus' and ev.key in VERSUS_KEYS:
                    player,cmd=VERSUS_KEYS[ev.key];app.versus.key_up(player,cmd)
                elif ev.type==pygame.KEYDOWN:
                    if app.state=='tetris' and app.stage is not None:
                        # typed secrets (E-C-E, U-A-C, L-E-D, B-U-G, C-L-K and the arrow code)
                        arrows={pygame.K_UP:'up',pygame.K_DOWN:'down',pygame.K_LEFT:'left',pygame.K_RIGHT:'right'}
                        if ev.key in arrows:app.stage.on_key(arrows[ev.key],app.game)
                        elif ev.unicode and ev.unicode.isalpha() and ev.unicode.isascii():app.stage.on_key(ev.unicode.lower(),app.game)
                    if ev.key==pygame.K_m:app.toggle_sound()
                    elif ev.key==pygame.K_n:app.audio.music_player.next_track()
                    elif ev.key==pygame.K_F3:show_fps=not show_fps
                    elif ev.key==pygame.K_F11:
                        try:pygame.display.toggle_fullscreen()
                        except pygame.error:pass
                    elif ev.key==pygame.K_r and app.state=='tetris':
                        app.save();app.start_tetris()
                    elif ev.key==pygame.K_F8 and app.state=='tetris':app.stage.trigger_snowball(app.game,preview=True)
                    elif ev.key==pygame.K_F9 and app.state=='tetris':
                        if app.stage.santa_flyby.timer.trigger():app.audio.play('santa')
                    elif ev.key in keymap:
                        key=keymap[ev.key]
                        if ev.key==pygame.K_SPACE and app.state!='tetris':key='confirm'
                        app.action(key)
                        if key in ('left','right','up','down'):app.keys_repeat[ev.key]=app.now+240
                elif ev.type==pygame.KEYUP:app.keys_repeat.pop(ev.key,None)
                elif ev.type==pygame.MOUSEMOTION:
                    if ev.rel!=(0,0):
                        app.idle_ms=0
                        for rect,i in app.clicks:
                            if isinstance(i,int) and rect.collidepoint(ev.pos):
                                if app.selection!=i:app.selection=i;app.audio.play('move')
                                break
                elif ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                    for rect,i in app.clicks:
                        if rect.collidepoint(ev.pos) and app.now>=app.input_until:
                            if isinstance(i,str):app.action(i)
                            else:app.selection=i;app.activate()
                            break
            for key,next_time in list(app.keys_repeat.items()):
                if app.now>=next_time:
                    command=keymap[key]
                    if not (app.state=='tetris' and command=='up'):app.action(command)
                    app.keys_repeat[key]=app.now+(75 if app.state=='tetris' else 145)
            if arduino:
                try:arduino.poll(app,app.now)
                except OSError as exc:
                    print('Controller disconnected; keyboard remains available:',exc)
                    if app.state in ('tetris','forge'):app.pause()
                    try:arduino.close()
                    except OSError:pass
                    arduino=None;app.link='KEYBOARD MODE'
                    if app.stage:app.stage.link_label=app.link
            if arduino2:
                try:arduino2.poll(app,app.now)
                except OSError as exc:
                    print('Second controller disconnected:',exc)
                    try:arduino2.close()
                    except OSError:pass
                    arduino2=None
            if legacy and app.state=='tetris':legacy.poll(app.game,app.now)
            app.update(dt);app.render()
            if show_fps:                               # F3: frame-rate counter (off by default)
                fps='%d FPS'%round(clock.get_fps())
                im=app.font(16,True).render(fps,True,(255,255,160));bg=pygame.Rect(W-im.get_width()-18,H-30,im.get_width()+12,24)
                pygame.draw.rect(screen,(0,0,0),bg,border_radius=6);screen.blit(im,(bg.x+6,bg.y+3))
            pygame.display.flip()
    finally:
        app.save()
        for control in (arduino,arduino2,legacy):
            if control:
                try:control.close()
                except OSError:pass
        pygame.quit()
