"""Run the same directory, navigation and recovery checks on PC and on the pendant."""
import os, sys
BOARD = sys.implementation.name == "micropython"
if BOARD:
    import gc, time
    from screen import Canvas
else:
    from pathlib import Path
    from tempfile import TemporaryDirectory
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "game"), str(root)]
    from desktop import Canvas
import contacts, life, storage, story
from player import Player


def run(folder):
    st = storage.Store(folder)
    monday = next(d for d in range(20780, 20788) if life.weekday(d) == 0)
    t = life.start(monday) + 10 * 3600
    p = Player(st, t, 17)
    p.power = lambda action: None
    v = Canvas()
    p.key("down", 0)
    p.key("up", 0)
    assert p.choices()[p.i] == "保时待机"
    p.key("up", 0)
    assert p.choices()[p.i] == "小鲸关系网"
    p.draw(v, 0)
    p.key("ok", 0)
    assert p.page == "contacts" and len(p.choices()) == 2
    p.draw(v, 0)
    p.key("ok", 0)
    assert p.page == "person" and p.i == 0 and contacts.PLAYER_CARD[:2] == ("我","小鲸的家长")
    p.draw(v, 0)
    p.key("ok", 0)
    assert p.page == "contacts" and not p.s["people"]
    contacts.record(p.s,{"name":"我","role":"玩家","bio":"重复资料"})
    assert not p.s.get("contactEdits") and p.s["contactN"] == 0
    p.key("down", 0)
    p.key("ok", 0)
    assert p.page == "pages" and p.choices()[p.i] == "小鲸关系网"

    # Use the layout an actual pre-directory save wrote to disk.
    s = p.s
    s.pop("contactN")
    s["people"] = ["小林（酒吧同事）", "隔壁店员：阿禾", "同事小林", "周店长（酒吧店长）", "阿雅"]
    storage.write(folder + "/save0", [st.version + 2, s])
    p = Player(storage.Store(folder), t, 17)
    st, s = p.store, p.s
    assert s["contactN"] == 4
    assert [st.contact(n)[0] for n in range(1, 5)] == ["小林", "阿禾", "周店长", "阿雅"]
    assert st.contact(2)[1] == "隔壁店员" and st.contact(3)[1] == "酒吧店长"

    bio = "我在吧台打翻了一杯冰水，小林递给我一条干毛巾。"
    again = {"name": "小林", "role": "同班调酒师", "bio": bio}
    long_bio = "她帮我把新菜单上那几个写歪了的字擦掉又重写。" * 5
    event = {"friend": [again, {"name": "乔乔", "role": "邻居", "bio": long_bio}], "plan": "friend"}
    assert story.apply(s, event, story.slot(t))
    assert not story.apply(s, event, story.slot(t))
    p.save()
    assert s["contactN"] == 5 and st.contact(1) == ["小林", "同班调酒师", bio]
    assert "乔乔" in story.compact(s)["people"][-1]
    life.advance(s, life.start(monday + 1))
    ticket = next(m for m in s["outbox"] if m["pic"] == "ticket")
    assert ticket["print"]["stub"] == "乔乔"
    p.save()
    p.go("contacts", 5)
    p.key("ok", 0)
    assert p.page == "person" and p.i == 5
    p.draw(v, 0)
    p.key("down", 0)
    p.draw(v, 0)
    assert p.detail_pg == 1
    p.key("ok", 0)
    assert p.page == "contacts" and p.i == 5

    for j in range(12):
        contacts.record(s, {"name": "伙伴" + str(j), "role": "旧书店常客", "bio": "小鲸在旧书店认识的人。"})
        p.save()
    assert len(s["people"]) == 10 and s["contactN"] == 17
    contacts.record(s, {"name": "小林", "bio": "再次见面。"})
    p.save()
    assert s["contactN"] == 17 and st.contact(1) == ["小林", "同班调酒师", bio]
    p.go("contacts", 6)
    p.key("down", 0)
    assert p.i == 7 and contacts.selected_number(p.i, 18) - 1 == 6
    p.draw(v, 0)
    p.key("ok", 0)
    p.draw(v, 0)
    p.key("ok", 0)
    assert p.page == "contacts" and p.i == 7
    for j in range(6):
        p.key("down", 0)
    p.key("ok", 0)
    assert p.page == "pages" and p.choices()[p.i] == "小鲸关系网"

    # The state is already committed when power is lost before archive publication.
    class Cut(storage.Store):
        def publish(self, state):
            if getattr(self, "cut", False):
                raise OSError("power cut")
            storage.Store.publish(self, state)
    interrupted = Cut(folder)
    s = interrupted.load()
    contacts.record(s, {"name": "阿喻", "role": "鼓手", "bio": "收工时聊过一次。"})
    interrupted.cut = True
    try:
        interrupted.save(s)
    except OSError:
        pass
    restored = st.load()
    assert restored["contactN"] == 18 and st.contact(18)[0] == "阿喻"
    st.load()
    assert st.contact(18)[0] == "阿喻" and st.contact(19) is None
    restarted = life.fresh(t + life.DAY, 20, restored)
    assert restarted["contactN"] == 18 and restarted["people"] == restored["people"]

    p.go("games", 1)
    p.key("ok", 0)
    p.key("ok", 0)
    p.draw(v, 0)
    if BOARD:
        gc.collect()
        print("CONTACT_TO_GAME_FREE_HEAP", gc.mem_free())
    print("CONTACTS_OK pinned parent, legacy, bios, offline appointment, 18 acquaintances, paging, interrupted archive, next life")


if BOARD:
    folder = "/qa-contacts-" + str(time.ticks_ms())
    os.mkdir(folder)
    try:
        run(folder)
    finally:
        for name in os.listdir(folder):
            os.remove(folder + "/" + name)
        os.rmdir(folder)
else:
    with TemporaryDirectory() as folder:
        run(folder)
