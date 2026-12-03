"""UAC Tetris: coordinated wood, pine and brass presentation."""
from functools import lru_cache
import math
import os
import pygame
import render_cache as _rc

ROOT = os.path.dirname(os.path.abspath(__file__))
PINE=(24,48,41)
IVORY=(243,231,201)
GOLD=(192,154,88)
MUTED=(156,172,150)

def install(g):
    fonts_dir=os.path.join(ROOT,'assets','fonts')
    @lru_cache(maxsize=32)
    def font(n,bold=False):
        # Headings and big numbers use the game's own UAC Pixel font at crisp sizes (28/42);
        # small print uses UAC Snow Round. Georgia is only a fallback if the files are missing.
        pixel=os.path.join(fonts_dir,'UACPixel-Regular.ttf')
        if n>=19 and os.path.isfile(pixel):
            return pygame.font.Font(pixel,28 if n<=34 else 42)
        small=os.path.join(fonts_dir,'UACSnowRound-Bold.ttf' if bold else 'UACSnowRound-Regular.ttf')
        if os.path.isfile(small):return pygame.font.Font(small,n)
        return pygame.font.SysFont('georgia,dejavuserif',n,bold=bold)
    def text(s,f,msg,pos,color=IVORY):
        s.blit(_rc.text(f,str(msg),color),pos)
    def center(s,f,msg,cx,cy,color=IVORY):
        im=_rc.text(f,str(msg),color);s.blit(im,(int(cx-im.get_width()/2),int(cy-im.get_height()/2)))
    def panel(s,r):
        r=pygame.Rect(r)
        pygame.draw.rect(s,(16,22,18),r.move(3,5),border_radius=5)
        g['wood_fill'](s,r,(86,52,32),67,.65)
        pygame.draw.rect(s,(164,117,66),r,2,border_radius=4)
        inside=r.inflate(-12,-12)
        pygame.draw.rect(s,PINE,inside,border_radius=2)
        pygame.draw.rect(s,GOLD,inside,1,border_radius=2)
        for x in (r.left+3,r.right-4):
            for y in (r.top+3,r.bottom-4):pygame.draw.rect(s,(221,180,113),(x,y,2,2))
    def greenery(s,x,y,width):
        for k in range(0,width,9):
            yy=y+int(3*math.sin(k/28))
            pygame.draw.line(s,(26,59,37),(x+k,yy),(x+k+8,yy+3),3)
            pygame.draw.line(s,(53,86,51),(x+k,yy),(x+k+5,yy-4),2)
            if k%36==0:pygame.draw.rect(s,(163,55,51),(x+k+3,yy+1,3,3))
    def seating(s):
        # Two wooden benches align with the two rows of students.
        for i,(top,seat) in enumerate(((624,687),(681,742))):
            r=pygame.Rect(886,top,394,seat-top+10)
            g['wood_fill'](s,r,(83,51,34),71+i,.6)
            pygame.draw.rect(s,(155,110,66),r,2)
            for x in range(895,1270,28):
                pygame.draw.line(s,(51,34,25),(x,top+5),(x,seat-8),2)
                pygame.draw.line(s,(108,73,44),(x+3,top+6),(x+3,seat-10))
            pygame.draw.rect(s,(26,52,41),(893,seat-10,387,12),border_radius=3)
            pygame.draw.line(s,(87,118,76),(896,seat-9),(1275,seat-9),2)
            pygame.draw.rect(s,(133,90,51),(886,seat+2,394,6))
        greenery(s,890,618,385)
    g['build_seating']=seating
    old_bg=g['build_lecture_bg']
    def background(hand):
        path=os.path.join(ROOT,'assets','christmas_hall.png')
        grad=os.path.join(ROOT,'assets','graduation_hall.png')
        if g.get('THEME')=='graduation' and os.path.isfile(grad):path=grad
        if not os.path.isfile(path):return old_bg(hand)
        s=pygame.transform.scale(pygame.image.load(path).convert(),(g['W'],g['H']))
        seating(s)
        panel(s,(32,22,490,62))
        logo_path=os.path.join(ROOT,'assets','title_pixel.png')
        if os.path.isfile(logo_path):
            logo=pygame.image.load(logo_path).convert_alpha()
            box=logo.get_bounding_rect(min_alpha=8)
            if box.w and box.h:
                logo=logo.subsurface(box)
                ratio=min(460/box.w,56/box.h)
                logo=pygame.transform.scale(logo,(max(1,round(box.w*ratio)),max(1,round(box.h*ratio))))
                s.blit(logo,(277-logo.get_width()//2,52-logo.get_height()//2))
        else:center(s,font(34,True),'UAC Tetris',277,51)
        return s
    g['build_lecture_bg']=background
    cls=g['LectureRenderer']
    def wall(self,scene,game,t):
        # Quiet snow in the windows, drawn before all game elements.
        clip=scene.get_clip();scene.set_clip(pygame.Rect(38,108,470,408))
        for i in range(24):
            x=int(40+(i*97+10*math.sin(t*.4+i))%466)
            y=112+int((i*43+t*(9+i%9))%396)
            pygame.draw.rect(scene,(164,191,200),(x,y,2,2))
        scene.set_clip(clip)
        if not hasattr(self,'holiday_hold'):
            self.holiday_hold=pygame.Surface((234,170),pygame.SRCALPHA)
            panel(self.holiday_hold,(0,0,230,166))
            center(self.holiday_hold,font(19,True),'HOLD',115,26)
            center(self.holiday_hold,font(12),'RESERVE',115,146,MUTED)
        scene.blit(self.holiday_hold,(24,160))
        if game.hold is None:
            center(scene,font(16),'—',139,249,MUTED)
        else:
            cells=g['SHAPES'][game.hold];sz=25
            xs=[p[0] for p in cells];ys=[p[1] for p in cells]
            ox=139-(max(xs)-min(xs)+1)*sz/2-min(xs)*sz
            oy=247-(max(ys)-min(ys)+1)*sz/2-min(ys)*sz
            col=g['COLORS'][game.hold+1]
            if game.hold_used:col=g['mix'](col,PINE,.6)
            for dx,dy in cells:scene.blit(g['marker_block'](col,sz),(int(ox+dx*sz),int(oy+dy*sz)))
        player=getattr(getattr(self,'audio',None),'music_player',None)
        if player:
            text(scene,font(12),'NOW PLAYING',(29,345),GOLD)
            title=player.title
            f=font(12)
            while len(title)>1 and f.size(title)[0]>228:title=title[:-2]+'…'
            text(scene,f,title,(29,365),IVORY)
    cls.draw_wall=wall

    def score(self,scene,game,t):
        c=self.CARD;ink=(57,59,48);red=(162,45,46);paper=(243,235,213)
        if not hasattr(self,'holiday_score'):
            surf=pygame.Surface((c.w+10,c.h+10),pygame.SRCALPHA)
            pygame.draw.rect(surf,(30,25,18,120),(6,7,c.w,c.h),border_radius=3)
            pygame.draw.rect(surf,(204,191,161),(3,3,c.w,c.h),border_radius=3)
            pygame.draw.rect(surf,paper,(0,0,c.w,c.h),border_radius=3)
            pygame.draw.rect(surf,(177,159,125),(0,0,c.w,c.h),1,border_radius=3)
            for yy in range(94,411,25):pygame.draw.line(surf,(218,214,192),(19,yy),(c.w-19,yy))
            pygame.draw.line(surf,(205,142,130),(21,91),(21,c.h-17))
            center(surf,font(24,True),'GRADE REPORT',c.w//2,29,ink)
            center(surf,font(12),'UAC  /  WINTER TERM',c.w//2,55,(87,104,77))
            pygame.draw.line(surf,(130,141,110),(25,72),(c.w-25,72))
            text(surf,font(12),'Student: __________________',(30,82),ink)
            for msg,pos in [('SCORE',(30,108)),('BEST SCORE',(30,192)),('LEVEL',(30,257)),('LINES',(191,257)),('PROGRESS',(30,309)),('TIME',(30,352)),('PIECES',(191,352))]:text(surf,font(12),msg,pos,ink)
            # Small holly sprigs keep the paper festive without covering the marks.
            for x in (17,c.w-35):
                pygame.draw.ellipse(surf,(51,93,60),(x,15,14,6))
                pygame.draw.ellipse(surf,(68,111,67),(x+9,9,6,15))
                pygame.draw.circle(surf,red,(x+10,19),3)
            self.holiday_score=surf
        scene.blit(self.holiday_score,c.topleft)
        digits=f'{int(self.disp_score):,}';sf=font(42,True)
        if sf.size(digits)[0]>202:sf=font(25,True)
        text(scene,sf,digits,(c.x+30,c.y+130),ink)
        letter=g['grade_for'](game.score)
        stamps=self.__dict__.setdefault('grade_stamps',{})
        stamp=stamps.get((letter,red))
        if stamp is None:                             # the red grade stamp changes only with the grade
            stamp=pygame.Surface((91,91),pygame.SRCALPHA)
            pygame.draw.ellipse(stamp,red,(5,5,80,80),2)
            pygame.draw.ellipse(stamp,red,(9,9,72,72),1)
            center(stamp,self.hand[42],letter,45,43,red)
            stamp=stamps[(letter,red)]=pygame.transform.rotate(stamp,-9)
        scene.blit(stamp,(c.x+242,c.y+102))
        text(scene,font(25),f'{game.best:,}',(c.x+30,c.y+215),ink)
        text(scene,font(25),f'{game.level:02d}',(c.x+30,c.y+277),ink)
        text(scene,font(25),f'{game.lines:03d}',(c.x+191,c.y+277),ink)
        text(scene,font(12),f'{game.lines%10}/10',(c.right-60,c.y+309),ink)
        r=pygame.Rect(c.x+30,c.y+332,c.w-60,5)
        pygame.draw.rect(scene,(207,202,176),r)
        fw=int(r.w*self.disp_prog)
        if fw>0:pygame.draw.rect(scene,(76,110,69),(r.x,r.y,fw,r.h))
        secs=int(game.play_ms//1000)
        text(scene,font(20),f'{secs//60:02d}:{secs%60:02d}',(c.x+30,c.y+370),ink)
        text(scene,font(20),f'{game.pieces:03d}',(c.x+191,c.y+370),ink)
        notes={'A+':'Outstanding work!','A':'Excellent effort.','B':'Good progress.','C':'Keep practicing.','D':'Study harder.','F':'See me after class.'}
        text(scene,font(13),notes[letter],(c.x+30,c.y+405),red)
    cls.draw_gradebook=score
    old_board=cls.draw_board
    def board(self,scene,game,t):
        old_board(self,scene,game,t)
        x,y,w,h=g['OX'],g['OY'],g['BW'],g['BH']
        # Sparse amber bulbs, with no lights inside the playfield.
        points=[(xx,y-18) for xx in range(x+3,x+w,35)]
        points += [(x-18,yy) for yy in range(y+20,y+h,62)]
        points += [(x+w+18,yy) for yy in range(y+20,y+h,62)]
        for i,(px,py) in enumerate(points):
            v=.8+.2*math.sin(t*.8+i)**2
            pygame.draw.rect(scene,(36,53,30),(px-2,py-4,5,8))
            pygame.draw.rect(scene,tuple(int(a*v) for a in (255,211,133)),(px-1,py-1,3,4))
    cls.draw_board=board
    def link(self,scene,r,t):
        pygame.draw.rect(scene,PINE,r,border_radius=5)
        pygame.draw.rect(scene,(126,105,66),r,1,border_radius=5)
        center(scene,font(12),self.link_label,r.centerx,r.centery,MUTED)
    cls.draw_link_pill=link
    def footer(self,muted):
        w=g['W']-112;s=pygame.Surface((w,43),pygame.SRCALPHA)
        pygame.draw.rect(s,(24,44,35),(0,0,w,43),border_radius=6)
        pygame.draw.rect(s,(141,112,68),(0,0,w,43),1,border_radius=6)
        entries=['ARROWS  Move','UP / X  Rotate','SPACE  Drop','SHIFT  Hold','P  Pause','R  Restart','M Sound / N Next']
        f=pygame.font.SysFont('consolas,dejavusansmono',14)
        for i,msg in enumerate(entries):center(s,f,msg,(i+.5)*w/len(entries),21,IVORY)
        return s
    cls.build_footer=footer
    # Disable the old synthesized loop; stream the user's song playlist instead.
    from music_player import MusicPlayer
    audio_cls=g['Audio'];old_init=audio_cls.__init__
    audio_cls.build_music=lambda self: None
    def audio_init(self,muted=False):
        old_init(self,muted)
        self.music_player=MusicPlayer(os.path.join(ROOT,'music'),enabled=self.ok)
    def audio_update(self,game,dt):
        self.music_player.update(self.muted,game.paused,game.over,dt)
    audio_cls.__init__=audio_init
    audio_cls.update=audio_update
    # Keep ordinary class banter, without the automatic electronics trivia.
    cls.check_eggs=lambda self,game: None
