"""Full photographs and letterpress keepsakes. The caption belongs to the letter."""
import life
from player import INK,TEAL,BLUE,WOOD,RED,PALE,fit,lines

def stamp_sketch(v,shapes,ink,paper,x=30,y=106,size=55):
    from array import array
    shades=(INK,paper,ink,0xdcc9,TEAL,BLUE,WOOD,0xe56e)
    w=size+10;h=size+7
    ops=[("r",paper,0,0,w,h)]
    for shape in shapes:
        kind,color=shape[:2];color=shades[color]
        coords=[3+n*size//100 for n in shape[2:]];a,b,c,d=coords[:4]
        if kind==0:ops.append(("r",color,a,b,max(1,c-a),max(1,d-b)))
        elif kind==1:ops.append(("e",color,(a+c)//2,(b+d)//2,max(1,(c-a)//2),max(1,(d-b)//2)))
        elif kind==2:ops.append(("l",color,a,b,c,d))
        else:ops.append(("p",color,array("h",coords)))
    v.rect(x-3,y-3,w+6,h+6,ink);v.illustration(x,y,w,h,ops)

def draw(v,m,text):
    r=m["print"];mode=r.get("medium","note")
    if r.get("plate"):
        v.image("photo_"+r["plate"],15,57);return
    if mode=="photo":
        v.rect(22,61,196,148,0xeb48)
        v.album(r["photo"],24,63);return
    paper=0xff9a;stamp=(TEAL,RED,BLUE)[r["seed"]%3]
    v.rect(17,59,206,151,WOOD);v.rect(19,61,202,147,paper)
    date=life.date(m["d"]);seed=r["seed"]
    if mode=="ticket":
        v.album(11,19,61,65,147-3,(seed%44)+12,0)
        for y in range(66,204,10):v.rect(87,y,2,4,WOOD)
        text(99,73,"留给家里",stamp,paper)
        for j,line in enumerate(lines(r.get("stub") or m["title"],111)[:2]):text(99,107+j*22,line,INK,paper)
        text(99,166,date,BLUE,paper)
        text(99,187,"%04d"%m["id"],stamp,paper)
    elif mode=="detail":
        v.album(r["photo"],24,69,94,116,seed%99,(seed//101)%29)
        text(127,73,date,BLUE,paper)
        for j,line in enumerate(lines(r["focus"],84)[:4]):text(127,105+j*21,line,INK,paper)
        v.rect(29,193,82,1,stamp)
    else:
        text(29,70,"小鲸手记",stamp,paper);text(155,70,date,BLUE,paper)
        v.rect(29,96,181,2,stamp)
        quote=r.get("focus") or m["title"]
        left=31
        if r.get("shapes"):
            stamp_sketch(v,r["shapes"],stamp,paper);left=105
        for j,line in enumerate(lines(quote,205-left)[:3]):
            y=108+26*j;v.rect(left,y+22,209-left,1,0xef13);text(left,y,line,INK,paper)
        # Each paper has its own impression and edition number in the archived print.
        for j in range(14):
            if (seed>>(j%12))&1:v.rect(33+j*3,188,1+(j%2),9,stamp)
        text(142,182,"%04d"%m["id"],stamp,paper)


def week(p,v,top,text,foot):
    frames=p.mail["album"];i=p.album_pg
    d,tile,note=frames[i];paper=0xfffe
    top("一周相册",life.date(d)+" "+life.WEEK[life.weekday(d)])
    v.rect(12,52,220,227,WOOD);v.rect(9,49,220,227,paper)
    v.rect(22,60,196,148,TEAL)
    if isinstance(tile,str) and tile.startswith("@"):
        v.image(tile[1:],0,43)
        v.rect(0,243,240,50,paper)
        for j,line in enumerate(lines(note,212)[:2]):text(13,246+j*22,line,INK,paper)
    elif type(tile)==int:v.album(tile,24,62)
    elif tile.startswith("!"):v.image("photo_"+tile[1:],15,57)
    elif tile.startswith("#"):
        import binascii
        data=binascii.unhexlify(tile[1:]);rows=[];j=0
        while j<len(data):
            n=8 if data[j]==3 else 6
            rows.append(data[j:j+n]);j+=n
        v.rect(24,62,192,144,PALE)
        stamp_sketch(v,rows,RED,paper,57,72,116)
    else:
        v.rect(24,62,192,144,PALE)
        v.rect(58,92,124,85,WOOD);v.rect(56,90,124,85,paper)
        v.image(tile,68,104)
        v.rect(91,85,54,10,0xee2e)
    if not (isinstance(tile,str) and tile.startswith("@")):
        for j,line in enumerate(lines(note,202)[:2]):text(19,219+j*23,line,INK,paper)
        for j in range(len(frames)):v.rect(20+j*50,266,48,3,TEAL if j==i else PALE)
    foot("↑↓ 翻页 %d/%d  ○ 返回"%(i+1,len(frames)))
