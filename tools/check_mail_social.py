"""Check cloud-planned introductions, shelf rotation and a third reply on old records."""
import sys
if sys.implementation.name!="micropython":
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"game"))
import life,story,storage,chats,encounters

def check(folder):
    d=20790
    while life.weekday(d)!=2:d+=1
    t=life.start(d)+12*3600
    st=storage.Store(folder);s=life.fresh(t,35);s["born"]=d-8;st.save(s)
    s["shelfday"]=d-1;old=s["shelf"][:]
    windows=story.compact(s)["meet_windows"]
    when=next(w[0] for w in windows if w[1]=="bar")
    person={"name":"阿葵","role":"同班调酒师","scene":"我收柠檬时碰见阿葵，她教我把果皮留成长长一卷。","bio":"收吧台时认识的搭档。","venue":"bar"}
    stamp=story.slot(t)
    data={"shelf":old,"encounter":person,"friend":person,"memory":"阿葵教我削果皮。","goal":"和阿葵聊天",
          "chats":{"today":{"line":"阿葵在这儿。"}},
          "letter":{"title":"太早的信","body":"我和阿葵聊过啦。","replies":["一","二","三"]}}
    assert story.apply(s,data,stamp) and not story.apply(s,data,stamp)
    assert len(set(s["shelf"])-set(old))>=2 and s["shelfday"]==d
    assert not s.get("people") and not s["draft"] and not any("阿葵" in m for m in s["memory"])
    assert "阿葵" not in s["goal"] and not chats.mentions(s["chatPlans"],"阿葵")
    st.save(s);s=st.load();assert not s.get("contactN") and s.get("meetPlan")
    life.advance(s,when-1);assert not s["people"]
    life.advance(s,when);st.save(s);assert s["contactN"]==1 and st.contact(1)[0]=="阿葵"
    life.advance(s,life.start(d+1));st.save(s)
    mail=[m for m in st.recent_letters(1,s["mailN"]) if "阿葵" in m["body"]]
    assert len(mail)==1 and len(mail[0]["choices"])==3 and mail[0]["d"]==d
    assert not encounters.invitations(s)
    rainy=life.fresh(t,12);rainy["born"]=d-8
    when=next(w[0] for w in encounters.invitations(rainy) if w[1]=="lane")
    encounters.plan(rainy,dict(person,venue="lane"))
    rainy["forecast"]=[[when,63,9]]
    life.advance(rainy,when+3600);assert not rainy.get("meetLetter") and not rainy["people"]
    life.advance(rainy,when+3*life.DAY);assert not rainy["people"]
    fair=life.fresh(t,18);fair["born"]=d-8;fair["outing"]=[d,"旧书交换会","胡同书店",14,16]
    encounters.plan(fair,dict(person,venue="outing"));at=fair["meetPlan"][0]
    assert fair["meetPlan"][2]=="胡同书店"
    fair["outing"][2]="街心公园";life.advance(fair,at);assert not fair["people"]
    for live in (False,True):
        oldchat={"phase":0,"messages":[[0,t,"下班了。"]],"replies":[["累吗？","有一点。"],["吃了吗？","吃了。"]],"late":["看到了。","你好呀。"]}
        opts=chats.reply_options(oldchat,live)
        assert len(opts)==len(set(opts))==3 and chats.answer(oldchat,2,live,t+60)
        assert oldchat["messages"][1][2]==opts[2] and len(oldchat["messages"])==(3 if live else 2)
        assert not chats.answer(oldchat,2,live,t+61)
    from player import Player
    oldmail=life.send_letter(s,d,"夜班带饭","收工时还有半盒饭。",["下班辛苦了。","饭还热吗？"])
    oldmail["choices"]=oldmail["choices"][:2];st.save(s)
    p=Player(st,s["at"],35);p.read_mail(oldmail["id"])
    assert len(set(p.mail["choices"]))==3 and p.mail["choices"][:2]==oldmail["choices"]
    p.go("reply",2);p.key("ok",0)
    stored=st.letter(oldmail["id"])
    assert stored["reply"]==2 and stored["choices"][2]==p.mail["choices"][2]
    print("MAIL_SOCIAL_OK real activity, next-day letter, rain cancellation, rotating shelf and three replies")

if __name__=="__main__":
    if sys.implementation.name=="micropython":
        import os,time
        folder="/qa-social-"+str(time.ticks_ms())
        try:check(folder)
        finally:
            for n in os.listdir(folder):os.remove(folder+"/"+n)
            os.rmdir(folder)
    else:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:check(folder)
