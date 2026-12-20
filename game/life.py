"""Shared life rules. All dates and money are integer local days and yuan."""
import chats
DAY = 86400
ZONE = 28800
WEEK = ("周一","周二","周三","周四","周五","周六","周日")
HOMES = (("合租",50,1500),("单间",100,2300),("两居",200,3800))
AREAS = ("朝阳 · 槐荫里","海淀 · 榆树里","东城 · 青砖巷","丰台 · 南杏里","西城 · 海棠巷")
# name, yuan, storage, illustration
GOODS = {
 "badge":("鲸鱼吧唧",12,1,"badge"), "album":("布面相册",48,2,"album"),
 "plush":("毛绒鲸鱼",89,3,"plush"), "phone":("手机",1999,1,"phone"),
 "scarf":("针织围巾",129,2,"scarf"), "cards":("北京明信片",8,1,"cards"),
 "tea":("茉莉花茶",36,1,"tea"), "camera":("旧相机",1200,2,"camera"),
 "notebook":("酒谱手记",26,1,"album"), "poster":("小剧场海报",18,1,"cards"),
 "pin":("胡同纪念章",24,1,"badge"), "cup":("搪瓷杯",42,1,"cup"),
 "bed":("单人床",0,6,"bed"), "desk":("书桌",0,3,"desk")}
MONEY = ("r100","r200","r500","r1000")
for denomination in (100,200,500,1000):
    GOODS["r"+str(denomination)] = (str(denomination)+"元汇款单",denomination,0,"remit")
GIFT_KEYS = ("badge","album","plush","phone","scarf","cards","tea","camera","notebook","poster","pin","cup")
GIFT_NOTES = {
    "badge":"一枚圆圆的鲸鱼吧唧。别在帆布包上，走到哪儿都带着一小片海。",
    "album":"布面相册里夹着半透明的衬纸。给她寄回来的第一张雪景留一页吧。",
    "plush":"这只胖鲸鱼软得能陷进臂弯里。搁在枕边，刚好占去半个枕头。",
    "phone":"屏幕亮堂，夜里拍照也清楚。下班路上的那盏灯，终于能拍给家里看了。",
    "scarf":"针织围巾上织着一排小鲸鱼。北京起风时，她可以把下巴藏进去。",
    "cards":"一叠印着北京街景的明信片。背面留着空白，正好写两句悄悄话。",
    "tea":"一小罐茉莉花茶，揭开盖子就有花香。下班回家，可以慢慢泡一杯。",
    "camera":"快门按下去咔哒一声。要是赶上北京初雪，她会先拍哪条胡同呢？",
    "notebook":"一本摊得平平的酒谱手记。酸甜比例能记，突然想到的酒名也能记。",
    "poster":"小剧场的彩色海报，纸角卷着一点。贴在书桌旁，房间就热闹起来了。",
    "pin":"一枚胡同纪念章，纹路里藏着老屋檐。她可以把它收进相册。",
    "cup":"带蓝边的搪瓷杯。倒进热水，捧在手心里正好能暖一暖指尖。",
    "bed":"她离家时带来的单人床。下了晚班，终于有地方好好睡一觉。",
    "desk":"窗边的小书桌。手机、半杯茶和还没写完的信，都能在这里找到。"}

GIFT_INSERTS = {
    'badge':'拆开包装时，想象她把这件小东西托在手心里看。',
    'album':'她那些舍不得扔的纸片，也许终于有个归处。',
    'plush':'送去陪她过第一个北京冬天，房间也会热闹一点。',
    'phone':'让她自己慢慢琢磨用法吧。说不定哪天会在信里提起。',
    'scarf':'想起她晚班收工走过的胡同，就想把这份心意捎给她。',
    'cards':'放在书桌一角，下次写信时或许还能派上用场。',
    'tea':'休息日留一点慢下来的时间，正好仔细尝尝。',
    'camera':'她总爱盯着巷口的光看，说不定能留下点什么。',
    'cup':'寄到她的小厨房，到了休息日再慢慢拆。'}

def gift_note(s, key):
    if key in MONEY: return "这笔钱明天直接到账。留作房租，还是买点惦记的东西，由小鲸决定。"
    if key in GIFT_NOTES: return GIFT_NOTES[key]
    note=s.get("gift_notes",{}).get(key)
    if note: return note
    # Older shop saves have a name and illustration but no written description.
    name,_,_,art=GOODS[key]
    return name+'。'+GIFT_INSERTS.get(art,'纸盒里夹了一张便签，等她回家慢慢拆。')

def product_name(name):
    return "".join(name.split()).lower()

def held_gift_names(s):
    names={product_name(GOODS[k][0]) for k,place,qty in s.get("giftItems",()) if qty>0}
    for k,d,place,amount in s["pending"]:
        if k not in MONEY:names.add(product_name(GOODS[k][0]))
    return names

def eligible_gifts(s,candidates,limit=None):
    seen=held_gift_names(s)
    chosen=[]
    for k in candidates:
        if not isinstance(k,str) or (k not in GIFT_KEYS and k not in s.get("custom",{})):continue
        name=product_name(GOODS[k][0])
        if name in seen:continue
        seen.add(name);chosen.append(k)
        if limit and len(chosen)>=limit:break
    return chosen

def stock_gifts(s,d,preferred=()):
    start=d%len(GIFT_KEYS)
    candidates=list(preferred)
    candidates.extend(GIFT_KEYS[start:]+GIFT_KEYS[:start])
    candidates.extend(s.get("custom",{}))
    return eligible_gifts(s,candidates,4)

def daily_shelf(s,d,preferred):
    previous=s["shelf"]
    order=stock_gifts(s,d,preferred)
    if s.get("shelfday",-1)<0:return order
    catalog=list(GIFT_KEYS[d%len(GIFT_KEYS):]+GIFT_KEYS[:d%len(GIFT_KEYS)])+list(s.get("custom",{}))
    fresh=[k for k in eligible_gifts(s,list(preferred)+catalog) if k not in previous]
    # Keep the model's order, exchanging the last repeats for up to two new gifts.
    need=min(2,len(fresh))
    for k in fresh:
        if sum(item not in previous for item in order)>=need:break
        if k in order:continue
        for i in range(len(order)-1,-1,-1):
            if order[i] in previous:
                order[i]=k;break
    return order

def keep_shelf(s):
    shelf=eligible_gifts(s,s["shelf"],4)
    s["shelf"]=shelf or stock_gifts(s,dayof(s["at"]))

def restore_inventory(s,store=None):
    for k,goods in s.get("custom",{}).items():GOODS[k]=goods
    # Earlier versions filed paid remittance slips alongside ordinary possessions.
    # Their value is already in cash. Only retire the physical slips.
    if any(item[0] in MONEY for item in s["items"]):
        s["items"]=[item for item in s["items"] if item[0] not in MONEY]
    if "giftItems" not in s:
        # In the old rules, only the starting furniture/phone and one self-bought
        # camera could enter the inventory without a parcel from home.
        personal={"phone":1,"bed":1,"desk":1}
        cameras=sum(n for k,place,n in s["items"] if k=="camera")
        if cameras:
            def evidence(memory,entry):
                if memory in s["memory"] or any(entry in row[1] for row in s["journal"]):return True
                archived=getattr(store,"has_memory",None)
                return bool(archived and archived(s,memory))
            received=evidence("家里寄来了旧相机","收到旧相机")
            if not received or (cameras>1 and evidence("买下旧货店那台相机。","旧货店买相机")):
                personal["camera"]=1
        gifts=[]
        for k,place,n in s["items"]:
            own=min(n,personal.get(k,0))
            personal[k]=personal.get(k,0)-own
            if n>own:gifts.append([k,place,n-own])
        s["giftItems"]=gifts
    keep_shelf(s)

SAMPLES = (
 ("冰块的声音","今天有个客人说，想喝一杯听起来很凉的。我多摇了两下冰，他居然听出来了。","还有这种点单法？","我也想听听。","bar"),
 ("床边的光","我把手机放在桌上开了十秒定时，拍到窗户在墙上的影子。北京的冬天，太阳走得也太早了。","给我留着这张。","下次拍个有你的。","room"),
 ("回来的路","下班走过胡同口，有人刚把早餐的炉子支起来。原来我的夜宵，跟人家的早饭能在同一口锅里碰头。","你最后吃了什么？","走到亮处再慢慢说。","lane"),
 ("想起家里的饭","翻到手机里那张拍糊了的饭桌。以前嫌糊，现在才发现，坐在旁边的人也拍进去了半只手。","我记得那天。","糊了也别删。","desk"),
 ("北京的天色","今天收工早了一点。我在巷口站了会儿，把这张天色寄给你。","我收到了。","下回也拍张白天的。","lane"))

def dayof(t): return (t+ZONE)//DAY
def start(d): return d*DAY-ZONE
def weekday(d): return (d+3)%7

def ymd(day):
    z=day+719468
    era=z//146097
    doe=z-era*146097
    yoe=(doe-doe//1460+doe//36524-doe//146096)//365
    y=yoe+era*400
    doy=doe-(365*yoe+yoe//4-yoe//100)
    m0=(5*doy+2)//153
    dd=doy-(153*m0+2)//5+1
    m=m0+3 if m0<10 else m0-9
    return y+(1 if m<=2 else 0),m,dd

def next_month(day, anchor=None):
    y,m,dd=ymd(day)
    if anchor is not None: dd=anchor
    yy,mm=(y+1,1) if m==12 else (y,m+1)
    t=day+1
    while ymd(t)[:2]!=(yy,mm): t+=1
    while ymd(t)[2]<dd and ymd(t+1)[:2]==(yy,mm): t+=1
    return t

def date(d):
    _,m,n=ymd(d)
    return "%02d/%02d"%(m,n)

def hour(t): return ((t+ZONE)%DAY)//3600
def daylight(t):
    month=ymd(dayof(t))[1]
    dawn=(7,7,6,6,5,5,5,5,6,6,7,7)[month-1]
    dusk=(17,18,18,19,19,20,20,19,19,18,17,17)[month-1]
    return dawn<=hour(t)<dusk

def clock(t): return "%02d:%02d"%(hour(t),((t+ZONE)//60)%60)

def scene(t):
    d=dayof(t); h=hour(t); w=weekday(d); prev=weekday(d-1)
    if h<(2 if prev in (4,5) else 1) and prev>=2: return "bar"
    if w>=2 and h>=(18 if w in (4,5) else 17): return "bar"
    if 2<=h<11 or (h<2 and prev<2): return "sleep"
    if 14<=h<17: return "lane"
    return "desk"

def pick(state,n):
    state["seed"]=(state["seed"]*1103515245+12345)&0x7fffffff
    return (state["seed"]>>10)%n

def place(s,t=None):
    if t is None:t=s["at"]
    base=scene(t)
    if base=="lane" and weather(s,t)[0] in ("雨","雪","雷雨","小雨"):return "desk"
    return base

def current_outing(s,t=None):
    if t is None:t=s["at"]
    event=s.get("outing")
    if (event and event[0]==dayof(t) and event[3]<=hour(t)<event[4]
            and scene(t) not in ("bar","sleep") and not s["gone"]):
        return event
    return None

def attend_outing(s):
    event=current_outing(s)
    if event and chats.free(s,s["at"]) and s.get("last_outing")!=event[:3]:
        s["last_outing"]=event[:3]
        log(s,"去"+event[2]+"参加了"+event[1])
        remember(s,event[1]+"，那天去了"+event[2]+"。")
        import journey
        journey.snap(s,event[0],11,event[2]+" · "+event[1])

def remember(s,text):
    if text and text not in s["memory"]:
        s["memory"].append(text)
        s["memN"]=s.get("memN",0)+1
        s.setdefault("memOut",[]).append([s["memN"],text])
        if len(s["memory"])>24: s["memory"].pop(1)

def log(s,text):
    s["journal"].append([s["at"],text]); s["journal"]=s["journal"][-18:]

def notice(s,text):
    if text not in s["alerts"]: s["alerts"].append(text)

def part(k,place=0,n=1): return [k,place,n]

def fresh(t,seed,prior=None):
    d=dayof(t); depart=d-1
    s={"v":1,"at":t,"born":depart,"seed":seed,"run":1,
       "wallet":200,"cash":5000,"volume":1,"music":False,"home":0,"address":"","rent":1500,"due":next_month(depart),
       "anchor":ymd(depart)[2],"ware":[],"items":[part("phone"),part("bed"),part("desk")],
       "pending":[],"giftItems":[],"memory":["离开家到北京，第一份工作是夜班调酒师。"],"people":[],
       "journal":[],"alerts":[],"danger":False,"low":False,"gone":0,"requests":[],
       "mailN":0,"unread":0,"outbox":[],"shelf":["badge","plush","album","phone"],"shelfday":-1,
       "slot":-1,"forecast":[],"ai":{},"draft":None,"lastletter":depart,"recentLetters":[],
       "goal":"想让酒单上出现一杯自己起名字的酒。","syncmsg":"本地生活","dayact":None,
       "sampleday":-1,"result":"","asked":-999,"look":0}
    if prior:
        for key in ("wallet","memory","people","contactN","contactEdits","contactOut","mailN","unread","outbox","forecast","alerts","memN","memOut","custom","gift_notes","volume","music","mail_notice","run_level","sort_level","chatN","chatUnread","chatFirst","chatOut","chatNotice","chatLast","chatSigs","recentChats","chatTopics","chatCards","letterPlates","albumOwners","recentLetters","keeps","links","sentWeek"):
            if key not in prior: continue
            s[key]=prior[key]
        s["run"]=prior["run"]+1
        remember(s,"记得上一次在北京生活时遇到的困难，付钱前会先算房租。")
    s["address"]=AREAS[pick(s,len(AREAS))]+str(1+pick(s,18))+"号院"
    s["rent"]=1500+pick(s,4)*50
    note="床和书桌都放好了，手机搁在桌角。我从窗边拍到了楼下盖饭店的营业时间。你别笑，夜班回来要用的。"
    if prior: note="我回来了。上一次的事我都记得。这回先把交租的日子记在手机上。"
    send_letter(s,depart,"到北京了" if not prior else "又见面了",note,["让我看看窗外。","到了就好，累了早点睡。"],"room")
    chats.enable(s,t)
    chats.day_start(s,t)
    return s

def send_letter(s,written,title,body,replies,picture="",event=0,art=None):
    if not event:
        from reply_text import letter
        replies=letter(replies,body)
    s["mailN"]+=1; s["unread"]+=1; s["lastletter"]=written
    mail={"id":s["mailN"],"run":s["run"],"d":written,"title":title,"body":body,
          "choices":replies,"pic":picture,"event":event,"read":False,"reply":-1}
    if picture:
        import postcards
        postcards.seal(s,mail,art)
        if "road" in s:
            import journey
            journey.print_snap(s,mail)
    if not event:
        import letter_notes
        letter_notes.record(s,mail)
    s["outbox"].append(mail)
    return mail

def slots(s):
    free=[HOMES[s["home"]][1]]+[100 for _ in s["ware"]]
    for k,p,n in s["items"]:
        if k not in MONEY: free[p]-=GOODS[k][2]*n
    for k,_,p,_amount in s["pending"]:
        if k not in MONEY: free[p]-=GOODS[k][2]
    return free

def add_copy(rows,k,p):
    for thing in rows:
        if thing[0]==k and thing[1]==p:
            thing[2]+=1; return
    rows.append(part(k,p))

def take_copy(rows,k,p):
    for i,item in enumerate(rows):
        if item[0]==k and item[1]==p and item[2]>0:
            item[2]-=1
            if not item[2]:rows.pop(i)
            return True
    return False

def add_item(s,k,p,gift=False):
    add_copy(s["items"],k,p)
    if gift:add_copy(s["giftItems"],k,p)

def discard_item(s,k,p,entry):
    if not take_copy(s["items"],k,p):return False
    take_copy(s["giftItems"],k,p)
    if s.get("displayed")==k and not any(a[0]==k and a[1]==0 for a in s["items"]):
        s.pop("displayed")
    log(s,entry)
    return True

def destination(s,k):
    if k in MONEY: return 0
    for n,space in enumerate(slots(s)):
        if space>=GOODS[k][2]: return n
    return -1

def ship(s,k):
    if s["gone"]: return "暂时无法投递"
    if "giftItems" not in s:restore_inventory(s)
    if k not in MONEY:
        if k in GOODS and product_name(GOODS[k][0]) in held_gift_names(s):return "这份礼物已经寄过了。"
        if k not in s["shelf"]:return "这件商品已经换架"
    name,price,_,_=GOODS[k]
    p=destination(s,k)
    if p<0: return "空间不够，未扣款"
    if s["wallet"]<price: return "钱包余额不足"
    s["wallet"]-=price
    s["pending"].append([k,dayof(s["at"])+1,p,price])
    if k in MONEY:return "汇款已寄出，明日到账。"
    keep_shelf(s)
    return "已寄出，明日送到"+("家里" if p==0 else "仓库"+str(p))

def apply_cash(s,amount,why):
    s["cash"]+=amount; log(s,why+" "+str(amount)+"元")
    if s["cash"]<0:
        s["gone"]=s["at"]+DAY
        remember(s,why+"之后余额为负，这一轮生活结束。")
        s["wallet"]+=sum(p[3] for p in s["pending"])
        s["pending"]=[]; s["alerts"]=[]
        notice(s,"小鲸暂时离开。"+why+"后余额"+str(s["cash"])+"元。24小时后回来。")

def bills(s,d,h):
    if h==9:
        if d==s["due"]: yield -s["rent"],"月租"
        for w in s["ware"]:
            if w[0]==d: yield -1000,"仓库租金"
    if h==12: yield -38,"餐食和通勤"
    if h==16 and s.get("gig")==d: yield 380,"活动备料班完工"
    if h==17 and weekday(d)==4: yield min(3000,2000+(d%6)*200+s.get("raise",0)),"酒吧周薪"

def risk(s):
    now=s["at"]; minimum=balance=s["cash"]
    for d in range(dayof(now),dayof(now+3*DAY)+1):
        for h in (0,9,12,16,17):
            at=start(d)+h*3600
            if not now<at<=now+3*DAY: continue
            if h==0: balance+=sum(p[3] for p in s["pending"] if p[1]==d and p[0] in MONEY)
            for amount,_ in bills(s,d,h):
                balance+=amount; minimum=min(minimum,balance)
    return minimum

def queue_letter(s,note):
    # All notes for this evening share the same midnight delivery.
    if not s["draft"]:
        s["draft"]=note
        return
    import letter_notes
    sig=letter_notes.fingerprint(note[1])
    if sig==letter_notes.fingerprint(s["draft"][1]):return
    if any(letter_notes.fingerprint(v[1])==sig for v in s.get("extraDrafts",())):return
    s.setdefault("extraDrafts",[]).append(note)

def check_money(s):
    if s["gone"]: return
    low=s["cash"]<3000
    if low and not s["low"]:
        log(s,"积蓄低于3000元，小鲸打算问店里是否有加班或向家里商量。")
        queue_letter(s,["手头有点紧","这阵子手头剩"+str(s["cash"])+"元。我先去问问店里的活动班，也想跟你商量一下。",["有需要就告诉我。","算过下次房租了吗？"],""])
    s["low"]=low
    forecast=risk(s); danger=s["cash"]<1000 or forecast<0
    if danger and not s["danger"]:
        reason="余额低于1000元" if s["cash"]<1000 else "未来三天按已知收支会变为负数"
        notice(s,"紧急提醒："+reason+"。当前"+str(s["cash"])+"元，三天内预计最低"+str(forecast)+"元。")
    s["danger"]=danger

def move(s,target):
    if target not in (0,1,2) or target==s["home"]: return False
    # Warehouses require a two-bedroom apartment. Never lose possessions in a move.
    if target<2 and s["ware"]: return False
    used=HOMES[s["home"]][1]-slots(s)[0]
    rent=HOMES[target][2]
    if used>HOMES[target][1] or s["cash"]<rent+500: return False
    s["home"]=target; s["rent"]=rent; d=dayof(s["at"]); s["anchor"]=ymd(d)[2]; s["due"]=next_month(d)
    s["address"]=AREAS[pick(s,len(AREAS))]+str(1+pick(s,30))+"号院"
    apply_cash(s,-rent,"新房首月租金"); remember(s,"当天搬进了"+s["address"]+"的"+HOMES[target][0])
    return True

def warehouse(s):
    if s["home"]!=2 or s["cash"]<1500: return False
    d=dayof(s["at"]); s["ware"].append([next_month(d),ymd(d)[2]])
    apply_cash(s,-1000,"新租仓库首月"); return True

def tidy(s):
    cleared=False
    for k,p,n in s["items"]:
        if k=="tea" and (pick(s,3)==0 or slots(s)[p]<4):
            cleared=discard_item(s,k,p,"喝完茉莉花茶，把空茶盒丢掉了。");break
    free=slots(s)
    if len(free)>1 and free[0]<8:
        for k,p,n in list(s["items"]):
            if p!=0 or k not in ("plush","album","scarf","poster"): continue
            for w in range(1,len(free)):
                if free[w]>=GOODS[k][2]:
                    take_copy(s["items"],k,0)
                    gift=take_copy(s["giftItems"],k,0)
                    add_item(s,k,w,gift);log(s,"把"+GOODS[k][0]+"收进仓库");return
    if s["ware"] and free[-1]==100 and s["cash"]<3000:
        s["ware"].pop(); log(s,"退掉了一间空仓库")
    if not cleared and s["giftItems"] and max(free)<3 and pick(s,4)==0:
        best=None;best_rank=None
        for k,p,n in s["giftItems"]:
            copies=sum(a[2] for a in s["items"] if a[0]==k)
            if k in ("bed","desk") or (k=="phone" and copies==1):continue
            if any(i!=p and room>=GOODS[k][2] for i,room in enumerate(free)):continue
            rank=(copies==1,GOODS[k][1])
            if best_rank is None or rank<best_rank:best=(k,p);best_rank=rank
        if best:
            k,p=best
            discard_item(s,k,p,"整理东西，丢掉了一件"+GOODS[k][0]+"。")

def ask(s,d,kind,days=2):
    names={"home":"要不要换间房？","work":"要不要接活动班？","friend":"休息日去赴约吗？","warehouse":"再租一间仓库？","job":"另一家店的邀请"}
    bodies={"home":"房东给我留了看房的时间。租金会变，地方也会宽敞些。我想听听你的看法。",
            "work":"店里有个临时活动班，去的话能多挣一点，休息时间也会少一些。你怎么想？",
            "friend":"熟人约我休息日出去走走。我有点想去，又有点想在家睡一天。",
            "warehouse":"家里的东西快放不下了。我在算，每月多一千租一间仓库划不划算。",
            "job":"北京另一家酒吧邀我去负责季节酒单，还是晚班。我想听听你的看法。"}
    if kind not in names or s["requests"]: return
    offer=s.pop("offered",None)
    fixed=offer and offer[0]==kind
    if fixed:days=offer[1]
    n=s["mailN"]+1; cutoff=start(d+days)+8*3600
    s["requests"].append({"id":n,"kind":kind,"until":cutoff,"first":start(d+1)+8*3600,"pick":-1,"will":offer[4] if fixed else []})
    send_letter(s,d-1,(offer[2] if fixed else "") or names[kind],(offer[3] if fixed else "") or bodies[kind],["我支持你。","再算算代价。","这次你自己决定。"],"",n)
    s["asked"]=d

def resolve(s):
    for e in list(s["requests"]):
        if s["at"]<e["first"] or (e["pick"]<0 and s["at"]<e["until"]): continue
        kind=e["kind"]; opinion=e["pick"]
        yes=pick(s,10)<(8 if opinion==0 else 4 if opinion==1 else 6)
        if e.get("will"):yes=e["will"][opinion if opinion>=0 else 3]
        if kind=="work" and s["cash"]<3000: yes=True
        result="我想了想，这次先缓一缓。"
        if yes:
            if kind=="home" and move(s,min(2,s["home"]+1)): result="我搬好了，床和书桌都到新家了。"
            elif kind=="warehouse" and warehouse(s): result="租好仓库了。先把暂时用不上的收过去。"
            elif kind=="work":
                s["gig"]=dayof(s["at"])+1; result="我接下了活动班，做完再拿报酬。"
            elif kind=="friend": result="我把休息日留给了这次见面。"; remember(s,"兑现了一次与朋友的约定。")
            elif kind=="job":
                s["raise"]=min(600,s.get("raise",0)+200)
                s["job"]="季节酒单调酒师"
                s.setdefault("promotionDay",dayof(s["at"]))
                result="我接了新店的邀请。还是晚班，这次可以自己设计酒单。"
        remember(s,result); log(s,result); queue_letter(s,["后来我这样选",result,["知道啦。","等你再讲。"],""])
        s["requests"].remove(e)

def tick(s,d,h):
    import journey
    journey.init(s)
    if h==0:
        gifts=[p for p in s["pending"] if p[1]<=d]
        s["pending"]=[p for p in s["pending"] if p[1]>d]
        for k,_,p,amt in gifts:
            if k in MONEY: apply_cash(s,amt,"收到家里汇款")
            else:
                if p==0:s.setdefault("newParcel",[]).append(k)
                else:
                    s["giftEcho"]="你寄来的"+GOODS[k][0]+"先放在仓库"+str(p)+"，家里腾出位置再拆。"
                    journey.letter(s,d,"仓库的收条",s["giftEcho"],["等有空再整理。","收到就好。","你安排吧。"])
                add_item(s,k,p,True); remember(s,"家里寄来了"+GOODS[k][0]); log(s,"收到"+GOODS[k][0])
        if s["draft"]:
            import letter_notes
            drafts=s.pop("extraDrafts",[])
            drafts.insert(0,s["draft"]);s["draft"]=None
            for a in drafts:
                if a[0]!="后来我这样选" and letter_notes.used(s,a[1]):
                    a=letter_notes.local_draft(s,d-1)
                if a:send_letter(s,d-1,a[0],a[1],a[2],a[3],art=a[4] if len(a)>4 else None)
        if s.get("meetLetter"):
            import encounters
            encounters.send(s,d)
        if d-s["asked"]>=5 and d-s["born"]>=3 and not s["requests"]:
            kind=s.get("askkind") or ("home" if slots(s)[0]<7 and s["home"]<2 else "warehouse" if max(slots(s))<7 else "work" if s["low"] else "")
            if kind: ask(s,d,kind,1+pick(s,3)); s["askkind"]=""
    for amount,why in bills(s,d,h):
        apply_cash(s,amount,why)
        if s["gone"]: return
    if h==9:
        if s["due"]==d: s["due"]=next_month(d,s["anchor"])
        for w in s["ware"]:
            if w[0]==d: w[0]=next_month(d,w[1])
    if h in (8,20): resolve(s)
    attend_outing(s)
    if s.get("meetPlan"):
        import encounters
        encounters.arrive(s)
    if h==11:journey.run(s,d,"date")
    if h==13 and (s.get("newParcel") or s["parcel"] or s["used"]):journey.run(s,d,"gift")
    if h==15:
        tidy(s)
        action=s.get("plan","") if s.get("pland",-1)==d else ""
        if action=="camera" and destination(s,"camera")>=0 and s["cash"]>=s["rent"]+1600 and not any(a[0]=="camera" for a in s["items"]):
            add_item(s,"camera",destination(s,"camera")); apply_cash(s,-1200,"旧货店买相机"); remember(s,"买下旧货店那台相机。")
        if (s["low"] or action=="extra") and not s.get("gig") and weekday(d)<2: s["gig"]=d+1
        if s["home"]<2 and slots(s)[0]<5 and s["cash"]>HOMES[s["home"]+1][2]+1500 and not s["requests"]:
            s["askkind"]="home"
        if s["home"]==2 and max(slots(s))<5 and not s["requests"]: s["askkind"]="warehouse"
        friend=s["people"][-1].split("（")[0] if action=="friend" and s["people"] else ""
        link=s["links"].get(friend)
        # Do not turn an unresolved disagreement into an accepted invitation.
        if friend and weekday(d)<2 and chats.free(s,s["at"]) and not current_outing(s) and not (link and (link[3] or link[1]=="暂时疏远")):
            s["walk"]=d
            who=s["people"][-1]
            log(s,"休息日赴约："+who)
            remember(s,"和"+who+"在北京散步，留了一张纪念票。")
            queue_letter(s,["休息日的票根","今天出去散步，约的是"+who+"。我把那张票留下了，寄给你看看。",["帮你收好了。","下次再和我讲。"],"ticket"])
        if s["people"] and (weekday(d)==0 or s.get("walk")==d):journey.run(s,d,"friend")
    if (h==13 and weekday(d)==2 and not current_outing(s)) or (h==15 and weekday(d)==5):
        if chats.free(s,s["at"]):journey.still(s,d)
    if h==20 and weekday(d)==6:journey.run(s,d,"album")
    if h==21 and d>s["born"]+1 and scene(s["at"])=="bar":journey.run(s,d,"shift")
    if h==16 and s.get("gig")==d:
        s["gig"]=0; remember(s,"靠一次额外备料班挣了380元。")
    if h==23 and not s["draft"] and (pick(s,3)!=0 or d-s["lastletter"]>=3):
        import letter_notes
        s["draft"]=letter_notes.local_draft(s,d)
    check_money(s)

def advance(s,target):
    if "giftItems" not in s:restore_inventory(s)
    if target<=s["at"]: return False
    chats.enable(s,target)
    chats.day_start(s,s["at"])
    old=s["at"]
    while s["at"]<target:
        if s["gone"]:
            if target<s["gone"]: s["at"]=target; break
            t=s["gone"]; new=fresh(t,s["seed"],s); s.clear(); s.update(new)
            import journey
            journey.init(s)
            continue
        next_tick=((s["at"]+ZONE)//3600+1)*3600-ZONE
        stop=min(target,next_tick)
        plans=s["chatPlans"]
        if plans and s["at"]<plans[0]["at"]<stop:stop=plans[0]["at"]
        s["at"]=stop
        hourly=stop==next_tick
        busy=hourly and hour(stop) in (0,8,11,13,15,20,21,23)
        if busy:
            import journey
            journey.release()
        if hourly:tick(s,dayof(stop),hour(stop))
        if not s["gone"]:
            if stop==next_tick:
                if hour(stop)==0:chats.day_start(s,stop)
                chats.track_activity(s,stop)
            if s["chatPlans"] and s["chatPlans"][0]["at"]<=stop:
                chats.deliver(s,stop)
                import journey
                busy=True
        if busy:journey.release()
    return s["at"]!=old

def weather(s,t):
    for stamp,code,temp in s["forecast"]:
        if stamp<=t<stamp+3600:
            desc="雷雨" if code>=95 else "雪" if code in (71,73,75,77,85,86) else "雨" if code>=51 else "雾" if code>=45 else "多云" if code>0 else "晴"
            return desc,str(temp)+"°"
    season=(ymd(dayof(t))[1]%12)//3
    return (("晴","多云","雪"),("晴","风","小雨"),("晴","多云","雷雨"),("晴","风","小雨"))[season][(dayof(t)+hour(t)//6)%3],"本地"
