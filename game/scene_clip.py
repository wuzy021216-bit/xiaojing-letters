"""Stream tiny precomposited pieces. Two reusable buffers retain the outgoing frame."""
import struct

class Clip:
    def __init__(self,path):
        self.file=open(path,"rb")
        try:
            magic,self.count,capacity=struct.unpack(">4sHH",self.file.read(8))
            if magic not in (b"XJF1",b"XJF2") or not 0<self.count<512 or not 0<capacity<=8192:
                raise ValueError("invalid scene clip")
            self.offsets=self.file.read((self.count+1)*4)
            self.groups=self.file.read(((self.count+3)//4+1)*2) if magic==b"XJF2" else None
            self.reader=None
            self.buffers=(memoryview(bytearray(capacity)),memoryview(bytearray(capacity)))
        except Exception:
            self.file.close();raise
        self.bank=0;self.number=-1;self.parts=()

    def release(self):
        if self.reader:
            self.reader.close()
            self.reader=None

    def close(self):
        self.release()
        self.file.close()

    def unpack(self,number,buf):
        # Discard at most three frames after a jump. Only keep the stream
        # between consecutive frames in the same block.
        first=number-number%4
        if self.reader is None or number!=self.number+1 or number==first:
            self.release()
            import deflate,io
            pos,end=struct.unpack_from(">HH",self.groups,(first//4)*2)
            self.file.seek(pos)
            self.reader=deflate.DeflateIO(io.BytesIO(self.file.read(end-pos)),deflate.RAW,11)
            for i in range(first,number):
                a,b=struct.unpack_from(">II",self.offsets,i*4)
                if self.reader.readinto(self.buffers[self.bank][:b-a])!=b-a:raise ValueError("clip seek")
        if self.reader.readinto(buf)!=len(buf):raise ValueError("clip data")
        if number%4==3 or number+1==self.count:self.release()

    def frame(self,number):
        if number==self.number:return self.parts
        if number<0:
            self.release()
            self.number=-1;self.parts=();return ()
        if number>=self.count:raise ValueError("scene frame out of range")
        start,end=struct.unpack_from(">II",self.offsets,number*4)
        self.bank^=1;buf=self.buffers[self.bank][:end-start]
        if self.groups:
            self.unpack(number,buf)
        else:
            if self.file.tell()!=start:self.file.seek(start)
            if self.file.readinto(buf)!=len(buf):raise ValueError("incomplete scene frame")
        parts=[];pos=1
        for _ in range(buf[0]):
            x,y,w,h,ix,iy,iw,ih=struct.unpack_from("8B",buf,pos);pos+=8
            size=w*h*2
            parts.append((x,y,w,h,ix,iy,iw,ih,buf[pos:pos+size]))
            pos+=size
        if pos!=len(buf):raise ValueError("invalid scene rectangles")
        self.number=number;self.parts=tuple(parts)
        return self.parts
