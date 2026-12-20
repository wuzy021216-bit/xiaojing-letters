import life
import journey
import story
import ambient
import chats
try:
    from time import ticks_diff
except ImportError:
    def ticks_diff(a,b):return a-b
from lettering import width,advance,CELL

PAPER=0xf6f7; INK=0x19e8; DIM=0x52e9; BLUE=0x236d; SEL=0xc6b6
WOOD=0xaccd; PALE=0xffbc; RED=0xb9e7; GREEN=0x344d; GOLD=0xfde9
MANILA=0xe613; TEAL=0x234a
MAIL_ROWS=6; DETAIL_ROWS=10
VOLUMES=("静音","轻声","标准","响亮")
MAIN_PAGES=("home","games","shop","settings","contacts")
_UNLOADED=object()

def lines(text,w):
    raw=text.encode();rows=[];start=0;size=0
    for i,b in enumerate(raw):
        if 128<=b<192:continue
        step=CELL//2 if 32<=b<127 else CELL
        if b==10 or size+step>w:
            rows.append(raw[start:i].decode());start=i;size=0
        if b==10:start=i+1
        else:size+=step
    if start<len(raw) or not rows:rows.append(raw[start:].decode())
    return rows

def fit(text,available):
    if width(text)<=available: return text
    if available<advance('…'): return ''
    return lines(text,available-advance('…'))[0]+'…'


class Player:
    def __init__(self,store,now,seed,desktop=False,clock_ready=True,loaded=_UNLOADED,catchup=None):
        self.store=store;self.catchup=catchup
        if loaded is _UNLOADED:loaded=store.load()
        self.s=loaded if loaded is not None else life.fresh(now,seed)
        checkpoint=(loaded is None or "road" not in self.s or "recentLetters" not in self.s or "giftItems" not in self.s
                    or "contactN" not in self.s or self.s.get("contactEdits") or "chatSince" not in self.s or "remaining" not in (self.s.get("ai") or {}))
        if clock_ready and self.s.get("syncmsg","").startswith("请连接") and self.s["syncmsg"].endswith("校准时间。"):
            self.s["syncmsg"]="北京时间已校准";checkpoint=True
        story.restore_state(self.s,store)
        story.restore_dialogue(self.s)
        self.desktop=desktop; self.page="home"; self.i=0; self.house=False; self.shop_page=0
        self.game=None; self.notice=""; self.back="home"; self.mail=None; self.good=None
        self.letter_layout=None;self.album_pg=0;self.before_hour=None
        self.sync=None; self.toggle=None; self.nextday=None; self.setup=None; self.detail_pg=0
        self.clock_ready=clock_ready; self.set_clock=None; self.wall_time=now
        self.book=None
        self.chat_entry=None;self.chat_pages=None;self.chat_page=0;self.update_game=None
        for k in ("chatN","chatUnread","chatNotice"):self.s.setdefault(k,0)
        self.s.setdefault("chatFirst",1)
        if clock_ready:
            chats.enable(self.s,now);chats.day_start(self.s,self.s["at"])
            chats.track_activity(self.s,self.s["at"])
        self.dialogue_index=(now//10)%3;self.dialogue_since=now
        self.wifi=None; self.wifi_factory=None; self.power=None
        self.audio=None
        if type(self.s.get("volume")) is not int or self.s["volume"] not in range(4):self.s["volume"]=1
        self.s.setdefault("music",False)
        self.s.setdefault("mail_notice",self.s["mailN"])
        self.offline=False; self.dirty=True
        self.city_key=None;self.city_start=0;self.city_frame=-1
        if checkpoint or self.s["outbox"] or self.s.get("chatOut"):self.store.save(self.s)
        self.pulse(now,0,False)

    def go(self,page,i=None):
        if self.page in ('chat','chat_choice') and page not in ('chat','chat_choice'):
            self.chat_pages=None
        if page not in ('mail','reply','attachment'):self.letter_layout=None
        if page in ("weeks","letters","archive","home","games","pages"):
            self.mail=None;self.chat_entry=None;self.chat_pages=None
            if page not in ("weeks","letters"):self.book=None
            if page!=self.page and page in ("archive","home","games","pages"):
                self.release_views()
        if i is None:
            i=0
            if page=="letters" and self.book:i=self.book.cursor
            elif page=="archive" and self.s.get("chatUnread") and not self.s["unread"]:i=1
        if page!=self.page:self.city_key=None
        if page!=self.page and page=="home" and not self.house:self.next_bubble()
        elif page!=self.page and page=="now":self.dialogue_since=self.wall_time
        if self.page=="wifi" and page!="wifi" and self.wifi:self.wifi.close()
        if page=="wifi" and self.page!="wifi":
            if self.wifi is None and self.wifi_factory:self.wifi=self.wifi_factory()
            if self.wifi:self.wifi.open()
        self.page=page; self.i=i; self.detail_pg=0; self.dirty=True
        self.refresh_sound()

    def attach_audio(self,output):
        self.audio=output
        self.refresh_sound()
        self.notify_mail()

    def refresh_sound(self):
        if self.audio:
            track=None
            if self.s["music"] and not self.s["gone"]:
                if self.page in ("home","now","sound"):track=ambient.home_music(self.s,self.wall_time,self.house if self.page=="home" else False)
                elif self.page=="sort":track="sorting"
                elif self.page=="run":track="alley"
            self.audio.configure(self.s["volume"],track)

    def cue(self,name):
        if self.audio and self.s["volume"]:self.audio.play(name)

    def notify_mail(self):
        s=self.s
        if s["mailN"]<=s["mail_notice"] or not self.audio or getattr(self.audio,"asleep",False):
            return
        if s["alerts"]:return
        s["mail_notice"]=s["mailN"]
        self.save()
        if s["unread"]:self.cue("arrival")

    def msg(self,text,back):
        self.notice=text; self.back=back; self.go("msg")

    def save(self): self.store.save(self.s); self.dirty=True

    def chat_live(self,entry):
        return self.clock_ready and chats.can_reply(self.s,entry,self.wall_time)

    def release_views(self):
        import sys
        if sys.implementation.name=="micropython":
            import gc
            for name in ("mailbox_ui","album_ui","album_tiles","chat_ui","postcards","reply_text","contact_ui","weekbook","chat_samples"):
                sys.modules.pop(name,None)
            gc.collect()

    def open_book(self,kind):
        import weekbook
        self.book=weekbook.Book(self,kind)
        self.go("weeks",0)

    def chat_prompt(self):
        s=self.s
        if (not s.get("chatUnread") or s.get("chatNotice",0)>=s["chatN"] or s["gone"] or
                (self.audio and getattr(self.audio,"asleep",False)) or
                self.page not in ("home","pages","now","settings","archive","games","stages","shop","contacts")):return
        self.chat_back=(self.page,self.i)
        self.go("chat_notice");self.cue("arrival")

    def pulse(self,now,ms,animate=True):
        s=self.s;old=self.wall_time;self.wall_time=now;previous_run=s["run"]
        span=s.get('chatSpan')
        if self.before_hour and now//3600>s["at"]//3600:
            if now-s["at"]>=3600 or life.hour(now) in (0,8,11,13,15,20,21,23):self.before_hour()
        # Checkpoint catch-up day by day so archived letters never accumulate in RAM.
        show_progress=self.catchup if now-s['at']>=life.DAY else None
        while now>s["at"]:
            if show_progress:show_progress(s['at'],now)
            end=min(now,life.start(life.dayof(s["at"])+1))
            prev=s["at"];previous_chat_day=s.get("chatDay");life.advance(s,end)
            arrivals=s.get("chatOut")
            if prev//3600!=end//3600 or s["outbox"] or arrivals or s.get("chatDay")!=previous_chat_day:self.save()
        if show_progress:self.dirty=True
        if self.book and self.page in ("weeks","letters") and self.book.count!=s.get("chatN" if self.book.kind else "mailN",0):
            self.book.update(self)
        if self.page=="chat" and span is not s.get('chatSpan'):self.dirty=True
        if self.page=="chat_choice" and self.choice_was_live and not self.chat_live(self.chat_entry):
            self.go("chat")
        if self.page in ("run","sort"):self.arcade_tick(ms)
        if s["alerts"] and self.page!="alert":
            self.interrupted="games" if self.page in ("run","sort") else self.page
            self.alert_position=(self.i,self.detail_pg) if self.page in ("contacts","person","letters","weeks","mail","chat","chat_choice") else (None,0)
            if self.page=="power_wait":self.interrupted="power" if self.i else "pages"
            self.go("alert");self.cue("alert")
        elif s["mailN"]>s["mail_notice"]:self.notify_mail()
        if animate and self.clock_ready:self.chat_prompt()
        if s["run"]!=previous_run or old//3600!=now//3600:
            self.refresh_sound()
            if self.page in ("home","now"):self.dirty=True
        if self.page in ("home","now") and old//60!=now//60:self.dirty=True
        if self.page=="now" or (self.page=="home" and not self.house):
            elapsed=now-self.dialogue_since
            if not animate or not self.clock_ready or s["gone"] or elapsed<0:self.dialogue_since=now
            elif elapsed>=10:
                self.dialogue_index=(self.dialogue_index+elapsed//10)%3
                self.dialogue_since=now-elapsed%10
                self.dirty=True
        if not animate or s["gone"] or not self.clock_ready:self.city_key=None

    def scene_frame(self,key,ms):
        if self.city_key!=key:
            self.city_key=key;self.city_start=ms
        return ambient.frame_at(key,max(0,ticks_diff(ms,self.city_start)))

    def animate(self,canvas,ms):
        if self.page!="home" or not self.city_key or self.city_key=="room":return False
        frame=self.scene_frame(self.city_key,ms)
        if frame==self.city_frame:return False
        self.city_frame=frame
        return canvas.animate(self.city_key,frame)

    def read_mail(self,num):
        self.album_pg=0
        self.mail=self.store.letter(num)
        if not self.mail: self.msg("找不到这封信。","letters" if self.book else "archive"); return
        changed=self.prepare_print()
        if not self.mail["event"] and self.mail["reply"]<0 and len(self.mail["choices"])!=3:
            from reply_text import letter
            self.mail["choices"]=letter(self.mail["choices"],self.mail["body"]);changed=True
        if not self.mail["read"]:
            if hasattr(self.store,"mark_read"):
                self.store.mark_read(self.s,0,num)
            else:
                self.s["unread"]=max(0,self.s["unread"]-1);changed=True
            self.mail["read"]=True
        if changed:self.s["outbox"].append(self.mail);self.save()
        self.letter_pg=0; self.go("mail")

    def prepare_print(self):
        if self.mail.get("pic") and self.mail.get("print",{}).get("v",0)<2:
            import postcards
            return postcards.seal(self.s,self.mail)
        return False

    def choices(self):
        s=self.s; p=self.page
        if p=="pages": return ["看小鲸","小游戏","商城","设置","小鲸关系网"]+(["保时待机"] if self.power else [])
        if p=="contacts":
            import contacts
            total=1+s.get("contactN",0)
            return range(total+contacts.page_count(total))
        if p=="archive":return ("信件","消息","回小鲸家")
        if p in ("weeks","letters") and self.book:return range(1+len(self.book.weeks if p=="weeks" else self.book.items))
        if p=="settings":
            return ["联网更新","收支与住房","物品与仓库","状态图标","联网设置" if self.wifi or self.wifi_factory else "联网配置","声音设置"]+(["手机更新游戏"] if self.update_game else [])+(["校准时间"] if self.set_clock else [])+(["保存并重启"] if self.power else [])+(["推进一天","切换联网 / 断网"] if self.desktop else [])+["返回主页"]
        if p=="power":return ["确认重启","返回设置"]
        if p=="sound":
            return ["音量  "+VOLUMES[s["volume"]],"背景音乐  "+("开" if s["music"] else "关"),"试听拆信声","返回设置"]
        if p=="games": return ["邮局分拣","雨巷快跑","返回主页"]
        if p=="stages":return ["第 "+str(n)+" 关" for n in range(1,self.unlocked()+1)]+["返回小游戏"]
        if p=="shop":
            return list(life.MONEY if self.shop_page else s["shelf"])+(["翻页","返回"] if self.shop_page else ["翻页","补货","返回"])
        if p=="good":
            return ["确认汇款" if self.good in life.MONEY else "确认寄出","返回货架"]
        if p=="mail":
            a=self.mail
            closed=a["event"] and not any(e["id"]==a["event"] for e in s["requests"])
            return (["翻信纸"] if len(self.letter_lines())>MAIL_ROWS else [])+(["看相册"] if a.get("album") else ["看附件"] if a["pic"] else [])+(["回复"] if a["reply"]<0 and not closed else [])+["返回列表" if self.book else "返回信匣"]
        if p=="reply": return self.mail["choices"]+["返回"]
        if p=="pause": return ["继续跑","退出本局"]
        if p=="bag": return range(len(s["items"])+1)
        return []

    def detail(self):
        s=self.s;p=self.page
        if p=="alert": return s["alerts"][0] if s["alerts"] else ""
        if p=="msg": return self.notice
        if p=="account":
            return ("小鲸的积蓄 "+str(s["cash"])+" 元\n玩家钱包 "+str(s["wallet"])+" 元\n"+s["address"]+"\n"+life.HOMES[s["home"]][0]+"  月租"+str(s["rent"])+"元\n下次缴租 "+life.date(s["due"])+"\n仓库 "+str(len(s["ware"]))+" 间\n空间可用 "+"/".join(str(v) for v in life.slots(s))+"格\n三天预计最低 "+str(life.risk(s))+"元")
        if p=="now":
            ev=s.get("outing");extra=""
            if ev and ev[0]==life.dayof(self.wall_time):extra="\n今日活动 "+ev[1]+" "+str(ev[3])+"至"+str(ev[4])+"点"
            return self.activity()+"\n"+self.bubble()+extra+"\n\n她最近想做的事\n"+journey.status(s)+("\n熟人："+s["people"][-1] if s["people"] else "")
        if p=="config":
            when=s.get("gpt_at",0)
            info=("\nGPT "+s.get("gpt_via","USB")+" "+life.date(life.dayof(when))+" "+life.clock(when)) if when else "\n等待 GPT 联网"
            help_text="Wi-Fi 校时和更新天气。接电脑打开「GPT 联网」可同步生活。" if self.wifi or self.wifi_factory else "在 Windows 上设置自己的密钥，再切换联网。联网生成可能计费。"
            return s["syncmsg"]+info+"\n北京预报 "+str(len(s["forecast"]))+" 小时\n\n"+help_text
        return ""

    def activity(self):
        s=self.s; t=self.wall_time
        event=life.current_outing(s,t)
        if event:return "在"+event[2]+"参加"+event[1]
        where=life.place(s,t)
        if where=="sleep":return "夜班后正在睡觉" if life.weekday(life.dayof(t)-1)>=2 else "正在家里睡觉"
        return {"bar":"在吧台摇酒","lane":"在北京胡同散步","desk":"在桌边看手机"}[where]

    def mail_body(self):
        a=self.mail; body=a["body"]
        if width(a['title'])>156:body=a['title']+'\n'+body
        ev=None
        for pending in self.s["requests"]:
            if pending["id"]==a["event"]: ev=pending;break
        if ev: body+="\n回复截止 "+life.date(life.dayof(ev["until"]))+" 08:00"
        elif a["event"]: body+="\n这件事已有决定。"
        if a["reply"]>=0: body+="\n已回："+a["choices"][a["reply"]]
        return body

    def letter_lines(self):
        body=self.mail_body()
        if self.letter_layout is None or self.letter_layout[0]!=body:
            self.letter_layout=(body,lines(body,216))
        return self.letter_layout[1]

    def bubble(self):
        return story.bubble(self.s,self.wall_time,self.dialogue_index)

    def next_bubble(self):
        self.dialogue_index=(self.dialogue_index+1)%3
        self.dialogue_since=self.wall_time

    def unlocked(self):
        import minigames as arcade
        return min(arcade.LEVELS,max(1,self.s.get(self.kind+"_level",1)))

    def finish(self):
        import minigames as arcade
        g=self.game;kind=self.kind;amount=arcade.reward(kind,g["score"])
        passed=g["score"]>=(7 if kind=="run" else 6)
        label="已通关" if passed else "再试一回"
        if passed and g["level"]==self.unlocked() and g["level"]<arcade.LEVELS:
            self.s[kind+"_level"]=g["level"]+1;label="已解锁第 "+str(g["level"]+1)+" 关"
        self.s["wallet"]+=amount; self.save()
        tally=("通过 %d / 10" if kind=="run" else "投对 %d / 8")%g["score"]
        self.msg("第 "+str(g["level"])+" 关 · "+label+"\n"+tally+"\n\n获得 "+str(amount)+" 元\n钱包余额 "+str(self.s["wallet"])+" 元","stages")

    def sort_letter(self,correct):
        g=self.game;g["round"]+=1;g["letter_age"]=0
        if correct:g["score"]+=1
        if g["round"]==8:self.finish();return "reward"
        g["mark"]=life.pick(self.s,2)
        return "sort_ok" if correct else "miss"

    def arcade_tick(self,ms):
        import minigames as arcade
        g=self.game;elapsed=max(0,ticks_diff(ms,g["last"]));g["last"]=ms
        if self.page=="sort":
            seconds=arcade.letter_seconds(g["level"])
            if not seconds:return
            before=g["letter_age"]//1000;g["letter_age"]+=elapsed
            if g["letter_age"]>=seconds*1000:self.cue(self.sort_letter(False));self.dirty=True
            elif before!=g["letter_age"]//1000:self.dirty=True
            return
        cue=arcade.step(g,min(250,elapsed))
        if cue:self.cue(cue)
        if g["x"]< -36000:
            g["round"]+=1
            if g["round"]==10:self.finish();self.cue("reward");return
            g["x"]=240000;g["hit"]=False;g["cleared"]=False;g["shape"]=life.pick(self.s,2)
        if ticks_diff(ms,g["draw"])>=40:g["draw"]=ms;self.dirty=True

    def key(self,key,ms):
        cue=self.handle_key(key,ms)
        self.cue(cue or ("select" if key=="ok" else "move"))

    def open_clock(self,back):
        self.clock_back=back
        self.clock_value=self.wall_time//60*60
        self.clock_edit=False
        self.go("clock")

    def clock_key(self,key):
        if self.clock_edit:
            if key=="ok":
                self.clock_edit=False
                return
            step=1 if key=="up" else -1
            value=self.clock_value
            if self.i==0:value+=step*life.DAY
            elif self.i==1:
                h=life.hour(value)
                value+=(((h+step)%24)-h)*3600
            else:
                minute=(value//60)%60
                value+=(((minute+step)%60)-minute)*60
            self.clock_value=value
            return
        if key!="ok":self.i=(self.i+(-1 if key=="up" else 1))%5
        elif self.i<3:self.clock_edit=True
        elif self.i==4:self.go(self.clock_back)
        elif self.set_clock(self.clock_value):
            if self.page=="clock":self.go("home")
        else:self.msg("时间未能保存，请重新核对日期。","home")

    def handle_key(self,key,ms):
        s=self.s;p=self.page; self.dirty=True
        if p=="wifi":return self.wifi.key(key,ms)
        if p=="power_wait":return
        if p=="clock":return self.clock_key(key)
        if p in ("weeks","letters"):
            if self.book:return self.book.key(self,key)
            self.go("archive");return
        if p=="chat_notice":
            if key=="ok":
                import chat_ui
                chat_ui.open_thread(self)
            else:
                s["chatNotice"]=s["chatN"];self.save();self.go(*self.chat_back)
            return
        if p in ("chat","chat_choice"):
            import chat_ui
            return chat_ui.key(self,key)
        if p=="home":
            if key=="up":
                self.house=not self.house
                if not self.house:self.next_bubble()
                self.refresh_sound()
            elif key=="down": self.go("pages")
            elif not self.house and not self.clock_ready:self.open_clock("home")
            elif s["gone"] and not self.house: self.msg("小鲸暂时离开。回来时间 "+life.date(life.dayof(s["gone"]))+" "+life.clock(s["gone"]),"home")
            elif self.house:self.go("archive")
            else: self.go("now")
            return
        if p=="sort":
            self.arcade_tick(ms)
            if self.page!=p:return
            g=self.game
            if key!="ok": g["bag"]=1-g["bag"]; return
            return self.sort_letter(g["bag"]==g["mark"])
        if p=="run":
            import minigames as arcade
            self.arcade_tick(ms)
            if self.page!=p:return
            if key=="ok": self.go("pause"); return
            if arcade.pose(self.game)[0]!="runner":return "move"
            self.game["action"]=0 if key=="up" else 1; self.game["action_at"]=self.game["time"]
            return "jump" if key=="up" else "slide"
        if p=="alert":
            if key=="ok":
                if s["alerts"]: s["alerts"].pop(0)
                index,leaf=getattr(self,"alert_position",(None,0))
                self.save(); self.go(getattr(self,"interrupted","home"),index);self.detail_pg=leaf
            else:self.detail_pg+=(-1 if key=='up' else 1)
            return
        if p=="msg":
            if key=="ok": self.go(self.back,self.unlocked()-1 if self.back=="stages" else None if self.back=="letters" else 0)
            else:self.detail_pg+=(-1 if key=='up' else 1)
            return
        if p in ("now","account","icons","config","attachment"):
            if key=="ok": self.go("mail" if p=="attachment" else "home" if p=="now" else "wifi" if p=="config" and (self.wifi or self.wifi_factory) else "settings")
            elif p!='attachment': self.detail_pg+=(-1 if key=='up' else 1)
            elif self.mail.get("album"):
                self.album_pg=(self.album_pg+(-1 if key=="up" else 1))%len(self.mail["album"])
                return "turn"
            return
        if p=="person":
            if key=="ok":self.go("contacts",self.i)
            else:self.detail_pg+=(-1 if key=="up" else 1)
            return
        rows=self.choices()
        if not rows: return
        if p=="shop":self.i=min(self.i,len(rows)-1)
        if key!="ok":
            self.i=(self.i+(-1 if key=="up" else 1))%len(rows); return
        i=self.i
        if p=="pages":
            if i==len(MAIN_PAGES):self.power("standby")
            else:self.go(MAIN_PAGES[i]);self.shop_page=0
        elif p=="contacts":
            import contacts
            if contacts.selected_number(i,1+s.get("contactN",0)):self.go("person",i)
            else:self.go("pages",MAIN_PAGES.index("contacts"))
        elif p=="archive":
            if i<2:self.open_book(i)
            else:self.go("home")
        elif p=="mail":
            choice=rows[i]
            if choice=="翻信纸": self.letter_pg+=1; return "turn"
            self.go("reply" if choice=="回复" else "attachment" if choice in ("看附件","看相册") else "letters" if self.book else "archive")
            if choice in ("看附件","看相册"):return "turn"
        elif p=="reply":
            if i==len(rows)-1: self.go("mail"); return
            a=self.mail
            if a["event"] and not self.clock_ready:self.open_clock("mail");return
            for e in s["requests"]:
                if e["id"]==a["event"] and s["at"]<e["until"]: e["pick"]=i
            a["reply"]=i; s["replytone"]=a["choices"][i]
            journey.reply(s,a,i)
            if self.book:self.book.block=-1
            s["outbox"].append(a); self.save(); self.msg("回信已收好。\n\n"+a["choices"][i],"letters" if self.book else "archive")
            return "stamp"
        elif p=="games":
            if i==2: self.go("home"); return
            self.kind="sort" if i==0 else "run";self.go("stages",self.unlocked()-1)
        elif p=="stages":
            if i==self.unlocked():self.go("games",self.kind=="run");return
            import minigames as arcade
            self.game=arcade.new(i+1,ms,life.pick(s,2),life.pick(s,2));self.go(self.kind)
        elif p=="pause":
            self.game["last"]=ms; self.go("run" if i==0 else "stages",0 if i==0 else self.game["level"]-1)
        elif p=="shop":
            if rows[i]=="返回":self.go("home")
            elif rows[i]=="翻页":self.shop_page=1-self.shop_page;self.go("shop")
            elif rows[i]=="补货":
                if not self.clock_ready:self.open_clock("shop");return
                if s["shelfday"]==life.dayof(self.wall_time):self.msg("今天的礼物已到货。明天联网时再换一批。","shop")
                elif s["slot"]==story.slot(self.wall_time):self.msg("今早八点起，联网就能收新货。","shop")
                elif self.offline:self.msg("现在是断网模式。恢复联网后就能补货。","shop")
                elif self.sync:
                    self.sync(True)
                    if not s.get("sync_requested"):self.msg(s["syncmsg"],"shop")
            else: self.good=rows[i]; self.go("good")
        elif p=="good":
            if i: self.go("shop"); return
            if not self.clock_ready:self.open_clock("good");return
            waiting=len(s["pending"])
            result=life.ship(s,self.good); self.save(); self.msg(result,"shop")
            if len(s["pending"])==waiting:return "miss"
            return "transfer" if self.good in life.MONEY else "stamp"
        elif p=="settings":
            item=rows[i]
            if i==0:
                if self.sync: self.sync(True)
                self.msg(s["syncmsg"],"settings")
            elif i in (1,2,3,4):
                if i==4 and self.desktop and self.setup: self.setup()
                self.go(("account","bag","icons","wifi" if self.wifi or self.wifi_factory else "config")[i-1])
            elif item=="声音设置":self.go("sound")
            elif item=="手机更新游戏":self.update_game()
            elif item=="校准时间":self.open_clock("settings")
            elif item=="保存并重启":self.go("power")
            elif item=="推进一天" and self.nextday: self.nextday(); self.msg("已推进一天。","settings")
            elif item.startswith("切换") and self.toggle: self.toggle(); self.msg("断网演练" if self.offline else "允许联网","settings")
            else: self.go("home")
        elif p=="power":
            if i==1:
                self.go("settings");self.i=self.choices().index("保存并重启")
            else:self.power("restart")
        elif p=="sound":
            if i==3:self.go("settings",5)
            elif i==2:return "paper"
            else:
                if i==0:s["volume"]=(s["volume"]+1)%len(VOLUMES)
                else:s["music"]=not s["music"]
                self.refresh_sound();self.save()
        elif p=="bag":
            if i==len(s["items"]): self.go("settings")
            else:
                k,place,n=s["items"][i]; self.msg(life.GOODS[k][0]+"\n"+str(n)+"件  每件"+str(life.GOODS[k][2])+"格\n"+("家里" if not place else "仓库"+str(place))+"\n\n"+life.gift_note(s,k),"bag")

    def draw(self,v,ms):
        self._paint(v,ms)
        v.present()

    def _paint(self,v,ms):
        self.dirty=False; p=self.page; s=self.s
        v.fill(PAPER)
        def text(x,y,t,c=INK,b=PAPER): v.text(x,y,str(t),c,b)
        def foot(t):
            v.rect(0,293,240,27,INK); text(7,296,fit(t,226),PALE,INK)
        def top(t,right=""):
            v.rect(0,0,240,34,INK);text(9,7,fit(t,222-width(right)-(8 if right else 0)),PALE,INK)
            if right: text(231-width(right),7,right,GOLD,INK)
            v.image('postal_band',0,34)
        def block(t,y,limit=10):
            for r in lines(t,216)[:limit]: text(12,y,r); y+=23
            return y
        def row(y,t,on,h=30):
            c=TEAL if on else PALE
            v.rect(9,y+2,222,h,MANILA);v.rect(8,y,222,h,WOOD)
            v.rect(9,y+1,220,h-2,c);v.rect(9,y+1,4,h-2,GOLD if on else MANILA)
            text(19,y+(h-20)//2,fit(t,200),PALE if on else INK,c)
        def button(x,y,w,t,on):
            c=TEAL if on else PALE
            v.rect(x,y,w,31,RED if on else WOOD);v.rect(x+2,y+2,w-4,27,c)
            text(x+(w-width(t))//2,y+5,t,PALE if on else INK,c)
        if p=="wifi":
            self.wifi.draw(top,text,row,foot);return
        if p in ("weeks","letters"):
            if self.book:self.book.draw(self,v,top,text,foot)
            else:top("读信");foot("○ 返回读信")
            return
        if p=="archive":
            import mailbox_ui
            mailbox_ui.draw(self,v,top,text,foot);return
        if p=="chat_notice":
            top("新消息","北京")
            v.rect(12,86,216,113,PALE)
            text(25,104,"小鲸发来消息",BLUE,PALE)
            text(25,145,str(s["chatUnread"])+" 段聊天等你看",INK,PALE)
            foot("↑↓稍后  ○看消息");return
        if p in ("chat","chat_choice"):
            import chat_ui
            chat_ui.draw(self,v,top,text,foot);return
        if p=="power":
            top("保存并重启")
            for j,label in enumerate(self.choices()):row(51+j*43,label,self.i==j,35)
            message="重启游戏，存档和时钟会保留。" if self.i==0 else "返回设置。"
            if not self.clock_ready and self.i==0:message="当前仍待校时。校准后，重启也能保时。"
            block(message,199,3);foot("↑↓选择  ○确认");return
        if p=="power_wait":
            top("保存并重启" if self.i else "保时待机")
            block("请松开按键。\n\n游戏将重新启动。" if self.i else "请松开按键。\n\n保时待机中，按两下上键即可唤醒。",92);return
        if p=='pages':
            top('小鲸来信','北京 '+life.date(life.dayof(s['at'])))
            icons=('nav_home','nav_games','nav_shop','nav_settings','nav_contacts','nav_standby')
            for j,(key,label) in enumerate(zip(icons,self.choices())):
                x=9+(j%2)*114;y=42+(j//2)*83;on=self.i==j
                color=TEAL if on else PALE
                v.rect(x+2,y+2,108,79,MANILA);v.rect(x,y,108,79,RED if on else WOOD)
                v.rect(x+2,y+2,104,75,PALE);v.image(key,x+13,y+2)
                v.rect(x+2,y+56,104,21,color)
                text(x+(108-width(label))//2,y+57,label,PALE if on else INK,color)
            foot('↑↓ 选择  ○ 打开');return
        if p in ("contacts","person"):
            import contact_ui
            contact_ui.draw(self,v,top,text,row,foot);return
        if p=="clock":
            top("校准北京时间")
            value=self.clock_value; calendar="%04d/%02d/%02d"%life.ymd(life.dayof(value))
            text(12,46,calendar+"  "+life.clock(value),BLUE)
            fields=("日期  "+calendar,"小时  %02d"%life.hour(value),"分钟  %02d"%((value//60)%60),"保存时间","返回")
            for j,label in enumerate(fields):row(80+j*41,label,self.i==j,32)
            foot("↑加 ↓减 ○完成" if self.clock_edit else "↑↓选择 ○确认");return
        if p=="home":
            t=self.wall_time; d=life.dayof(t); we,temp=life.weather(s,t)
            if self.clock_ready:top(life.date(d)+" "+life.clock(t),"北京 "+we)
            else:
                top("北京时间","待校时")
                if not self.house:
                    text(12,67,"上次记录",BLUE)
                    text(12,99,life.date(d)+"  "+life.clock(t))
                    block("连上已保存的 Wi-Fi 后会自动校时。也可以按确认键，填入现在的北京时间。",158,5)
                    foot("↑小鲸家 ↓菜单 ○校时");return
            if s["gone"]:
                block("小鲸暂时离开\n\n回来时间\n"+life.date(life.dayof(s["gone"]))+" "+life.clock(s["gone"]),70)
            else:
                key=ambient.art_scene(ambient.visible_scene(s,t,self.house),t)
                self.city_frame=self.scene_frame(key,ms) if self.clock_ready else -1
                v.scenery(key,39,ambient.crop_top(key),ambient.SCENE_HEIGHT,self.city_frame)
                v.rect(0,211,240,82,PAPER)
                label=(life.HOMES[s["home"]][0]+" · "+s["address"]) if self.house else self.activity()
                marks=ambient.status(s,t) if self.clock_ready else []
                text(9,216,fit(label,218-24*len(marks)));v.rect(9,239,222,1,MANILA)
                for i,kind in enumerate(marks):v.image("st_"+kind,234-24*(len(marks)-i),214)
                kept=s.get("displayed")
                note=(("小鲸有"+str(s["chatUnread"])+"段新聊天" if s.get("chatUnread") else "家里有"+life.GOODS[kept][0] if kept and s["unread"]==0 else "旧信匣  "+str(s["unread"])+" 封未读") if self.house else self.bubble())
                for j,r in enumerate(lines(note,220)[:2]):text(9,245+22*j,r,BLUE)
            foot("↑切换 ↓菜单 ○"+("读信" if self.house else "近况"))
            return
        if p=="icons":
            pages=(len(ambient.ICONS)+4)//5;pg=self.detail_pg%pages
            top("状态图标","%d/%d"%(pg+1,pages))
            for j,(kind,name,meaning) in enumerate(ambient.ICONS[pg*5:pg*5+5]):
                y=45+48*j;v.image("st_"+kind,10,y+8);text(41,y,name)
                text(41,y+21,meaning,BLUE)
            foot("↑↓翻页  ○ 返回");return
        if p in ("now","account","alert","msg","config"):
            words=lines(self.detail(),216);pages=max(1,(len(words)+DETAIL_ROWS-1)//DETAIL_ROWS);pg=self.detail_pg%pages
            top({"now":"小鲸近况","account":"收支与住房","icons":"状态图标","alert":"紧急来讯","msg":"小鲸来信","config":"联网设置"}[p],('%d/%d'%(pg+1,pages)) if pages>1 else '')
            for j,r in enumerate(words[pg*DETAIL_ROWS:(pg+1)*DETAIL_ROWS]):text(12,48+23*j,r)
            foot(('↑↓翻页  ' if pages>1 else '')+('○ 知道了' if p=='alert' else '○ 返回'));return
        if p=="attachment":
            if self.mail.get("album"):
                import album_ui
                album_ui.week(self,v,top,text,foot)
                return
            if self.prepare_print():
                self.s["outbox"].append(self.mail);self.save();self.dirty=False
            m=self.mail;r=m["print"];is_ticket=m["pic"]=="ticket"
            top("随信票根" if is_ticket else "随信纪念物",life.date(m["d"]))
            v.rect(11,52,220,229,MANILA);v.rect(9,50,220,229,0xfffe)
            import album_ui
            album_ui.draw(v,m,text)
            for j,line in enumerate(lines(r["focus"],202)[:2]):text(20,226+j*22,line,INK,0xfffe)
            foot("○ 返回信件");return
        if p=="shop":
            keys=list(life.MONEY if self.shop_page else s["shelf"])
            stamp=s.get("shelfday",-1)
            top("汇款单" if self.shop_page else "礼物货架","固定" if self.shop_page else life.date(stamp)+"到货" if stamp>=0 else "等联网")
            self.i=min(self.i,len(self.choices())-1)
            text(8,38,fit('钱包'+str(s['wallet'])+'元'+('' if self.shop_page else '  余'+str(max(life.slots(s)))+'格'),224))
            if not keys:
                block("现有礼物她都收过或正在路上。可以翻页汇款，或等下次联网来新货。",102,5)
            for n,k in enumerate(keys):
                x=6+115*(n%2); y=60+100*(n//2); name,price,sz,art=life.GOODS[k];on=n==self.i
                c=TEAL if on else PALE; fg=PALE if on else INK
                v.rect(x,y,111,98,RED if on else WOOD);v.rect(x+1,y+1,109,96,c);v.image(art,x+5,y+1)
                v.rect(x+1,y+55,109,42,c)
                label=str(price)+'元' if self.shop_page else name
                text(x+5,y+55,fit(label,103),fg,c)
                note='明日到账' if self.shop_page else str(price)+'元 '+str(sz)+'格'
                text(x+5,y+76,fit(note,104),GOLD if on else BLUE,c)
            labels=("去礼物页","返回") if self.shop_page else ("汇款单","补货","返回")
            space=230//len(labels)
            for j,t in enumerate(labels):button(6+space*j,260,space-4,t,self.i==j+len(keys))
            stale=not self.desktop and not self.shop_page and stamp!=life.dayof(self.wall_time)
            foot("↑↓挑选 ○看 闲置补货" if stale else "↑↓ 挑选  ○ 查看"); return
        if p=="good":
            name,price,size,art=life.GOODS[self.good]; top(name)
            money=self.good in life.MONEY
            v.rect(10,47,109,66,WOOD);v.rect(11,48,107,64,PALE);v.image(art,14,51)
            text(129,51,fit(str(price)+'元',105),RED)
            text(129,82,'占 0 格' if money else '占'+str(size)+'格',BLUE)
            v.rect(10,119,220,1,WOOD);block(life.gift_note(s,self.good),126,4)
            dest=life.destination(s,self.good)
            delivery='明天汇入小鲸的积蓄' if money else ('空间已满' if dest<0 else '明天送到'+('家里' if dest==0 else '仓库'+str(dest)))
            text(12,224,fit(delivery,216),RED if dest<0 else BLUE)
            for j,t in enumerate(self.choices()):button(7+115*j,256,110,t,self.i==j)
            foot("↑↓ 选择  ○ 确认");return
        if p=="games":
            top("小游戏","钱包 "+str(s["wallet"]))
            for j,k in enumerate(("sorting","running")):
                y=43+j*105;v.image(k,21,y);row(y+68,self.choices()[j],self.i==j)
            row(259,"返回",self.i==2);foot("↑↓ 选游戏 ○进入");return
        if p=="stages":
            import minigames as arcade
            unlocked=self.unlocked();level=self.i+1;run=self.kind=="run"
            top("雨巷快跑" if run else "邮局分拣","关卡")
            v.image("running" if run else "sorting",21,48)
            label="返回小游戏" if level>unlocked else "第 "+str(level)+" 关"
            row(130,label,True,34)
            if level<=unlocked:
                limit=arcade.letter_seconds(level)
                block(("通过 7 / 10 段过关" if run else "投对 6 / 8 封过关")+"\n"+(("速度 "+str(arcade.speed(level))+" 像素/秒") if run else ("每封 "+str(limit)+" 秒" if limit else "本关不限时")),178,3)
            text(12,263,"已解锁 %d / %d 关"%(unlocked,arcade.LEVELS),BLUE)
            foot("↑↓选关  ○确认");return
        if p=="sort":
            import minigames as arcade
            g=self.game; top("邮局分拣","第%d关 %d/8"%(g["level"],g["round"]+1))
            v.image("sorting",21,49)
            mark=("叶子","月亮")[g["mark"]]; text(20,138,"邮票印着："+mark)
            row(178,"叶子邮袋",g["bag"]==0);row(216,"月亮邮袋",g["bag"]==1)
            limit=arcade.letter_seconds(g["level"])
            text(14,261,"投对 %d 封"%g["score"]+("  余 %d 秒"%max(0,limit-g["letter_age"]//1000) if limit else ""));foot("↑↓ 选袋  ○ 投递");return
        if p=="run":
            import minigames as arcade
            g=self.game; top("雨巷快跑","金币 "+str(g["score"]));v.image("road",0,40)
            item,x,y=arcade.obstacle(g);low=g['shape']==0
            v.sprite(item,x,y)
            if not g['cleared'] and not g['hit']:
                narrow=(ms//160)%3==1
                v.sprite('coin_turn' if narrow else 'coin',x+(10 if narrow else 6),130 if low else 180)
            v.sprite(*arcade.pose(g))
            v.rect(0,208,240,2,WOOD)
            tip=('踩到水洼了' if low else '碰到雨棚了') if g["hit"] else '通过！' if g["cleared"] else ('前方水洼，按上跳' if low else '前方雨棚，按下滑')
            text(10,219,tip,RED if g["hit"] else INK)
            text(10,257,'第%d关  路段 %d/10'%(g['level'],g['round']+1),BLUE)
            foot('↑ 跳  ↓ 滑  ○暂停');return
        if p=="mail":
            a=self.mail; top(a["title"],life.date(a["d"]))
            # Scroll consecutive text sections with the same three keys.
            wordslist=self.letter_lines(); page_count=max(1,(len(wordslist)+MAIL_ROWS-1)//MAIL_ROWS)
            pg=getattr(self,"letter_pg",0)%page_count
            for j,r in enumerate(wordslist[pg*MAIL_ROWS:(pg+1)*MAIL_ROWS]):text(12,44+j*23,r)
            for j,t in enumerate(self.choices()):row(181+j*28,('翻信纸 %d/%d'%(pg+1,page_count)) if t=='翻信纸' else t,self.i==j,26)
            foot("↑↓ 选择  ○ 确认");return
        if p=="sound":
            top("声音设置")
            for j,label in enumerate(self.choices()):row(51+j*44,label,self.i==j,35)
            if self.audio and self.audio.error:text(12,241,"播放设备暂不可用",RED)
            elif s["volume"]==0:text(12,241,"当前为静音",BLUE)
            foot(("↑↓选择 ○换一档","↑↓选择 ○开关","↑↓选择 ○试听","↑↓选择 ○返回")[self.i])
            return
        titles={"pages":"小鲸来信","settings":"设置","reply":"写给小鲸","pause":"休息一下","bag":"物品与仓库"}
        top(titles.get(p,"小鲸来信"))
        rows=self.choices(); offset=(self.i//7)*7
        for j in range(offset,min(offset+7,len(rows))):
            if p=="bag" and j<len(s["items"]):
                k,place,n=s["items"][j];label=life.GOODS[k][0]+" x"+str(n)+(" 家" if not place else " 库"+str(place))
            elif p=="bag": label="返回"
            else: label=rows[j]
            row(46+(j-offset)*34,label,self.i==j)
        if p=="reply" and self.i<len(rows)-1:
            y=46+(len(rows)-1)*34+35;block(rows[self.i],y,(293-y)//23)
        foot("↑↓ 选择  ○ 确认")
