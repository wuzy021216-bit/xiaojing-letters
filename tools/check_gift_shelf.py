"""Test the same parcel, shelf and inventory transitions on PC and on the pendant."""
import os,sys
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
import life,story,storage
from player import Player

def run(folder):
    st=storage.Store(folder)
    day=20782
    now=life.start(day)+14*3600
    def fresh():
        return life.fresh(now,27)

    s=fresh()
    del s["giftItems"]
    s["home"]=2;s["ware"]=[[day+20,15],[day+20,15]]
    s["items"] += [["cup",0,1],["cup",1,1],["scarf",2,1],["camera",0,1]]
    alias="a针织围巾"
    s["custom"]={alias:["针织围巾",130,2,"scarf"]}
    s["shelf"]=["scarf","cup",alias,"pin"]
    s["pending"]=[["badge",day+1,1,12],["r100",day+1,0,100]]
    story.restore_goods(s,st)
    assert s["shelf"]==["pin"]
    assert ["cup",0,1] in s["giftItems"] and ["cup",1,1] in s["giftItems"]
    assert life.eligible_gifts(s,["phone","camera","badge",alias])==["phone","camera"]
    template={"name":"针织围巾","price":100,"size":2,"art":"scarf","description":"一条围巾。"}
    assert story.apply(s,{"shelf":["new","scarf","cup","album"],"new_gift":template},story.slot(now))
    assert len(s["shelf"])==4 and s["shelf"][0]=="album"
    assert all(k not in s["shelf"] for k in ("cup","scarf",alias,"badge"))
    assert life.discard_item(s,"cup",0,"丢掉杯子。") and not life.eligible_gifts(s,["cup"])
    assert life.discard_item(s,"cup",1,"丢掉最后一只杯子。") and life.eligible_gifts(s,["cup"])==["cup"]
    assert "cup" not in s["shelf"]
    # Legacy cameras can be a gift or a purchase. A receipt in the older memory
    # pages still identifies a gift after it has fallen out of the recent list.
    old=fresh();del old["giftItems"]
    old["items"] += [["camera",0,1],["phone",0,1]];old["memN"]=1
    storage.write(folder+"/b0",[[1,"家里寄来了旧相机"]])
    story.restore_goods(old,st)
    assert sorted(old["giftItems"])==[["camera",0,1],["phone",0,1]]
    assert life.discard_item(old,"phone",0,"丢掉送来的旧手机。")
    assert ["phone",0,1] in old["items"] and life.eligible_gifts(old,["phone"])==["phone"]

    s=fresh();s["wallet"]=3000;s["shelf"]=["scarf","cup","pin"];s["home"]=2
    s["ware"]=[[day+20,15],[day+20,15]]
    assert life.ship(s,"scarf").startswith("已寄出")
    assert s["shelf"]==["cup","pin"] and "scarf" not in story.compact(s)["catalog"]
    assert life.ship(s,"scarf")=="这份礼物已经寄过了。"
    assert s["wallet"]==2871 and len(s["pending"])==1
    for key in life.MONEY:
        assert "明日到账" in life.ship(s,key)
    assert "明日到账" in life.ship(s,"r100")
    st.save(s);s=st.load();story.restore_goods(s,st)
    assert "scarf" not in s["shelf"] and len(s["pending"])==6
    life.advance(s,life.start(day+1))
    assert s["giftItems"]==[["scarf",0,1]] and not s["pending"]
    s["items"] += [["badge",0,182],["badge",1,100]]
    life.tidy(s)
    assert ["scarf",2,1] in s["giftItems"] and ["scarf",0,1] not in s["items"]
    assert "scarf" not in life.eligible_gifts(s,["scarf","pin"])
    assert life.discard_item(s,"scarf",2,"丢掉围巾。")
    assert "scarf" not in s["shelf"]
    assert story.apply(s,{"shelf":["scarf","pin"]},story.slot(s["at"])) and s["shelf"][0]=="scarf"

    s=fresh();s["shelf"]=["badge"];s["wallet"]=0
    assert life.ship(s,"badge")=="钱包余额不足" and s["shelf"]==["badge"]
    s["items"].append(["badge",0,40]);s["wallet"]=100
    assert life.ship(s,"badge")=="空间不够，未扣款" and s["shelf"]==["badge"]
    s=fresh();s["items"].append(["badge",0,39]);life.add_item(s,"tea",0,True)
    life.tidy(s)
    assert not s["giftItems"] and "空茶盒" in s["journal"][-1][1]
    s=fresh();s["items"].append(["badge",0,37]);life.add_item(s,"plush",0,True)
    for i in range(20):
        life.tidy(s)
        if not s["giftItems"]:break
    assert not s["giftItems"] and "丢掉了一件毛绒鲸鱼" in s["journal"][-1][1]

    s=fresh();s["wallet"]=2000
    for k in life.GIFT_KEYS:life.add_item(s,k,0,True)
    assert story.apply(s,{"shelf":["tea","scarf","phone"]},story.slot(now)) and not s["shelf"]
    st.save(s);p=Player(st,now,13);v=Canvas();p.go("shop",5);p.draw(v,0)
    assert p.i==2 and p.choices()==["翻页","补货","返回"]
    p.key("down",0);p.key("ok",0)
    assert p.shop_page==1 and len(p.choices())==6 and p.choices()[:4]==list(life.MONEY)
    p.key("ok",0);p.key("ok",0)
    assert p.s["wallet"]==1900 and p.s["pending"][0][0]=="r100"
    if BOARD:
        gc.collect();print("SHELF_FREE_HEAP",gc.mem_free())
    print("GIFT_SHELF_OK legacy, aliases, queued, two warehouses, last discard, no duplicate debit, empty shelf, repeat remittance")

if BOARD:
    folder="/qa-gifts-"+str(time.ticks_ms());os.mkdir(folder)
    try:run(folder)
    finally:
        for name in os.listdir(folder):os.remove(folder+"/"+name)
        os.rmdir(folder)
else:
    with TemporaryDirectory() as folder:run(folder)
