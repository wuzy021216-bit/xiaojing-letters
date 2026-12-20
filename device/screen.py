"""Compose finished RGB565 strips in RAM and update only damaged LCD regions."""
import struct,gc
import framebuf
from st7789 import ST7789
from lettering import CELL, STRIDE, GLYPH_BYTES, FONT_FILES, byte_width, codes, code_slot

WIDTH, HEIGHT, BAND = 240, 320, 16
RECT, TEXT, IMAGE, SPRITE, SCENE, ILLUSTRATION, TILE, PHOTO = 0, 1, 2, 3, 4, 5, 6, 7
NARROW_SLOTS, WIDE_SLOTS = 16, 32

def wire_color(color):
    # The framebuffer stores 16-bit words little-endian; the LCD takes them high byte first.
    return ((color & 255) << 8) | (color >> 8)

class Panel(ST7789):
    def _init_display(self):
        super()._init_display()
        # The stock constructor turns the backlight on immediately afterwards.
        # Keep the controller's old pixels invisible until our first full frame.
        self._write(0x28)

    def blit(self,pixels,x,y,width,height):
        # Wi-Fi also uses the native DMA heap. Limit each transfer, keeping one LCD window.
        self._window(x,y,x+width-1,y+height-1)
        self.cs.value(0);self.dc.value(1)
        try:
            for pos in range(0,len(pixels),512):self.spi.write(pixels[pos:pos+512])
        finally:self.cs.value(1)

class Canvas:
    band_height=BAND

    def __init__(self, service=None):
        self.service = service
        self.lcd = Panel()
        self.hide_until_frame()
        try:self.strip=memoryview(bytearray(WIDTH*BAND*2))
        except MemoryError:
            self.band_height=BAND//2
            self.strip=memoryview(bytearray(WIDTH*self.band_height*2))
        self.image_rows = memoryview(bytearray(WIDTH * 4 * 2))
        self.fonts = tuple(open('/art/'+name, 'rb') for name in FONT_FILES)
        slots=NARROW_SLOTS+WIDE_SLOTS
        self.glyph_keys=[-1]*slots
        self.glyph_bits=[bytearray(GLYPH_BYTES) for _ in range(slots)]
        self.glyphs=[framebuf.FrameBuffer(bits, CELL//2 if i<NARROW_SLOTS else CELL,
                                          CELL,framebuf.MONO_HLSB,STRIDE)
                     for i,bits in enumerate(self.glyph_bits)]
        self.sizes = {}
        self.images = []
        self.tile_index=None;self.tile_cache=[]
        self.palette = framebuf.FrameBuffer(bytearray(4), 2, 1, framebuf.RGB565)
        self.previous = None
        self.old_background = None
        self.clip = self.clip_key = None
        self.runner_cache=None
        self.fill(0)

    def hide_until_frame(self):
        self.lcd.bl.value(0)
        self.reveal_panel=self.lcd
        self.previous=None

    def discard_frame(self):
        # A failed strip may already have reached the LCD. Retry from a clean frame.
        self.hide_until_frame()
        self.commands=[]
        if self.clip:self.clip.close();self.clip=self.clip_key=None
        if self.runner_cache:self.runner_cache.close();self.runner_cache=None

    def fill(self, color):
        # Start a frame. Only present() writes to the visible panel.
        self.background = wire_color(color)
        self.commands = []
        self.scene_index = -1
        self.has_runner=False
        self.has_album=False

    def rect(self, x, y, w, h, color):
        if w > 0 and h > 0:
            self.commands.append((RECT, x, y, w, h, wire_color(color)))

    def text(self, x, y, text, color, background):
        if text:
            raw=text.encode()
            self.commands.append((TEXT, x, y, byte_width(raw), CELL, raw,
                                  wire_color(color), wire_color(background)))

    def image_file(self, key):
        for name, stream in self.images:
            if name == key:
                return stream
        if len(self.images) == 2:
            self.images.pop(0)[1].close()
        try:
            stream = open('/art/' + key + '.rgb', 'rb')
        except OSError:
            stream = open('/art/cards.rgb', 'rb')
        head=stream.read(4)
        if head==b'XJR1':
            from room_art import Room
            stream=Room(stream)
            self.sizes[key]=(240,200)
        else:self.sizes[key]=struct.unpack('>HH',head)
        self.images.append((key, stream))
        return stream

    def image(self, key, x, y, kind=IMAGE):
        if kind==IMAGE and (key=='postal_band' or key.startswith('st_')):
            tile=self.small_tile(key)
            if tile:
                w,h,pixels=tile
                self.commands.append((TILE,x,y,w,h,pixels))
                return
        if key not in self.sizes:
            self.image_file(key)
        w, h = self.sizes[key]
        self.commands.append((kind, x, y, w, h, key))

    def small_tile(self,key):
        if self.tile_index is None:
            self.tile_index={}
            try:
                f=open('/art/ui_tiles.idx','rb')
            except OSError:return None
            self.tile_file=f
            if f.read(4)!=b'XJT1':f.close();return None
            count=f.read(1)[0]
            palette=bytearray(32);f.readinto(palette)
            self.tile_palette=framebuf.FrameBuffer(palette,16,1,framebuf.RGB565)
            for _ in range(count):
                name=f.read(f.read(1)[0]).decode()
                self.tile_index[name]=struct.unpack('>BBH',f.read(4))
            self.tile_start=f.tell()
        for name,tile in self.tile_cache:
            if name==key:return tile
        if key not in self.tile_index:return None
        w,h,offset=self.tile_index[key]
        if len(self.tile_cache)>=6:self.tile_cache.pop(0)
        self.tile_file.seek(self.tile_start+offset)
        data=bytearray(w*h//2);self.tile_file.readinto(data)
        tile=(w,h,framebuf.FrameBuffer(data,w,h,framebuf.GS4_HMSB))
        self.tile_cache.append((key,tile))
        return tile

    def sprite(self,key,x,y):
        self.has_runner=True
        self.image(key,x,y,SPRITE)

    def illustration(self,x,y,w,h,ops):
        self.commands.append((ILLUSTRATION,x,y,w,h,ops))

    def album(self,index,x,y,w=192,h=144,sx=0,sy=0):
        self.has_album=True
        if getattr(self,"album_reader",None) is None:
            from album_tiles import Reader
            self.album_reader=Reader()
        self.commands.append((PHOTO,x,y,w,h,index,sx,sy))

    def scene_parts(self,key,frame):
        if self.clip_key!=key:
            if self.clip:self.clip.close()
            self.clip=None;self.clip_key=key
        if frame<0:return self.clip.frame(-1) if self.clip else ()
        if self.clip is None:
            from scene_clip import Clip
            self.clip=Clip('/art/'+key+'.fx')
        return self.clip.frame(frame)

    def scenery(self,key,y,crop,height,frame):
        self.scene_index=len(self.commands)
        self.commands.append((SCENE,0,y,WIDTH,height,key,crop,frame,self.scene_parts(key,frame)))

    def animate(self,key,frame):
        if self.scene_index<0 or self.commands is not self.previous:return False
        old=self.previous[self.scene_index]
        if old[5]!=key or old[7]==frame:return False
        parts=self.scene_parts(key,frame);dy=old[2]
        for x,y,w,h,ix,iy,iw,ih,_ in old[8]:
            area=(x+ix,y+iy,x+ix+iw,y+iy+ih)
            for rect in uncovered(area,parts):self.restore_scene(key,dy,old[6],rect)
        for x,y,w,h,ix,iy,iw,ih,pixels in parts:
            self.lcd.blit(pixels,x,dy+y,w,h)
        self.previous[self.scene_index]=old[:7]+(frame,parts)
        if self.service and (parts or old[8]):self.service()
        return bool(parts or old[8])

    def restore_scene(self,key,dy,crop,rect):
        left,top,right,bottom=rect
        w=right-left;rowbytes=w*2
        rows_per_chunk=len(self.strip)//rowbytes
        stream=self.image_file(key)
        stream.seek(4+(top+crop)*WIDTH*2)
        for first in range(top,bottom,rows_per_chunk):
            end=min(bottom,first+rows_per_chunk);dest=0
            target=self.strip[:rowbytes*(end-first)]
            for y in range(first,end,4):
                count=min(4,end-y);rows=self.image_rows[:count*WIDTH*2]
                stream.readinto(rows);offset=left*2
                for _ in range(count):
                    target[dest:dest+rowbytes]=rows[offset:offset+rowbytes]
                    dest+=rowbytes;offset+=WIDTH*2
            self.lcd.blit(target,left,first+dy,w,end-first)

    def glyph(self, code):
        # Fixed slots never grow a dictionary or allocate a new bitmap mid-strip.
        slot=code%NARROW_SLOTS if 32<=code<127 else NARROW_SLOTS+code%WIDE_SLOTS
        if self.glyph_keys[slot]!=code:
            number, offset = code_slot(code)
            source = self.fonts[number]
            source.seek(offset)
            if source.readinto(self.glyph_bits[slot])!=GLYPH_BYTES:raise OSError('incomplete font')
            self.glyph_keys[slot]=code
        return self.glyphs[slot]

    def mark(self, command, lefts, rights):
        _, x, y, w, h = command[:5]
        left, right = max(0, x), min(WIDTH, x + w)
        top, bottom = max(0, y), min(HEIGHT, y + h)
        if left >= right or top >= bottom:
            return
        height=self.band_height
        for band in range(top // height, (bottom - 1) // height + 1):
            lefts[band] = min(lefts[band], left)
            rights[band] = max(rights[band], right)

    def present(self):
        if not self.has_album and getattr(self,"album_reader",None) is not None:
            self.album_reader.file.close();self.album_reader=None
        if self.has_runner and self.runner_cache is None:
            self.runner_cache=RunnerArt(self.image_rows)
        elif not self.has_runner and self.runner_cache is not None:
            self.runner_cache.close();self.runner_cache=None
        old, new = self.previous, self.commands
        count = HEIGHT // self.band_height
        if old is None or self.old_background != self.background:
            lefts, rights = [0] * count, [WIDTH] * count
        elif old == new:
            self.previous=new
            return
        elif self.runner_cache and self.runner_frame(old,new):
            self.previous=new
            return
        else:
            lefts, rights = [WIDTH] * count, [0] * count
            if len(old) == len(new):
                for a, b in zip(old, new):
                    if a != b:
                        if a[0]==SCENE and b[0]==SCENE and a[:7]==b[:7]:
                            for item in (a,b):
                                for part in item[8]:
                                    self.mark((RECT,part[0],item[2]+part[1],part[2],part[3]),lefts,rights)
                        else:
                            self.mark(a, lefts, rights)
                            self.mark(b, lefts, rights)
            else:
                # An insertion or removal changes command positions. The unchanged
                # prefix and suffix still describe identical pixels outside the damage.
                first, old_end, new_end = 0, len(old), len(new)
                while first < min(old_end, new_end) and old[first] == new[first]:
                    first += 1
                while min(old_end, new_end) > first and old[old_end - 1] == new[new_end - 1]:
                    old_end -= 1
                    new_end -= 1
                for i in range(first, old_end):
                    self.mark(old[i], lefts, rights)
                for i in range(first, new_end):
                    self.mark(new[i], lefts, rights)
        for band in range(count):
            if lefts[band] < rights[band]:
                self.paint_strip(lefts[band], band * self.band_height, rights[band])
                if self.service:self.service()
        self.previous, self.old_background = new, self.background
        if self.reveal_panel is not None:
            self.reveal_panel._write(0x29)
            self.reveal_panel.bl.value(1)
            self.reveal_panel=None
        if self.scene_index<0 and self.clip:
            self.clip.close();self.clip=self.clip_key=None

    def runner_frame(self,old,new):
        fixed=[cmd for cmd in old if cmd[0]!=SPRITE]
        update=[cmd for cmd in new if cmd[0]!=SPRITE]
        if fixed!=update:
            if len(fixed)!=len(update):return False
            labels=[(a,b) for a,b in zip(fixed,update) if a!=b]
            if any(a[0]!=TEXT or b[0]!=TEXT or (40<=a[2]<208) or (40<=b[2]<208) for a,b in labels):
                return False
            # A collected coin and a changing score can occur together. Updating
            # only the changed labels avoids repainting the whole street between them.
            count=HEIGHT//self.band_height;lefts=[WIDTH]*count;rights=[0]*count
            for a,b in labels:self.mark(a,lefts,rights);self.mark(b,lefts,rights)
            for index in range(count):
                if lefts[index]<rights[index]:
                    self.paint_strip(lefts[index],index*self.band_height,rights[index])
                    if self.service:self.service()
        before=[cmd for cmd in old if cmd[0]==SPRITE]
        after=[cmd for cmd in new if cmd[0]==SPRITE]
        boxes=[]
        for cmd in before+after:
            if cmd in before and cmd in after:continue
            _,x,y,w,h,_=cmd
            l,t,r,b=max(0,x),y,min(WIDTH,x+w),y+h
            if r<=l:continue
            # Keep distant obstacles independent of the player while she is jumping.
            i=0
            while i<len(boxes):
                x0,y0,x1,y1=boxes[i]
                if l<=x1+1 and x0<=r+1 and t<=y1 and y0<=b:
                    l,t,r,b=min(l,x0),min(t,y0),max(r,x1),max(b,y1)
                    boxes.pop(i);i=0
                else:i+=1
            boxes.append((l,t,r,b))
        cache=self.runner_cache
        for l,t,r,b in boxes:
            w=r-l;rows=len(self.strip)//(2*w)
            for top in range(t,b,rows):
                bottom=min(b,top+rows);h=bottom-top
                pixels=self.strip[:w*h*2]
                frame=framebuf.FrameBuffer(pixels,w,h,framebuf.RGB565)
                cache.road(frame,l,top,w,h)
                for _,sx,sy,sw,sh,key in after:
                    if sx<r and sx+sw>l and sy<bottom and sy+sh>top:
                        cache.blit_sprite(frame,key,sw,sh,sx-l,sy-top,h)
                self.lcd.blit(pixels,l,top,w,h)
                if self.service:self.service()
        return True

    def paint_strip(self, left, top, right):
        span = right - left
        height=self.band_height;bottom=top+height
        pixels = self.strip[:span * height * 2]
        target = framebuf.FrameBuffer(pixels, span, height, framebuf.RGB565)
        target.fill(self.background)
        for item in self.commands:
            y=item[2];h=item[4]
            if y>=bottom or y+h<=top:continue
            x=item[1];w=item[3]
            if x>=right or x+w<=left:continue
            kind=item[0]
            if kind == RECT:
                target.fill_rect(x - left, y - top, w, h, item[5])
            elif kind==TILE:
                target.blit(item[5],x-left,y-top,-1,self.tile_palette)
            elif kind == TEXT:
                self.palette.pixel(0, 0, item[7])
                self.palette.pixel(1, 0, item[6])
                for code in codes(item[5]):
                    step = CELL//2 if 32<=code<127 else CELL
                    if x + step > left:
                        target.blit(self.glyph(code), x - left, y - top, -1, self.palette)
                    x += step
                    if x >= right:
                        break
            elif kind==SCENE:
                self.copy_image(item,target,pixels,left,top,right,item[6])
                for sx,sy,sw,sh,_,_,_,_,raw in item[8]:
                    if sx<right and sx+sw>left and y+sy<bottom and y+sy+sh>top:
                        target.blit(framebuf.FrameBuffer(raw,sw,sh,framebuf.RGB565),sx-left,y+sy-top)
            elif kind==ILLUSTRATION:
                self.print_slice(item,pixels,left,top,right)
            elif kind==PHOTO:
                self.album_reader.paint(item,pixels,left,top,right,height)
            else:
                if self.runner_cache and (kind==SPRITE or item[5]=="road"):
                    if kind==SPRITE:
                        self.runner_cache.blit_sprite(target,item[5],w,h,x-left,y-top,height)
                    else:self.runner_cache.road(target,left,top,span,height)
                else:self.copy_image(item, target, pixels, left, top, right)
        self.lcd.blit(pixels, left, top, span, height)

    def print_slice(self,item,pixels,left,top,right):
        _,x,y,w,h,ops=item
        x1=max(left,x);y1=max(top,y)
        stride=right-left;offset=((y1-top)*stride+x1-left)*2
        frame=framebuf.FrameBuffer(pixels[offset:],min(right,x+w)-x1,
                                   min(top+self.band_height,y+h)-y1,framebuf.RGB565,stride)
        dx=x-x1;dy=y-y1
        for op in ops:
            kind=op[0];c=wire_color(op[1])
            if kind=="p":frame.poly(dx,dy,op[2],c,True)
            elif kind=="r":frame.fill_rect(dx+op[2],dy+op[3],op[4],op[5],c)
            elif kind=="e":frame.ellipse(dx+op[2],dy+op[3],op[4],op[5],c,True)
            else:frame.line(dx+op[2],dy+op[3],dx+op[4],dy+op[5],c)

    def copy_image(self, item, frame, target, left, top, right, source_top=0):
        kind, x, y, w, h, key = item[:6]
        first, last = max(top, y), min(top + self.band_height, y + h)
        stream = self.image_file(key)
        stream.seek(4 + (source_top+first-y)*w*2)
        size = (last - first) * w * 2
        stride = (right - left) * 2
        dest = (first - top) * stride
        if kind != SPRITE and x == left and w == right - left:
            stream.readinto(target[dest:dest + size])
            return
        start = max(left, x)
        length = (min(right, x + w) - start) * 2
        dest += (start - left) * 2
        batch = len(self.image_rows)//(w*2)
        for y0 in range(first,last,batch):
            height=min(batch,last-y0)
            rows=self.image_rows[:w*height*2]
            stream.readinto(rows)
            if kind==SPRITE:
                source_frame=framebuf.FrameBuffer(rows,w,height,framebuf.RGB565)
                frame.blit(source_frame,x-left,y0-top,wire_color(0xf81f))
            else:
                source=(start-x)*2
                for _ in range(height):
                    target[dest:dest+length]=rows[source:source+length]
                    source+=w*2;dest+=stride

class RunnerArt:
    """Cache sprites in eight-row strips so a fragmented heap can still run the game."""
    HEADROOM=10240
    def __init__(self,scratch):
        gc.collect()
        self.file=open('/art/road.idx','rb')
        colors=bytearray(512);self.file.readinto(colors)
        self.colors=framebuf.FrameBuffer(colors,256,1,framebuf.RGB565)
        self.sprites={};self.scratch=scratch
        # Standing, jumping and sliding never appear together. Reserve one pose,
        # in small pieces, before any of the street and obstacle caches grow.
        shapes=((54,66),(56,65),(63,41))
        self.pose_buffers=[]
        sizes=[2*max(w*max(0,min(8,h-y)) for w,h in shapes) for y in range(0,66,8)]
        if gc.mem_free()>self.HEADROOM+sum(sizes)+1024:
            try:self.pose_buffers=[bytearray(n) for n in sizes]
            except MemoryError:gc.collect()
        self.pose_key=None;self.pose_parts=[]
        self.tile_file=None;self.street_tiles=[];self.next_tile=0
        try:
            self.tile_file=open('/art/road_tiles.idx','rb')
            if self.tile_file.read(4)!=b'XJR1':
                self.tile_file.close();self.tile_file=None
        except OSError:pass
        if self.tile_file:
            # Keep working room for the frame, file reads, sound and incoming messages.
            # Small obstacles bring more benefit than the last few background tiles.
            tile_count=max(0,min(16,(gc.mem_free()-self.HEADROOM-2048)//640))
            for _ in range(tile_count):
                try:
                    raw=bytearray(512)
                    self.street_tiles.append((raw,framebuf.FrameBuffer(raw,32,16,framebuf.GS8)))
                except MemoryError:break
        self.tile_keys=[-1]*len(self.street_tiles)

    def blit_sprite(self,target,key,w,h,x,y,height):
        first=max(0,-y//8);end=min((h+7)//8,(height-y+7)//8)
        if key in ('runner','jump','slide'):
            if self.pose_key!=key:
                self.pose_key=key;self.pose_parts=[]
                if ((h+7)//8<=len(self.pose_buffers) and
                    all(2*w*min(8,h-row)<=len(self.pose_buffers[row//8]) for row in range(0,h,8))):
                    with open('/art/'+key+'.rgb','rb') as f:
                        f.seek(4)
                        for row in range(0,h,8):
                            count=min(8,h-row);buf=self.pose_buffers[row//8]
                            f.readinto(memoryview(buf)[:2*w*count])
                            self.pose_parts.append(framebuf.FrameBuffer(buf,w,count,framebuf.RGB565))
            if not self.pose_parts:
                self.stream_sprite(target,key,w,h,x,y,first,end);return
            parts=self.pose_parts
        else:parts=self.sprites.get(key)
        if parts is None and gc.mem_free()<self.HEADROOM+2*w*h+512:
            parts=();self.sprites[key]=parts
        if parts is None:
            parts=[]
            try:
                with open('/art/'+key+'.rgb','rb') as f:
                    f.seek(4)
                    for row in range(0,h,8):
                        count=min(8,h-row);raw=bytearray(w*count*2);f.readinto(raw)
                        parts.append(framebuf.FrameBuffer(raw,w,count,framebuf.RGB565))
                self.sprites[key]=parts
            except MemoryError:
                del parts[:]
                self.sprites[key]=parts
                gc.collect()
        if not parts:
            self.stream_sprite(target,key,w,h,x,y,first,end)
            return
        for i in range(first,end):target.blit(parts[i],x,y+8*i,wire_color(0xf81f))

    def stream_sprite(self,target,key,w,h,x,y,first,end):
        with open('/art/'+key+'.rgb','rb') as f:
            f.seek(4+first*8*w*2)
            for i in range(first,end):
                count=min(8,h-8*i);raw=self.scratch[:count*w*2];f.readinto(raw)
                target.blit(framebuf.FrameBuffer(raw,w,count,framebuf.RGB565),x,y+8*i,wire_color(0xf81f))

    def road(self,target,left,top,width,height):
        first=max(top,40);end=min(top+height,208)
        if first>=80 and width<160 and self.street_tiles:
            for ty in range((first-80)//16,(end-81)//16+1):
                for tx in range(left//32,(left+width-1)//32+1):
                    key=ty*8+tx
                    if key in self.tile_keys:
                        slot=self.tile_keys.index(key)
                    else:
                        slot=self.next_tile;self.next_tile=(slot+1)%len(self.street_tiles)
                        self.tile_file.seek(4+key*512)
                        self.tile_file.readinto(self.street_tiles[slot][0])
                        self.tile_keys[slot]=key
                    target.blit(self.street_tiles[slot][1],tx*32-left,80+ty*16-top,-1,self.colors)
            return
        self.file.seek(512+(first-40)*WIDTH)
        for row in range(first,end,4):
            rows=min(4,end-row);buf=self.scratch[:rows*WIDTH];self.file.readinto(buf)
            target.blit(framebuf.FrameBuffer(buf,WIDTH,rows,framebuf.GS8),-left,row-top,-1,self.colors)

    def close(self):
        self.file.close()
        if self.tile_file:self.tile_file.close()

def uncovered(area,parts):
    # Most adjacent frames include every old pixel in their margin: one LCD write.
    for x,y,w,h,ix,iy,iw,ih,pixels in parts:
        if x<=area[0] and y<=area[1] and x+w>=area[2] and y+h>=area[3]:return ()
    pending=[area]
    for x,y,w,h,ix,iy,iw,ih,pixels in parts:
        remaining=[]
        for l,t,r,b in pending:
            a,c=max(l,x),min(r,x+w);d,e=max(t,y),min(b,y+h)
            if a>=c or d>=e:remaining.append((l,t,r,b));continue
            if t<d:remaining.append((l,t,r,d))
            if e<b:remaining.append((l,e,r,b))
            if l<a:remaining.append((l,d,a,e))
            if c<r:remaining.append((c,d,r,e))
        pending=remaining
    return pending
