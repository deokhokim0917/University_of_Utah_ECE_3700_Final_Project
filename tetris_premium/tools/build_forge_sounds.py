"""Synthesize original forge effects. Requires numpy only to regenerate."""
from pathlib import Path
import wave
import numpy as np
ROOT=Path(__file__).resolve().parents[1]/'assets/sfx'
RATE=22050

def write(name,seconds,perfect=False,success=False,fail=False):
 t=np.arange(round(RATE*seconds))/RATE;rng=np.random.default_rng(37)
 attack=np.minimum(1,t/.002)
 if success:
  y=np.zeros_like(t)
  for i,hz in enumerate((523.25,659.25,783.99,1046.5)):
   u=np.maximum(0,t-i*.11);gate=t>=i*.11
   y+=.24*np.sin(2*np.pi*hz*u)*np.exp(-u*7)*gate
 elif fail:
  y=.55*np.sin(2*np.pi*125*t)*np.exp(-t*18)+.12*rng.normal(size=t.size)*np.exp(-t*40)
 else:
  y=.4*np.sin(2*np.pi*170*t)*np.exp(-t*23)
  for i,hz in enumerate((780,1263,1940,2911)):
   y+=.17/(1+i*.4)*np.sin(2*np.pi*hz*t)*np.exp(-t*(8+i*3))
  y+=.18*rng.normal(size=t.size)*np.exp(-t*65)
  if perfect:y+=.20*np.sin(2*np.pi*1568*t)*np.exp(-t*5)
 y*=attack*np.minimum(1,(seconds-t)/.035)
 y=np.tanh(y*1.25);y*=.87/max(.87,np.max(np.abs(y)))
 stereo=np.column_stack((y,y*.97))
 with wave.open(str(ROOT/(name+'.wav')),'wb') as w:
  w.setnchannels(2);w.setsampwidth(2);w.setframerate(RATE);w.writeframes((stereo*32767).astype('<i2').tobytes())
for name,sec,kwargs in [('forge_hit',.40,{}),('forge_perfect',.55,{'perfect':True}),('forge_success',.85,{'success':True}),('forge_fail',.30,{'fail':True})]:write(name,sec,**kwargs)
