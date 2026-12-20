"""Each contact keeps their own last meeting, state, and open invitation."""
import life,journey

def run(s,d,kind):
    links=s["links"]
    names=[label.split("（")[0] for label in s["people"]]
    if not names:return
    for name in names:
        if name not in links:
            if len(links)>=10:
                for other in list(links):
                    if other not in names:
                        del links[other];break
            links[name]=[s.get("metDay",d) if name==names[-1] else d,"初识","还在慢慢了解。",0,-1,0]
    promised=s.get("walk")==d
    if not promised and (life.weekday(d)!=0 or life.current_outing(s)):return
    if promised:name=names[-1]
    else:
        name=min(names,key=lambda a:links[a][0])
        # A friend who has been waiting longest gets the next free afternoon.
        for n in names:
            if links[n][3] and d-links[n][0]>=6:name=n;break
    row=links[name]
    last,bond,_,pending,choice,count=row
    role=s["people"][names.index(name)]
    clock="修钟" in role or "修表" in role
    flowers="花店" in role or "花艺" in role
    if not promised and count>=4 and not pending and d-last<14:return
    if not promised and d-last<5:return
    busy=s.get("gig")==d
    opts=["给彼此留点时间。","说开就好了。","照你的节奏来。"]
    title="";new=bond;tile=5;ask=False
    if promised:
        new="好友" if count>=2 else "熟人"
        line="一起走了很远，收好一张票根。";tile=11
    elif busy and not pending:
        if bond=="初识":return
        new="有点别扭";title="等了半小时";ask=True
        line="临时加班，忘了改约。等我看到消息，"+name+"已经自己回去了。"
    elif pending or bond=="有点别扭":
        if choice==0 or (choice==-1 and busy):
            new="暂时疏远";line="我先给"+name+"留了条消息。对方回了一句，等忙完再聊。"
        else:
            new="和好了"
            if "加班" in row[2]:line="我给"+name+"打了电话。原来对方在意的是我没提前说。我们约好，下次有变先告诉对方。"
            elif clock:line="我给"+name+"道了歉。那只表修了两晚，当然舍不得借。我可以带着杯子去摊上计时。"
            elif flowers:line="我跟"+name+"说，以后先问清楚再替人答应。忙完这阵，咱们只约顿饭。"
            else:line="我给"+name+"打电话，说上次是我太着急。这次我等到对方说完了才挂。"
        title="电话那头";tile="phone"
    elif bond=="暂时疏远":
        if d-last<14:return
        new="重新联系";line=name+"发来一张旧照片，问我还记不记得那天。我们聊到了晚饭。";tile="phone"
        title="隔了好久"
    elif count==0:
        new="熟人"
        if clock:line=name+"给我听一块停了好久的表。刚响了两声，旁边睡觉的猫就把耳朵竖起来了。"
        elif flowers:line=name+"教我把折了的花茎剪短，插进一只矮杯里。原来断掉的地方也能开花。"
        else:line="我和"+name+"在巷口碰到，各买了一份点心，又掰开换了一半。"
    elif count==1:
        new="朋友";line=name+"记得我上夜班，把约人的时间从早上八点划掉，改成了下午三点。"
        title="被改掉的八点";tile="phone"
        if clock:
            title="一块旧秒表";tile=7
            line=name+"听说我调酒要计时，翻出一块旧秒表。咱俩蹲在摊前看秒针走了一整圈。"
        elif flowers:
            title="最短的花枝";tile=9
            line=name+"专门给我留了两枝短花，说这种长度搁在吧台上，正好不会挡住客人的脸。"
    elif count==2 and bond not in ("和好了","重新联系"):
        new="有点别扭";title="我把话接早了";ask=True;tile="phone"
        line=name+"说起最近的一件烦心事。我忙着出主意，对方忽然说，能不能先听我讲完。我才发现自己插了三次嘴。"
        if clock:
            title="没借到的表"
            line="我想把那只秒表带去上班，"+name+"按住了盒子。我说用完就还。对方说，你都没问我愿不愿意。"
        elif flowers:
            title="多答应的一束花"
            line="同事问谁能帮忙布置桌子，我顺口报了"+name+"的名字。对方听说后半天没回话。我忘了先问那天忙不忙。"
    else:
        new="好友"
        j=(count+len(name))%4
        line=(name+"把上次我没吃够的那半份点心又买了一份。","我陪"+name+"坐了一会儿，这次等对方说完才开口。",name+"问我最近睡得怎么样。居然有人记得我白天才睡。","今天换我给"+name+"留了一份刚出炉的点心。")[j]
        if clock:line=(name+"请我帮忙听秒针走得匀不匀，猫在旁边不耐烦地甩尾巴。","我带水去"+name+"的摊子，给一块慢表当了半小时的计时员。",name+"说那只爱睡觉的猫，最近听见我脚步声就往外探头。","我和"+name+"换了个座位，原来从摊子后面看，胡同是另一种样子。")[j]
        elif flowers:line=(name+"发来一张花店收工的照片，地上的碎叶子刚好像一条鱼。","去找"+name+"吃饭，顺便把上次的空花瓶还了。",name+"教我打了个不容易松的结。回家一试，又忘了一半。","我给"+name+"留了靠窗的座位，聊了半天，谁都没提工作。")[j]
        if bond!="好友":title="现在能说心里话了"
    row[:]=[d,new,line,0,-1,count+1]
    life.log(s,name+" · "+new+"。"+line)
    if title or count==0:life.remember(s,life.date(d)+"，"+name+"："+new+"。"+line)
    journey.snap(s,d,tile,name+" · "+new)
    if not title:return
    if ask:opts=["先让对方静一静。","打个电话认真道歉。","你自己拿主意吧。"]
    m=journey.letter(s,d,title,line+("我现在该打过去吗？" if ask else ""),opts,"friend")
    m["who"]=name
    if ask:row[3]=m["id"]
