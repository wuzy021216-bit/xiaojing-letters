"""Small illustrated prints drawn from a letter's frozen composition, in LCD pixels."""
from array import array

W,H=208,156
def rgb(n):return ((n>>19)<<11)|(((n>>10)&63)<<5)|((n>>3)&31)
INK,CREAM,RED,HONEY,PINE,BLUE,WOOD,PINK=[rgb(n) for n in (
    0x283849,0xffefce,0xbd5542,0xe9b361,0x45675e,0x91bbc6,0x905f47,0xe4a794)]
CHALK,TEAL,OLIVE,SAND,BRICK,SLATE,PLUM,SKY=[rgb(n) for n in (
    0xfff9e5,0x639594,0x959568,0xe2cdab,0x9e776a,0x51657a,0x5a4650,0xc7d8cb)]
COLORS=(INK,CREAM,RED,HONEY,PINE,BLUE,WOOD,PINK)

class Drawing:
    def __init__(self,seed):
        self.seed=seed
        self.ops=[]
    def pick(self,n):
        self.seed=(self.seed*1664525+1013904223)&0x3fffffff
        return (self.seed>>10)%n
    def rect(self,c,x,y,w,h):self.ops.append(("r",c,x,y,w,h))
    def oval(self,c,x,y,rx,ry):self.ops.append(("e",c,x,y,rx,ry))
    def line(self,c,x,y,xx,yy):self.ops.append(("l",c,x,y,xx,yy))
    def poly(self,c,*points):self.ops.append(("p",c,array("h",points)))

def street(d,r):
    night=r["night"];snow=r["weather"]=="snow";wet=r["weather"]=="rain"
    sky=SLATE if night else BLUE if wet else SKY
    d.rect(sky,0,0,W,H)
    vx=66+d.pick(80);horizon=66+d.pick(24)
    d.oval(CREAM if not night else SAND,24+d.pick(157),15+d.pick(17),8,8)
    d.rect(SAND if not night else SLATE,0,horizon,W,H-horizon)
    for side in (0,1):
        edge=207*side;sign=1 if side==0 else -1;span=abs(edge-vx)
        for k in (3,2,1,0):
            x=vx+((edge-vx)*(5-k))//5
            xx=vx+((edge-vx)*(4-k))//5
            base=horizon+((5-k)**2)*2
            near=base-(31+(4-k)*12+d.pick(10));far=near+(horizon-near)//(5-k)
            shade=(INK,SLATE,PLUM)[d.pick(3)] if night else (BRICK,SAND,WOOD)[d.pick(3)]
            d.poly(shade,x,near,xx,far,xx,horizon+(4-k)**2*2,x,base)
            d.poly(CREAM if snow else INK,x-sign*3,near,x,near-5,xx,far-2,xx+sign*2,far+2)
            mid=(x+xx)//2
            d.rect(INK,mid-3,near+13,max(4,span//12),max(6,(base-near)//3))
            d.rect(HONEY if night else TEAL,mid-2,near+14,max(2,span//12-3),max(4,(base-near)//3-3))
        d.line(CREAM if not night else BLUE,edge,143,vx,horizon)
    d.line(INK,0,13,vx,33);d.line(INK,vx,33,207,5)
    if r.get("detail")=="lamp" or night:
        x=24 if vx>103 else 183
        d.rect(INK,x,40,3,80);d.line(INK,x+1,40,x-11,44)
        d.oval(HONEY,x-11,48,6,7);d.rect(INK,x-18,41,14,3)
    for i in range(22):
        x=d.pick(W);y=horizon+4+d.pick(H-horizon-4)
        d.line(BLUE if wet or night else CREAM,x,y,x+2+d.pick(8),y)
    if snow or wet:
        for i in range(28):
            x=d.pick(W);y=d.pick(H)
            if snow:d.oval(CHALK,x,y,1+d.pick(2),1)
            else:d.line(BLUE,x,y,x-2,y+5)

def interior(d,r):
    night=r["night"];h=64+d.pick(19);window=118 if d.pick(2) else -24
    d.rect(SLATE if night else SAND,0,0,W,H)
    d.rect(INK if night else BRICK,window,0,102,h-7)
    d.rect(PLUM if night else SKY,window+4,0,94,h-13)
    for i in range(7):
        x=window+5+i*13;top=18+d.pick(15)
        d.rect(INK if night else TEAL,x,top,15,h-top-12)
        if night:d.rect(HONEY,x+4,top+7,3,3)
    if r["weather"]:
        for i in range(12):
            xx=window+6+d.pick(84);yy=3+d.pick(h-22)
            if r["weather"]=="snow":d.oval(CHALK,xx,yy,1,1)
            else:d.line(BLUE,xx,yy,xx-2,yy+4)
    d.rect(WOOD,window+51,0,4,h-9);d.rect(WOOD,window+2,14,99,3)
    d.rect(PLUM if night else WOOD,0,h,W,H-h)
    d.poly(BRICK if night else HONEY,12,h+3,65,h+3,164,155,61,155)
    for y in range(h+8,H,15):
        d.line(WOOD if night else BRICK,0,y+5,207,y)
        x=d.pick(140);d.line(SAND if not night else BRICK,x,y+1,x+11+d.pick(18),y)

def bar_counter(d,r):
    night=r["night"];edge=78+d.pick(10)
    d.rect(INK if night else PLUM,0,0,W,H)
    for level in (23,61):
        x=-7+d.pick(16)
        for j in range(10):
            w=7+d.pick(9);h=10+d.pick(15);shade=(PINE,TEAL,WOOD,BRICK)[d.pick(4)]
            d.rect(shade,x,level-h,w,h)
            d.rect(shade,x+w//3,level-h-6,max(2,w//3),6)
            if j%3!=0:d.rect(SAND,x+2,level-7,max(3,w-4),4)
            x+=w+5+d.pick(9)
        d.rect(WOOD,0,level,W,4);d.line(HONEY,0,level,207,level)
    d.rect(SLATE if night else WOOD,0,edge,W,H-edge)
    d.poly(BRICK,0,edge+18,207,edge,207,edge+12,0,edge+43)
    d.line(SAND,0,edge+18,207,edge)
    for i in range(12):
        x=d.pick(W);y=edge+4+d.pick(63)
        d.line(HONEY if i%3 else PINK,x,y,x+4+d.pick(9),y)

def scarf(d,x,y,c):
    d.poly(INK,x-52,y-15,x-16,y-39,x+47,y-18,x+33,y+12,x+54,y+24,x+32,y+36,x-6,y+9,x-38,y+10)
    d.poly(c,x-53,y-18,x-17,y-40,x+45,y-20,x+29,y+8,x+51,y+22,x+32,y+33,x-7,y+6,x-38,y+7)
    for i in range(4):
        dx=11*i;d.poly(CREAM,x-43+dx,y-21-dx//2,x-38+dx,y-24-dx//2,
                         x-12+dx,y-dx//2,x-17+dx,y+2-dx//2)
    d.poly(SLATE,x-8,y+5,x+5,y-8,x+40,y-19,x+28,y+5,x+8,y+12)
    for i in range(7):
        xx=x+31+3*i;yy=y+34-i*2
        d.line(CREAM if i%2 else c,xx,yy,xx+5,yy+8)

def cup(d,x,y,glass,detail):
    if glass:
        d.oval(INK,x,y+26,24,5);d.oval(BLUE,x,y+24,24,4)
        d.rect(CREAM,x-2,y-3,4,27)
        d.poly(INK,x-37,y-38,x+38,y-38,x+3,y+2,x-4,y+2)
        d.poly(BLUE,x-33,y-35,x+34,y-35,x+2,y-2,x-2,y-2)
        d.poly(RED,x-25,y-26,x+26,y-26,x+2,y-3,x-2,y-3)
        if detail=="ice":
            for i in range(3):
                xx=x-18+12*i;yy=y-29-d.pick(5);d.poly(CHALK,xx,yy,xx+6,yy-2,xx+9,yy+4,xx+2,yy+6)
        else:
            d.oval(HONEY,x+21,y-39,10,10);d.oval(CREAM,x+21,y-39,7,7);d.line(HONEY,x+15,y-44,x+26,y-34)
        d.line(CHALK,x-36,y-38,x+37,y-38)
    else:
        d.oval(INK,x+29,y-6,18,17);d.oval(CREAM,x+29,y-6,14,13);d.oval(WOOD,x+30,y-6,8,8)
        d.oval(INK,x,y+19,32,13);d.rect(TEAL,x-31,y-24,61,44);d.oval(TEAL,x,y+17,30,12)
        d.oval(CHALK,x,y-24,32,10);d.oval(WOOD,x,y-23,27,6)
        for i in range(3):
            xx=x-13+i*13;d.line(CREAM,xx,y-35,xx+4,y-43);d.line(CREAM,xx+4,y-43,xx+2,y-49)

def bowl(d,x,y,stove):
    if stove:
        d.rect(INK,x-37,y+11,74,29);d.rect(BRICK,x-34,y+14,68,23)
        d.rect(INK,x-14,y+18,29,18);d.poly(HONEY,x-10,y+32,x-4,y+20,x+1,y+27,x+9,y+18,x+8,y+32)
    d.oval(INK,x,y+8,48,21);d.oval(BLUE,x,y+4,47,22)
    d.oval(CREAM,x,y-7,49,18);d.oval(HONEY,x,y-8,43,13)
    for i in range(15):
        xx=x-30+d.pick(57);yy=y-13+d.pick(12)
        d.oval((CHALK,PINE,RED)[i%3],xx,yy,2+d.pick(4),2)
    d.line(WOOD,x+14,y-10,x+57,y-44);d.line(INK,x+17,y-7,x+61,y-40)

def paper(d,x,y,kind,cross):
    d.poly(INK,x-49,y-20,x+30,y-40,x+50,y+15,x-31,y+36)
    d.poly(CREAM,x-51,y-23,x+28,y-42,x+48,y+12,x-33,y+33)
    if kind=="book":
        d.poly(SAND,x-49,y-22,x-11,y-30,x+7,y+21,x-32,y+32)
        d.line(WOOD,x-10,y-31,x+7,y+21);d.poly(RED,x+13,y-37,x+19,y-38,x+25,y-23,x+21,y-25,x+19,y-20)
    for i in range(4):
        xx=x-33+i*3;yy=y-13+i*7
        d.line(SLATE,xx,yy,xx+38+d.pick(16),yy-10)
        if cross:d.line(RED,xx-1,yy+2,xx+40,yy-13)
    if kind=="coaster":
        d.oval(WOOD,x+23,y+1,9,8);d.oval(CREAM,x+23,y+1,7,6)
    d.poly(PINE,x+41,y+21,x+65,y-25,x+69,y-23,x+45,y+24)
    d.poly(HONEY,x+41,y+21,x+45,y+24,x+39,y+29)

def camera(d,x,y):
    d.oval(INK,x+4,y+20,46,7)
    d.rect(INK,x-47,y-24,93,47);d.rect(BLUE,x-44,y-21,87,15);d.rect(SLATE,x-44,y-6,87,26)
    d.rect(INK,x-34,y-29,18,5);d.rect(CREAM,x-38,y-16,12,6)
    d.oval(INK,x+8,y,23,23);d.oval(CREAM,x+8,y,18,18);d.oval(PINE,x+8,y,14,14);d.oval(BLUE,x+4,y-6,4,4)

def shop(d,x,y):
    d.rect(SAND,x-57,y-53,112,77)
    d.poly(INK,x-66,y-49,x-57,y-61,x+50,y-61,x+61,y-48)
    d.rect(RED,x-50,y-43,99,16);d.rect(TEAL,x-49,y-22,39,46);d.rect(WOOD,x-5,y-22,54,46)
    d.rect(CREAM,x,y-17,43,28);d.rect(INK,x-34,y-9,19,15)
    for i in range(3):d.rect(HONEY,x-39+i*24,y-39,14,3)
    d.rect(SAND,x-59,y+24,116,5)

def custom(d,rows,x,y):
    for row in rows:
        k,color,x1,y1,x2,y2=row[:6];c=COLORS[color]
        x1+=x-50;x2+=x-50;y1+=y-54;y2+=y-54
        if k==0:d.rect(c,x1,y1,x2-x1+1,y2-y1+1)
        elif k==1:d.oval(c,(x1+x2)//2,(y1+y2)//2,max(1,(x2-x1)//2),max(1,(y2-y1)//2))
        elif k==2:d.line(c,x1,y1,x2,y2)
        else:d.poly(c,x1,y1,x2,y2,x-50+row[6],y-54+row[7])

def frame_object(d,start,x,y,scale):
    # All object drawings are relative to their centre. Scale before placing in the shot.
    for i in range(start,len(d.ops)):
        op=d.ops[i];kind,color=op[:2]
        if kind=="p":
            coords=op[2]
            d.ops[i]=(kind,color,array("h",[(y if j%2 else x)+v*scale//100 for j,v in enumerate(coords)]))
        elif kind=="l":
            d.ops[i]=(kind,color,x+op[2]*scale//100,y+op[3]*scale//100,x+op[4]*scale//100,y+op[5]*scale//100)
        else:
            d.ops[i]=(kind,color,x+op[2]*scale//100,y+op[3]*scale//100,max(1,op[4]*scale//100),max(1,op[5]*scale//100))

def still_life(d,kind,accent,detail,x=0,y=0):
    if kind=="scarf":scarf(d,x,y,accent)
    elif kind in ("drink","tea"):cup(d,x,y,kind=="drink",detail)
    elif kind=="meal":bowl(d,x,y,detail=="stove")
    elif kind=="camera":camera(d,x,y)
    else:paper(d,x,y,kind,detail=="cross")

def ticket(d,mail):
    text=mail["title"]+mail["body"]
    paper=(CREAM,SAND,SKY)[d.pick(3)];ink=(PINE,PLUM,SLATE)[d.pick(3)]
    d.rect(ink,0,0,W,H);d.rect(WOOD,13,26,185,115);d.rect(paper,10,22,186,115)
    for x in (10,196):
        for y in range(30,136,13):d.oval(ink,x,y,4,3)
    d.rect(ink,20,32,167,2);d.rect(ink,20,124,167,2)
    for y in range(37,120,7):d.rect(BRICK,77,y,1,3)
    x=45+d.pick(6);y=75+d.pick(6)
    d.oval(ink,x,y,23,23);d.oval(paper,x,y,20,20)
    if any(w in text for w in ("音乐","演出","歌","乐队")):
        d.oval(ink,x-8,y+6,5,3);d.oval(ink,x+7,y+4,5,3)
        d.rect(ink,x-4,y-10,2,17);d.rect(ink,x+11,y-13,2,17);d.line(ink,x-4,y-10,x+12,y-13)
    elif any(w in text for w in ("电影","剧场","放映")):
        d.rect(ink,x-12,y-9,25,18);d.poly(paper,x-3,y-6,x+6,y,x-3,y+6)
    else:
        d.poly(ink,x-15,y-2,x-9,y-11,x+10,y-11,x+16,y-2)
        d.rect(ink,x-11,y,22,11);d.rect(paper,x-4,y+2,7,9)
    bits=(mail["id"]<<9)|(d.pick(511)+1)
    for i in range(23):
        d.rect(ink,86+4*i,103,1+((bits>>(i%22))&1)*2,12)
    return paper,ink

def compose(mail):
    r=mail["print"];kind=r["subject"];detail=r.get("detail","")
    d=Drawing(r["seed"])
    if mail["pic"]=="ticket":
        paper,ink=ticket(d,mail)
        return d.ops,("ticket",paper,ink)
    x=78+d.pick(54);y=89+d.pick(17);accent=(TEAL,BLUE,RED,OLIVE)[d.pick(4)]
    accent={"red":RED,"blue":BLUE,"green":PINE,"pink":PINK,"white":CREAM}.get(r.get("color"),accent)
    if kind in ("street","shop","friends"):
        street(d,r)
        if kind=="shop":shop(d,x,y)
        if kind=="friends":
            for xx,yy,c in ((x-15,y+17,accent),(x+11,y+14,WOOD)):
                d.oval(INK,xx,yy-17,7,8);d.poly(c,xx-6,yy-10,xx+6,yy-10,xx+11,yy+15,xx-10,yy+15)
                for off in (-4,3):d.rect(INK,xx+off,yy+15,3,12)
    else:
        if mail["pic"]=="bar":bar_counter(d,r)
        elif mail["pic"]=="lane":street(d,r)
        else:interior(d,r)
        if r.get("beside"):
            start=len(d.ops);still_life(d,r["beside"],TEAL,"")
            frame_object(d,start,26 if x>104 else 175,75+d.pick(18),55+d.pick(18))
        if kind in ("scarf","drink","tea","meal","camera","book","coaster"):
            start=len(d.ops);still_life(d,kind,accent,detail)
            frame_object(d,start,x,y,82+d.pick(49))
        elif kind=="flower":
            for i in range(5):
                xx=x-28+d.pick(55);yy=y-63+d.pick(26)
                d.line(PINE,x,y,xx,yy)
                for dx,dy in ((-4,0),(0,-4),(4,0),(0,4)):d.oval(PINK,xx+dx,yy+dy,4,4)
                d.oval(HONEY,xx,yy,3,3)
            d.oval(TEAL,x,y+8,17,19);d.rect(TEAL,x-8,y-14,16,16)
        elif kind=="phone":
            d.poly(INK,x-28,y-42,x+20,y-46,x+31,y+30,x-18,y+37)
            d.poly(BLUE,x-23,y-35,x+16,y-39,x+25,y+19,x-16,y+24)
            d.poly(SKY,x-20,y-33,x-5,y-34,x+19,y+18,x+8,y+19)
            d.oval(SLATE,x+7,y+27,3,2)
        elif kind=="gift":
            d.poly(WOOD,x-41,y-11,x+9,y-28,x+44,y-14,x+43,y+16,x-9,y+34,x-40,y+18)
            d.poly(HONEY,x-41,y-12,x+10,y-30,x+46,y-15,x-9,y+5)
            d.poly(CREAM,x-18,y-20,x-9,y-23,x+25,y-7,x+16,y-4)
            d.line(INK,x-9,y+5,x-9,y+34)
        elif kind=="sketch":custom(d,r["shapes"],x,y)
        elif kind=="window":
            d.poly(SAND,16,93,85,77,179,123,91,147)
            d.line(WOOD,52,86,134,134);d.line(WOOD,53,112,131,94)
        else:
            d.rect(INK,21,43,168,83);d.rect(CREAM,18,40,168,83)
            d.poly(HONEY,139,37,166,34,169,42,141,45)
            return d.ops,("note",CREAM,INK)
    return d.ops,None
