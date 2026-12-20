"""Daily and outing chats. Only delivered messages enter the rolling history."""
import life



HISTORY=60
PREVIEW=10
_PUNCT=" ，。？！；：、·…—～~,.?!:;「」『』“”‘’（）()【】《》\r\n\t"

def normalized(line):
    line=line.lower()
    for c in _PUNCT:
        if c in line:line=line.replace(c,"")
    return line

def signature(line):
    import hashlib,binascii
    return binascii.hexlify(hashlib.sha256(normalized(line).encode()).digest()[:4]).decode()

def similar(a,b):
    if a==b:return True
    if len(a)>len(b):a,b=b,a
    n=len(a)
    if n<5:return False
    if a in b and (n>=8 or len(b)-n<=3):return True
    if n<8 or 2*n<len(b):return False
    # A recast question or a new lead-in must still bring a different detail.
    hits=0
    for i in range(n-1):
        if a[i:i+2] in b:hits+=1
    return hits*4>=3*(n-1)

def repeated(s,line,plans=()):
    clean=normalized(line)
    if not clean or "."+signature(line)+"." in s.get("chatSigs","."):return True
    for old in s.get("recentChats",()):
        if similar(clean,normalized(old)):return True
    for p in plans:
        lines=p.get("lines")
        if lines and similar(clean,normalized(lines[0])):return True
    return False

def record(s,line):
    s["chatSigs"]=(s.get("chatSigs",".")+signature(line)+".")[-(1+9*HISTORY):]
    recent=s.setdefault("recentChats",[])
    recent.append(line)
    if len(recent)>PREVIEW:recent.pop(0)

def restore(s,st):
    if "chatSigs" in s:return
    s["chatSigs"]=".";s["recentChats"]=[]
    import storage
    last=s.get("chatN",0)
    book=None
    for number in range(max(1,last-HISTORY+1),last+1):
        path=st.chatbook(number)
        if book!=path:
            rows=storage.read(path,{})
            book=path
        entry=rows.get(str(number))
        if not entry or not entry.get("messages"):continue
        initial=entry["messages"][0]
        if len(initial)==3 and initial[0]==0 and isinstance(initial[2],str):
            record(s,initial[2])

def locked(p):
    return p and p.get("fixed") and p.get("lines")

def upcoming(s):
    return [p["lines"][0] for p in s.get("chatPlans",()) if locked(p)]

def enable(s, now):
    if "chatSince" not in s:
        s["chatSince"] = max(now, s["at"])
        s["chatPlans"] = []
        s["chatDay"] = -1
        s["chatMask"] = 0
        s.setdefault("chatN", 0)
        s.setdefault("chatUnread", 0)
        s.setdefault("chatFirst", s["chatN"] + 1)
        s.setdefault("chatNotice", 0)
        s.setdefault("chatOut", [])
    if not s.get('chatSpan'):track_activity(s,s['at'])

def free(s, t):
    h = life.hour(t)
    return life.scene(t) not in ("bar", "sleep") and not (s.get("gig") == life.dayof(t) and 11 <= h < 16)

def activity(s,t):
    if s['gone'] or not free(s,t):return ''
    event=life.current_outing(s,t)
    if event:return 'outing/'+event[1]+'/'+event[2]
    return life.place(s,t)

def track_activity(s,t):
    key=activity(s,t);span=s.get('chatSpan');day=life.dayof(t)
    if span and span[1]==key and life.dayof(span[0])==day:return
    begin=t
    if not span:
        # A pre-update save knows the send times but has no activity marker.
        begin=t-t%3600
        while begin>life.start(day) and activity(s,begin-1)==key:begin-=3600
    s['chatSpan']=[begin,key]

def can_reply(s,entry,now):
    span=s.get('chatSpan')
    return bool(entry and entry['phase']!=2 and span and span[1] and not s['gone']
                and span[0]<=entry['t']<=now)

def find_plan(s, day, kind):
    for p in s["chatPlans"]:
        if p["kind"] == kind and life.dayof(p["at"]) == day:
            return p

def schedule(s, day, kind, now, data=None, event=None, fixed=False):
    if day == s["chatDay"] and s["chatMask"] & kind:
        return
    plans = s["chatPlans"]
    old = find_plan(s, day, kind)
    if old and (locked(old) or not fixed):
        return
    base = life.start(day)
    first = max(660, (max(s["chatSince"], now) - base) // 60 + 1)
    if event:
        first = max(first, event[3] * 60)
    ranges = []
    for h in range(max(11, first // 60), 24):
        if free(s, base + h * 3600):
            lower = max(first, h * 60)
            if lower < (h + 1) * 60:
                ranges.append((lower, (h + 1) * 60))
    count = sum(b-a for a,b in ranges)
    if not count:
        return
    # Stable if a day is rebuilt after an interrupted save. Never consume the life RNG.
    offset = (day * 157 + s["born"] * 73 + s["run"] * 43 + kind * 313) % count
    for a,b in ranges:
        if offset < b-a:
            minute = a + offset
            break
        offset -= b-a
    wanted = data.get("minute") if isinstance(data,dict) else None
    if type(wanted) is int and any(a <= wanted < b for a,b in ranges):
        minute = wanted
    other = find_plan(s, day, 3-kind)
    if other and abs(base+minute*60-other["at"]) < 30*60:
        for candidate in (minute+45, minute-45):
            if any(a <= candidate < b for a,b in ranges):
                minute = candidate
                break
    lines=script(data)
    if lines and repeated(s,lines[0],plans):lines=None
    # A missing or rejected script must not block a better one at the next sync.
    if old and lines is None and wanted is None:return
    plan = {"at":base+60*minute, "kind":kind, "fixed":bool(fixed and lines),
            "lines":lines, "event":event[:3] if event else None}
    if old:plans.remove(old)
    plans.append(plan)
    plans.sort(key=lambda p:p["at"])

def day_start(s, t):
    day = life.dayof(t)
    if day < life.dayof(s["chatSince"]) or s["gone"]:return
    if s["chatDay"] == day:return
    s["chatDay"] = day
    s["chatMask"] = 0
    s["chatPlans"] = [p for p in s["chatPlans"] if life.dayof(p["at"]) >= day]
    schedule(s, day, 1, t)
    event = s.get("outing")
    if event and event[0] == day:
        schedule(s, day, 2, t, event=event)

def needed(s):
    day = life.dayof(s["at"])
    dates = {}
    for label,d in (("today",day),("tomorrow",day+1)):
        p = find_plan(s,d,1)
        if not locked(p) and not (s["chatDay"]==d and s["chatMask"]&1):
            dates[label] = life.date(d)
    return dates

def _line(value, limit):
    if isinstance(value,str):
        value = " ".join(value.split())
        if 0 < len(value) <= limit:return value

def branches(value):
    if not isinstance(value,list) or len(value) not in (2,3):return
    out=[]
    for row in value:
        if not isinstance(row,list) or len(row)!=2:return
        a,b=_line(row[0],18),_line(row[1],32)
        if not a or not b:return
        out.append([a,b])
    if len({normalized(row[0]) for row in out})==len(out) and len({normalized(row[1]) for row in out})==len(out):
        from reply_text import branches as complete
        return complete(out)

def script(obj):
    if not isinstance(obj,dict):return
    line = _line(obj.get("line"),32)
    options = branches(obj.get("replies"))
    late = obj.get("late")
    if not line or not options or not isinstance(late,list) or len(late) not in (2,3):return
    late = [_line(v,18) for v in late]
    if not all(late) or len({normalized(x) for x in late})!=len(late):return
    if any(similar(normalized(line),normalized(b)) for a,b in options):return
    from reply_text import late as complete
    result = [line,options,complete(late)]
    more = obj.get("more")
    if isinstance(more,list) and len(more)==2:
        q,opts = _line(more[0],32),branches(more[1])
        if q and opts and not similar(normalized(line),normalized(q)):result.append([q,opts])
    return result

def mentions(value,name):
    if isinstance(value,str):return name in value
    if isinstance(value,dict):value=value.values()
    elif not isinstance(value,(list,tuple)):return False
    return any(mentions(part,name) for part in value)

def apply(s,obj,pending_name=""):
    t=s["at"]; day=life.dayof(t)
    enable(s,t); day_start(s,t)
    bundle=obj.get("chats")
    if not isinstance(bundle,dict):bundle={}
    if pending_name:bundle={k:v for k,v in bundle.items() if not mentions(v,pending_name)}
    origin=obj.get("_chat_day",day)
    for name,d in (("today",origin),("tomorrow",origin+1)):
        if day<=d<=day+1:
            schedule(s,d,1,t,bundle.get(name),fixed=True)
    event=s.get("outing")
    if event and event[0]==day:
        schedule(s,day,2,t,bundle.get("bonus") if origin==day else None,event,True)

def deliver(s,t):
    track_activity(s,t)
    plans=s["chatPlans"]; day=life.dayof(t)
    while plans and plans[0]["at"]<=t:
        p=plans.pop(0); kind=p["kind"]
        if s["chatDay"]!=day or s["chatMask"]&kind or s["gone"]:continue
        if not free(s,t):
            event=s.get("outing") if kind==2 else None
            if kind==1 or (event and event[:3]==p["event"]):
                schedule(s,day,kind,t,event=event,fixed=p["fixed"])
                later=find_plan(s,day,kind)
                if later:
                    later["lines"]=p["lines"];later["fixed"]=bool(locked(p))
            continue
        if kind==2:
            life.attend_outing(s)
            if s.get("last_outing")!=p["event"]:continue
        words=p["lines"]
        if not words or repeated(s,words[0]):
            from chat_samples import choose
            words=choose(s,t,p["event"],plans)
        record(s,words[0])
        s["chatMask"] |= kind
        s["chatN"]+=1; s["chatUnread"]+=1; s["chatLast"]=t
        entry={"id":s["chatN"],"t":t,"seen":False,"phase":0,"messages":[[0,t,words[0]]],
               "replies":words[1],"late":words[2]}
        if len(words)>3:entry["more"]=words[3]
        s["chatOut"].append(entry)

def reply_options(entry,live):
    import reply_text
    if live:return [row[0] for row in reply_text.branches(entry['replies'])]
    if entry['phase']==1:return ('你先忙，回头再聊。','等你有空再告诉我。','刚看完，家里惦记你呢。')
    return reply_text.late(entry['late'])

def answer(entry,index,live,now):
    phase=entry["phase"]
    if phase==2 or index not in (0,1,2):return False
    msg=entry["messages"]
    if live:
        from reply_text import branches as complete
        choice,echo=complete(entry["replies"])[index]
        msg.extend(([1,now,choice],[0,now,echo]))
        more=entry.pop("more",None)
        if more:
            msg.append([0,now,more[0]])
            entry["replies"]=more[1];entry["phase"]=1
            return True
    else:msg.append([1,now,reply_options(entry,False)[index]])
    entry["phase"]=2
    for key in ("late","more","replies"):entry.pop(key,None)
    return True
