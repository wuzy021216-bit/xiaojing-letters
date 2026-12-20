"""Two-level calendar for letters and chats. Keep only visible previews."""
import life

PAGE=4

def monday(day):
    return day-life.weekday(day)

def day_at(table,n):
    k=n*3-3
    return table[k]+(table[k+1]<<8)

def span(start):
    return life.date(start)+"-"+life.date(start+6)

class Book:
    def __init__(self,p,kind):
        self.kind=kind
        self.week=None
        self.cursor=0
        self.block=-1
        self.preview=[]
        self.anchor=0
        self.items=[]
        self.refresh(p)

    def refresh(self,p):
        self.count=p.s.get("chatN" if self.kind else "mailN",0)
        self.tab=p.store.index(self.kind,self.count)
        weeks={}
        for n in range(1,self.count+1):
            if self.tab[n*3-1]:
                w=monday(day_at(self.tab,n))
                if w not in weeks:weeks[w]=[0,0]
                pair=weeks[w]
                pair[0]+=1
                if self.tab[n*3-1]==2:pair[1]+=1
        self.summary=weeks
        self.weeks=sorted(weeks,reverse=True)
        self.block=-1
        self.preview=[]

    def select(self,p,w,number=0):
        self.week=w
        self.items=[i for i in range(self.count,0,-1) if self.tab[3*i-1] and monday(day_at(self.tab,i))==w]
        self.items.sort(key=lambda i:day_at(self.tab,i),reverse=True)
        self.cursor=0
        for i,n in enumerate(self.items):
            if (n==number if number else self.tab[3*n-1]==2):
                self.cursor=i;break
        self.block=-1
        p.go("letters",self.cursor)

    def update(self,p):
        groups=p.page=="weeks"
        rows=self.weeks if groups else self.items
        key=rows[p.i] if p.i<len(rows) else None
        self.refresh(p)
        if groups:
            p.i=self.weeks.index(key) if key in self.summary else 0
        elif self.week in self.summary:self.select(p,self.week,key)
        else:p.go("weeks",0)
        p.dirty=True

    def back(self,p):
        p.go("letters",self.cursor)

    def key(self,p,key):
        groups=p.page=="weeks"
        rows=self.weeks if groups else self.items
        if key!="ok":
            if p.i<len(rows):self.anchor=p.i
            p.i=(p.i+(-1 if key=="up" else 1))%(len(rows)+1)
            return
        if p.i==len(rows):
            if groups:p.go("archive",self.kind)
            else:
                self.refresh(p)
                p.go("weeks",self.weeks.index(self.week) if self.week in self.summary else 0)
            return
        if groups:
            self.select(p,rows[p.i])
            return
        self.cursor=p.i
        n=rows[p.i]
        if self.kind:
            import chat_ui
            p.go("chat")
            chat_ui.load(p,n)
        else:
            p.read_mail(n)
            return "paper" if p.page=="mail" else "miss"

    def previews(self,p,first):
        if self.block==first:return self.preview
        from player import fit
        title=[]
        for a in p.store.records(self.kind,self.items[first:first+PAGE]):
            if not a:title.append(("","暂时无法打开"));continue
            if self.kind:
                meta=life.clock(a["t"])
                line=a["messages"][0][2]
            else:
                meta="有附件" if a.get("pic") else ""
                if a.get("album"):meta="有相册"
                elif a.get("reply",-1)>=0:meta="已回信"
                line=a["title"]
            title.append((meta,fit(line,200)))
        self.preview=title
        self.block=first
        return title

    def draw(self,p,v,top,text,foot):
        from player import TEAL,PALE,BLUE,INK,RED,GOLD,PAPER,MANILA,width
        groups=p.page=="weeks"
        rows=self.weeks if groups else self.items
        count=len(rows)
        active=p.i if p.i<count else self.anchor
        first=max(0,min(active,count-1))//PAGE*PAGE
        label="消息" if self.kind else "信件"
        top(label+" · 按周" if groups else label+" "+span(self.week),"%d/%d"%(first//PAGE+1,max(1,(count+PAGE-1)//PAGE)))
        now=monday(life.dayof(p.wall_time))
        if not count:text(47,144,"还没有"+label+"。",BLUE)
        if not groups:preview=self.previews(p,first)
        for j in range(first,min(count,first+PAGE)):
            item=rows[j];sel=p.i==j;y=43+(j-first)*54
            bg=TEAL if sel else PALE
            fg=PALE if sel else INK
            dim=GOLD if sel else BLUE
            if groups:
                size,unread=self.summary[item]
                a="本周" if item==now else "上周" if item==now-7 else str(life.ymd(item)[0])+"年"
                b=str(size)+("段" if self.kind else "封")
                line=span(item)
            else:
                day=day_at(self.tab,item)
                a=life.WEEK[life.weekday(day)]+" "+life.date(day)
                b,line=preview[j-first]
                unread=self.tab[item*3-1]==2
            v.rect(8,y,224,50,bg)
            v.rect(8,y,4,50,GOLD if sel else MANILA)
            text(18,y+3,a,dim,bg)
            if unread:
                mark=(str(unread) if groups else "")+"未读"
                text(223-width(mark),y+3,mark,GOLD if sel else RED,bg)
            if b and (groups or not unread or self.kind):
                text(223-width(b)-(49 if not groups and unread else 0),y+26 if groups else y+3,b,dim,bg)
            text(18,y+26,line,fg,bg)
        on=p.i==count
        bg=TEAL if on else PAPER
        v.rect(8,261,224,28,bg)
        text(80 if groups else 70,265,"返回读信" if groups else "返回周列表",PALE if on else BLUE,bg)
        foot("↑↓ 选择  ○ 打开" if not on else "↑↓ 选择  ○ 返回")
