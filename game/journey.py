"""Small persistent pointers into the existing letter, gift and chat archives."""
import life

def keep(s,d,topic,words,remember=True):
    if not words:return
    row=[d,topic[:24],words[:42]]
    a=s.setdefault("keeps",[])
    if row in a:return
    a.append(row)
    if len(a)>4:a.pop(1)  # the first note stays on the inside cover
    if remember:life.remember(s,life.date(d)+"，家里回我“"+row[1]+"”："+row[2])

def chat(s,m,remember=True):
    a=m.get("messages",())
    for i in range(len(a)-1,0,-1):
        if a[i][0]==1:
            keep(s,life.dayof(a[i][1]),a[i-1][2],a[i][2],remember)
            if remember and "backPage" not in s:s["backPage"]=[life.dayof(a[i][1]),a[i][2][:42]]
            return

def week(d):return d-life.weekday(d)

def snap(s,d,tile,note):
    if s.get("sentWeek",-1)>=week(d) or not note:return
    if s.get("rollDay",-1)>week(d):return
    if s.get("rollDay")!=week(d):
        s["rollDay"]=week(d);s["roll"]=[]
    a=s["roll"]
    # Preserve an assortment of scenes; a later print may replace the same view.
    for r in a:
        if r[1]==tile:
            if r[0]>=d:return
            a.remove(r);break
    a.append([d,tile,note[:20]])
    if len(a)>4:a.pop(1)

def print_snap(s,m):
    art=m.get("print") or {}
    if art.get("plate"):
        snap(s,m["d"],"!"+art["plate"],art.get("focus") or m["title"])
        return
    if art.get("shapes"):
        # Freeze the validated drawing in the album, without loading a second mailbook.
        import binascii
        buf=bytearray()
        for shape in art["shapes"]:buf.extend(bytes(shape))
        snap(s,m["d"],"#"+binascii.hexlify(buf).decode(),art.get("focus") or m["title"])
        return
    tile=art.get("photo")
    if type(tile)==int and 0<=tile<12:
        snap(s,m["d"],tile,art.get("focus") or m["title"])

def init(s,store=None):
    if "road" in s:return
    d=life.dayof(s["at"])
    # Stage, shifts completed, next shift threshold, current advice, advice mail.
    s["road"]=[0,0,1,-1,0]
    s["links"]=s.get("links",{})
    for label in s.get("people",()):
        name=label.split("（")[0]
        if name and name not in s["links"]:
            s["links"][name]=[s.get("metDay",d) if label==s["people"][-1] else d,"初识","还在慢慢了解。",0,-1,0]
    s["keeps"]=s.get("keeps",[])
    goal=s["goal"].replace("「","“").replace("」","”")
    s["drink"]=goal.split("“",1)[1].split("”")[0][:10] if "“" in goal and "”" in goal else "再眯一会儿"
    s["goal"]=goal
    s["parcel"]=[v[0] for v in s.get("giftItems",()) if v[1]==0 and v[2]>0]
    s["used"]=[]
    if s.get("last_outing") and week(s["last_outing"][0])==week(d):
        when,title,place=s["last_outing"]
        snap(s,when,11,place+" · "+title)
    if store and hasattr(type(store),"records"):
        import gc
        gc.collect()
        n=s.get("chatN",0)
        if not s["keeps"]:
            for m in store.records(1,range(n,max(0,n-6),-1)):
                if m:chat(s,m,False)
                if s["keeps"]:break
        gc.collect()
        n=s["mailN"]
        for m in store.records(0,range(max(1,n-6),n+1)):
            if not m or m.get("run")!=s["run"]:continue
            if week(m["d"])==week(d):print_snap(s,m)
            i=m.get("reply",-1)
            if not s["keeps"] and 0<=i<len(m["choices"]):keep(s,m["d"],m["title"],m["choices"][i],False)
        gc.collect()

def reply(s,m,i):
    init(s)
    d=life.dayof(s["at"])
    keep(s,d,m["title"],m["choices"][i])
    if m["run"]!=s["run"]:return
    tag=m.get("thread")
    if tag=="job" and s["road"][4]==m["id"]:
        s["road"][3]=i
    elif tag=="friend":
        link=s["links"].get(m.get("who"))
        if link and link[3]==m["id"]:link[4]=i
    elif tag=="album" and s.get("lastBook")==m["id"]:
        s["albumPick"]=i

def letter(s,d,title,body,options,tag=""):
    m=life.send_letter(s,d,title,body,options)
    if tag:m["thread"]=tag
    return m

def still(s,d):
    # The image name denotes an immutable scene asset, never today's live view.
    import ambient
    t=s["at"];scene=ambient.visible_scene(s,t,False)
    asset=ambient.art_scene(scene,t)
    event=life.current_outing(s)
    if event:caption=event[1]
    elif scene=="lane":caption=("走到巷口，抬头看天","又从这条胡同穿过去","下午三点的北京")[d%3]
    elif scene=="bar":caption=("刚到吧台","今晚换我守着冰桶","店里的灯亮了")[d%3]
    elif scene=="sleep":caption="夜班后的补觉时间"
    else:caption=("出门前的书桌","午饭后，手机搁在桌边","今天想慢慢醒过来")[d%3]
    snap(s,d,"@"+asset,caption)

def compact(s):
    init(s)
    d=life.dayof(s["at"])
    pictures=[[a[0],a[2]] for a in s.get("roll",())] if s.get("rollDay")==week(d) else []
    return {"home_words":s["keeps"],"shifts":s["road"][1],"chapter":s.get("beat",""),
            "wish":s.get("wish",""),"recipe":s["drink"],"path":s.get("path",""),
            "relationships":[[n,a[1],a[2]] for n,a in s["links"].items()],
            "gift_echo":s.get("giftEcho",""),"this_week":pictures}

def status(s):
    r=s["road"]
    a=s["goal"]+"\n这段旅程已值班%d晚，离下一步还要%d晚"%(r[1],max(0,r[2]-r[1]))
    if s.get("beat"):a+="\n"+s["beat"]
    if s.get("wish") and s["wish"]!=s["goal"]:a+="\n小心愿："+s["wish"]
    if s.get("giftEcho"):a+="\n\n寄来的东西\n"+s["giftEcho"]
    return a

def release():
    import sys
    if sys.implementation.name=="micropython":
        import gc
        for mod in ("chat_samples","letter_templates","postcards","encounters","reply_text","letter_notes","contacts","contact_ui","chat_ui","album_ui","mailbox_ui"):
            sys.modules.pop(mod,None)
        gc.collect()

def run(s,d,kind):
    # Import only one scene at a time on the pendant.
    if kind=="shift":
        r=s["road"];r[1]+=1
        if r[1]<r[2]:
            if life.weekday(d)==4:snap(s,d,7,"周五的晚班，冰块刚补满")
            return
    if kind=="date":
        age=d-s["born"]
        if age not in (30,100) and s.get("menuDay")!=d-7 and s.get("promotionDay")!=d-1:
            if age<365 or life.ymd(d)[1:]!=life.ymd(s["born"])[1:]:return
    import sys
    name="chapters" if kind=="shift" else "friendship" if kind=="friend" else "days"
    tiny=sys.implementation.name=="micropython"
    if tiny:release()
    try:__import__(name).run(s,d,kind)
    finally:
        if tiny:
            sys.modules.pop(name,None)
            release()
