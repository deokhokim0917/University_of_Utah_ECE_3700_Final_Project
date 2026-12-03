"""Reuse existing sounds and add synthesized ability cues.

Startup: the character cues are synthesized in pure Python (~0.2 s in total), so they are no
longer built before the first frame.  ``pump()`` (called once per frame by the app) builds a
few of them per frame from a small time budget, and ``play()``/``sync_loops()`` build any cue
that is still pending immediately, so a sound is never skipped.  Generation order and random
seeds are unchanged, so every cue sounds exactly as before.
"""
import math
import random
import time
from collections import deque
from pathlib import Path
from array import array
from common.audio import Audio as BaseAudio

# (name, frequency, duration) per family, in the original generation order.
BASE_CUES = (('summon',780,.24),('bike_hit',100,.2),('orbital',260,.65),('laser',80,.5),('laser_hit',60,.3),
             ('code',920,.16),('demux',440,.5),('digital_hit',180,.18),('spike_launch',300,.16),('spike',90,.26),
             ('wall',55,.34),('slam',45,.32),('flex',180,.4),('tear',600,.22))
BELLOWS_CUES = (('turret_deploy',520,.22),('turret_shot',150,.14),('construct',900,.07),('cable',300,.12),
                ('speaker_charge',120,.5),('sonic',70,.6),('pressure',58,.5),
                ('hammer_hit',1700,.13),('wrench_ratchet',2400,.24))
FATEMEH_CUES = (('bow_charge',300,.42),('arrow_fire',1400,.2),('arrow_hit',140,.3),('circuit_form',520,.3),
                ('wire_plug',240,.1),('zap',900,.16),('explosion',50,.75),('overload_hum',60,.5))
DEOKHO_CUES = (('chute',180,.5),('landing',70,.28),('chute_release',420,.18),('emp_throw',600,.16),
               ('emp_bounce',300,.08),('emp_arm',1500,.3),('emp_pulse',110,.5),('dragon_smoke',55,.6),
               ('dragon_eyes',700,.3),('dragon_roar',48,.95),('command',380,.2),('dragon_charge',70,.55),
               ('dragon_hit',90,.22),('dragon_slam',38,.9))
BHUTTA_CUES = (('typing',1200,.4),('syntax_alarm',880,.35),('glitch',300,.22),('digital_blast',70,.5),
               ('shadow_gather',50,.7),('clone_summon',180,.35),('clone_hit',160,.14),('clone_vanish',500,.3))
JUNHO_CUES = (('footsteps',140,.5),('bottle_open',900,.1),('gulp',160,.42),('bottle_place',120,.14),
              ('charge',90,.6),('energy_burst',60,.55),('bottle_swing',260,.22),('bottle_smash',70,.4),
              ('dash',400,.24),('rush_start',800,.2),('rush_hit',220,.1),('final_impact',36,.95),
              ('empty_shake',600,.3))
# Deokho's commands (ATTENTION! / WRONG ANSWER!).  Generated LAST so every older cue keeps its seed.
DEOKHO_COMMAND_CUES = (('whistle_raise',900,.08),('whistle',2900,.42),('kick_whoosh',260,.3),('kick_hit',85,.3),
                       ('question',520,.22),('answer_select',1300,.05),('answer_confirm',880,.12),
                       ('shout',210,.4),('pushup',140,.12),('judgment',95,.3),('stamp_drop',600,.3),
                       ('stamp_slam',36,.9))


def _base(name, freq, duration, rng):
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        pitch = freq*(1+1.8*p if name in ('summon','orbital') else 1-.7*p)
        tone = math.sin(math.tau*pitch*t)
        if name in ('laser','laser_hit','bike_hit','spike','wall','slam','tear'): tone = .55*tone+.45*rng.uniform(-1,1)
        samples.append(int(tone*(1-p)**1.5*6500))
    return samples


def _bellows(name, freq, duration, rng):
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'pressure':      # seamless loop: whole cycles, constant level
            tone = .5*math.sin(math.tau*58*t)+.3*math.sin(math.tau*116*t)+.2*rng.uniform(-1,1)
            samples.append(int(tone*3600)); continue
        if name == 'wrench_ratchet':  # Task 10: three dry ratchet clicks
            click = (t*12.5) % 1
            tone = (math.sin(math.tau*freq*t)*.4+.6*rng.uniform(-1,1)) if click < .12 else 0.0
            samples.append(int(tone*(1-click/.12 if click < .12 else 0)*5200)); continue
        pitch = freq*(1+1.5*p if name == 'speaker_charge' else 1-.6*p)
        tone = math.sin(math.tau*pitch*t)
        if name == 'hammer_hit':      # Task 10: metallic clank (two inharmonic partials + noise)
            tone = .45*tone+.3*math.sin(math.tau*pitch*2.76*t)+.25*rng.uniform(-1,1)
        if name in ('turret_shot','construct','sonic'): tone = .5*tone+.5*rng.uniform(-1,1)
        samples.append(int(tone*(1-p)**1.4*6500))
    return samples


def _fatemeh(name, freq, duration, rng):
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'overload_hum':  # seamless loop: whole cycles, constant level
            tone = .45*math.sin(math.tau*60*t)+.25*math.sin(math.tau*180*t)+.3*rng.uniform(-1,1)*(rng.random()<.3)
            samples.append(int(tone*3400)); continue
        pitch = freq*(1+2.0*p if name in ('bow_charge','circuit_form') else 1-.6*p)
        tone = math.sin(math.tau*pitch*t)
        if name in ('zap','arrow_hit','explosion','wire_plug'):
            # crackle: square-ish buzz plus noise bursts
            tone = .4*(1 if tone > 0 else -1)+.6*rng.uniform(-1,1)
        samples.append(int(tone*(1-p)**1.3*6200))
    return samples


def _deokho(name, freq, duration, rng):
    """Deokho Kim: tactical clicks / electronic pulse (EMP) and deep growls / thuds (dragon)."""
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'emp_arm':          # fast electronic beeps
            tone = math.sin(math.tau*freq*t) * (1 if int(t*16) % 2 == 0 else 0)
        elif name in ('chute', 'dragon_smoke'):   # cloth / smoke whoosh: filtered noise swell
            tone = rng.uniform(-1,1) * math.sin(math.pi*p) * .8
            samples.append(int(tone*4200)); continue
        elif name in ('dragon_roar', 'dragon_charge'):   # growl: low saw + noise + vibrato
            pitch = freq*(1+.35*math.sin(math.tau*7*t))*(1-.3*p)
            tone = .5*((t*pitch) % 1*2-1)+.5*rng.uniform(-1,1)
            samples.append(int(tone*math.sin(math.pi*min(1, p*3))*(1-p)**.6*6800)); continue
        else:
            pitch = freq*(1+1.6*p if name in ('dragon_eyes', 'emp_throw') else 1-.6*p)
            tone = math.sin(math.tau*pitch*t)
            if name in ('emp_pulse', 'dragon_hit', 'dragon_slam', 'landing', 'emp_bounce'):
                tone = .45*tone+.55*rng.uniform(-1,1)
        samples.append(int(tone*(1-p)**1.3*6400))
    return samples


def _deokho_command(name, freq, duration, rng):
    """Drill whistle (trilled pea whistle), shouts, whooshes, the stamp's fall and slam."""
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'whistle':                       # pea whistle: high tone with a fast trill
            pitch = freq*(1+.06*math.sin(math.tau*38*t))
            tone = .8*math.sin(math.tau*pitch*t)+.2*rng.uniform(-1,1)
            env = min(1, p*12)*(1-p)**.4
        elif name in ('kick_whoosh', 'stamp_drop'):  # rising / falling air
            pitch = freq*(1+1.5*p if name == 'stamp_drop' else 1-.4*p)
            tone = .35*math.sin(math.tau*pitch*t)+.65*rng.uniform(-1,1)
            env = math.sin(math.pi*p)
        elif name == 'shout':                      # gruff vocal-ish buzz
            pitch = freq*(1-.25*p)
            tone = .6*((t*pitch) % 1*2-1)+.4*math.sin(math.tau*pitch*2*t)
            env = min(1, p*10)*(1-p)**.8
        else:
            pitch = freq*(1-.5*p)
            tone = math.sin(math.tau*pitch*t)
            if name in ('kick_hit', 'stamp_slam', 'judgment', 'pushup'):
                tone = .45*tone+.55*rng.uniform(-1,1)
            env = (1-p)**1.3
        samples.append(int(tone*env*6400))
    return samples


def _junho(name, freq, duration, rng):
    """Junho: plastic jug thumps, water gulps / sloshing and green energy whooshes."""
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'footsteps':        # four soft steps
            tone = rng.uniform(-1, 1) * max(0.0, 1 - (t*8 % 1)*6)
            samples.append(int(tone*3600)); continue
        if name in ('gulp', 'empty_shake'):   # bubbling water: pitch bursts
            phase = (t*(7 if name == 'gulp' else 14)) % 1
            tone = math.sin(math.tau*freq*(1+phase*1.5)*t) * (1-phase) * (.6 if name == 'gulp' else .3)
            tone += rng.uniform(-1, 1)*.12
            samples.append(int(tone*math.sin(math.pi*p)*7000)); continue
        if name in ('charge', 'dash', 'bottle_swing'):   # rising whoosh
            pitch = freq*(1+2.2*p)
            tone = .4*math.sin(math.tau*pitch*t)+.6*rng.uniform(-1, 1)
            samples.append(int(tone*math.sin(math.pi*p)*6000)); continue
        pitch = freq*(1-.5*p) if name in ('final_impact', 'energy_burst', 'bottle_smash') else freq
        tone = math.sin(math.tau*pitch*t)
        if name in ('final_impact', 'energy_burst', 'bottle_smash', 'rush_hit', 'bottle_place'):
            tone = .4*tone+.6*rng.uniform(-1, 1)
        samples.append(int(tone*(1-p)**1.3*6600))
    return samples


def _bhutta(name, freq, duration, rng):
    """Bhutta: key clicks, an error alarm, digital crunches and dark shadow swells."""
    samples = array('h')
    for i in range(int(22050*duration)):
        t = i/22050; p = t/duration
        if name == 'typing':           # rapid key clicks
            click = (t*26) % 1
            tone = rng.uniform(-1, 1) * max(0.0, 1 - click*9)
            samples.append(int(tone*4200)); continue
        if name == 'syntax_alarm':     # two-tone error beep
            tone = math.copysign(1, math.sin(math.tau*(freq if int(t*8) % 2 == 0 else freq*.75)*t))*.5
        elif name in ('shadow_gather', 'clone_summon'):   # dark swell: low saw + noise
            pitch = freq*(1+.8*p)
            tone = .45*((t*pitch) % 1*2-1)+.4*rng.uniform(-1, 1)
            samples.append(int(tone*math.sin(math.pi*p)*6200)); continue
        else:
            pitch = freq*(1-.5*p)
            tone = math.sin(math.tau*pitch*t)
            if name in ('digital_blast', 'glitch', 'clone_hit', 'clone_vanish'):
                tone = .4*tone+.6*(1 if rng.random() < .5 else -1)*(1 if int(t*3000) % 3 else 0)
        samples.append(int(tone*(1-p)**1.2*6400))
    return samples


class Audio(BaseAudio):
    def __init__(self,enabled=True):
        super().__init__(enabled)
        self._pending = []
        self.master_volume = 1.0
        self.sfx_volume = 1.0
        self.voice_volume = 1.0
        self.bgm_volume = 0.35
        self._last_variant = {}
        self._rng = random.Random()
        self._event_ids = set()
        self._event_order = deque()
        self._duck_reasons = set()
        self._duck_level = 1.0
        self._last_pump = time.monotonic()
        self._channels = []
        self._loops = {}
        self._voice_queue = deque()
        self._voice_channel = None
        self._music = None
        self._music_pending = None
        self._music_deadline = 0.0
        if not enabled: return
        import pygame as pg
        if not pg.mixer.get_init(): return
        pg.mixer.set_num_channels(max(24, pg.mixer.get_num_channels()))
        pg.mixer.set_reserved(1)
        root = Path(__file__).parent / 'assets' / 'audio'
        for folder in ('combat', 'announcer', 'characters'):
            for path in (root / folder).glob('*.wav'):
                try:
                    key = ('voice_' if folder == 'announcer' else '') + path.stem
                    self.sounds[key] = pg.mixer.Sound(str(path))
                except (pg.error, OSError):
                    pass
        for path in (root / 'combat').glob('*.ogg'):
            try:
                self.sounds[path.stem] = pg.mixer.Sound(str(path))
            except (pg.error, OSError):
                pass
        for family in ('punch_swing', 'kick_swing', 'step', 'benoit_skid'):
            variants = [f'{family}_{i}' for i in range(3) if f'{family}_{i}' in self.sounds]
            if variants: self._last_variant[family] = (variants, None)
        for family in ('attack_swing', 'punch_hit', 'kick_hit'):
            variants = [f'{family}_{i}' for i in range(3) if f'{family}_{i}' in self.sounds]
            if variants: self._last_variant[family] = (variants, None)
        # Create several independent, consistent variants from the existing synth.
        for name, freq, duration in (('hit',90,.12), ('block',650,.08)):
            variants = []
            for i in range(4):
                key = f'{name}__{i}'
                self.sounds[key] = pg.mixer.Sound(buffer=_base(name, freq*(.92+i*.05), duration, random.Random(3700+i)))
                variants.append(key)
            self._last_variant[name] = (variants, None)
        rng = random.Random(82)          # one shared stream, consumed in the original order
        self._pending = ([(cue, _base, rng) for cue in BASE_CUES] + [(cue, _bellows, rng) for cue in BELLOWS_CUES]
                         + [(cue, _fatemeh, rng) for cue in FATEMEH_CUES]
                         + [(cue, _deokho, rng) for cue in DEOKHO_CUES]
                         + [(cue, _junho, rng) for cue in JUNHO_CUES]
                         + [(cue, _bhutta, rng) for cue in BHUTTA_CUES]
                         + [(cue, _deokho_command, rng) for cue in DEOKHO_COMMAND_CUES])

    def _build_next(self):
        import pygame as pg
        (name, freq, duration), make, rng = self._pending.pop(0)
        try:
            self.sounds[name] = pg.mixer.Sound(buffer=make(name, freq, duration, rng))
        except pg.error:
            pass

    def pump(self, budget=.004):
        """Build pending cues for at most `budget` seconds (called once per frame)."""
        start = time.perf_counter()
        while self._pending and time.perf_counter() - start < budget:
            self._build_next()
        self.update()

    def set_volume(self, category, value):
        if category not in ('master', 'sfx', 'voice', 'bgm'):
            raise ValueError('Unknown audio category')
        setattr(self, category + '_volume', max(0.0, min(1.0, float(value))))
        for channel, group in self._channels:
            if channel.get_busy():
                channel.set_volume(self.master_volume * getattr(self, group + '_volume'))

    def duck(self, reason, active=True):
        if active: self._duck_reasons.add(reason)
        else: self._duck_reasons.discard(reason)

    def update(self):
        import pygame as pg
        now = time.monotonic()
        dt = min(.1, max(0, now-self._last_pump))
        self._last_pump = now
        self._channels = [(ch, group) for ch, group in self._channels if ch.get_busy()]
        if self._voice_channel and not self._voice_channel.get_busy():
            self._voice_channel = None
        if not self._voice_channel and self._voice_queue:
            self._voice_channel = self._play_one(self._voice_queue.popleft(), 'voice')
        self.duck('voice', bool(self._voice_channel))
        target = .35 if self._duck_reasons else 1.0
        self._duck_level += (target-self._duck_level)*min(1.0, dt*5)
        if pg.mixer.get_init():
            if self._music_pending and now >= self._music_deadline:
                name = self._music_pending
                self._music_pending = None
                self._start_music(name)
            pg.mixer.music.set_volume(self.master_volume*self.bgm_volume*self._duck_level)

    def _play_one(self, name, group='sfx'):
        sound = self.sounds.get(name)
        if sound is None: return None
        if group == 'voice':
            import pygame as pg
            channel = pg.mixer.Channel(0)
            channel.play(sound)
        else:
            channel = sound.play()
        if channel is not None:
            channel.set_volume(self.master_volume * getattr(self, group + '_volume'))
            self._channels.append((channel, group))
        return channel

    def announce(self, name):
        key = 'voice_' + name
        if key in self.sounds:
            self._voice_queue.append(key)

    def music(self, name):
        import pygame as pg
        if not pg.mixer.get_init(): return
        if name == self._music and not self._music_pending: return
        if name == self._music_pending: return
        if self._music is not None:
            pg.mixer.music.fadeout(300)
            self._music_pending = name
            self._music_deadline = time.monotonic() + .3
        else:
            self._start_music(name)

    def _start_music(self, name):
        import pygame as pg
        root = Path(__file__).parent / 'assets' / 'audio' / 'bgm'
        path = root / (name + '.wav')
        if not path.exists(): return
        try:
            pg.mixer.music.stop()
            pg.mixer.music.load(str(path))
            pg.mixer.music.set_volume(self.master_volume*self.bgm_volume*self._duck_level)
            pg.mixer.music.play(-1, fade_ms=400)
            self._music = name
        except (pg.error, OSError):
            self._music = None

    def cleanup(self, keep_voice=False):
        """Stop everything; keep_voice lets an announcer call that is playing (K.O.) finish."""
        kept = [(ch, group) for ch, group in self._channels if keep_voice and group == 'voice']
        for channel, group in self._channels:
            if (channel, group) not in kept:
                channel.stop()
        self._channels = kept
        self.sync_loops(())
        self._voice_queue.clear()
        if not keep_voice:
            self._voice_channel = None
        self._duck_reasons.clear()
        self._event_ids.clear()
        self._event_order.clear()

    def ensure(self, name):
        """Build every cue up to `name` now (generation order keeps the original sounds)."""
        while self._pending and name not in self.sounds and any(cue[0][0] == name for cue in self._pending):
            self._build_next()

    @property
    def ready(self):
        return not self._pending

    def play(self, name, event_id=None):
        fallback = {'attack_swing': 'punch_swing', 'punch_hit': 'hit', 'kick_hit': 'hit'}
        if name in fallback and name not in self._last_variant:
            name = fallback[name]
        if name == 'wrench_ratchet' and 'bellows_ratchet' in self.sounds:
            name = 'bellows_ratchet'
        if event_id is not None:
            if event_id in self._event_ids: return
            self._event_ids.add(event_id)
            self._event_order.append(event_id)
            if len(self._event_order) > 1024:
                self._event_ids.discard(self._event_order.popleft())
        if name not in self.sounds and self._pending:
            self.ensure(name)
        if name in self._last_variant:
            variants, previous = self._last_variant[name]
            name = self._rng.choice([v for v in variants if v != previous])
            family = next((k for k, (v, _) in self._last_variant.items() if v is variants), None)
            if family is not None: self._last_variant[family] = (variants, name)
        self._play_one(name)

    def sync_loops(self,names):
        """Start/stop looping sounds so exactly `names` are sustained (no-op when muted)."""
        wanted=set(names)
        for name in wanted:
            if name not in self.sounds and self._pending:
                self.ensure(name)
        active=getattr(self,'_loops',{})
        for name in list(active):
            if name not in wanted:
                active.pop(name).stop()
        for name in wanted:
            if name not in active and name in self.sounds:
                channel=self.sounds[name].play(loops=-1)
                if channel is not None:
                    channel.set_volume(self.master_volume*self.sfx_volume)
                    active[name]=channel
                    self._channels.append((channel, 'sfx'))
        self._loops=active
