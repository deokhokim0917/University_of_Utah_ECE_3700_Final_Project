"""Shuffled playback of local MP3, OGG and WAV files; no downloads required."""
from pathlib import Path
import random
import pygame

class MusicPlayer:
    def __init__(self, directory, enabled=True):
        self.directory=Path(directory)
        self.enabled=enabled
        self.tracks=[]
        self.index=-1
        self.current=None
        self.volume=0.0
        self.failed=set()
        self.refresh()
        if enabled:self.next_track()

    @property
    def title(self):
        return self.current.stem.replace('_',' ') if self.current else 'Add songs to the music folder'

    def refresh(self):
        self.tracks=sorted(p for p in self.directory.glob('*') if p.is_file() and p.suffix.lower() in ('.mp3','.ogg','.wav'))
        random.Random().shuffle(self.tracks)
        self.index=-1
        self.failed.clear()

    def next_track(self):
        if not self.enabled:return
        if not self.tracks:self.refresh()
        if not self.tracks:return
        previous=self.current
        for _ in range(len(self.tracks)):
            self.index+=1
            if self.index>=len(self.tracks):
                self.tracks=[p for p in self.tracks if p not in self.failed]
                if not self.tracks:break
                random.Random().shuffle(self.tracks)
                self.index=0
                if len(self.tracks)>1 and self.tracks[0]==previous:
                    self.tracks[0],self.tracks[1]=self.tracks[1],self.tracks[0]
            path=self.tracks[self.index]
            if path in self.failed:continue
            try:
                pygame.mixer.music.load(str(path))
                pygame.mixer.music.set_volume(self.volume)
                pygame.mixer.music.play()
                self.current=path
                return
            except (pygame.error,OSError) as exc:
                self.failed.add(path)
                print('Could not play',path.name,':',exc)
        self.current=None
        pygame.mixer.music.stop()

    def update(self,muted,paused,over,dt):
        if not self.enabled:return
        target=0.0 if muted else (.10 if paused or over else .35)
        self.volume+=(target-self.volume)*min(1.0,dt/350)
        pygame.mixer.music.set_volume(self.volume)
        if self.current and not pygame.mixer.music.get_busy():self.next_track()
