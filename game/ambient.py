"""Background cues and the icons justified by the current life record."""
import life

FRAME_MS=40
SCENE_HEIGHT=172
BAR_FRAMES=100
# Start and length of each gust in 40 ms frames. The long gaps are completely still.
GUSTS={
    "lane": (610,((18,91),(320,83))),
    "desk": (750,((25,94),(397,78))),
    "sleep":(940,((45,94),(525,88))),
}

ICONS = (
    ("phone","看手机","在书桌边翻手机"),
    ("walk","散步","在北京胡同走走"),
    ("work","上班","在吧台做晚班"),
    ("sleep","补眠","小鲸正在睡觉"),
    ("outing","参加活动","正在赴当天的活动"),
    ("hungry","肚子饿","临近午饭或晚班前"),
    ("shelter","躲雨雪","散步改成在家休息"),
    ("happy","开心","刚有一件好事"),
    ("reply","等你回信","有件事想听你意见"),
    ("mail","未读来信","信匣里有新信"),
    ("parcel","礼物在途","寄出的礼物还在路上"),
    ("remit","汇款在途","汇款单还没到账"),
    ("budget","手头紧","小鲸在留意开支"),
)

def visible_scene(state,now,house):
    scene="lane" if life.current_outing(state,now) else life.place(state,now)
    return "room" if house and scene in ("bar","lane") else scene

DAY_VARIANTS={"sleep":"sleep_day","bar":"bar_day"}
NIGHT_VARIANTS={"lane":"lane_night","desk":"desk_night","room":"room_night"}

def art_scene(scene,now):
    return (DAY_VARIANTS if life.daylight(now) else NIGHT_VARIANTS).get(scene,scene)

def base_scene(scene):
    return scene.split("_",1)[0]

def home_music(state,now,house=False):
    scene=visible_scene(state,now,house)
    if not house and life.current_outing(state,now):return "fair"
    if scene=="sleep":return "doze"
    if scene=="bar":return "barjazz"
    if scene=="lane":return "stroll"
    return "window" if life.daylight(now) else "lamplight"

def crop_top(scene):
    return 25 if base_scene(scene)=="bar" else 0

def frame_at(scene,elapsed):
    scene=base_scene(scene)
    tick=elapsed//FRAME_MS
    if scene=="bar":return tick%BAR_FRAMES
    if scene not in GUSTS:return -1
    period,cues=GUSTS[scene];tick%=period;offset=0
    for start,length in cues:
        if start<=tick<start+length:return offset+tick-start
        offset+=length
    return -1

def status(state,now):
    where=life.place(state,now)
    outing=life.current_outing(state,now)
    icons=["outing" if outing else {"bar":"work","lane":"walk","desk":"phone","sleep":"sleep"}[where]]
    if any(e["pick"]<0 and now<e["until"] for e in state["requests"]):icons.append("reply")
    if state.get("danger") or state["cash"]<3000:icons.append("budget")
    hour=life.hour(now)
    if where!="sleep" and (hour==11 and now//60%60>=30 or hour==16):icons.append("hungry")
    if state["unread"]:icons.append("mail")
    if any(p[0] not in life.MONEY for p in state["pending"]):icons.append("parcel")
    if any(p[0] in life.MONEY for p in state["pending"]):icons.append("remit")
    if not outing and where=="desk" and life.scene(now)=="lane":icons.append("shelter")
    if where!="sleep" and not state.get("danger") and any(
            0<=now-when<3*3600 and note.startswith(("收到","酒吧周薪","休息日赴约"))
            for when,note in state["journal"]):icons.append("happy")
    return icons[:3]
