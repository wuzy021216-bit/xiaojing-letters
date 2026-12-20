"""One chronological thread, with a separate full-screen reply picker."""
import life
from lettering import width

def show_entry(p,entry,last):
    p.chat_entry=entry;p.chat_pages=None;p.chat_page=0
    if last and entry:p.chat_page=len(pages(p))-1

def pages(p):
    if p.chat_pages is None:p.chat_pages=layout(p.chat_entry)
    return p.chat_pages

def load(p,number,last=False,save_notice=False):
    entry=p.store.chat(number) if number else None
    if entry and not entry["seen"] and hasattr(p.store,"mark_read"):
        p.store.mark_read(p.s,1,number)
        entry["seen"]=True
        save_notice=False
    if entry and not entry["seen"]:
        entry["seen"]=True
        s=p.s;s["chatUnread"]=max(0,s["chatUnread"]-1)
        if number==s["chatFirst"]:
            cursor=number+1
            while cursor<=s["chatN"]:
                other=p.store.chat(cursor)
                if other and not other["seen"]:break
                cursor+=1
            s["chatFirst"]=cursor
        s["chatOut"].append(entry);save_notice=True
    if save_notice:p.save()
    show_entry(p,entry,last)

def open_thread(p):
    p.book=None
    s=p.s
    number=s["chatFirst"] if s["chatUnread"] else s["chatN"]
    changed=s["chatNotice"]!=s["chatN"]
    s["chatNotice"]=s["chatN"]
    p.go("chat")
    load(p,number,last=not s["chatUnread"],save_notice=changed)

def layout(entry):
    from player import lines
    pages=[];page=[];height=0;last_time=None
    for sender,t,words in entry["messages"]:
        wrapped=lines(words,176)
        show_time=last_time is None or t//60!=last_time//60
        bubble=9+len(wrapped)*22
        used=bubble+7+(24 if show_time else 0)
        if page and height+used>243:
            pages.append(page);page=[];height=0;show_time=True
        page.append((sender,t,wrapped,bubble,show_time))
        height+=bubble+7+(24 if show_time else 0)
        last_time=t
    if page:pages.append(page)
    return pages

def options(p):
    import chats
    return chats.reply_options(p.chat_entry,p.chat_live(p.chat_entry))

def leave(p):
    if p.book:p.book.back(p)
    else:p.go("archive",1)

def key(p,key):
    import chats
    e=p.chat_entry
    if not e:leave(p);return
    if p.page=="chat_choice":
        if key!="ok":p.i=(p.i+(-1 if key=="up" else 1))%3;return
        if not p.clock_ready:p.open_clock("chat");return
        if p.choice_was_live and not p.chat_live(e):p.go("chat");return
        current=p.store.chat(e["id"])
        if not current or current["phase"]!=e["phase"]:
            p.go("chat");load(p,e["id"],True);return
        if chats.answer(current,p.i,p.chat_live(current),p.wall_time):
            import journey
            journey.chat(p.s,current)
            p.s["chatOut"].append(current);p.save()
        p.go("chat");show_entry(p,current,True)
        return "stamp"
    count=len(pages(p))
    if key=="up":
        if p.chat_page:p.chat_page-=1
        elif not p.book and e["id"]>1:load(p,e["id"]-1,True)
        else:leave(p)
    elif key=="down":
        if p.chat_page<count-1:p.chat_page+=1
        elif not p.book and e["id"]<p.s["chatN"]:load(p,e["id"]+1)
        else:leave(p)
    elif e["phase"]!=2 and not p.s["gone"]:
        if not p.clock_ready:p.open_clock("chat");return
        p.choice_was_live=p.chat_live(e)
        p.go("chat_choice")
    else:leave(p)

def draw(p,v,top,text,foot):
    from player import INK,BLUE,PAPER,PALE,TEAL,WOOD,GOLD,lines
    e=p.chat_entry
    if p.page=="chat_choice":
        late=not p.chat_live(e)
        top("补回一句" if late else "回小鲸")
        for n,option in enumerate(options(p)):
            y=42+n*83;on=n==p.i
            bg=TEAL if on else PALE;fg=PALE if on else INK
            v.rect(9,y,222,78,WOOD);v.rect(10,y+1,220,76,bg)
            v.rect(10,y+1,5,76,GOLD if on else WOOD)
            rows=lines(option,188)
            for j,line in enumerate(rows):text(25,y+(78-22*len(rows))//2+22*j,line,fg,bg)
        foot("↑↓选一句  ○发送");return
    top("和小鲸的聊天",life.date(life.dayof(e["t"])) if e else "")
    if not e:
        text(20,118,"还没有聊天记录。",BLUE);text(20,151,"她发来的消息会留在这儿。")
        foot("○ 返回读信");return
    thread=pages(p);y=43
    for sender,t,rows,h,stamp in thread[p.chat_page]:
        if stamp:
            label=life.date(life.dayof(t))+"  "+life.clock(t)
            text((240-width(label))//2,y,label,BLUE);y+=24
        w=max(width(line) for line in rows)+16
        x=229-w if sender else 11
        bg=0xb70e if sender else 0xffff
        v.rect(x,y,w,h,bg)
        v.rect(x+w if sender else x-3,y+10,3,4,bg)
        for j,line in enumerate(rows):text(x+8,y+4+22*j,line,INK,bg)
        y+=h+7
    action="返回" if e["phase"]==2 or p.s["gone"] else ("回复" if p.chat_live(e) else "补一句")
    up="↑返回" if p.book and p.chat_page==0 else "↑前页"
    nav="↓返回" if (p.book or e["id"]==p.s["chatN"]) and p.chat_page==len(thread)-1 else "↓后页"
    foot(up+" "+nav+" ○"+action)
