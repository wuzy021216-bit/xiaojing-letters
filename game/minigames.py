"""Shared timing, scoring and painted-pixel collision for the two arcade games."""
from runner_masks import MASKS

LEVELS=8
PLAYER_X=14
FLOOR=206
JUMP_MS=900
SLIDE_MS=840

def speed(level):
    return 112+12*(level-1)  # pixels per second

def letter_seconds(level):
    return 0 if level==1 else 10-level

def pose(g):
    age=g["time"]-g["action_at"]
    if g["action"]==0 and 0<=age<JUMP_MS:
        rise=4*53*age*(JUMP_MS-age)//(JUMP_MS*JUMP_MS)
        return "jump",PLAYER_X,FLOOR-65-rise
    if g["action"]==1 and 0<=age<SLIDE_MS:return "slide",PLAYER_X,FLOOR-41
    return "runner",PLAYER_X,FLOOR-66

def obstacle(g):
    return ("puddle",g["x"]//1000,FLOOR-11) if g["shape"]==0 else ("awning",g["x"]//1000,143)

def touches(actor,item):
    name,ax,ay=actor; key,bx,by=item
    aw,rows=MASKS[name];bw,other=MASKS[key]
    offset=bx-ax
    if offset>=aw or -offset>=bw:return False
    for y in range(max(ay,by),min(ay+len(rows),by+len(other))):
        a=rows[y-ay];b=other[y-by]
        if (a & (b<<offset)) if offset>=0 else ((a<<-offset) & b):return True
    return False

def new(level,ms,mark,shape):
    return {"level":level,"round":0,"score":0,"bag":0,"mark":mark,"shape":shape,
            "x":240000,"hit":False,"cleared":False,"time":0,"action":-1,"action_at":0,
            "last":ms,"draw":ms,"letter_age":0}

def step(g,elapsed):
    # Keep fast falls and low frame rates from passing through thin sprite edges.
    cue=None
    while elapsed>0:
        dt=min(18,elapsed);elapsed-=dt
        g["time"]+=dt;g["x"]-=dt*speed(g["level"])
        if g["hit"] or g["cleared"]:continue
        item=obstacle(g)
        if item[1]>80:continue
        if touches(pose(g),item):
            g["hit"]=True;cue="splash" if g["shape"]==0 else "miss"
        elif item[1]+MASKS[item[0]][0]<=PLAYER_X:
            g["cleared"]=True;g["score"]+=1;cue="coin"
    return cue

def reward(kind,score):
    return 100+30*score+(60 if kind=="sort" and score==8 else 0)
