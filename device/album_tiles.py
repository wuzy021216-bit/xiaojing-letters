"""Decode one horizontal row of an album photo. The original C3 uses mpy-cross -march=rv32imc."""
import framebuf
import micropython

@micropython.viper
def expand_row(source:ptr8, expanded:ptr8):
    # Input is six 140-byte tiles. Each has a 32-byte palette and 24 x 9 packed pixels.
    # The display needs 32 x 12 per tile, with the same nearest-neighbour sampling as the PC.
    dest=0
    for tile in range(6):
        for y in range(12):
            pos=tile*140+32+((3*y+1)>>2)*12
            for group in range(4):
                ab=source[pos];cd=source[pos+1];ef=source[pos+2]
                expanded[dest]=ab
                expanded[dest+1]=((ab&15)<<4)|(cd>>4)
                expanded[dest+2]=((cd&15)<<4)|(ef>>4)
                expanded[dest+3]=ef
                pos+=3;dest+=4

class Reader:
    def __init__(self):
        self.source=bytearray(840);self.expanded=bytearray(1152)
        source=memoryview(self.source);expanded=memoryview(self.expanded)
        self.tiles=[]
        for col in range(6):
            palette=framebuf.FrameBuffer(source[col*140:col*140+32],16,1,framebuf.RGB565)
            tile=framebuf.FrameBuffer(expanded[col*192:(col+1)*192],32,12,framebuf.GS4_HMSB)
            self.tiles.append((tile,palette))
        self.file=open("/art/keepsakes.bin","rb")
        if self.file.read(4)!=b"XJP2":
            self.file.close();raise ValueError("照片文件不完整")
        self.last=-1

    def paint(self,item,pixels,left,top,right,height):
        _,x,y,w,h,photo,sx,sy=item
        x0=max(x,left);y0=max(y,top);x1=min(x+w,right);y1=min(y+h,top+height)
        pitch=right-left;offset=2*((y0-top)*pitch+x0-left)
        dest=framebuf.FrameBuffer(pixels[offset:],x1-x0,y1-y0,framebuf.RGB565,pitch)
        ox=x-sx-x0;oy=y-sy-y0
        first=(-ox)//32;last=(x1-x0-1-ox)//32
        for row in range((-oy)//12,(y1-y0-1-oy)//12+1):
            key=photo*12+row
            if self.last!=key:
                if key!=self.last+1:self.file.seek(4+840*key)
                if self.file.readinto(self.source)!=840:raise OSError("照片文件不完整")
                expand_row(self.source,self.expanded);self.last=key
            for col in range(first,last+1):
                tile,palette=self.tiles[col]
                dest.blit(tile,col*32+ox,row*12+oy,-1,palette)
