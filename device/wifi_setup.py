"""Three-button Wi-Fi setup for the original Passport."""
import gc,time
import wifi_profiles as profiles
from player import fit, lines, BLUE, RED

ALPHABETS=("abcdefghijklmnopqrstuvwxyz","ABCDEFGHIJKLMNOPQRSTUVWXYZ","0123456789",
           " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
TYPES=("小写字母","大写字母","数字","符号和空格")
INPUT_VIEWS=("input","groups","chars")

def char_label(c):
    return "空格" if c==" " else c

def nearby(rows):
    found={}
    for name,bssid,_,strength,auth,_ in rows:
        if not name:continue
        old=found.get(name)
        if old is None or (auth!=0,strength)>(old[0]!=0,old[1]):
            found[name]=(auth,strength,bssid)
    return sorted(((name,auth,strength,bssid) for name,(auth,strength,bssid) in found.items()),key=lambda r:-r[2])

class WifiSetup:
    def __init__(self,game,conf,queue=None,station=None):
        self.game=game
        self.conf=conf
        self.wlan=station
        self.restore_on_exit=False
        self.queue=queue;self.restart_pending=False
        self.audio_held=False
        self.show("menu")

    def show(self,view,index=0):
        self.quiet_radio(view in ("scanning","joining","phone_start","scan_start"))
        self.view=view;self.index=index
        self.game.dirty=True

    def quiet_radio(self,quiet):
        # The radio handshake and I2S both allocate from the C3's DMA heap.
        audio=self.game.audio
        if quiet and audio and not self.audio_held and not audio.asleep:
            audio.sleep(True);self.audio_held=True
        elif not quiet and self.audio_held:
            self.audio_held=False;audio.sleep(False)

    def open(self):
        self.known=profiles.saved()
        self.found=[];self.value="";self.name=b""
        self.error="";self.show("menu")

    def restore(self):
        if not self.restore_on_exit:return
        self.restore_on_exit=False
        try:
            self.wlan.disconnect()
            if self.conf.get("ssid"):
                self.wlan.active(True)
                self.wlan.connect(self.conf["ssid"],self.conf.get("password",""))
            else:self.wlan.active(False)
        except (OSError,ValueError,RuntimeError):pass

    def close(self):
        if self.restart_pending:
            import wifi_worker
            wifi_worker.cancel();self.restart_pending=False
        self.restore()
        self.quiet_radio(False)
        self.value="";self.saved_pw=None;self.known=[];self.found=[]

    def connected(self):
        try:return self.wlan is not None and self.wlan.isconnected()
        except OSError:return False

    def stop_attempt(self):
        # The ESP32 port keeps reconnecting across active(False) unless disconnected.
        if self.wlan is None:return
        try:self.wlan.disconnect()
        except (OSError,RuntimeError):pass

    def scan(self,ms):
        if self.wlan is None:
            self.scan_after_restart();return
        self.show("scanning")
        try:
            if not self.connected():
                self.restore_on_exit=True
                self.wlan.active(True);self.stop_attempt()
            self.next_at=time.ticks_add(ms,350)
            self.scan_tries=0;self.error=""
        except (OSError,RuntimeError):
            self.scan_after_restart()

    def scan_after_restart(self):
        import wifi_worker
        self.show("scan_start")
        try:
            wifi_worker.start_scan();self.restart_pending=True
        except (OSError,RuntimeError,MemoryError):
            self.found=[];self.error="扫描未完成，请重试";self.show("list")

    def select(self,name,auth,back,bssid=None):
        self.name=name;self.auth=auth;self.back=back
        self.bssid=bssid
        self.saved_pw=dict(self.known).get(name)
        self.value="";self.error="";self.show("network")

    def edit(self,field):
        self.field=field;self.value="";self.error="";self.show("input")

    def finish_input(self,ms):
        if self.field=="ssid":
            if not self.value:self.error="请先输入网络名称";return
            self.select(self.value.encode(),None,"menu")
            return
        password=self.value
        if self.auth not in (None,0,1) or (self.auth is None and password):
            if not (8<=len(password)<=63 or (len(password)==64 and all(c in "0123456789abcdefABCDEF" for c in password))):
                self.error="密码通常需要 8 至 63 位";return
        self.connect(password,ms)

    def connect(self,password,ms):
        self.show("joining")
        self.value="";self.error=""
        try:
            self.queue(self.name,self.auth,password,self.bssid)
            self.restart_pending=True
        except (OSError,ValueError,RuntimeError,MemoryError):
            self.error="无法开始连接，请重试";self.show("failed")
            return
        # Release the existing station's buffers before painting the join screen.
        # The boot worker starts its own station after the clock-preserving restart.
        try:
            self.stop_attempt()
            if self.wlan is not None:self.wlan.active(False)
        except (OSError,RuntimeError):pass
        gc.collect()

    def result(self,outcome):
        name,auth,detail=outcome
        self.restart_pending=False
        if auth=="scan":
            self.found=nearby(detail)
            self.restore_on_exit=self.wlan is not None
            self.error="" if self.found else "没找到 2.4 GHz 网络"
            self.show("list");return
        if not name:
            self.error=detail;self.show("menu");return
        self.select(name,auth,"menu");self.error=detail
        self.show("failed" if detail else "success")

    def phone(self):
        import wifi_worker
        self.show("phone_start");self.error=""
        try:
            wifi_worker.start_phone();self.restart_pending=True
        except (OSError,ValueError,RuntimeError,MemoryError):
            self.error="未能开始手机配网";self.show("menu");return
        self.stop_attempt()
        try:
            if self.wlan is not None:self.wlan.active(False)
        except (OSError,RuntimeError):pass

    def poll(self,ms):
        if self.view=="scanning" and time.ticks_diff(ms,self.next_at)>=0:
            self.scan_tries+=1
            gc.collect()
            try:
                self.found=nearby(self.wlan.scan())
                self.error="" if self.found else "没找到 2.4 GHz 网络"
            except (OSError,RuntimeError):
                self.found=[];self.error="扫描未完成，请重试"
            if not self.found and self.scan_tries<3:
                self.next_at=time.ticks_add(time.ticks_ms(),700);return
            self.show("list")

    def options(self):
        v=self.view
        if v=="menu":return ["手机扫码配网","已保存网络","扫描附近网络","手动输入名称","联网状态","返回设置"]
        if v=="list":return [profiles.label(r[0]) for r in self.found]+["重新扫描","返回"]
        if v=="saved":return [profiles.label(r[0]) for r in self.known]+["返回"]
        if v=="network":
            if self.auth==5:return ["返回"]
            if self.auth==0:return ["连接此网络","返回"]
            options=["用已存密码连接"] if self.saved_pw is not None else []
            return options+["输入新密码" if options else "输入密码","返回"]
        if v=="input":return list(TYPES)+["删除一位","完成输入","返回"]
        if v=="groups":return [" ".join(char_label(c) for c in group) for group in self.groups]+["换字符类型","完成输入"]
        if v=="chars":return [char_label(c) for c in self.groups[self.group]]+["换一组","删除一位","完成输入"]
        if v=="failed":return ["手机扫码配网","重新选择","返回联网设置"]
        if v=="success":return ["完成"]
        return ["取消"]

    def key(self,key,ms):
        opts=self.options()
        if key!="ok":
            self.index=(self.index+(-1 if key=="up" else 1))%len(opts)
            return
        i=self.index;v=self.view;choice=opts[i]
        if v=="menu":
            if i==0:self.phone()
            elif i==1:self.show("saved")
            elif i==2:self.scan(ms)
            elif i==3:self.edit("ssid")
            elif i==4:self.game.go("config")
            else:self.game.go("settings",4)
        elif v=="list":
            if i<len(self.found):
                name,auth,_,bssid=self.found[i];self.select(name,auth,"list",bssid)
            elif i==len(self.found):self.scan(ms)
            else:self.show("menu")
        elif v=="saved":
            if i==len(self.known):self.show("menu")
            else:
                name,pw=self.known[i];self.select(name,None if pw else 0,"saved")
        elif v=="network":
            if choice=="返回":self.show(self.back)
            elif choice=="连接此网络":self.connect("",ms)
            elif choice=="用已存密码连接":self.connect(self.saved_pw,ms)
            else:self.edit("password")
        elif v in INPUT_VIEWS:
            self.error=""
            # SSIDs and individual characters can have the same text as menu labels.
            if v=="input" and i<len(TYPES):
                self.alphabet=i;chars=ALPHABETS[i]
                self.groups=[chars[j:j+5] for j in range(0,len(chars),5)]
                self.show("groups")
            elif v=="groups" and i<len(self.groups):
                self.group=i;self.show("chars")
            elif v=="chars" and i<len(self.groups[self.group]):
                c=self.groups[self.group][i];limit=32 if self.field=="ssid" else 64
                if len(self.value)<limit:self.value+=c
                else:self.error="已达到长度上限"
            elif choice=="换一组":self.show("groups",self.group)
            elif choice=="换字符类型":self.show("input",self.alphabet)
            elif choice=="删除一位":self.value=self.value[:-1]
            elif choice=="完成输入":self.finish_input(ms)
            else:
                self.value="";self.show("menu" if self.field=="ssid" else "network")
        elif v=="scanning":self.show("menu")
        elif v=="joining":return
        elif v=="failed":
            if i==0:self.phone()
            else:self.error="";self.show("network" if i==1 else "menu")
        elif v=="success":self.game.go("settings",4)

    def draw(self,top,text,row,foot):
        v=self.view;opts=self.options()
        if v in ("phone_start","scan_start"):
            phone=v=="phone_start"
            top("手机扫码配网" if phone else "扫描附近网络","")
            text(15,105,"正在打开配网二维码" if phone else "正在寻找附近网络",BLUE)
            foot("稍后用手机相机扫码" if phone else "请稍候");return
        per_page=5;offset=(self.index//per_page)*per_page
        title={"menu":"联网设置","scanning":"扫描附近网络","list":"附近网络","saved":"已保存网络",
               "network":"选择网络","joining":"正在连接","failed":"连接未成功","success":"已连接"}.get(v)
        if v in INPUT_VIEWS:title="输入网络名称" if self.field=="ssid" else "输入密码"
        top(title,("%d/%d"%(offset//per_page+1,(len(opts)+per_page-1)//per_page)) if len(opts)>per_page else "")
        tip=""
        if v=="menu":
            current=self.conf.get("ssid")
            header="已连接" if self.connected() else "上次选择" if current else "尚未选网"
            tip=self.error or (profiles.label(current) if current else "用手机输入新网络密码")
        elif v in INPUT_VIEWS:
            header=self.value[-20:] if self.field=="ssid" else ("*"*min(13,len(self.value))+"  %d 位"%len(self.value))
            if not header:header="网络名称"
            tip=self.error or ("选字符类型" if v=="input" else "选一组字符" if v=="groups" else "按确认输入所选字符")
        elif v in ("network","joining","failed","success"):
            header=profiles.label(self.name)
            if v=="failed":tip=self.error
            elif v=="joining":tip="取得网络地址后会保存"
            elif v=="success":tip="网络已保存"
            elif self.auth==5:tip="需单位账号认证"
            elif self.auth==0:tip="开放网络"
            elif self.auth is None and self.saved_pw is None:tip="开放网络可留空密码"
            else:tip="需要 Wi-Fi 密码"
        else:
            if v=="scanning":header="正在扫描 2.4 GHz…"
            elif v=="list":header=self.error or "按信号强弱排列"
            else:header="选择一个网络重新连接" if self.known else "还没有保存过网络"
        if v in ("network","joining","failed","success"):
            for j,line in enumerate(lines(header,216)[:3]):text(12,41+j*21,line,BLUE)
            text(12,106,fit(tip,216),RED if v=="failed" else BLUE)
            first=137
        else:
            text(12,49,fit(header,216),BLUE)
            if tip:text(12,78,fit(tip,216),RED if self.error and v in INPUT_VIEWS else BLUE)
            first=111
        if v!="joining":
            for j in range(offset,min(offset+per_page,len(opts))):
                row(first+(j-offset)*35,opts[j],j==self.index,30)
        foot("按上键取消连接" if v=="joining" else "↑↓选择  ○确认")
