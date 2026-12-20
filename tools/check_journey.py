"""End-to-end life tests. Always use a temporary save, never the active game."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"game"),str(ROOT)]
import life,storage,story,journey,contacts
from player import Player

def send(p,number,index):
    p.read_mail(number)
    p.i=p.choices().index("回复")
    p.key("ok",0)
    assert p.page=="reply"
    p.i=index
    p.key("ok",0)
    assert p.store.letter(number)["reply"]==index
    p.go("home")

def check(folder):
    st=storage.Store(folder)
    d=20807
    now=life.start(d)+8*3600
    s=life.fresh(now,127)
    s.update(born=d-26,cash=16300,goal="想把“午后”写上酒单",metDay=d-10)
    contacts.record(s,{"name":"阿衡","role":"修表师傅","bio":"在街边修表。"})
    contacts.record(s,{"name":"小柳","role":"花店店员","bio":"在街边卖花。"})
    s["pending"]=[["cup",d+1,0,42]]
    life.add_item(s,"camera",0) # bought herself, not from home
    life.add_item(s,"scarf",0,True)
    msg={"id":1,"t":now-7200,"phase":2,"seen":True,"messages":[[0,now-7200,"想叫它午后。"],[1,now-5400,"这个名字真好。"]]}
    s["chatOut"]=[msg];s["chatN"]=1
    st.save(s);p=Player(st,now,0);s=p.s
    assert s["keeps"][0][2]=="这个名字真好。" and s["parcel"]==["scarf"]
    assert len(s["links"])==2 and s["road"][1]==0
    assert "cup" not in s["parcel"] and s["cash"]==16300
    p.pulse(life.start(d)+19*3600,0,False)
    assert "围巾" in s["giftEcho"] and "杯" not in s["giftEcho"]
    assert "lastBook" not in s
    p.pulse(life.start(d)+20*3600,0,False)
    book=s["lastBook"];frames=deepcopy(st.letter(book)["album"])
    assert all(journey.week(a[0])==journey.week(d) for a in frames)
    p.read_mail(book);p.i=p.choices().index("看相册");p.key("ok",0)
    assert p.page=="attachment" and p.album_pg==0
    p.key("up",0);assert p.album_pg==len(frames)-1
    p.key("down",0);assert p.album_pg==0
    p.key("ok",0);assert p.page=="mail"
    send(p,book,1)
    p=Player(st,s["at"],99);s=p.s
    before=s["mailN"]
    journey.run(s,d,"album")
    assert s["mailN"]==before and not s["outbox"]
    p.pulse(life.start(d)+21*3600,0,False)
    num=s["road"][4]
    assert "这个名字真好。" in st.letter(num)["body"]
    other=deepcopy(s)
    journey.reply(other,st.letter(num),1)
    life.advance(other,life.start(d+4)+22*3600)
    assert other["path"]=="冷泡茶"
    send(p,num,0)
    assert s["road"][3]==0
    p.pulse(life.start(d+1)+14*3600,1,False)
    assert "搪瓷杯" in s["giftEcho"] and "camera" not in s["used"]
    p.pulse(life.start(d+4)+22*3600,2,False)
    assert s["path"]=="烤橘皮"
    journey.reply(s,st.letter(num),1)
    assert s["road"][3]==-1
    if s["slot"]==story.slot(s["at"]):s["slot"]=-1
    goal=s["goal"]
    assert story.apply(s,{"goal":"养盆薄荷"},story.slot(s["at"]))
    assert s["goal"]==goal and s["wish"]=="养盆薄荷"
    assert "continuity" in story.compact(s)
    p.save()
    handled=set();bonds=set()
    for off in range(5,375):
        p.pulse(life.start(d+off)+22*3600,off*100,False)
        for name,link in s["links"].items():
            bonds.add(link[1])
            if link[3] and link[3] not in handled:
                send(p,link[3],0 if name=="阿衡" else 1);handled.add(link[3])
        if off%30==0:
            p=Player(st,s["at"],55);s=p.s
            assert s["keeps"][0][2]=="这个名字真好。"
    assert s["run"]==1 and s["road"][0]>10 and s["line"] in ("窗口","带教")
    assert {"朋友","有点别扭","和好了","暂时疏远","好友"}.issubset(bonds),bonds
    assert st.letter(book)["album"]==frames and st.letter(book)["reply"]==1
    books=[];events=[];echoes=0
    for m in st.records(0,range(1,s["mailN"]+1)):
        if m.get("thread")=="date":events.append(m["title"])
        if "album" not in m:continue
        books.append(m["d"])
        assert life.weekday(m["d"])==6 and 1<=len(m["album"])<=4
        assert all(journey.week(t)==journey.week(m["d"]) and t<=m["d"] for t,tile,note in m["album"])
        if "还记得你寄来的" in m["body"]:echoes+=1
    assert books==list(range(d,d+375,7)) and echoes>=1,(len(books),echoes)
    assert len(events)==len(set(events)) and len(events)>=4,events
    print("PASS",len(books),"albums",s["road"][1],"shifts",len(events),"dates",len(handled),"answers")


def edge_cases(folder):
    # A Monday with a previous evening draft and an incoming social plan.
    st=storage.Store(folder)
    monday=20808
    t=life.start(monday)+11*3600
    s=life.fresh(t,901)
    s["born"]=monday-24
    contacts.record(s,{"name":"小方","role":"同事"})
    s["metDay"]=monday-8
    st.save(s);p=Player(st,t,901);s=p.s
    s["draft"]=["窗边","小猫躲在窗边。",["好呀。","看到了。"],""]
    other={"title":"临时来信","body":"巷口的树开了花。","replies":["好看。","拍下来吧。"]}
    assert story.apply(s,{"letter":other,"plan":"friend"},story.slot(t))
    life.queue_letter(s,["同一件事","巷口的树开了花！",["好。","嗯。"],""])
    p.save()
    p=Player(st,t,99);s=p.s
    conflict=deepcopy(s)
    conflict["links"]["小方"]=[monday-7,"有点别扭","忘了说要加班。",84,0,3]
    life.advance(conflict,t+4*3600)
    assert conflict["links"]["小方"][1]=="暂时疏远"
    assert conflict.get("walk")!=monday
    short=deepcopy(s);short["cash"]=1
    life.advance(short,t+3600);assert short["gone"]
    life.advance(short,short["gone"]+1)
    assert short["run"]==2 and journey.status(short)
    st.mark_read(s,0,1)
    p.pulse(life.start(monday+1),0,False)
    p=Player(st,s["at"],1);s=p.s
    letters=list(st.records(0,range(1,s["mailN"]+1)))
    titles=[m["title"] for m in letters]
    for title in ("窗边","临时来信","休息日的票根"):assert titles.count(title)==1,titles
    assert "同一件事" not in titles
    assert letters[0]["read"] and letters[0]["reply"]==-1
    assert s["unread"]==s["mailN"]-1
    p.open_book(0);p.book.select(p,monday)
    n=titles.index("窗边")+1;idx=p.book.items.index(n)
    assert p.book.previews(p,0)[idx][0]!="已回信"
    p.read_mail(n);p.i=p.choices().index("回复");p.key("ok",1);p.i=0;p.key("ok",2);p.key("ok",3)
    assert p.book.previews(p,0)[idx][0]=="已回信"
    from encounters import arrive
    test=deepcopy(s)
    test["at"]=life.start(monday+2)+21*3600
    test["people"]=[]
    test["meetPlan"]=[test["at"],"bar","酒吧","未知","客人","略","未见面"]
    test.pop("meetLetter",None)
    arrive(test)
    assert not test["people"] and "meetLetter" not in test
    print("PASS simultaneous drafts, return, friendship, preview and read markers")

if __name__=="__main__":
    with TemporaryDirectory() as root:check(root)
    with TemporaryDirectory() as root:edge_cases(root)
