"""Encode the desktop game's public resources for the 240x320 LCD and I2S."""
import math
import struct
import sys
import wave
import zlib
from array import array
from pathlib import Path

from PIL import Image
import build_runner_tiles
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT/'art'/'packed'
sys.path.insert(0,str(ROOT/'game'))
from ambient import ICONS

MUSIC = {'window','sorting','alley','doze','lamplight','stroll','barjazz','fair'}
SPRITES = {'runner','jump','slide','puddle','awning','coin','coin_turn'}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def rgb565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def palette(image, n):
    colors = ((image.getpalette() or [])+[0]*(n*3))[:n*3]
    return b''.join(struct.pack('>H',rgb565(*colors[i:i+3])) for i in range(0,n*3,3))


def wire(image, sprite=False):
    data=bytearray(struct.pack('>HH',*image.size))
    samples=image.convert('RGBA').tobytes()
    for r,g,b,a in struct.iter_unpack('4B',samples):
        c=rgb565(r,g,b)
        if sprite:
            if a<128:c=0xf81f
            elif c==0xf81f:c=0xf81e
        data.extend((c>>8,c&255))
    return bytes(data)


def room(raw):
    check(raw[:4]==struct.pack('>HH',240,200),'room')
    blocks=[]
    for pos in range(4,len(raw),1920):
        chunk=raw[pos:pos+1920]
        c=zlib.compressobj(8,zlib.DEFLATED,-10)
        piece=c.compress(chunk)+c.flush()
        check(zlib.decompress(piece,-10)==chunk,'room block')
        blocks.append(piece)
    offsets=[106]
    for block in blocks:offsets.append(offsets[-1]+len(block))
    return b'XJR1'+struct.pack('>51H',*offsets)+b''.join(blocks)


def photographs():
    # Recover the original 144x108 indexed samples from each 192x144 preview.
    # Preview pixels were expanded by nearest-neighbour when the game was made.
    out=bytearray(b'XJP2')
    for i in range(12):
        with Image.open(ART/('letter_photo_%02d.png'%i)) as src:
            check(src.size==(192,144),'photo')
            rgb=src.convert('RGB').load()
            for row in range(12):
                for col in range(6):
                    colors={}
                    codes=[]
                    for y in range(row*9,row*9+9):
                        for x in range(col*24,col*24+24):
                            c=rgb565(*rgb[(x*4+2)//3,(y*4+2)//3])
                            codes.append(colors.setdefault(c,len(colors)))
                    check(len(colors)<=16,'palette in photo '+str(i))
                    out.extend(b''.join(struct.pack('>H',k) for k in colors).ljust(32,b'\0'))
                    out.extend(a*16+b for a,b in zip(codes[::2],codes[1::2]))
    check(len(out)==120964,'photo bank')
    return bytes(out)


def music(path):
    with wave.open(str(path),'rb') as f:
        check((f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,16000),path.name)
        samples=array('h',f.readframes(f.getnframes()))
    if sys.byteorder!='little':samples.byteswap()
    out=bytearray()
    for i in range(0,len(samples),2):
        v=(samples[i-1]+2*samples[i]+samples[(i+1)%len(samples)])//4
        magnitude=min(127,round(math.sqrt(abs(v)/2)))
        out.append(128+(magnitude if v>=0 else -magnitude))
    return bytes(out)


def build(folder):
    art=folder/'art'
    sounds=folder/'sounds'
    art.mkdir()
    sounds.mkdir()
    for path in sorted(ART.glob('*.png')):
        key=path.stem
        if key.startswith('letter_photo_'):continue
        with Image.open(path) as source:
            raw=wire(source,key in SPRITES)
            if key.startswith('room'):raw=room(raw)
            (art/(key+'.rgb')).write_bytes(raw)
            if key=='road':
                image=source.convert('RGB').quantize(256)
                (art/'road.idx').write_bytes(palette(image,256)+image.tobytes())
    build_ui_tiles(art)
    build_runner_tiles.build(art)
    (art/'keepsakes.bin').write_bytes(photographs())
    for name in ['han20.bin','symbols20.bin','chats.bin']+[p.name for p in ART.glob('*.fx')]:
        (art/name).write_bytes((ART/name).read_bytes())
    for path in sorted((ROOT/'sounds').glob('*.wav')):
        if path.stem in MUSIC:(sounds/(path.stem+'.b8')).write_bytes(music(path))
        else:(sounds/path.name).write_bytes(path.read_bytes())

def build_ui_tiles(folder):
    names=['postal_band']+['st_'+key for key,_,_ in ICONS]
    colors={};index=bytearray();pixels=bytearray()
    for name in names:
        raw=(folder/(name+'.rgb')).read_bytes()
        w,h=struct.unpack_from('>HH',raw)
        assert w%2==0 and len(raw)==4+w*h*2
        key=name.encode('ascii');index.append(len(key));index.extend(key)
        index.extend(struct.pack('>BBH',w,h,len(pixels)))
        for pos in range(4,len(raw),4):
            a,b=struct.unpack_from('>HH',raw,pos)
            left=colors.setdefault(a,len(colors));right=colors.setdefault(b,len(colors))
            if max(left,right)>15:raise ValueError('status tile palette exceeds 16 colors')
            pixels.append(left*16+right)
    palette=b''.join(struct.pack('>H',col) for col in colors)
    header=b'XJT1'+bytes([len(names)])+palette.ljust(32,b'\0')
    (folder/'ui_tiles.idx').write_bytes(header+index+pixels)
