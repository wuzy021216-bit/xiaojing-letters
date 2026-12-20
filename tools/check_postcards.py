"""Exercise real mailbox navigation and fingerprint only the illustration, excluding its caption."""
import os,sys,hashlib,binascii
BOARD=sys.implementation.name=="micropython"
if BOARD:
    import time,gc
    from screen import Canvas
else:
    from pathlib import Path
    from tempfile import TemporaryDirectory
    root=Path(__file__).resolve().parents[1]
    sys.path[:0]=[str(root/"game"),str(root)]
    from desktop import Canvas
import storage,life,story,postcards
from player import Player

def photo(p,v,number):
    p.read_mail(number);p.i=p.choices().index("看附件");p.key("ok",0)
    assert p.page=="attachment"
    if BOARD:v.previous=None
    p.draw(v,0)
    if BOARD:
        return binascii.hexlify(v.lcd.digest.digest())
    tile=v.frame.crop((15,57,223,213));pixels=bytearray()
    for r,g,b in (tile.get_flattened_data() if hasattr(tile,"get_flattened_data") else tile.getdata()):
        n=(r>>3)<<11|(g>>2)<<5|(b>>3)
        pixels.extend((n>>8,n&255))
    return binascii.hexlify(hashlib.sha256(pixels).digest())

class Capture:
    def __init__(self,real):self.real=real
    def blit(self,pixels,x,y,w,h):
        if y==0:self.digest=hashlib.sha256()
        if x==0 and w==240:
            for row in range(max(y,57),min(y+h,213)):
                start=((row-y)*w+15)*2;self.digest.update(pixels[start:start+416])
        self.real.blit(pixels,x,y,w,h)

def run(folder):
    st=storage.Store(folder);now=life.start(20782)+8*3600;day=life.dayof(now)
    s=life.fresh(now,55)
    life.send_letter(s,day,"冰水脚","收工后先烧热水。",["好","知道了"])
    life.send_letter(s,day,"收工回来","收工回屋已过两点，进门摸到你们寄来的围巾。",["好","知道了"],"room")
    for m in s["outbox"]:
        m.pop("print",None);m["read"]=True
    s["unread"]=0;s.pop("letterPlates");st.save(s)
    p=Player(st,now,55);v=Canvas()
    if BOARD:v.lcd=Capture(v.lcd)
    h1=photo(p,v,1);h3=photo(p,v,3)
    assert h1!=h3 and st.letter(1)["print"]["plate"]=="rice_shop" and st.letter(3)["print"]["plate"]=="night_scarf"
    print("OLD_PRINTS",h1.decode(),h3.decode())
    p.read_mail(2);assert "看附件" not in p.choices() and not st.letter(2).get("print")
    p=Player(st,now+1,99);assert photo(p,v,3)==h3 and p.s["unread"]==0
    # The test letter was created at 08:00, delivered at midnight with its original art brief.
    shape=[[1,1,10,10,60,69],[3,3,35,50,75,50,73,15],[2,0,45,50,70,22],[0,2,12,74,76,81]]
    obj={"letter":{"title":"纸鹤","body":"窗边放着我刚叠好的纸鹤。","replies":["好看。","收好啦。"],"picture":"desk",
                   "art":{"focus":"刚叠好的纸鹤","subject":"sketch","shapes":shape}}}
    assert story.apply(p.s,obj,story.slot(now));p.save()
    s=st.load();assert s["draft"][4]["shapes"]==shape
    life.advance(s,life.start(day+1));st.save(s)
    p=Player(st,s["at"],12)
    m=st.letter(4);assert m["print"]["shapes"]==shape and m["d"]==day
    draw=photo(p,v,4);assert draw not in (h1,h3)
    def add(title,body,pic="room",art=None):
        m=life.send_letter(p.s,day,title,body,["好","嗯"],pic,art=art);p.save();return m
    scarf=add("收工回来","收工回屋已过两点，进门摸到你们寄来的围巾。")
    assert scarf["print"]["subject"]=="scarf" and not scarf["print"].get("plate")
    assert photo(p,v,scarf["id"])!=h3
    examples=(("雪景","我用旧相机拍了巷口的雪景。","street"),
              ("一口茶","桌上的茉莉花茶还有点热。","tea"),("一页手记","我把手记摊在书桌上。","book"))
    for title,body,subject in examples:
        m=add(title,body)
        assert m["print"]["subject"]==subject
        photo(p,v,m["id"])
    m=add("休息日的票根","今天出去散步，约的是小林。留了张票给你。","ticket")
    assert m["print"]["stub"]=="小林";photo(p,v,m["id"])
    m=add("一样新东西","我寄来的那页纸上留了个问号。","desk",{"subject":"sketch","focus":"编的焦点","shapes":shape})
    assert "shapes" not in m["print"];photo(p,v,m["id"])
    # Even repeated samples have visibly different pixels inside the picture.
    seen=set()
    for i in range(4 if BOARD else 36):
        m=add("冰块的声音","我多摇了两下冰，今天的冰块声音很好听。","bar")
        sig=photo(p,v,m["id"]);assert sig not in seen
        seen.add(sig)
    # Reproduce opening the runner directly after an attachment and a chat reply.
    from chat_ui import show_entry
    number=p.s["chatN"]+1;t=p.wall_time-life.DAY
    chat={"id":number,"t":t,"kind":1,"seen":True,"phase":0,"messages":[[0,t,"杯垫我收了。"]],
          "late":["写的什么？","收好啦。","回来一起看。"]}
    p.s["chatN"]=number;p.s["chatOut"].append(chat);p.save()
    p.go("chat");show_entry(p,chat,True);p.draw(v,0);p.key("ok",0)
    assert p.page=="chat_choice";p.i=2;p.draw(v,0);p.key("ok",0);p.draw(v,0)
    assert st.chat(number)["messages"][-1][2]=="回来一起看。"
    p.go("games",1);p.key("ok",0);p.key("ok",0);p.draw(v,0)
    for i in range(9):
        p.game["shape"]=i%2;p.game["x"]=(180-i*12)*1000
        p.game["action"]=i%3-1;p.game["time"]=320;p.game["action_at"]=0;p.draw(v,i*50)
    if BOARD:
        assert v.album_reader is None
        gc.collect();print("AFTER_PRINT_CHAT_RUNNER_HEAP",gc.mem_free())
    print("PRINTS_OK old save, text-only letter, delayed delivery, off-grid prints, unique pixels, stable reopening")

if BOARD:
    folder="/qa-prints-"+str(time.ticks_ms());os.mkdir(folder)
    try:run(folder)
    finally:
        for name in os.listdir(folder):os.remove(folder+"/"+name)
        os.rmdir(folder)
else:
    with TemporaryDirectory() as folder:run(folder)
