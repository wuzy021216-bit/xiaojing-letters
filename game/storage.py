import os
import json

# On a normal boot the update check and the game use the same committed snapshot.
boot_snapshot=None

def game_store():
    global boot_snapshot
    if boot_snapshot is not None:
        ready=boot_snapshot;boot_snapshot=None
        return ready
    store=Store('/save')
    return store,store.load()

def read(path,default=None):
    try:
        with open(path,"r") as f: return json.load(f)
    except (OSError,ValueError): return default

def remove(path):
    try: os.remove(path)
    except OSError: pass

def write(path,data):
    tmp=path+".tmp"
    with open(tmp,"w") as f: json.dump(data,f,separators=(",",":"))
    replace(tmp,path)

def replace(tmp,path):
    # LittleFS rename replaces atomically. Windows requires replace instead.
    # Keep the last good file if the new snapshot cannot be committed.
    if hasattr(os,'replace'):os.replace(tmp,path)
    else:os.rename(tmp,path)

class Store:
    def __init__(self,folder):
        self.dir=folder
        try: os.mkdir(folder)
        except OSError: pass
        self.version=0
        self.calendar=[bytearray(),bytearray()]

    def load(self):
        slots=[]
        for k in (0,1):
            path=self.dir+"/save"+str(k)
            try:
                with open(path,'rb') as f:head=f.read(48).lstrip()
            except OSError:continue
            comma=head.find(b',');number=head[1:comma].strip()
            # An unfamiliar prefix still gets a full validation before we choose.
            version=int(number) if (head.startswith(b'[') and comma>1 and number and
                                    all(48<=ch<=57 for ch in number)) else -1
            slots.append((version,k,path))
        slots.sort(reverse=True)
        best=None;best_order=(-1,-1)
        for version,k,path in slots:
            if version>=0 and (version,k)<=best_order:continue
            row=read(path)
            if (isinstance(row,list) and len(row)==2 and type(row[0]) is int and row[0]>=0
                    and isinstance(row[1],dict) and row[1].get('v')==1 and (row[0],k)>best_order):
                best_order=(row[0],k);best=row[1]
            del row
        self.version=max(0,best_order[0])
        if best is not None:
            self.publish(best)
            self.load_calendar(best)
            if "chatSigs" not in best and best.get("chatN"):
                import chats
                chats.restore(best,self)
        return best

    def path(self,i): return self.dir+"/m"+str(i)
    def mailbook(self,i):return self.dir+"/letters"+str((i-1)//12)
    def letter(self,i):
        rows=read(self.mailbook(i),{})
        return self.stamped(rows.get(str(i)) or read(self.path(i)),0,i)

    def recent_letters(self,first,last):
        book=None
        for i in range(first,last+1):
            path=self.mailbook(i)
            if path!=book:book=path;rows=None;rows=read(path,{})
            mail=rows.get(str(i)) or read(self.path(i))
            if mail:yield self.stamped(mail,0,i)

    # Three bytes per archived record: local day (little-endian), read flag.
    # A clean read only commits this small file, never a full world checkpoint.
    def stamped(self,entry,kind,i):
        table=self.calendar[kind]
        if entry and 0<i<=len(table)//3 and table[i*3-1]==1:
            entry["seen" if kind else "read"]=True
        return entry

    def records(self,kind,numbers):
        last=None
        for n in numbers:
            path=self.chatbook(n) if kind else self.mailbook(n)
            if path!=last:
                rows=None
                rows=read(path,{})
                last=path
            obj=rows.get(str(n))
            if not kind and not obj:obj=read(self.path(n))
            yield self.stamped(obj,kind,n)

    def index(self,kind,count):
        import life
        table=self.calendar[kind]
        n=len(table)//3
        if n>count:
            table=table[:count*3];self.calendar[kind]=table
        if n<count:
            more=bytearray(3*(count-n))
            pos=0
            for obj in self.records(kind,range(n+1,count+1)):
                if obj:
                    day=life.dayof(obj['t']) if kind else obj['d']
                    more[pos]=day&255;more[pos+1]=(day>>8)&255
                    more[pos+2]=1 if obj['seen' if kind else 'read'] else 2
                pos+=3
            table.extend(more)
        return table

    def load_calendar(self,s):
        for kind in (0,1):
            path=self.dir+"/week"+str(kind)
            try:
                with open(path,"rb") as f:
                    head=f.read(8)
                    if len(head)!=8 or head[:4]!=b'XJW1':continue
                    data=f.read()
            except OSError:continue
            if not data or len(data)%3 or any(data[i]>2 for i in range(2,len(data),3)):continue
            size=s.get("chatN" if kind else "mailN",0)
            self.calendar[kind]=bytearray(data[:size*3])
            del data
            table=self.index(kind,size)
            unread=0;first=size+1
            for i in range(2,len(table),3):
                if table[i]==2:
                    if not unread:first=i//3+1
                    unread+=1
            if kind:
                s["chatFirst"]=first
                notified=min(size,int.from_bytes(head[4:],"little"))
                s["chatNotice"]=max(notified,s.get("chatNotice",0))
            s["chatUnread" if kind else "unread"]=unread

    def mark_read(self,s,kind,num):
        count=s["chatN" if kind else "mailN"]
        table=self.index(kind,count)
        pos=3*num-1
        old=table[pos]
        path=self.dir+"/week"+str(kind)
        tmp=path+".tmp"
        notice=s.get("chatNotice",0) if kind else 0
        try:
            table[pos]=1
            with open(tmp,"wb") as f:
                if f.write(b'XJW1'+notice.to_bytes(4,"little"))!=8:raise OSError("read header")
                if f.write(table)!=len(table):raise OSError("read marker")
            replace(tmp,path)
        except Exception:
            table[pos]=old
            raise
        key="chatUnread" if kind else "unread"
        if old==2:s[key]=max(0,s.get(key,0)-1)
        if kind and s["chatFirst"]==num:
            num+=1
            while num<=count and table[3*num-1]!=2:num+=1
            s["chatFirst"]=num

    def edit_letter(self,letter):
        i=letter["id"];path=self.mailbook(i);rows=read(path,{})
        if rows.get(str(i))==letter:return
        rows[str(i)]=letter
        write(path,rows)

    def chatbook(self,i):return self.dir+"/chats"+str((i-1)//6)

    def chat(self,i):
        return self.stamped(read(self.chatbook(i),{}).get(str(i)),1,i)

    def contact_page(self,page):
        return read(self.dir+"/contacts"+str(page),{})

    def contact(self,number):
        from contacts import PAGE_SIZE
        return self.contact_page((number-1)//PAGE_SIZE).get(str(number))

    def find_contact(self,name,count):
        from contacts import PAGE_SIZE
        for page in range((count-1)//PAGE_SIZE,-1,-1):
            for key,card in self.contact_page(page).items():
                if card[0]==name:return int(key),card
        return 0,None

    def recall(self,s):
        n=s.get("memN",0)
        if not n:return []
        block=(s["at"]//43200)%((n-1)//16+1)
        rows=read(self.dir+"/b"+str(block),[])
        return [v[1] for v in rows[:5]]

    def has_memory(self,s,text):
        if any(v[1]==text for v in s.get("memOut",())):return True
        for page in range((s.get("memN",0)+15)//16-1,-1,-1):
            if any(v[1]==text for v in read(self.dir+"/b"+str(page),[])):return True
        return False

    def publish(self,s):
        for mail in s["outbox"]: self.edit_letter(mail)
        s["outbox"]=[]
        if s.get("contactOut"):
            from contacts import PAGE_SIZE
            for number,card in s["contactOut"]:
                page=(number-1)//PAGE_SIZE;rows=self.contact_page(page)
                if rows.get(str(number))!=card:
                    rows[str(number)]=card
                    write(self.dir+"/contacts"+str(page),rows)
            s["contactOut"]=[]
        for entry in s.get("chatOut",()):
            i=entry["id"]; path=self.chatbook(i); rows=read(path,{})
            if rows.get(str(i))!=entry:
                rows[str(i)]=entry;write(path,rows)
        s["chatOut"]=[]
        for seq,text in s.get("memOut",[]):
            path=self.dir+"/b"+str((seq-1)//16)
            rows=read(path,[]) or []
            if not any(v[0]==seq for v in rows):
                rows.append([seq,text]);write(path,rows)
        s["memOut"]=[]

    def save(self,s):
        if "contactN" not in s:
            if s.get("people"):
                import contacts
                contacts.upgrade(s)
            else:s["contactN"]=0
        if s.get("contactEdits"):
            import contacts
            contacts.prepare(self,s)
        # Commit the cash, reserved space, reply and pending archive writes together.
        # If power goes out while copying to the archive, load() replays this slot.
        version=self.version+1
        write(self.dir+"/save"+str(version%2),[version,s])
        self.version=version;self.publish(s)
