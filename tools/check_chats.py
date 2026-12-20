"""Exercise the mailbox, both types of reply, and multi-day saves on PC or Passport."""
import sys, os
BOARD=sys.implementation.name=="micropython"
if not BOARD:
    from pathlib import Path
    from tempfile import TemporaryDirectory
    root=Path(__file__).resolve().parents[1]
    sys.path[:0]=[str(root/"game"),str(root)]
    from desktop import Canvas
else:
    from screen import Canvas
import life,story,chats,storage
from player import Player

def check(folder):
    day=20782;at=life.start(day);t=at+8*3600
    st=storage.Store(folder);p=Player(st,t,53);s=p.s
    script={"minute":720,"line":"咱家的小碗是不是有条蓝边？",
            "replies":[["你还记着呀。","我一眼就能认出来。"],["你最爱用那个。","想起来就想喝汤。"]],
            "late":["刚看到，碗还在呢。","等你回家就拿出来。"],
            "more":["下回盛什么汤？",[["番茄汤。","好，给我多留番茄。"],["你来挑。","我写进菜单里。"]]]}
    event={"title":"旧书市集","place":"小书店","start":14,"end":17}
    bonus=dict(script, line="旧书市集里有一排专门放菜谱的架子。",replies=[["挑中哪本了？","我还在看封面。"],["你想学做什么？","先从蒸鸡蛋开始！"]]);bonus["minute"]=14*60+17
    tomorrow=dict(script, line="我的头发今天终于肯乖乖扎起来了。");tomorrow["minute"]=12*60+35
    bundle={"chats":{"today":script,"tomorrow":tomorrow,"bonus":bonus},"outing":event}
    assert story.apply(s,bundle,story.slot(t))
    booked=[row["at"] for row in s["chatPlans"]]
    assert booked==[at+720*60,at+857*60,at+life.DAY+755*60]
    assert not story.apply(s,bundle,story.slot(t))
    p.save()
    # Choosing the letter icon lists only letters. Nothing is read until selected.
    p.key("up",0);p.key("ok",0);p.key("ok",0)
    assert p.page=="weeks" and s["unread"]==1
    p.key("ok",0)
    assert p.page=="letters" and s["unread"]==1
    p.key("ok",0)
    assert p.page=="mail" and s["unread"]==0
    p.go("home")
    due=booked[0]
    p.pulse(due-1,0);p.pulse(due,1000)
    assert p.page=="chat_notice" and s["chatN"]==s["chatUnread"]==1
    screen=Canvas();p.draw(screen,0)
    p.key("ok",0);p.draw(screen,0);assert p.page=="chat" and s["chatUnread"]==0
    p.key("ok",0);p.draw(screen,0);assert p.page=="chat_choice"
    p.key("down",0);p.key("ok",0);p.draw(screen,0)
    assert st.chat(1)["phase"]==1 and st.chat(1)["messages"][1][2]=="你最爱用那个。"
    p.key("ok",0);p.key("ok",0)
    assert st.chat(1)["phase"]==2 and len(st.chat(1)["messages"])==6
    # Wake two hours after the message, still at the same book fair.
    p=Player(st,booked[1]+7200,3);s=p.s
    assert s["chatN"]==2 and s["last_outing"]==[day,"旧书市集","小书店"] and st.chat(2)["t"]==booked[1]
    p.pulse(s["at"],0);assert p.page=="chat_notice"
    p.key("ok",0);p.key("ok",0);p.draw(screen,0)
    p.key("ok",0);assert st.chat(2)["messages"][1:3]==[[1,s["at"],bonus["replies"][0][0]],[0,s["at"],bonus["replies"][0][1]]]
    p.key("ok",0);assert p.page=="chat_choice"
    p.pulse(at+17*3600,10);assert p.page=="chat"
    p.key("ok",0);p.key("ok",0);assert st.chat(2)["phase"]==2 and st.chat(2)["messages"][-1][0]==1
    p.key("ok",0);assert p.page=="archive" and p.i==1
    p.key("ok",0)
    assert p.page=="weeks" and p.book.kind==1
    p.key("ok",0);assert p.page=="letters"
    p.key("down",0);p.key("ok",0)
    assert p.chat_entry["id"]==1
    p.key("up",0);assert p.page=="letters" and p.i==1
    p.go("home");p.pulse(at+20*3600,0,False);story.apply(s,bundle,story.slot(s["at"]));p.save()
    assert [r["at"] for r in s["chatPlans"]]==booked[2:]
    p=Player(st,at+life.DAY*4+23*3600,12)
    assert p.s["chatN"]==6 and p.s["chatUnread"]==4
    p.s["alerts"]=[];p.pulse(p.s["at"],0)
    assert p.page=="chat_notice";p.key("ok",0)
    assert p.chat_entry["id"]==3 and p.chat_entry["t"]==booked[2]
    assert all(chats.free(p.s,st.chat(i)["t"]) for i in range(1,7))
    assert st.chat(1)["messages"][-1][2]=="好，给我多留番茄。"
    # A missed or cancelled activity never produces a phantom extra message.
    for mode in ("cancel","asleep"):
        v=life.fresh(t,7)
        evt=dict(event)
        if mode=="asleep":evt.update(start=6,end=9)
        story.apply(v,{"outing":evt,"chats":{"today":script,"bonus":bonus}},story.slot(t))
        if mode=="cancel":v.pop("outing")
        life.advance(v,at+23*3600);assert v["chatN"]==1
    # No retrospective mail on installation into an older save.
    legacy=life.fresh(t,8)
    for k in list(legacy):
        if k.startswith("chat"):del legacy[k]
    installed=at+life.DAY*3+8*3600
    chats.enable(legacy,installed);life.advance(legacy,installed);assert legacy["chatN"]==0
    life.advance(legacy,installed+10*3600);assert legacy["chatN"]==1
    # A live notice waits until the game is over. An expired choice must be reselected.
    s=life.fresh(t,9);st.save(s);p=Player(st,t,9)
    story.apply(p.s,{"chats":{"today":script}},story.slot(t));p.save()
    p.go("games");p.key("ok",0);p.key("ok",0);p.pulse(due-1,10);p.pulse(due,20)
    assert p.page=="sort" and p.s["chatUnread"]==1
    p.go("home");p.pulse(due,30);p.key("ok",30);p.key("ok",30);assert p.page=="chat_choice"
    p.pulse(at+17*3600,31);assert p.page=="chat"
    p.key("ok",32);p.key("ok",33);assert len(st.chat(1)["messages"])==2
    # A later desk session cannot reopen an earlier one on the same day.
    monday=day-(life.weekday(day)%7);midnight=life.start(monday)
    s=life.fresh(midnight+11*3600,12)
    s['forecast']=[[midnight+h*3600,0,12] for h in range(24)]
    entry={'t':midnight+12*3600,'phase':0}
    life.advance(s,midnight+13*3600);assert chats.can_reply(s,entry,s['at'])
    life.advance(s,midnight+17*3600);assert life.place(s)=='desk' and not chats.can_reply(s,entry,s['at'])
    late=chats.can_reply(s,entry,midnight+12*3600);assert not late
    if BOARD:
        import gc
        gc.collect();print("CHAT_LCD_FREE",gc.mem_free())
    print("CHAT_OK live branches, missed one-line reply, four offline days, dated activity, inbox, migration and retry")

if BOARD:
    import time
    folder="/qa-chat-"+str(time.ticks_ms());os.mkdir(folder)
    try:check(folder)
    finally:
        for name in os.listdir(folder):os.remove(folder+"/"+name)
        os.rmdir(folder)
else:
    with TemporaryDirectory() as folder:check(folder)
