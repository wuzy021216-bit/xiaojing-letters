"""Letters tied to actual deliveries, dates, and Sunday mail time."""
import life,journey

def gift(s,d):
    if not life.chats.free(s,s["at"]) or life.current_outing(s) or life.place(s)!="desk":return
    home=[k for k,p,n in s.get("giftItems",()) if not p and n and k in life.GOODS]
    new=s.get("newParcel",[])
    old=s["parcel"];later=s["used"]
    follow=False
    if new:
        k=new.pop(0)
        if k not in home:return
    elif later and later[0][0]<=d and d-s.get("useDay",-100)>=2:
        when,k=later.pop(0);follow=True
        if k not in home:return
    elif old and d-s.get("useDay",-100)>=3:
        k=old.pop(0)
        if k not in home:return
    else:return
    name,_,_,art=life.GOODS[k]
    lines={
     "notebook":("我把第一张酒谱抄进去了，留白比字多。好给调坏的那几杯留地方。","翻到第一页，原来当时连冰块都画了个小方框。今天我在旁边打了个勾。"),
     "poster":("贴在门边试了三回，终于找到开门时不会遮住演员名字的位置。","回家一开灯，墙上的字先亮。我给那面墙起名叫散场口。"),
     "pin":("扣在了布袋内侧。挤地铁时碰不到人，我伸手拿钥匙时刚好摸到。","差点把袋子落在店里，同事认出那枚小章，追到门口喊我。"),
     "cup":("第一次倒热水时杯底响了一声。我用勺子轻轻敲，居然能接上。","现在一听见勺子碰杯沿，我就知道水没倒满，闭着眼也行。"),
     "scarf":("对着镜子学你以前的系法，绕到第二圈就只剩两只眼睛了。","在围巾里发现一根蓝头发。你看，我连自己的毛都收集。"),
     "plush":("让它替你占了半个枕头。试睡五分钟，它先被我挤到墙边了。","今天醒来第一件事是伸手捞它。这回抱得好好的。"),
     "camera":("用它拍了窗框，第一张歪得很像北京的巷子。","这几天在同一扇窗前多拍了几次，才发现阳光每天走得不一样远。"),
     "album":("我把第一页空了下来，想留给以后咱俩的合影。","翻到那张空白页了。我拿铅笔描了两个脑袋，谁也不许抢中间。"),
     "cards":("我挑了一张夹进书里，露出一小截边，当作回家的路标。","今天翻到夹着它的那页。上次没看完的那行字，还在等我。"),
     "badge":("我把它别在包上，背过来照镜子，会看到一个小小的亮点。","背包磨出一道浅印子，只有它下面的布还是原来的颜色。"),
     "phone":("把家里的号码放在第一格。我才发现这串数字我一直背得出来。","我录了几秒窗外的声音。听回放才听见自己在旁边哼歌。"),
     "tea":("只抓了一小撮，屋里已经都是花香了。","第二泡放凉了更好喝，我记下了用多少水。")}
    use=lines.get(k,lines.get(art))
    if k.startswith("a") and art not in ("camera","cup","scarf","plush","tea","phone"):
        use=("特意在桌边给它腾了块地方，坐下正好看得见。","本来想收好，收进去以后总往那个位置看，又摆回去了。")
    body=("还记得你寄来的" if follow else "今天拿出了你寄来的")+name+("吗？" if follow else "。")+use[int(follow)]
    s["displayed"]=k;s["useDay"]=d;s["giftEcho"]=body
    life.remember(s,body);life.log(s,body)
    tile={"cup":9,"tea":9,"camera":8,"scarf":4,"plush":3}.get(art,art)
    journey.snap(s,d,tile,name+"，"+("又陪了我一天" if follow else "放到手边了"))
    if not follow:
        later.append([d+7,k])
        journey.letter(s,d,"你寄来的"+name,body,["听着就像你。","改天让我看看。","用得顺手就好。"])
    else:s["revisit"]=[d,body]

def album(s,d):
    monday=journey.week(d)
    if s.get("sentWeek",-1)>=monday:return
    if s.get("rollDay")!=monday or len(s.get("roll",()))<2:
        journey.still(s,d)
    frames=sorted(s["roll"],key=lambda x:x[0])
    def work(r):return r[1] in (7,0,11,"@bar","@bar_day")
    choice=s.pop("albumPick",-1)
    picked=False
    if choice>=0:
        for frame in frames:
            if (choice==0 and work(frame)) or (choice==1 and not work(frame)):
                frames.remove(frame);frames.insert(0,frame);picked=True;break
    a=s.get("revisit")
    extra=a[1] if a and monday<=a[0]<=d else ""
    body=life.date(max(monday,s["born"]))+"到"+life.date(d)+"，留了%d张。"%len(frames)
    if picked:body+="你上次说想先看的，我夹在最前面了。"
    caption=frames[-1][2]
    body+=("看到“"+caption+"”那页，想起这周过得好快。","我想让你猜猜，我最喜欢的是哪张。提示是“"+caption+"”。","最后一张的字写歪了。“"+caption+"”，这样看清了吧。","把“"+caption+"”这页对着灯看，就像又回到那天。")[(d//7)%4]
    body+=extra
    back=s.get("backPage")
    if back and d-back[0]>=7 and d-s.get("lastEcho",-100)>=21:
        body+="背面是我抄的那句。"+life.date(back[0])+"，你说“"+back[1]+"”"
        s.pop("backPage");s["lastEcho"]=d
    m=journey.letter(s,d,"这周的生活相册",body,["下回先看上班的。","想先看生活小事。","你最喜欢的放前面。"],"album")
    m["album"]=frames
    s["lastBook"]=m["id"];s["sentWeek"]=monday
    s.pop("roll",None);s.pop("rollDay",None)

def occasion(s,d):
    age=d-s["born"];y,m,day=life.ymd(d);start,month,born=life.ymd(s["born"])
    key="";tile=10
    if age==30:
        key="30";title="钥匙不用看了"
        body="搬来整整三十天。刚才摸黑把门打开，忽然想起头一天把钥匙插反了三次。今天这点小事，想第一个告诉你。"
    elif age==100:
        key="100";title="寄给第一百天"
        body="来北京满一百天。我给刚下车的自己留了张纸条，说你会慢慢认得这座城市。要是她不信，就给她看咱俩寄过的这些信。"
    elif y>start and (m,day)==(month,born):
        key=str(y);title="来北京%d年了"%(y-start)
        body="出门前站在门口，试着回想第一天屋里的样子。那时候屋子真空啊。现在光把你寄来的心意一件件数完，就要好久。"
    if key:mark(s,d,key,title,body,tile)
    if s.get("menuDay")==d-7:
        key="menu";title="酒单上的第七天";tile=0
        body="整整一周了。昨晚有位客人没翻酒单，直接说了“"+s["drink"]+"”。我转身去取冰，笑了一路。"
        mark(s,d,key,title,body,tile)
    if s.get("promotionDay")==d-1:
        key="job";title="新名牌";tile=7
        body="新工作定下来的第二天，我把旧名牌夹进抽屉。试着念了一遍新的头衔，居然差点笑出声。"
        mark(s,d,key,title,body,tile)

def mark(s,d,key,title,body,tile):
    marks=s.setdefault("marks",[])
    if key in marks:return
    marks.append(key)
    if s["keeps"] and key not in ("menu","job"):
        row=s["keeps"][0 if key=="30" else -1]
        body+="有句话我还留着。你说过，“"+row[2]+"”"
    life.remember(s,title+"。"+body)
    journey.snap(s,d,tile,title)
    journey.letter(s,d,title,body,["我也记得那天。","替你高兴。","这一页我收好啦。"],"date")

def run(s,d,kind):
    if kind=="album":album(s,d)
    elif kind=="date":occasion(s,d)
    else:gift(s,d)
