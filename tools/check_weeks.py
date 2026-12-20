"""Check calendar navigation and small atomic read receipts on a disposable save."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date
from unittest.mock import patch
import sys
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'game'),str(root)]
import life,storage,weekbook,chat_ui
from player import Player
from desktop import Canvas

def test(tmp):
    epoch=date(1970,1,1)
    mon=(date(2026,12,28)-epoch).days
    assert weekbook.monday(mon+6)==mon and weekbook.span(mon)=='12/28-01/03'
    assert weekbook.monday(mon+7)==mon+7
    base=life.start(mon-29)+8*3600
    st=storage.Store(tmp);s=life.fresh(base,42);st.save(s)
    p=Player(st,base,0)
    v=Canvas()
    p.open_book(1);p.draw(v,0)
    assert not p.book.weeks
    p.key("ok",0);assert p.page=="archive" and p.i==1
    s=p.s
    # 6+ weeks including an empty week, two letters on one day and a Sunday/Monday boundary.
    days=[mon-27,mon-21,mon-9,mon-1,mon,mon,mon+2,mon+3,mon+4,mon+5,mon+6,mon+7]
    for i,d in enumerate(days,1):
        t=life.start(d)+12*3600+i
        life.send_letter(s,d,"测试信"+str(i),"一封普通信",["收到","晚安"])
        s["chatN"]+=1;s["chatUnread"]+=1
        s["chatOut"].append({"id":i,"t":t,"seen":False,"phase":0,
            "messages":[[0,t,"聊天"+str(i)]],"replies":[["一","好"],["二","嗯"],["三","是"]],
            "late":["一","二","三"]})
        st.save(s)
    s["at"]=t
    st.save(s)
    p=Player(storage.Store(tmp),t,0);s=p.s;st=p.store
    before=[(f.name,f.read_bytes()) for f in Path(tmp).glob("save*")]
    for kind in (0,1):
        p.go("archive",kind);p.key("ok",0)
        assert p.page=="weeks" and p.book.weeks[:2]==[mon+7,mon]
        assert p.book.summary[mon]==[7,7]
        for i in range(len(p.book.weeks)+1):
            p.draw(v,0);p.key("down",0)
        assert p.i==0
        p.key("down",0);p.key("ok",0)
        assert p.page=="letters" and len(p.book.items)==7
        order=p.book.items[:]
        assert order==sorted(order,reverse=True)
        for i in range(5):p.draw(v,0);p.key("down",0)
        p.draw(v,0)
        assert s["chatUnread" if kind else "unread"]==12+int(not kind)
        picked=order[5]
        p.key("ok",0);p.draw(v,0)
        if kind:
            assert p.chat_entry['id']==picked and p.s["chatFirst"]==1
            p.key("up",0)
        else:
            assert p.mail["id"]==picked
            p.i=len(p.choices())-1;p.key("ok",0)
        assert p.page=="letters" and p.i==5
        p.draw(v,0)
        p.key("down",0);p.key("down",0);p.key("ok",0)
        assert p.page=="weeks" and p.i==1 and p.book.summary[mon]==[7,6]
        restored=storage.Store(tmp)
        check=restored.load()
        assert check["chatUnread" if kind else "unread"]==11+int(not kind)
        assert restored.chat(picked)["seen"] if kind else restored.letter(picked)["read"]
        assert all((Path(tmp)/name).read_bytes()==data for name,data in before)
        # A failed rename may not change the in-memory read status or durable count.
        with patch.object(storage,"replace",side_effect=OSError("disk full")):
            try:st.mark_read(s,kind,order[0])
            except OSError:pass
            else:raise AssertionError("expected interrupted commit")
        assert st.calendar[kind][3*order[0]-1]==2
        assert storage.Store(tmp).load()["chatUnread" if kind else "unread"]==11+int(not kind)
    p.open_book(1)
    p.key("ok",0);p.key("ok",0);p.key("ok",0)
    assert p.page=="chat_choice"
    p.key("ok",0);p.key("ok",0)
    assert p.page=="letters" and p.i==0
    reboot=storage.Store(tmp);state=reboot.load()
    assert reboot.chat(12)["phase"]==2 and state["chatUnread"]==10
    life.send_letter(state,mon+14,"下周","新内容",["好","收到"])
    reboot.save(state)
    chk=storage.Store(tmp);updated=chk.load()
    assert updated["unread"]==13
    p=Player(chk,updated["at"],0)
    p.open_book(0);assert p.book.weeks[0]==mon+14
    print('PASS week boundaries, dates, paging, focus, save/restart, read-only navigation, interrupted writes, both channels')

if __name__=='__main__':
    with TemporaryDirectory() as tmp:test(tmp)
