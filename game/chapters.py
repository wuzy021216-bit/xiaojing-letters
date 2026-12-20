"""A shift-based serial. A reply only affects its still-open chapter."""
import life,journey

def run(s,d,kind):
    r=s["road"]
    stage,n,_,choice,_=r
    drink="“"+s["drink"]+"”"
    advice=choice if choice in (0,1) else (s["born"]+n)%2
    opts=["把这张纸留好。","慢慢来，我在听。","下回还想听后续。"]
    delay=4;tile=7
    if stage==0:
        quote=""
        for a in s["keeps"]:
            if s["drink"] in a[1]:
                quote="那天你回我“"+a[2]+"”我把这句话写在了背面。";break
        title="杯垫的背面";tile=0
        body="我把"+drink+"写上杯垫。"+quote+"店长问，醒来第一口是什么味道？我一张嘴，才发现自己只想好了名字。"
        opts=["像剥开一只橘子。","像刚泡好的热茶。","你睡醒了尝尝看。"]
        goal="把"+drink+"调到能上酒单";delay=2
    elif stage==1:
        s["path"]="烤橘皮" if advice==0 else "冷泡茶"
        title="倒掉的第一杯"
        body="试了"+s["path"]+"。刚调完明明很香，等我洗完三个杯子再喝，只剩水味。我管它叫"+drink+"，它却连五分钟都等不了。"
        opts=["把冰换成大一点的。","先把杯子冰凉。","照你的想法再试。"]
        goal="让第一口的香气留到最后一口";delay=3
    elif stage==2:
        trick="一整块方冰" if advice==0 else "提前冻过的杯子"
        title="酒单最下面";tile=0
        body="换成"+trick+"，这次洗完杯子，"+s["path"]+"的味道还在。店长拿我那张杯垫垫着纸，把"+drink+"抄到了酒单最下面。那一行是我的。"
        goal="攒够一场盲品会的经验";s["menuDay"]=d
    elif stage==3:
        title="号码牌";tile=11
        body="店里要办盲品会。报名表上有个小框，问我愿不愿意把配方交给另一个人，让对方替我调一杯。"
        opts=["看看别人调的味道。","先自己练稳一点。","按你的性子来。"]
        goal="让别人也能调出这杯酒";delay=5
    elif stage==4:
        s["pair"]=not advice
        title="半颗到底有多大"
        body=("搭档看了我的配方，拿两只大小差一倍的柠檬给我看。" if not advice else "我自己练了三晚，今天换了一筐柠檬才发现哪里不对。")+"上面写着半颗。笑死，我以前考数学也没这么认真称过东西。"
        goal="写出一份能照着做的酒谱";delay=5
    elif stage==5:
        title="第三号杯"
        body=("搭档照着我写的克数，一次就调对了。" if s.get("pair") else "我给每一步标了秒数，换班的人终于也调对了。")+"盲品时我没喝出哪杯是自己调的。散场了还蹲在桌边，拍那两只空杯底。"
        goal="争取独立负责一晚的菜单"
        opts=["做一晚家乡的味道。","让客人自己取名吧。","选你最想做的主题。"]
    elif stage==6:
        s["theme"]="回家的路" if not advice else "无名酒单"
        title="轮到我当晚班主理人"
        body="下个月有一晚交给我了。主题叫“"+s["theme"]+"”。"+("我想收集大家家门口的气味。第一张纸上写的是晒热的床单。" if not advice else "我把酒名一栏留白，打算每桌放一支铅笔。")
        goal="做完第一场主题夜";delay=6
    elif stage==7:
        title="打烊后的小票";tile=11
        body="“"+s["theme"]+"”结束了。"+("最后一位客人说，家里楼下也有人晒床单。" if s["theme"]=="回家的路" else "有人在空白处写了“周一不用早起”。和我起名的水平差不多。")+"我把今晚的小票叠好，想攒出自己的小店。"
        goal="先攒到两万元，留足房租再看店面";delay=6
    elif stage==8:
        if life.risk(s)<20000:
            r[2]=n+5
            if not s.get("saving"):
                s["saving"]=True
                life.log(s,"先留足近期支出，再存开店的钱。")
            return
        title="一扇空窗";tile=10
        body="留完这几天要交的钱，还攒下了两万。巷口有扇空窗，下午能晒到太阳。店里也愿意让我带新人。我还没签东西，想听听你怎么想。"
        opts=["先借个窗口试营业。","先在店里带带新人。","我相信你的判断。"]
        goal="在自己的窗口和带新人之间做决定";delay=5
    elif stage==9:
        s["line"]="窗口" if not advice else "带教"
        title="第二把钥匙" if not advice else "第一位学生"
        body=("店长把临街那扇窗借给我试一个月，不收租金。钥匙跟家里的挂在一起，走路叮当响。" if not advice else "我把那张写着半颗柠檬的旧配方给新人看。看完他就敢问我问题了。")
        goal="把试营业做满一个月" if not advice else "陪新人走完第一个月";delay=22
    else:
        # Keep the two careers separate after the first arc.
        season=("冬","春","夏","秋")[life.ymd(d)[1]%12//3]
        window=s.get("line")=="窗口"
        turn=(stage-10)%3
        if not turn:
            title="窗口的第%d本账"%(1+(stage-10)//3) if window else "第%d本练习册"%(1+(stage-10)//3)
            body=("小窗又续了一期。有人把上回的杯套带来，让我在背面画个记号。" if window else "今天我坐在客人那边，看新人从开店忙到打烊。下班收到一页满满的问题。")+"这次想留个"+season+"天的味道。"
            opts=["闻闻当季的水果。","试试焙过的谷物。","随你喜欢。"]
            goal="写一页"+season+"日酒谱"
        elif turn==1:
            s["flavour"]="果皮" if not advice else "麦香"
            title=season+"天的样杯"
            body=("小窗前的客人" if window else "新来的徒弟")+"说这杯"+s["flavour"]+"太淡。我端起来闻了闻，发现香味全留在杯口。"
            goal="把这一季的配方定下来"
        else:
            title="新添的一页";tile=0
            body="这回先润杯再倒进去，"+s["flavour"]+"就跟着进去了。"+("小窗外有人拿着空杯排了第二次队。" if window else "这次我把署名的位置留给了徒弟。")
            goal="整理下一本"+("小窗手账" if window else "带教笔记")
        delay=(12,10,40)[turn]
    r[:]=[stage+1,n,n+delay,-1,0]
    s["beat"]=title+"。"+body.split("。")[0]+"。"
    s["goal"]=goal
    life.log(s,title);life.remember(s,life.date(d)+" "+title+"："+body)
    journey.snap(s,d,tile,title)
    r[4]=journey.letter(s,d,title,body,opts,"job")["id"]
