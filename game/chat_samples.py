"""Seek one matching chat from flash. Do not advance the life or animation RNG."""
import sys,binascii
import life,chats

if sys.implementation.name=="micropython":
    BANK="/art/chats.bin"
else:
    from pathlib import Path
    BANK=str(Path(__file__).resolve().parents[1]/'art'/'packed'/'chats.bin')

def conditions(s,t):
    day=life.dayof(t)
    w=life.weekday(day)
    tags={"O":""} if w<2 else {"B":"18" if w in (4,5) else "17"}
    if s.get("gig")==day:tags.pop("O",None)
    weather=life.weather(s,t)[0]
    if not life.current_outing(s,t):
        if life.place(s,t)=="lane":tags['L']=""
        elif weather in ("雨","小雨","雷雨"):tags['R']=""
        elif weather=="雪":tags['S']=""
    for at,detail in s.get("journal",()):
        if life.dayof(at)!=day or at>t:continue
        if detail.startswith("月租 "):tags["H"]=""
        elif detail.startswith("酒吧周薪 "):tags["C"]=""
        elif detail.startswith("收到家里汇款 "):tags["T"]=""
        elif detail.startswith("收到") and not detail.startswith("收到家里汇款"):
            name=detail[2:]
            if 0<len(name)<=9:tags["G"]=name
    return tags

def choose(s,t,event,plans):
    day=life.dayof(t)
    tags=conditions(s,t)
    if event:tags['E']=event[1]
    mix=(day*137+s['born']*89+s['run']*47+s.get("chatN",0)*113+s['seed'])&0x3fffffff
    mix=((mix^(mix>>12))*2654435761)&0x3fffffff
    recent=s.get('chatTopics','')
    history=s.get('chatSigs','.')
    templates=s.get("chatCards","")
    planned=[p['lines'][0] for p in plans if p.get('lines')]
    # Reward a parcel, pay day, or real outing before an ordinary conversation.
    with open(BANK,'rb') as f:
        header=f.read(4)
        if header[:3]!=b'XJ1':raise ValueError('chat bank')
        size=header[3];index=f.read(size*7)
        for mode in (0,1,2,3):
            if mode==0 and not event and not any(k in tags for k in 'GTHC'):continue
            if mode==1 and (event or mix%4!=0):continue
            for j in range(size):
                i=((mix+j*37)%size)*7
                cat=chr(index[i])
                if mode==0:
                    if cat not in tags or (cat!='E' if event else cat not in 'GTHC'):continue
                elif mode==1:
                    if cat not in tags or cat in recent:continue
                elif not 'a'<=cat<='z' or (mode==2 and cat in recent):continue
                if '.'+binascii.hexlify(index[i+3:i+7]).decode()+'.' in history:continue
                f.seek(index[i+1]+256*index[i+2])
                fields=f.readline().decode().rstrip().split(' ')
                line=fields[0]
                if '#' in line:
                    if chr(i//7+33) in templates:continue
                    value=tags[cat]
                    if len(value)+len(line)>33:continue
                    line=line.replace('#',value)
                    if '.'+chats.signature(line)+'.' in history:continue
                if any(chats.similar(chats.normalized(line),chats.normalized(x)) for x in planned):continue
                if mode<3 and chats.repeated(s,line):continue
                s["chatCards"]=(templates+chr(i//7+33))[-chats.HISTORY:]
                s["chatTopics"]=(recent+cat)[-2:]
                return [line,[[fields[k],fields[k+1]] for k in (1,3,5)],fields[7:]]
    raise ValueError("chat bank exhausted")
