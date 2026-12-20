"""Keyboard player. The same Player and life modules run on the ESP32."""
import sys,time,os,threading,queue,subprocess,random
from pathlib import Path
import tkinter as tk
from PIL import Image,ImageDraw,ImageTk
import requests
import settings_pc
from desktop_audio import DesktopAudio

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"game"))
import life,story,storage,ambient,openai_pc
from player import Player
from lettering import CELL,GLYPH_BYTES,FONT_FILES,advance,font_slot

def rgb(n):
    return ((n>>11)*255//31,((n>>5)&63)*255//63,(n&31)*255//31)

class Canvas:
    def __init__(self):
        self.frame=Image.new("RGB",(240,320)); self.d=ImageDraw.Draw(self.frame)
        packed=ROOT/"art"/"packed"
        self.fonts=[(packed/name).read_bytes() for name in FONT_FILES]
        self.glyphs={}
        self.art={}
        for file in (ROOT/"art"/"packed").glob("*.png"):
            with Image.open(file) as source:
                self.art[file.stem]=source.convert('RGBA' if 'A' in source.getbands() else 'RGB')
        # The baked patches and their underlying scene use the same LCD palette.
        rgb5=[(v>>3)*255//31 for v in range(256)];rgb6=[(v>>2)*255//63 for v in range(256)]
        for name in ("lane","bar","desk","sleep","room")+tuple(ambient.DAY_VARIANTS.values())+tuple(ambient.NIGHT_VARIANTS.values()):
            self.art[name]=self.art[name].point(rgb5+rgb6+rgb5)
        self.clip=None;self.clip_key=None;self.scene_key=None
    def rect(self,x,y,w,h,c): self.d.rectangle((x,y,x+w-1,y+h-1),fill=rgb(c))
    def fill(self,c):
        self.scene_key=None;self.rect(0,0,240,320,c)
    def text(self,x,y,t,c,b):
        for ch in str(t):
            step=advance(ch)
            if ch not in self.glyphs:
                number,offset=font_slot(ch)
                mask=Image.frombytes('1',(CELL,CELL),self.fonts[number][offset:offset+GLYPH_BYTES])
                self.glyphs[ch]=mask.crop((0,0,step,CELL))
            box=(x,y,x+step,y+CELL)
            self.frame.paste(rgb(b),box)
            self.frame.paste(rgb(c),box,self.glyphs[ch]); x+=step
    def present(self):
        if self.scene_key is None and self.clip:
            self.clip.close();self.clip=self.clip_key=None
    def image(self,key,x,y):
        pic=self.art.get(key,self.art["cards"]); self.frame.paste(pic,(x,y))
    def sprite(self,key,x,y):
        pic=self.art[key];self.frame.paste(pic,(x,y),pic.getchannel('A'))

    def album(self,index,x,y,w=192,h=144,sx=0,sy=0):
        pic=self.art["letter_photo_%02d"%index]
        self.frame.paste(pic.crop((sx,sy,sx+w,sy+h)),(x,y))

    def illustration(self,x,y,w,h,ops):
        tile=Image.new("RGB",(w,h));draw=ImageDraw.Draw(tile)
        for op in ops:
            kind=op[0];c=rgb(op[1])
            if kind=="p":draw.polygon(list(op[2]),fill=c)
            elif kind=="l":draw.line(op[2:],fill=c)
            else:
                a,b,u,v=op[2:]
                if kind=="r":draw.rectangle((a,b,a+u-1,b+v-1),fill=c)
                else:draw.ellipse((a-u,b-v,a+u,b+v),fill=c)
        self.frame.paste(tile,(x,y))

    def city_parts(self,key,frame):
        if key!=self.clip_key:
            if self.clip:self.clip.close()
            self.clip=None;self.clip_key=key
        if frame<0:return ()
        if self.clip is None:
            from scene_clip import Clip
            self.clip=Clip(str(ROOT/"art"/"packed"/(key+".fx")))
        return self.clip.frame(frame)

    def paint_parts(self,parts):
        for x,y,w,h,ix,iy,iw,ih,raw in parts:
            tile=Image.new("RGB",(w,h))
            tile.putdata([rgb((raw[i]<<8)|raw[i+1]) for i in range(0,len(raw),2)])
            self.frame.paste(tile,(x,y+self.scene_y))

    def scenery(self,key,y,crop,height,frame):
        self.scene_key=key;self.scene_y=y;self.crop=crop;self.city_frame=frame
        self.frame.paste(self.art[key].crop((0,crop,240,crop+height)),(0,y))
        self.parts=self.city_parts(key,frame);self.paint_parts(self.parts)

    def animate(self,key,frame):
        if key!=self.scene_key or frame==self.city_frame:return False
        previous=self.parts;parts=self.city_parts(key,frame)
        for x,y,w,h,ix,iy,iw,ih,raw in previous:
            left=x+ix;top=y+iy+self.crop
            self.frame.paste(self.art[key].crop((left,top,left+iw,top+ih)),(left,y+iy+self.scene_y))
        self.paint_parts(parts);self.parts=parts;self.city_frame=frame
        return bool(previous or parts)

class Desktop:
    def __init__(self,win):
        self.win=win; self.canvas=Canvas(); self.img=tk.Label(win,borderwidth=0); self.img.pack()
        self.photo=None
        win.title("小鲸来信 · 北京 | ↑ ↓ 选择 · 回车确认")
        self.folder=settings_pc.FOLDER/"pc-save"; self.folder.mkdir(parents=True,exist_ok=True)
        self.store=storage.Store(str(self.folder)); self.player=Player(self.store,int(time.time()),random.randrange(2**29),True)
        self.audio=DesktopAudio(ROOT/"sounds");self.player.attach_audio(self.audio)
        self.offset=max(0,self.player.s["at"]-int(time.time()))
        self.q=queue.Queue(); self.busy=False; self.retry=0
        self.player.sync=self.sync; self.player.nextday=self.nextday; self.player.toggle=self.toggle
        self.player.setup=lambda:subprocess.Popen([sys.executable.replace("python.exe","pythonw.exe"),str(ROOT/"settings_pc.py")],cwd=ROOT)
        self.player.offline=self.player.s.get("pc_offline",True)
        if self.player.offline: self.player.s["syncmsg"]="离线试玩"
        self.sleeping=False;self.held=set();self.wake_at=None
        self.player.power=self.power
        for key,name in (("Up","up"),("Down","down"),("Return","ok"),("space","ok")):
            win.bind("<KeyPress-"+key+">",lambda ev,n=name:self.press(n))
            win.bind("<KeyRelease-"+key+">",lambda ev,n=name:self.release(n))
        win.bind("<FocusOut>",lambda ev:self.clear_keys())
        win.protocol("WM_DELETE_WINDOW",self.close)
        self.update()
    def ms(self): return int(time.monotonic()*1000)
    def now(self): return int(time.time())+self.offset
    def clear_keys(self):
        self.held.clear();self.wake_at=None
    def press(self,key):
        if key in self.held:return
        self.held.add(key);ms=self.ms()
        if self.sleeping:
            if key!="up":self.wake_at=None;return
            if self.wake_at is None or ms-self.wake_at>1300:self.wake_at=ms;return
            self.player.pulse(self.now(),ms,False)
            self.sleeping=False;self.wake_at=None;self.audio.asleep=False;self.player.go("home");return
        self.player.key(key,ms)
    def release(self,key):
        self.held.discard(key)
    def power(self,action):
        self.player.save()
        if action=="restart":
            subprocess.Popen([sys.executable,str(ROOT/"desktop.py")],cwd=ROOT);self.close();return
        self.sleeping=True;self.wake_at=None;self.audio.asleep=True;self.audio.close()
        self.photo=ImageTk.PhotoImage(Image.new("RGB",(480,640)))
        self.img.configure(image=self.photo)
    def nextday(self):
        self.offset+=life.DAY; self.player.pulse(self.now(),self.ms(),False); self.retry=0
    def toggle(self):
        p=self.player;p.offline=not p.offline;p.s["pc_offline"]=p.offline
        p.s["syncmsg"]="断网演练" if p.offline else "等待联网"; self.retry=0;p.save()
    def sync(self,manual=False):
        p=self.player;s=p.s; stamp=story.slot(self.now())
        if p.offline:
            if manual:s["syncmsg"]="离线中，请先切换联网"
            return
        if s["gone"] or self.busy: return
        if stamp==s["slot"]:
            s["syncmsg"]="本时段已更新";return
        if not manual and time.monotonic()<self.retry: return
        self.retry=time.monotonic()+3600
        conf=settings_pc.load_settings(); self.busy=True;s["syncmsg"]="正在更新北京生活"
        context=story.compact(s); context["old_memories"]=self.store.recall(s); run=s["run"]; day=life.dayof(self.now())
        def work():
            forecast=None; result=None; label="";generated=False
            try:
                if abs(self.offset)<3600:
                    ans=requests.get(story.WEATHER_URL,timeout=12,allow_redirects=False);ans.raise_for_status()
                    forecast=ans.json(); temp={"forecast":[]};story.apply_weather(temp,forecast)
                    context["next_weather"]=temp["forecast"];context["weather"]=life.weather(temp,self.now())
            except Exception: pass
            try:
                if conf.get("key"):
                    res=openai_pc.submit(story.MODEL_URL,story.story_request(context),conf["key"])
                    res.raise_for_status();result=story.decode(openai_pc.result(res),context.get("bubble_target"),context.get("chat_day"));generated=True
                else:
                    sample=life.SAMPLES[day%len(life.SAMPLES)]
                    result={"letter":{"title":sample[0],"body":sample[1],"replies":sample[2:4],"picture":sample[4]}}
                    label="电脑本地示例"
            except Exception as exc: label="更新失败，保留本地生活："+type(exc).__name__[:15]
            self.q.put((stamp,run,forecast,result,label,generated))
        threading.Thread(target=work,daemon=True).start()
    def update(self):
        p=self.player
        if self.sleeping:self.win.after(55,self.update);return
        p.pulse(self.now(),self.ms())
        if not self.q.empty():
            stamp,run,weather,data,label,generated=self.q.get();self.busy=False
            if not p.offline and run==p.s["run"] and stamp==story.slot(p.s["at"]):
                if weather: story.apply_weather(p.s,weather)
                if data and story.apply(p.s,data,stamp,update_dialogue=generated):p.refresh_sound()
                if label: p.s["syncmsg"]=label
                p.save()
        if p.s["slot"]!=story.slot(p.s["at"]): self.sync()
        ms=self.ms();changed=p.dirty
        if changed:p.draw(self.canvas,ms)
        else:changed=p.animate(self.canvas,ms)
        if changed:
            frame=self.canvas.frame.resize((480,640),Image.Resampling.NEAREST)
            if self.photo is None:
                self.photo=ImageTk.PhotoImage(frame);self.img.configure(image=self.photo)
            else:self.photo.paste(frame)
        self.win.after(16 if p.page=="home" else 35,self.update)
    def close(self):
        self.audio.close();self.player.save();self.win.destroy()

if __name__=="__main__":
    root=tk.Tk(); app=Desktop(root);root.mainloop()
