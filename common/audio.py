"""Original synthesized sound effects. No downloaded audio assets."""
import math
import random
from array import array

class Audio:
    def __init__(self, enabled=True):
        import pygame
        self.sounds = {}
        if not enabled:
            return
        try:
            pygame.mixer.init(22050, -16, 1, 512)
            rng = random.Random(3700)
            for name, freq, duration in [('hit',90,.12), ('block',650,.08), ('start',440,.25), ('end',220,.45)]:
                samples = array('h')
                for i in range(int(22050*duration)):
                    t = i/22050
                    wave = math.sin(2*math.pi*freq*t*(1-t))
                    if name == 'hit':
                        wave = .6*wave + .4*rng.uniform(-1,1)
                    samples.append(int(wave*(1-t/duration)*6500))
                self.sounds[name] = pygame.mixer.Sound(buffer=samples)
        except pygame.error:
            self.sounds = {}

    def play(self, name):
        if name in self.sounds:
            self.sounds[name].play()
