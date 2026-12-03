"""'K.O.!' is called once, on the lethal hit, in keyboard mode and with the board (real game loop)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCRIPT = r'''
import sys
from dataclasses import replace
import pygame as pg
from common import settings as S
from common.protocol import Snapshot
import common.serial_manager as serial
from common.input_manager import Controls
from game1 import app, audio
from game1.combat import DamageEvent, DAMAGE
from game1.renderer import Renderer

mode = sys.argv.pop()
log, live = [], {}

class Board:
    """The board's behaviour: READY -> FIGHT on START_ROUND, ROUND_OVER when a player reaches 0."""
    healthy, error = True, ''
    def __init__(self, port): self.session, self.snapshot = 7, Snapshot(linked=True)
    def start(self): self.snapshot = replace(self.snapshot, state=S.FIGHT, round_id=self.snapshot.round_id + 1)
    def poll(self, now):
        if self.snapshot.state == S.FIGHT and not (self.snapshot.hp1 and self.snapshot.hp2):
            self.snapshot = replace(self.snapshot, state=S.ROUND_OVER, winner=1, wins1=1)
    def hits(self, a, b):
        s = self.snapshot
        self.snapshot = replace(s, hp1=max(0, s.hp1 - DAMAGE[a]), hp2=max(0, s.hp2 - DAMAGE[b]))
    def controls(self): return [Controls(), Controls()]
    def close(self): pass
serial.SerialManager = Board

real_init = app.Session.__init__
def init(self, *a, **k): real_init(self, *a, **k); live['session'] = self
app.Session.__init__ = init
real_announce, real_cleanup = audio.Audio.announce, audio.Audio.cleanup
def announce(self, name):
    live['audio'] = self
    log.append((name, live['session'].flow.state)); real_announce(self, name)
def cleanup(self, *a, **k):
    playing = self._voice_channel is not None and self._voice_channel.get_busy()
    real_cleanup(self, *a, **k)
    if k.get('keep_voice'): log.append(('kept', playing and self._voice_channel.get_busy()))
audio.Audio.announce, audio.Audio.cleanup = announce, cleanup

real_get, frame = pg.event.get, [0]
def get(*a, **k):
    frame[0] += 1
    events, s = list(real_get(*a, **k)), live['session']
    if s.arena is None:
        if frame[0] % 20 == 0: events.append(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, unicode='', mod=0))
        if frame[0] % 20 == 8: events.append(pg.event.Event(pg.KEYUP, key=pg.K_RETURN, mod=0))
    elif s.snapshot.state == S.FIGHT and not s.health.pending:
        s.health.deliver(s.authority, s.mode, [DamageEvent(0, 200)])
    return events
pg.event.get = get
sys.argv = ['game1', '--mode', mode, '--smoke', '1500'] + (['--port', 'COM9'] if mode == 'fpga' else [])
app.run(Renderer, 'test')
print('LOG', log)
'''


class KoSoundTests(unittest.TestCase):
    def calls(self, mode):
        env = dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        out = subprocess.run([sys.executable, '-c', SCRIPT, mode], cwd=ROOT, env=env,
                             capture_output=True, text=True, timeout=180)
        line = next((l for l in out.stdout.splitlines() if l.startswith('LOG ')), None)
        self.assertIsNotNone(line, out.stderr[-2000:])
        return eval(line[4:])

    def test_called_once_at_the_lethal_hit_and_not_cut_off(self):
        for mode in ('keyboard', 'fpga'):
            with self.subTest(mode=mode):
                log = self.calls(mode)
                kos = [state for name, state in log if name == 'ko']
                self.assertEqual(len(kos), 1, log)
                self.assertNotIn('OVER', str(kos[0]).upper())                 # still fighting: the KO blow itself
                self.assertTrue(any(name == 'kept' for name, _ in log), log)   # the round end was noticed


if __name__ == '__main__':
    unittest.main()
