"""Non-blocking 16 kHz playback on the original Passport's ES8311."""
from array import array
import select
import time
import framebuf
from machine import I2S, Pin
from es8311 import ES8311

FRAMES = 512
# The highest setting is the codec's nominal 0 dB. Music is mastered below the cues.
DAC_VOLUME = (0, 0xa8, 0xb6, 0xbf)


class Voice:
    def __init__(self):
        self.file = self.name = None

    def close(self):
        if self.file:
            self.file.close()
        self.file = self.name = None

    def start(self, name):
        self.close()
        self.file = open('/sounds/' + name + '.wav', 'rb')
        # The game's packer writes canonical mono, 16-bit PCM WAV files.
        self.file.seek(44)
        self.name = name

    def read(self, target, loop):
        if not self.file:
            return 0
        count = self.file.readinto(target) // 2
        if count < FRAMES:
            if loop:
                self.file.seek(44)
                count += self.file.readinto(target[count:]) // 2
                if count != FRAMES:
                    raise ValueError('short music file')
            else:
                self.close()
        return count


class MusicVoice(Voice):
    def __init__(self,output):
        super().__init__()
        self.buf=bytearray(FRAMES//2)
        self.source=framebuf.FrameBuffer(self.buf,1,FRAMES//2,framebuf.GS8)
        self.output=framebuf.FrameBuffer(output,2,FRAMES//2,framebuf.RGB565)
        table=array('h',[0]*256)
        for i in range(256):
            n=i-128;table[i]=max(-32768,min(32767,2*n*abs(n)))
        self.palette=framebuf.FrameBuffer(table,256,1,framebuf.RGB565)

    def start(self,name):
        self.close()
        self.file=open('/sounds/'+name+'.b8','rb')
        self.name=name

    def read(self,target,loop):
        if not self.file:return 0
        count=self.file.readinto(self.buf)
        if count<len(self.buf):
            self.file.seek(0)
            if self.file.readinto(memoryview(self.buf)[count:])+count!=len(self.buf):
                raise ValueError('short music file')
        # Lookup and upsample in native code, leaving Python time for the buttons.
        self.output.blit(self.source,0,0,-1,self.palette)
        self.output.blit(self.source,1,0,-1,self.palette)
        return FRAMES

class Speaker:
    def __init__(self):
        self.output = memoryview(array('h', [0] * FRAMES))
        self.overlay = memoryview(array('h', [0] * FRAMES))
        self.music, self.effect = MusicVoice(self.output), Voice()
        self.codec = self.port = self.poller = None
        self.track = None
        self.volume = 0
        self.offset = self.length = 0
        self.last_write = 0
        self.asleep = self.error = False

    def start(self):
        if self.port:
            return
        self.codec = ES8311()
        self.port = I2S(0, sck=Pin(5), ws=Pin(3), sd=Pin(2), mck=Pin(6),
                        mode=I2S.TX, bits=16, format=I2S.MONO, rate=16000, ibuf=2048)
        self.codec.configure_slave(sample_rate=16000, bits=16)
        self.codec.write_reg(0x32, DAC_VOLUME[self.volume])
        self.codec.mute(False)
        self.poller = select.poll()
        self.poller.register(self.port, select.POLLOUT)
        self.last_write = time.ticks_ms()
        self.error = False

    def close(self):
        self.music.close()
        self.effect.close()
        if self.codec:
            try:
                self.codec.mute(True)
                self.codec.sleep()
            except OSError:
                pass
        if self.port:
            self.port.deinit()
        self.codec = self.poller = self.port = None
        self.offset = self.length = 0

    def failed(self):
        self.error = True
        self.close()

    def configure(self, volume, track):
        old_volume = self.volume
        self.volume, self.track = volume, track
        if not volume or self.asleep:
            self.close()
            return
        try:
            if self.codec and volume != old_volume:
                self.codec.write_reg(0x32, DAC_VOLUME[volume])
            if self.music.name != track:
                self.music.close()
                self.offset = self.length = 0
                if track:
                    self.start()
                    self.music.start(track)
        except (OSError, ValueError, MemoryError):
            self.failed()

    def sleep(self, asleep):
        if asleep != self.asleep:
            self.asleep = asleep
            self.configure(self.volume, self.track)

    def play(self, name):
        if self.asleep or not self.volume:
            return
        if name == 'move' and self.effect.name not in (None, 'move'):
            return
        try:
            self.start()
            self.effect.start(name)
            self.error = False
        except (OSError, ValueError, MemoryError):
            self.failed()

    def mix(self):
        music = self.music.read(self.output, True)
        effect = self.effect.read(self.overlay if music else self.output, False)
        if music and effect:
            # Both tracks are peak-limited at packing time; their sum fits in int16.
            for i in range(effect):
                self.output[i] += self.overlay[i]
        return max(music, effect)

    def pump(self):
        if not self.port:
            return
        try:
            for _ in range(2):
                if self.offset >= self.length:
                    self.offset = 0
                    self.length = self.mix()
                    if not self.length:
                        if time.ticks_diff(time.ticks_ms(), self.last_write) > 1200:
                            self.close()
                        return
                # Polling puts this port into zero-timeout mode. Keep any partial
                # write and finish it on a later button scan or completed LCD strip.
                if not self.poller.poll(0):
                    return
                n = self.port.write(self.output[self.offset:self.length])
                if not n:
                    return
                self.offset += n // 2
                self.last_write = time.ticks_ms()
        except (OSError, ValueError, MemoryError):
            self.failed()
