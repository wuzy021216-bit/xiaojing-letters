"""Two local playback channels, one for the scene and one for the latest action."""
import os
import time


class DesktopAudio:
    def __init__(self, folder):
        self.folder = folder
        self.mixer = None
        self.error = False
        self.asleep = False
        self.volume = 0
        self.track = self.current = None
        self.wanted_track = None
        self.retry_after = 0
        self.effects = {}
        os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

    def start(self):
        if self.mixer:
            return True
        if time.monotonic() < self.retry_after:
            return False
        try:
            from pygame import mixer
            mixer.init(frequency=16000, size=-16, channels=1, buffer=512)
            self.effect = mixer.Channel(0)
            self.score = mixer.Channel(1)
            self.mixer = mixer
            self.error = False
        except (ImportError, OSError, RuntimeError):
            self.error = True
            self.retry_after = time.monotonic() + 5
        return bool(self.mixer)

    def configure(self, volume, track):
        self.volume, self.wanted_track = volume, track
        if not volume or self.asleep:
            self.close()
            return
        if not self.start():
            return
        gain = (0, .27, .60, 1.0)[volume]
        self.effect.set_volume(gain)
        self.score.set_volume(gain)
        if track != self.track:
            self.score.stop()
            self.track = None
            if track:
                try:
                    music = self.mixer.Sound(str(self.folder / (track + '.wav')))
                    self.score.play(music, loops=-1)
                    self.track = track
                    self.error = False
                except (FileNotFoundError, OSError, RuntimeError):
                    self.error = True

    def play(self, name):
        if not self.volume or self.asleep:
            return
        if not self.mixer:
            self.configure(self.volume, self.wanted_track)
            if not self.mixer:
                return
        if name == 'move' and self.effect.get_busy() and self.current != 'move':
            return
        try:
            if name not in self.effects:
                self.effects[name] = self.mixer.Sound(str(self.folder / (name + '.wav')))
            self.current = name
            self.effect.play(self.effects[name])
            self.error = False
        except (FileNotFoundError, OSError, RuntimeError):
            self.error = True

    def close(self):
        if self.mixer:
            self.mixer.stop()
            self.effects.clear()
            self.mixer.quit()
            self.mixer = None
        self.track = self.current = None
