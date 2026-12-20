import json
import life
import chats
from story_stream import MODEL_URL,MODEL,REASONING_EFFORT,COMPLETION_LIMIT,check_request,check_model,read_events

WEATHER_URL="https://api.open-meteo.com/v1/forecast?latitude=39.9042&longitude=116.4074&hourly=temperature_2m,weather_code&forecast_hours=24&timeformat=unixtime"

def slot(t):
    return (t+life.ZONE-8*3600)//43200

def slot_end(stamp):
    return (stamp+1)*43200-life.ZONE+8*3600

LINES={
    "sleep":("再睡五分钟……","明天吃什么好？要不吃饺子。","怎么做梦也在洗杯子……"),
    "bar":("听这一下，冰摇匀了。","杯沿擦干净，才好递给人家。","这杯叫什么？先让我尝一口。"),
    "lane":("走慢点，闻到饭香了。","这条胡同，闭着眼也能闻到烧饼。","下次带家里人从这儿走。"),
    "desk":("这件事得写给家里。","晚饭吃什么？我再翻翻。","刚想好一句，先记手机里。"),
    "desk_night":("屏幕调暗点，眼睛都眯了。","这个点儿发消息，会吵醒家里吧。","先存草稿，睡醒了再发。"),
    "outing":("这么热闹，我往前瞧瞧。","这个可得记下来，回去讲。","走完这一圈，再找点好吃的。"),
}

SPARE_LINES={
    "sleep":("被子先替我留个窝。","梦里的烧饼还热着呢。"),
    "bar":("冰块一响，手就知道怎么摇了。","闻一下橙皮，好，够香了。"),
    "lane":("听这声车铃，又有人拐进胡同了。","这阵风把烧饼香送过来了。"),
    "desk":("翻了半天，还是想吃面。","这张照片得留给家里看。"),
    "desk_night":("开盏小灯，慢慢回消息。","这么晚了，给家里留个草稿吧。"),
    "outing":("我再凑近一点瞧瞧。","这趟出来，还真有点意思。","我就再逛一小会儿。","这个角度拍张照正好。"),
}

# Stable save IDs. Her regular walk is 14:00–17:00, always in daylight.
BUBBLE_GROUPS=(("sleep","天亮后在家补觉"),("sleep_night","天黑时在家睡觉"),
               ("desk","白天坐在书桌前看手机"),("desk_night","夜里坐在书桌前看手机"),
               ("bar","天还亮着，在吧台调酒"),("bar_night","夜里在吧台调酒"),
               ("lane","下午在北京胡同散步"),("outing","出门逛活动，写逛不同活动时都适用的一句，不提专名和时间"))
BUBBLE_COUNT=3*len(BUBBLE_GROUPS)

def new_draw(last=None):
    from random import randrange
    draw=list(range(BUBBLE_COUNT))
    for i in range(len(draw)-1,0,-1):
        j=randrange(i+1)
        draw[i],draw[j]=draw[j],draw[i]
    if draw[-1]==last:draw[0],draw[-1]=draw[-1],draw[0]
    return draw

def scene_tag(s,t):
    outing=life.current_outing(s,t)
    return [life.dayof(t),"outing" if outing else life.place(s,t),life.daylight(t),outing[1] if outing else ""]

def clean_lines(obj):
    single=obj.get("bubble")
    values=[single] if isinstance(single,str) and single.strip() else obj.get("bubbles")
    if not isinstance(values,list):return []
    out=[]
    for line in values[:3]:
        if isinstance(line,str):
            line=line.strip()
            if (2<=len(line)<=20 and "\n" not in line and "\r" not in line and line not in out
                    and line.count("……")<=1 and line.count("“")==line.count("”")):out.append(line)
    return out

def valid_tag(tag):
    return (isinstance(tag,(list,tuple)) and len(tag)==4 and type(tag[0]) is int
            and tag[1] in ("sleep","bar","desk","lane","outing") and type(tag[2]) is bool and isinstance(tag[3],str))

def default_scene(tag):
    return "desk_night" if tag[1]=="desk" and not tag[2] else tag[1]

def pool_key(tag):
    if tag[1]=="outing":return "outing"
    return tag[1] if tag[2] else tag[1]+"_night"

def legacy_dialogue(s,old):
    ai={"pools":{}}
    tag=old.get("tag")
    legacy=clean_lines({"bubbles":old.get("lines")})
    if tag is None and old.get("bubble"):
        tag=scene_tag(s,s["at"])
        if (old.get("day"),old.get("scene"))==(tag[0],tag[1]):legacy=clean_lines(old)
    if legacy and valid_tag(tag) and tag[0]==life.dayof(s["at"]):
        defaults=LINES[default_scene(tag)]
        if tag[1]=="sleep":
            # Preserve the three lines the previous release actually displayed.
            dreams=[line for line in legacy if any(x in line for x in ("梦","枕头","被子","翻身","闹钟","睡醒"))
                    and not any(x in line for x in ("五分钟","吃什么","饺子"))]
            legacy=list(defaults[:2])+dreams
        for line in defaults:
            if line not in legacy:legacy.append(line)
        ai["pools"][pool_key(tag)]=legacy[:3]
        if tag[1]=="outing":ai["outing_tag"]=tag
    return ai

def restore_dialogue(s):
    ai=s.get("ai")
    if not isinstance(ai,dict) or not isinstance(ai.get("pools"),dict):
        s["ai"]=ai=legacy_dialogue(s,ai if isinstance(ai,dict) else {})
    if "remaining" not in ai:
        # An older outing's words belong to that particular event alone.
        if ai.get("outing_tag") and "outing" in ai["pools"]:
            ai["old_outing"]=ai["pools"].pop("outing")
        ai["remaining"]=new_draw()
    return ai

def pool_lines(ai,key):
    saved=ai["pools"].get(key)
    if isinstance(saved,list) and len(saved)==3:return saved
    return LINES[key if key in LINES else key.split("_")[0]]

def scene_lines(s,tag):
    ai=restore_dialogue(s)
    current=pool_lines(ai,pool_key(tag))
    if tag[1]=="outing" and ai.get("outing_tag")==tag and ai.get("old_outing"):
        return [old or new for old,new in zip(ai["old_outing"],current)]
    return current

def wording(line):
    # MicroPython strips a supplied character set byte by byte. Compare whole
    # Chinese characters so removing punctuation never cuts a UTF-8 character.
    end=len(line)
    while end and line[end-1] in "。！？!?…～~ ":end-=1
    return line[:end]

def keep_lines(s,obj):
    ai=restore_dialogue(s)
    draw=ai["remaining"];target=draw[-1]
    key=BUBBLE_GROUPS[target//3][0];position=target%3
    current=list(pool_lines(ai,key))
    scene=key if key in LINES else key.split("_")[0]
    # Old USB helpers may have asked the model to write for the current scene.
    options=clean_lines(obj) if obj.get("_bubble_id")==target else []
    if scene=="sleep":
        options=[line for line in options if any(x in line for x in ("睡","梦","枕","被子","翻身","闹钟","醒","困"))]
    existing=[wording(line) for line in current]
    old_outing=ai.get("old_outing") if key=="outing" else None
    if old_outing:existing.extend(wording(line) for line in old_outing if line)
    for line in options+list(SPARE_LINES[scene])+list(LINES[scene]):
        text=wording(line)
        if len(text)>=2 and text not in existing:
            current[position]=line
            ai["pools"][key]=current
            if old_outing:
                old_outing[position]=None
                if not any(old_outing):
                    ai.pop("old_outing");ai.pop("outing_tag")
            draw.pop()
            if not draw:ai["remaining"]=new_draw(target)
            return

def bubble(s,t,index=None):
    return scene_lines(s,scene_tag(s,t))[(t//10)%3 if index is None else index]

def compact(s):
    import encounters
    if "giftItems" not in s:life.restore_inventory(s)
    t=s["at"]; d=life.dayof(t);tag=scene_tag(s,t)
    chats.enable(s,t);chats.day_start(s,t)
    ai=restore_dialogue(s);target=ai["remaining"][-1];key,activity=BUBBLE_GROUPS[target//3]
    import journey
    return {"continuity":journey.compact(s),"city":"北京","date":life.date(d),"weekday":life.WEEK[life.weekday(d)],"time":life.clock(t),
            "meet_windows":encounters.invitations(s),"previous_shelf":s["shelf"],
            "scene":tag[1],"light":"白天" if tag[2] else "天黑",
            "bubble_target":{"id":target,"activity":activity,"position":target%3+1,"lines":list(pool_lines(ai,key))},
            "active_outing":life.current_outing(s,t),"scheduled_outing":s.get("outing"),"chat_day":d,"chat_dates":chats.needed(s),
            "recent_chats":s.get("recentChats",[]),"pending_chats":chats.upcoming(s),"run":s["run"],"cash":s["cash"],"due":life.date(s["due"]),"rent":s["rent"],
            "opening":s["run"]==1 and s["mailN"]==1 and s["unread"]==1 and d==s["born"]+1,
            "home":life.HOMES[s["home"]][0],"address":s["address"],"space":life.slots(s),
            "job":s.get("job","夜班调酒师"),"warehouse_count":len(s["ware"]),"lowest_3d":life.risk(s),
            "already_sent":[[life.GOODS[a[0]][0],life.date(a[1])] for a in s["pending"][:12]],
            "belongings":[[life.GOODS[a[0]][0],a[2]] for a in s["items"][:35]],
            "weather":life.weather(s,t),"next_weather":s["forecast"][:24],"people":s["people"],
            "memory":s["memory"],"journal":s["journal"][-10:],"goal":s["goal"],"appointments":s["requests"],
            "recent_letters":[[row[2],row[3]] for row in s.get('recentLetters',())],
            "fresh_shop":s["shelfday"]!=d,"catalog":life.eligible_gifts(s,list(life.GIFT_KEYS)+list(s.get("custom",{})),24),
            "gifts_to_skip":sorted(life.held_gift_names(s)),"reply":s.get("replytone",""),
            "missing_notes":{k:s['custom'][k][0] for k in s['shelf'] if k in s.get('custom',{}) and k not in s.get('gift_notes',{})}}

def words(obj,k,n):
    v=obj.get(k,""); return v[:n] if isinstance(v,str) else ""

def gift_description(obj,key):
    note=' '.join(words(obj,key,80).split())
    return note if len(note)<=38 else note[:37]+'…'

def apply_weather(s,data):
    a=data["hourly"]
    rows=[[int(t),int(c),int(round(temp))] for t,c,temp in zip(a["time"],a["weather_code"],a["temperature_2m"]) if c is not None and temp is not None]
    if rows: s["forecast"]=rows[:24]

def story_request(context):
    from model_prompt import SYSTEM_TEXT
    req={"model":MODEL,"store":False,"reasoning_effort":REASONING_EFFORT,
            "response_format":{"type":"json_object"},"max_completion_tokens":COMPLETION_LIMIT,
            "messages":[{"role":"system","content":SYSTEM_TEXT},
                        {"role":"user","content":json.dumps(context)}]}
    check_request(MODEL_URL,req)
    return req


def decode(response,target=None,chat_day=None):
    if "model" in response:check_model(response["model"])
    choice=response["choices"][0]
    reason=choice.get('finish_reason')
    if reason=='length':raise ValueError('GPT length')
    if reason not in (None,'stop'):raise ValueError('GPT finish '+str(reason)[:30])
    if choice['message'].get('refusal'):raise ValueError('GPT refusal')
    return decode_text(choice['message']['content'],target,chat_day)

def decode_text(text,target=None,chat_day=None):
    if not isinstance(text,str) or not text.strip():raise ValueError("empty GPT output")
    if len(text.encode())>10000:raise ValueError("GPT response too long")
    text=text.strip()
    if text.startswith("\x60\x60\x60"): text=text[text.find("{"):text.rfind("}")+1]
    obj=json.loads(text)
    if not isinstance(obj,dict) or not (isinstance(obj.get("bubbles"),list) or words(obj,"bubble",24)):raise ValueError("story format")
    obj.pop("_bubble_id",None)
    obj.pop("_chat_day",None)
    if type(chat_day) is int:obj["_chat_day"]=chat_day
    if isinstance(target,dict) and type(target.get("id")) is int:obj["_bubble_id"]=target["id"]
    return obj

def restore_goods(s,store=None):
    life.restore_inventory(s,store)

def restore_state(s,store):
    restore_goods(s,store)
    import journey
    journey.init(s,store)
    if 'recentLetters' not in s:
        import letter_notes
        letter_notes.restore(s,store)

def apply(s,obj,stamp,update_dialogue=True):
    import sys,story_apply
    try:return story_apply.apply(s,obj,stamp,update_dialogue)
    finally:
        if sys.implementation.name=="micropython":sys.modules.pop("story_apply",None)
