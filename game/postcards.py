"""Freeze what a particular letter depicts. Only letter-time facts belong here."""


SUBJECTS = (
    ("shop",("营业时间","盖饭店","招牌","店门口","早点铺")),
    ("scarf",("围巾","围脖")),
    ("coaster",("杯垫","酒单","便签","草稿")),
    ("street",("拍了巷口","雪景","街景","街灯","路灯","胡同","街上","巷口","初雪","落雪")),
    ("meal",("饭桌","早餐","早饭","炉子","饺子","面条","炒面","饭碗","盖饭","锅里","烧饼","红薯")),
    ("drink",("冰块","摇酒","调酒","杯沿","酒杯","酸的","柠檬","一杯酒","摇了两下冰")),
    ("tea",("茶叶","花茶","茉莉","搪瓷杯","泡茶","茶杯","热茶","杯子")),
    ("camera",("相机","镜头","快门")),
    ("window",("窗户","窗影","窗边","窗台","窗外","窗帘","墙上的影子","阳光")),
    ("flower",("花束","枝花","花瓣","花瓶","小雏菊","银杏叶","树叶")),
    ("book",("相册","手记","本子","手账","书页","旧书","书签","明信片")),
    ("phone",("手机","屏幕","闹钟")),
    ("friends",("合照","合影","赴约","碰面","一起散步","肩并肩")),
    ("gift",("包裹","纸盒","礼盒","快递","邮包","礼物")),
)
NIGHT=("深夜","凌晨","半夜","夜里","两点","月亮","月光","天黑","入夜","星星","熄灯","霓虹")

def has(text,words):
    return any(w in text for w in words)

def words_for(subject):
    for kind,words in SUBJECTS:
        if kind==subject:return words
    return ()

def sketch(rows):
    if not isinstance(rows,list) or not 4<=len(rows)<=12:return None
    for row in rows:
        if not isinstance(row,list) or len(row) not in (6,8) or any(type(n) is not int for n in row):return None
        kind,color=row[:2]
        if kind not in (0,1,2,3) or len(row)!=(8 if kind==3 else 6) or not 0<=color<8:return None
        if any(not 0<=n<=100 for n in row[2:]):return None
        if kind in (0,1) and (row[4]<=row[2] or row[5]<=row[3]):return None
    return rows

def hint(raw,body):
    if not isinstance(raw,dict):return None
    focus=raw.get("focus");kind=raw.get("subject")
    if not isinstance(focus,str) or not 2<=len(focus)<=18 or focus not in body:return None
    shapes=sketch(raw.get("shapes"))
    if shapes and kind=="sketch":return {"focus":focus,"subject":kind,"shapes":shapes}
    clean={"focus":focus}
    if words_for(kind):
        clean["subject"]=kind
        if shapes:clean["shapes"]=shapes
    beside=raw.get("beside")
    if isinstance(beside,str) and 2<=len(beside)<=12 and beside in body and subject_in(beside):
        clean["beside"]=beside
    return clean

def passage(body,words,title):
    clauses=body
    for ch in "。！？，；\n":clauses=clauses.replace(ch,"|")
    parts=[p.strip() for p in clauses.split("|") if p.strip()]
    for clause in parts:
        for word in words:
            if word in clause:
                if len(clause)<=20:return clause
                pos=max(0,clause.index(word)-7)
                return clause[pos:pos+20]
    return (parts[0] if parts else title)[:20]

def subject_in(text):
    best="";score=0
    for kind,words in SUBJECTS:
        strength=sum(len(w) for w in words if w in text)
        if strength>score:best,score=kind,strength
    return best

def finish(s,mail,recipe):
    recipe["v"]=2
    if recipe.get("plate"):return True
    body=mail["body"];title=mail["title"];kind=recipe["subject"]
    index=-1
    if mail["pic"]=="ticket":index=11
    elif "冰箱" in body and "看着办吧" in body:index=2
    elif "毛绒鲸鱼" in body and has(body,("枕","蓝毛","床")):index=3
    elif "杯垫" in body and has(body,("酒名","划掉","划了","涂掉")):index=0
    elif has(body,("早餐","早饭","早点")) and has(body,("炉子","炉火","蒸笼","支起")):index=1
    elif kind=="scarf":index=4
    elif kind=="street" and recipe.get("weather")=="snow":index=6
    elif kind=="street" and not recipe.get("weather") and not recipe.get("night"):index=5
    elif kind=="drink" and has(body,("冰","杯沿","柠檬")):index=7
    elif kind=="camera" and not has(body,("想买","没买","还没","钱不够")):index=8
    elif kind=="tea" and has(body,("搪瓷","茉莉","茶杯","花茶")):index=9
    elif kind=="window" and not recipe.get("night") and has(body,("光","窗影","窗帘")):index=10
    if index>=0:
        recipe["photo"]=index
        owners=s.setdefault("albumOwners",{})
        key=str(index)
        if index!=11 and owners.get(key,mail["id"])==mail["id"]:
            owners[key]=mail["id"];recipe["medium"]="photo"
        else:recipe["medium"]="ticket" if index==11 else "detail"
    else:recipe["medium"]="note"
    return True

def seal(s,mail,raw=None):
    if not mail.get("pic"):return False
    saved=mail.get("print")
    if saved:return bool(saved.get("v",1)<2 and finish(s,mail,saved))
    body=mail["body"];title=mail["title"];text=title+" "+body
    provided=hint(raw,body) or {}
    focus=provided.get("focus","")
    pic=mail["pic"];night=has(text,NIGHT)
    if focus:
        primary=(provided.get("subject") if provided.get("shapes") else subject_in(focus)) or provided.get("subject") or subject_in(body)
    elif "营业时间" in body and "盖饭店" in body:
        primary="shop"
    elif "围巾" in body and has(body,("摸到","围上","围着","戴上","戴着","针织","寄来的围巾")):
        primary="scarf"
    elif has(text,("拍街景","拍了巷口","拍了一张街景","拍了张街景","拍雪","雪景")):
        primary="street"
    else:
        primary=subject_in(title) or subject_in(body)
    # A quotation gives an unknown subject its own keepsake even on a fully offline day.
    primary=primary or ("street" if pic=="ticket" else "note")
    if not focus:
        focus=passage(body,words_for(primary),title)
    weather="snow" if has(text,("下雪","雪景","初雪","飘雪","雪花","落雪","积雪")) else "rain" if has(text,("下雨","雨点","雨滴","雨水","淋雨","雨丝")) else ""
    seed=(mail["id"]*1009+mail["d"]*31+mail.get("run",1))&0x3fffffff
    # Avoid adding every Chinese letter in the archive to MicroPython's intern pool.
    from lettering import codes
    for c in codes(text.encode()):seed=(seed*33+c)&0x3fffffff
    recipe={"v":1,"subject":primary,"focus":focus,"seed":seed,"night":night,"weather":weather}
    if provided.get("shapes") and pic!="ticket":recipe["shapes"]=provided["shapes"]
    beside=subject_in(provided.get("beside",""))
    if beside in ("drink","tea","book","coaster","camera","scarf","meal") and beside!=primary:
        recipe["beside"]=beside
    for color,name in (("red","红"),("blue","蓝"),("green","绿"),("pink","粉"),("white","白")):
        if has(focus,tuple(name+w for w in ("色","围巾","花","杯","盒"))):
            recipe["color"]=color;break
    if pic=="ticket":
        stub=title
        for word in ("旧书市集","音乐会","电影院","放映","画展","市集","展览","演出"):
            if word in text:stub=word;break
        if "约的是" in body:
            who=body.split("约的是",1)[1]
            for end in "。，（( ·｜":who=who.split(end,1)[0]
            if who:stub=who
            recipe["focus"]=passage(body,("约的是",),title)
        recipe["stub"]=stub[:12]
    # Give an actual observed detail precedence over a decorative default prop.
    if primary=="drink" and has(text,("冰","凉")):recipe["detail"]="ice"
    elif primary=="meal" and has(text,("早餐","早饭","炉子")):recipe["detail"]="stove"
    elif primary in ("book","coaster") and has(text,("划掉","涂掉","划了")):recipe["detail"]="cross"
    elif primary=="street" and has(text,("路灯","街灯","灯光")):recipe["detail"]="lamp"
    plate=""
    if pic!="ticket":
        if primary=="shop" and "盖饭店" in body and "营业时间" in body and not night:plate="rice_shop"
        if primary=="scarf" and night and has(body,("进门","回屋","桌上","家里")):plate="night_scarf"
    if plate:
        owners=s.setdefault("letterPlates",{})
        if owners.get(plate,mail["id"])==mail["id"]:
            owners[plate]=mail["id"];recipe["plate"]=plate
    mail["print"]=recipe
    ok=finish(s,mail,recipe)
    # A real plate or matching album picture already carries the visual.
    if recipe.get("plate") or recipe.get("medium")!="note":recipe.pop("shapes",None)
    return ok
