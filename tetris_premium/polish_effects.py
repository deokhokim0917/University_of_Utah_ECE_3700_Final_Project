"""Clear feedback and score-triggered snowball surprises; scoring is unchanged."""
from pathlib import Path
import math
import random
import pygame
ROOT=Path(__file__).resolve().parent
PRIDE_LINES={
    'me':['ECE is the best!','ECE students never give up!','We are carrying this class!','Team ECE. Let us go!','One more Tetris for ECE!'],
    'junho':['ECE is the best. Obviously.','ECE knows how to clear a board.','We make ECE look good.','Best department. No debate.','ECE students get it done.']
}

class SnowMilestone:
    impact_ms=850
    duration=2450
    def __init__(self):
        self.next_score=2500;self.last_score=0;self.pending=False;self.wait=0
        self.elapsed=None;self.milestone=0
    def trigger(self):
        if self.elapsed is not None:return False
        self.pending=False;self.elapsed=0
        return True
    def update(self,score,dt,paused=False,over=False,safe=True):
        if score<self.last_score:self.__init__()
        self.last_score=score
        if over:
            self.elapsed=None;self.pending=False
            return None
        if paused:return None
        if score>=self.next_score:
            self.milestone=self.next_score
            self.next_score=(score//5000+1)*5000
            if self.elapsed is None:self.pending=True;self.wait=1800
        if self.elapsed is not None:
            old=self.elapsed;self.elapsed+=dt
            if self.elapsed>=self.duration:self.elapsed=None;return 'done'
            if old<self.impact_ms<=self.elapsed:return 'impact'
            return None
        if self.pending:
            self.wait-=dt
            if self.wait<=0 and safe:self.trigger();return 'launch'
        return None

def outside_regions(width,height,board):
    x,y,w,h=board
    return [(0,0,x,height),(x+w,0,width-x-w,height),(x,0,w,y),(x,y+h,w,height-y-h)]

def install(g):
    cls=g['LectureRenderer'];audio_cls=g['Audio']
    audio_init=audio_cls.__init__;audio_play=audio_cls.play;audio_handle=audio_cls.handle;audio_update=audio_cls.update
    def init_audio(self,*args,**kwargs):
        audio_init(self,*args,**kwargs)
        self.duck_ms=0;self.clear_channel=None
        if self.ok:
            pygame.mixer.set_num_channels(max(16,pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(1)
            self.clear_channel=pygame.mixer.Channel(0)
    def play(self,name):
        if name in ('clear2','clear3','clear4') and self.ok and not self.muted:
            sound=self.sfx.get(name)
            if sound and self.clear_channel:
                self.clear_channel.set_volume(.80)
                self.clear_channel.play(sound)
        else:audio_play(self,name)
    def handle(self,events):
        for ev in events:
            if ev[0]=='clear' and ev[2]>=2:
                count=min(4,ev[2]);self.duck_ms={2:700,3:900,4:1200}[count]
                self.play('clear%d'%count)
            else:audio_handle(self,[ev])
    def update_audio(self,game,dt):
        audio_update(self,game,dt)
        self.duck_ms=max(0,self.duck_ms-dt)
        if self.ok and self.duck_ms>0:
            factor=.52+.48*(1-min(1,self.duck_ms/350))
            pygame.mixer.music.set_volume(self.music_player.volume*factor)
    audio_cls.__init__=init_audio;audio_cls.play=play;audio_cls.handle=handle;audio_cls.update=update_audio

    old_init=cls.__init__;old_update=cls.update;old_render=cls.render;old_reset=cls.reset
    old_clear=cls.on_clear;old_pose=cls.prof_pose;old_prof=cls.draw_prof
    def init(self,*args,**kwargs):
        old_init(self,*args,**kwargs)
        self.snow_event=SnowMilestone();self.snow_prof=None;self.snow_origin=None
        self.surprise_rng=random.Random();self.power_clear=None
        self.pride_wait=16000;self.pride_speaker=0
        self.power_layer=pygame.Surface((g['W'],g['H']),pygame.SRCALPHA)
        path=ROOT/'assets/snow_splash.png'
        self.snow_overlay=pygame.transform.scale(pygame.image.load(str(path)).convert_alpha(),(g['W'],g['H'])) if path.is_file() else None
        self.power_font=pygame.font.SysFont('consolas,dejavusansmono',32,bold=True)
        self.power_small=pygame.font.SysFont('consolas,dejavusansmono',13)
    def reset(self,game):
        old_reset(self,game)
        self.snow_event=SnowMilestone();self.snow_prof=None;self.snow_origin=None;self.power_clear=None
        self.pride_wait=16000;self.pride_speaker=0
        if hasattr(self,'audio'):self.audio.duck_ms=0
    def begin(self,game,preview=False):
        if game.paused or game.over:return False
        if preview and not self.snow_event.trigger():return False
        choices=[p for p in self.order[:4] if p!=self.cam_p]
        if not choices:return False
        self.snow_prof=self.surprise_rng.choice(choices)
        self.snow_origin=None
        self.prof_say(g['PROF_CAST'][self.snow_prof][0],'Nice score!\nCatch this!',2000)
        return True
    def update(self,game,dt):
        old_update(self,game,dt)
        if self.power_clear and not game.paused:
            self.power_clear['t']+=dt
            if self.power_clear['t']>=1350:self.power_clear=None
        if not game.paused and not game.over:
            self.pride_wait-=dt
            key=('me','junho')[self.pride_speaker%2]
            c=self.cm[key]
            if self.pride_wait<=0 and self.danger<.55 and c['left']<=0 and not c['bubble']:
                self.cbub(key,self.surprise_rng.choice(PRIDE_LINES[key]),2500)
                self.cplay(key,'cheer' if key=='me' else 'smug',1600)
                self.pride_wait=self.surprise_rng.uniform(25000,45000)
                self.pride_speaker+=1
        safe=self.danger<.65 and self.tl>750
        event=self.snow_event.update(game.score,dt,game.paused,game.over,safe)
        if event=='launch':begin(self,game)
        elif event=='impact' and hasattr(self,'audio'):self.audio.play('snow_splat')
        elif event=='done':self.snow_prof=None;self.snow_origin=None
    def pose(self,game,p,s):
        t=self.snow_event.elapsed
        if t is not None and t<500 and p==self.snow_prof:return 'throw',False,t
        return old_pose(self,game,p,s)
    def ball(scene,x,y,r):
        x,y,r=int(x),int(y),max(2,int(r))
        pygame.draw.circle(scene,(156,194,214),(x,y),r)
        pygame.draw.circle(scene,(225,243,248),(x-1,y-2),max(1,r-2))
        pygame.draw.circle(scene,(250,253,251),(x-r//4,y-r//4),max(1,r//2))
    def prof(self,scene,game,p,s,kind,t):
        elapsed=self.snow_event.elapsed
        special=elapsed is not None and elapsed<500 and p==self.snow_prof
        if special:
            state=self.pst[p];had='held_kind' in state;held=state.get('held_kind')
            state['held_kind']=None
            try:old_prof(self,scene,game,p,s,None,t)
            finally:
                if had:state['held_kind']=held
                else:state.pop('held_kind',None)
            if elapsed<g['THROW_RELEASE_MS']:
                _,hand=self.pose_hands(p,'throw',elapsed)
                ball(scene,*hand,8)
        else:old_prof(self,scene,game,p,s,kind,t)
    def clear(self,ev):
        before=len(self.banners);old_clear(self,ev)
        if ev[2]>=2:
            self.banners[before:]=[b for b in self.banners[before:] if b['text'] not in ('DOUBLE!','TRIPLE!','TETRIS!')]
            self.power_clear={'count':min(4,ev[2]),'points':ev[4],'combo':ev[5],'t':0}
    def render(self,screen,game,elapsed):
        old_render(self,screen,game,elapsed)
        effect=self.power_clear
        if effect and not game.over:
            p=effect['t']/1350;count=effect['count']
            color={2:(138,228,255),3:(255,215,111),4:(255,164,184)}[count]
            layer=self.power_layer
            layer.fill((0,0,0,0))
            alpha=int(255*min(1,(1-p)*3))
            pygame.draw.rect(layer,(*color,int(alpha*.65)),(g['OX']-8,g['OY']-8,g['BW']+16,g['BH']+16),2,border_radius=4)
            r=pygame.Rect(g['OX'],60,g['BW'],53)
            pygame.draw.rect(layer,(13,31,28,228),r,border_radius=5)
            pygame.draw.line(layer,(*color,alpha),(r.x+12,r.bottom-1),(r.right-12,r.bottom-1),2)
            title={2:'DOUBLE!',3:'TRIPLE!',4:'TETRIS!'}[count]
            im=self.power_font.render(title,True,color)
            layer.blit(im,(r.centerx-im.get_width()//2,r.y-1))
            subtitle='+'+str(effect['points'])+' POINTS'
            if effect['combo']>=1:subtitle+='  |  COMBO x'+str(effect['combo']+1)
            sub=self.power_small.render(subtitle,True,(245,238,216))
            layer.blit(sub,(r.centerx-sub.get_width()//2,r.y+35))
            layer.set_alpha(alpha);screen.blit(layer,(0,0))
        t=self.snow_event.elapsed
        if t is None or game.over or self.snow_prof is None:return
        release=g['THROW_RELEASE_MS']
        if release<=t<self.snow_event.impact_ms:
            if self.snow_origin is None:
                _,hand=self.pose_hands(self.snow_prof,'throw',release);self.snow_origin=hand
            q=(t-release)/(self.snow_event.impact_ms-release)
            x0,y0=self.snow_origin
            # Aim at the left window; even the growing ball stays clear of the board.
            x=x0+(320-x0)*q;y=y0+(295-y0)*q-100*math.sin(math.pi*q)
            radius=8+66*q*q*q
            x=min(x,g['OX']-radius-12)
            ball(screen,x,y,radius)
        elif t>=self.snow_event.impact_ms and self.snow_overlay:
            p=(t-self.snow_event.impact_ms)/(self.snow_event.duration-self.snow_event.impact_ms)
            self.snow_overlay.set_alpha(int(190*(1-p)**1.4))
            original_clip=screen.get_clip()
            board=(g['OX']-7,g['OY']-7,g['BW']+14,g['BH']+14)
            for rect in outside_regions(g['W'],g['H'],board):
                screen.set_clip(rect);screen.blit(self.snow_overlay,(0,0))
            screen.set_clip(original_clip)
    cls.__init__=init;cls.reset=reset;cls.update=update;cls.render=render
    cls.prof_pose=pose;cls.draw_prof=prof;cls.on_clear=clear
    cls.trigger_snowball=begin
