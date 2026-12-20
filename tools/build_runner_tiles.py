"""Pack the moving part of the street losslessly into 32 by 16 pixel tiles."""
from pathlib import Path

def build(folder):
    street=(folder/'road.idx').read_bytes()[512:]
    assert len(street)==240*168
    packed=bytearray(b'XJR1')
    for top in range(40,168,16):
        for left in range(0,240,32):
            for y in range(top,top+16):
                row=street[240*y+left:240*y+min(240,left+32)]
                packed.extend(row.ljust(32,b'\0'))
    (folder/'road_tiles.idx').write_bytes(packed)

if __name__=='__main__':build(Path(__file__).resolve().parents[1]/'art'/'packed')
