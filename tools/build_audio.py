"""Compose the game's original mono cues and loops for the Passport speaker."""
from array import array
from math import exp, pi, sin, sqrt
from pathlib import Path
import random
import sys
import wave

RATE = 16000
TAU = 2 * pi
OUT = Path(__file__).resolve().parents[1] / 'sounds'


class Recording:
    def __init__(self, seconds):
        self.samples = array('f', [0]) * round(RATE * seconds)

    def note(self, start, pitch, length, gain, voice='pluck', bend=0):
        """MIDI pitch, with a rounded attack and a quiet release at both ends."""
        first = round(start * RATE)
        count = min(round(length * RATE), len(self.samples) - first)
        freq = 440 * 2 ** ((pitch - 69) / 12)
        bright = {'pluck': .34, 'bell': .22, 'bass': .52, 'wood': .65}[voice]
        overtone = 2.71 if voice == 'bell' else 2.0
        decay = {'pluck': 4.2, 'bell': 4.6, 'bass': 3.8, 'wood': 6.2}[voice]
        phase = 0
        for i in range(count):
            u = i / max(1, count)
            phase += TAU * freq * 2 ** (bend * u / 12) / RATE
            envelope = min(1, i / (RATE * .006), (count - 1 - i) / (RATE * .018))
            wavelet = sin(phase) + bright * exp(-4*u) * sin(phase * overtone)
            self.samples[first+i] += gain * exp(-decay*u) * envelope * wavelet

    def rustle(self, start, length, gain, seed, coarse=False):
        rng = random.Random(seed)
        first = round(RATE * start)
        count = min(round(RATE * length), len(self.samples) - first)
        smooth = prior = 0
        for i in range(count):
            u = i / count
            prior, smooth = smooth, .7*smooth + .3*rng.uniform(-1, 1)
            texture = smooth if coarse else (smooth - prior) + .24*smooth
            ripple = .7 + .3 * sin(u * 36 + 2*sin(u*19))
            self.samples[first+i] += gain * texture * ripple * sin(pi*u)**1.5

    def save(self, name, peak):
        scale = peak * 32767 / max(abs(v) for v in self.samples)
        pcm = array('h', (round(v*scale) for v in self.samples))
        if sys.byteorder != 'little':
            pcm.byteswap()
        with wave.open(str(OUT / (name + '.wav')), 'wb') as f:
            f.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            f.writeframes(pcm.tobytes())


def effects():
    # start time, MIDI pitch, duration, strength, timbre, optional pitch glide
    cues = {
        'move': (.065, .28, [(0, 76, .06, .65, 'wood')], []),
        'select': (.16, .38, [(0, 69, .10, .6, 'pluck'), (.05, 76, .10, .5, 'pluck')], []),
        'paper': (.40, .51, [(.23, 74, .16, .10, 'pluck')],
                  [(.00,.15,1.0,31),(.12,.23,.62,94),(.23,.07,.55,3)]),
        'turn': (.20, .38, [], [(0,.16,.8,43),(.10,.08,.42,9)]),
        'stamp': (.31, .56, [(.09, 48, .12, .72, 'wood', -4),(.10, 67, .08, .24, 'wood')],
                  [(0,.09,.56,24),(.08,.095,1.25,12,True),(.21,.08,.30,8)]),
        'transfer': (.42, .54, [(0,76,.18,.5,'bell'),(.075,81,.21,.65,'bell'),(.19,86,.22,.40,'bell')], []),
        'arrival': (.64, .57, [(0,74,.31,.52,'bell'),(.15,78,.28,.47,'bell'),(.30,81,.33,.48,'bell')], []),
        'alert': (.40, .48, [(0,67,.18,.55,'wood'),(.20,64,.19,.50,'pluck')], []),
        'sort_ok': (.23, .50, [(0,57,.09,.7,'wood'),(.07,76,.15,.50,'pluck')], [(.01,.09,.52,39)]),
        'miss': (.19, .36, [(0,63,.17,.65,'wood',-5)], [(.015,.08,.24,13,True)]),
        'jump': (.23, .43, [(0,66,.22,.60,'pluck',12)], [(.015,.13,.27,6)]),
        'slide': (.25, .42, [(0,67,.18,.16,'wood',-8)], [(0,.24,.95,17),(.05,.15,.41,29,True)]),
        'splash': (.26, .40, [(.015,59,.14,.19,'wood',-5)], [(0,.15,1.2,53,True),(.10,.14,.62,37)]),
        'coin': (.28, .58, [(0,83,.13,.64,'bell'),(.052,90,.22,.47,'bell')], []),
        'reward': (.65, .60, [(0,69,.18,.58,'pluck'),(.12,74,.19,.55,'pluck'),(.24,78,.20,.52,'pluck'),
                              (.39,81,.25,.53,'bell'),(.39,74,.24,.24,'pluck')], []),
    }
    for name, (length, peak, notes, noises) in cues.items():
        r = Recording(length)
        for hit in notes:
            r.note(*hit)
        for hit in noises:
            r.rustle(*hit)
        r.save(name, peak)


def theme(name, beat, melody, chords, percussion):
    r = Recording(16 * beat)
    for when, pitch, span in melody:
        r.note(when*beat, pitch, span*beat, .37 if name=='doze' else .48,
               'bell' if name in ('doze','lamplight') else 'pluck')
        if name == 'window' and when < 14:
            r.note((when+.36)*beat, pitch+12, .52*beat, .047, 'bell')
    for bar, chord in enumerate(chords):
        start = 4 * bar
        r.note(start*beat, chord[0]-12, 2.3*beat, .33, 'bass')
        for offset, pitch in zip((.66,1.66,2.66,3.66) if name=='barjazz' else (.5,1.5,2.5,3.5), chord):
            if name=='doze' and offset in (1.5,3.5):continue
            r.note((start+offset)*beat, pitch, .48*beat, .10 if name=='doze' else .19)
        if percussion:
            for tick in range(4):
                r.note((start+tick)*beat, 50 if tick%2==0 else 63, .10, .23, 'wood', -2)
                r.rustle((start+tick+.5)*beat, .045, .25, start+tick+1)
    r.save(name, .23 if name=='window' else .26)

def pack_music(name):
    # Low-pass 16 kHz to 8 kHz, then compand to eight bits for quiet notes.
    with wave.open(str(OUT/(name+'.wav')),'rb') as f:
        samples=array('h',f.readframes(f.getnframes()))
    if sys.byteorder!='little':samples.byteswap()
    packed=bytearray()
    for i in range(0,len(samples),2):
        v=(samples[i-1]+2*samples[i]+samples[(i+1)%len(samples)])//4
        magnitude=min(127,round(sqrt(abs(v)/2)))
        packed.append(128+(magnitude if v>=0 else -magnitude))
    (OUT/(name+'.b8')).write_bytes(packed)

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    effects()
    theme('window', .72,
          [(0,74,1.6),(2,78,.95),(3,76,.8),(4.5,73,1.8),(7,69,.75),
           (8,71,1.4),(10,74,1.1),(11.5,78,.7),(12.5,76,1.1),(14,74,1.85)],
          [(62,66,69,73),(57,64,68,73),(59,66,69,74),(55,62,66,69)], False)
    theme('sorting', .48,
          [(0,74,.7),(1,78,.65),(2.5,81,1),(4,78,1.3),(6,76,.7),(7,73,.7),
           (8,71,.7),(9,74,.7),(10.5,78,1),(12,76,.85),(13.5,73,.8),(15,69,.8)],
          [(62,66,69,74),(57,64,69,73),(59,62,66,71),(57,64,67,73)], True)
    theme('alley', .40,
          [(0,74,.7),(.75,78,.65),(1.5,81,.85),(3,83,.7),(4,81,.8),(5,78,.8),
           (6.5,76,1.1),(8,71,.65),(8.75,74,.6),(9.5,78,.9),(11,81,.8),
           (12,79,.9),(13.5,76,.7),(14.5,73,1.2)],
          [(62,69,74,78),(54,61,66,69),(55,62,67,71),(57,64,69,73)], True)
    theme('doze',.83,[(1,71,2.6),(5,67,1.8),(8,69,2.2),(12,66,2),(15,62,.8)],
          [(55,62,67,71),(52,59,64,67),(54,61,66,69),(50,57,62,66)],False)
    theme('lamplight',.67,[(.5,64,1.4),(2.5,67,.8),(4,71,2.4),(7,69,.7),(9,67,1.6),(12,64,2),(15,62,.8)],
          [(48,55,60,64),(52,59,64,67),(53,60,64,69),(55,62,65,69)],False)
    theme('stroll',.54,[(0,69,.7),(1,72,.8),(2,74,1.4),(4,76,1),(5.5,74,.6),(7,69,.7),
                        (8.5,67,.8),(10,69,1.4),(12,72,1),(13.5,69,1.5)],
          [(53,60,65,69),(50,57,62,65),(55,62,67,71),(48,55,60,64)],False)
    theme('barjazz',.54,[(.66,65,.65),(1.66,68,.8),(3,69,.6),(4.66,72,1.3),(6.66,70,.9),
                         (8,67,1.3),(9.66,65,.85),(11,62,.7),(12.66,64,.6),(14,67,1.6)],
          [(50,57,60,65),(55,59,62,65),(48,55,59,64),(57,61,64,67)],True)
    theme('fair',.43,[(0,72,.75),(1,76,.65),(1.75,79,.8),(3,76,.8),(4,74,.8),(5.5,77,1.2),
                      (8,79,1),(9,81,.65),(10,79,.9),(12,76,1),(13.5,74,.65),(15,72,.8)],
          [(48,55,60,64),(50,57,62,65),(53,60,65,69),(55,62,67,71)],True)
    for name in ('window','sorting','alley','doze','lamplight','stroll','barjazz','fair'):pack_music(name)
    print('15 effects and 8 loops;',sum(p.stat().st_size for p in OUT.glob('*.b8')),'bytes of handheld music')
