"""Rebuild original cinematic Foley; stdlib only, no downloaded recordings."""
from array import array
import math
from pathlib import Path
import random
import sys
import wave


def generate(root=None):
    root = root or Path(__file__).resolve().parents[1] / 'assets' / 'audio' / 'combat'
    root.mkdir(parents=True, exist_ok=True)
    rate = 22050
    for index, (name, duration) in enumerate((('activate', .38), ('contact', .16),
                                             ('finish', .68), ('lock', .12), ('power', .65))):
        rng = random.Random(370026+index)
        samples = array('h')
        low_noise = 0.0
        for i in range(round(rate*duration)):
            t = i/rate; p = t/duration
            noise = rng.uniform(-1, 1)
            low_noise = .84*low_noise+.16*noise
            if name == 'finish':
                # Fast crack + pitched-down body + decaying low rumble.
                body = math.sin(math.tau*(86*t-36*t*t))
                value = (.52*body*math.exp(-7*t) + .27*noise*math.exp(-50*t)
                         + .55*low_noise*math.exp(-4*t))
            elif name == 'contact':
                value = (.42*math.sin(math.tau*(130*t-160*t*t))+.28*noise)*math.exp(-25*t)
            elif name == 'lock':
                value = .23*math.sin(math.tau*1350*t)*math.sin(math.pi*p)**2
            elif name == 'power':
                # Original nonverbal energy growl, no announcer or imitated voice.
                value = (.35*math.sin(math.tau*65*t)+.20*math.sin(math.tau*132*t)
                         +.5*low_noise)*math.sin(math.pi*p)**.6
            else:
                value = (.28*math.sin(math.tau*(140*t+900*t*t))+.6*low_noise)*math.sin(math.pi*p)**1.3
            # Short edge ramps prevent clicks; conservative peaks leave mixing headroom.
            ramp = min(1, t/.003, (duration-t)/.018)
            samples.append(round(max(-.8,min(.8,value))*ramp*22000))
        if sys.byteorder != 'little': samples.byteswap()
        with wave.open(str(root/f'cinematic_{name}.wav'), 'wb') as output:
            output.setnchannels(1); output.setsampwidth(2); output.setframerate(rate)
            output.writeframes(samples.tobytes())
    return root


if __name__ == '__main__':
    print(generate())
