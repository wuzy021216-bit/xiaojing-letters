"""Random-access decompression for the two still room backgrounds."""
import io,struct,deflate

class Room:
    def __init__(self,f):
        self.f=f
        self.pos=0
        self.offsets=f.read(102)
    def close(self):self.f.close()
    def seek(self,pos):
        self.pos=pos-4
    def readinto(self,buf):
        j=0
        while j<len(buf):
            part,skip=divmod(self.pos,1920)
            start,stop=struct.unpack_from(">HH",self.offsets,part*2)
            self.f.seek(start)
            size=min(1920-skip,len(buf)-j)
            reader=deflate.DeflateIO(io.BytesIO(self.f.read(stop-start)),deflate.RAW,10)
            try:
                if skip:reader.read(skip)
                if reader.readinto(buf[j:j+size])!=size:raise ValueError("room strip")
            finally:reader.close()
            j+=size
            self.pos+=size
        return j
