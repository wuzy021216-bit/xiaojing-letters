"""Local, on-demand phone setup on the pendant's own temporary WPA2 network."""
import binascii
import gc
import os
import socket
import time

PAPER=0xffbb
INK=0x194b
TEAL=0x236c
ADDRESS="192.168.4.1"
LIMIT_MS=300000

def escaped(text):
    return text.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")

def decode_value(value):
    out=bytearray();i=0
    while i<len(value):
        c=value[i]
        if c==37:
            if i+3>len(value):raise ValueError()
            part=value[i+1:i+3]
            if any(c not in b"0123456789abcdefABCDEF" for c in part):raise ValueError()
            out.append(int(part,16));i+=3
        else:
            out.append(32 if c==43 else c);i+=1
    return bytes(out).decode()

def fields(body):
    values={}
    for field in body.split(b"&"):
        part=field.split(b"=",1)
        if len(part)!=2 or part[0] in values:raise ValueError()
        values[part[0]]=decode_value(part[1])
    return values

def candidate(values,near):
    name=values.get(b"ssid","").encode()
    password=values.get(b"password","")
    if not 0<len(name)<=32 or any(c<32 or c==127 for c in name):raise ValueError("请核对网络名称")
    auth,address=near.get(name,(None,None))
    if auth==5:raise ValueError("请选择个人 Wi-Fi 或热点")
    n=len(password.encode())
    if any(ord(c)<32 or ord(c)==127 for c in password):raise ValueError("密码含有无效字符")
    if auth==0 and password:raise ValueError("开放网络请留空密码")
    if (auth not in (None,0,1) or (auth is None and n)) and not (
            8<=n<=63 or n==64 and all(c in "0123456789abcdefABCDEF" for c in password)):
        raise ValueError("请核对 Wi-Fi 密码，个人热点通常至少 8 位")
    return name,auth,password,address

def reply(client,status,html):
    content=html.encode()
    header=("HTTP/1.0 "+status+"\r\nContent-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n"
            "Referrer-Policy: no-referrer\r\nX-Content-Type-Options: nosniff\r\n"
            "Connection: close\r\nContent-Length: "+str(len(content))+"\r\n\r\n")
    for part in (header.encode(),content):
        rest=memoryview(part)
        while len(rest):
            n=client.send(rest[:512])
            if not n:raise OSError("closed")
            rest=rest[n:]

def handle(client,near,token,form):
    client.settimeout(2)
    buf=b""
    while b"\r\n\r\n" not in buf:
        if len(buf)>=3072:raise ValueError()
        data=client.recv(384)
        if not data:raise ValueError()
        buf+=data
    header,body=buf.split(b"\r\n\r\n",1)
    lines=header.split(b"\r\n");verb,path,_=lines[0].split(b" ",2)
    headers={}
    for line in lines[1:]:
        key,value=line.split(b":",1);headers[key.lower()]=value.strip()
    if headers.get(b"host") not in (ADDRESS.encode(),(ADDRESS+":80").encode()):
        reply(client,"400 Bad Request","");return None
    error=""
    if verb==b"POST" and path==b"/join":
        length=int(headers.get(b"content-length",b"-1"))
        if not 0<length<=900 or headers.get(b"content-type",b"").split(b";",1)[0]!=b"application/x-www-form-urlencoded":
            reply(client,"400 Bad Request","");return None
        while len(body)<length:
            data=client.recv(length-len(body))
            if not data:raise ValueError()
            body+=data
        values=fields(body[:length])
        if values.get(b"ticket")!=token:
            reply(client,"403 Forbidden","");return None
        try:result=candidate(values,near)
        except ValueError as exc:error=str(exc)
        else:
            reply(client,"200 OK",'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>挂件已收到</title><body style="margin:3rem 1.5rem;background:#fff9ed;color:#264a40;font:18px/1.7 system-ui"><h2>挂件已收到</h2><p>如果这台手机或 iPad 也负责开热点，现在可以打开个人热点。</p><p>回到挂件，按确认键开始连接。</p></body></html>')
            return result
    elif verb!=b"GET" or path!=b"/":
        reply(client,"404 Not Found","");return None
    reply(client,"200 OK",form.replace("@ERROR@",escaped(error)))
    return None

def nearby(station):
    station.active(True)
    found={}
    try:
        for name,bssid,_,rssi,auth,_ in station.scan():
            if not name:continue
            try:name.decode()
            except UnicodeError:continue
            old=found.get(name)
            if old is None or (auth!=0,rssi)>(old[0]!=0,old[2]):
                found[name]=(auth,bssid,rssi)
    except OSError:pass
    finally:station.active(False)
    return {n:(a,b) for n,(a,b,_) in found.items()}

class Keys:
    def __init__(self):
        import machine
        self.adc=machine.ADC(machine.Pin(0));self.adc.atten(machine.ADC.ATTN_11DB)
        self.raw=self.stable=-1;self.changed=time.ticks_ms();self.armed=False

    def read(self):
        mv=self.adc.read_uv()//1000
        key=1 if mv<150 else 2 if mv<447 else 3 if mv<1900 else 0
        now=time.ticks_ms()
        if key!=self.raw:self.raw=key;self.changed=now
        if key!=self.stable and time.ticks_diff(now,self.changed)>=35:
            self.stable=key
            if not key:self.armed=True
            elif self.armed:self.armed=False;return key
        return 0

class Display:
    def __init__(self):
        from screen import Canvas
        self.canvas=Canvas()

    def page(self,title,rows,footer,code=None):
        from lettering import width
        c=self.canvas;c.fill(PAPER)
        c.rect(0,0,240,34,INK);c.text(10,7,title,0xffff,INK)
        for y,line in rows:c.text(max(4,(240-width(line))//2),y,line,INK,PAPER)
        c.rect(0,292,240,28,TEAL);c.text(7,296,footer,0xffff,TEAL)
        c.previous=None;c.present()
        if code:
            import setup_qr
            setup_qr.draw(c.lcd,code,27,38)

def run():
    import machine,network,wifi_worker,wifi_profiles,select
    ap=network.WLAN(network.AP_IF);listener=None;result=None;error="";step="screen"
    try:
        display=Display();keys=Keys()
        display.page("手机配网",[(118,"正在准备二维码")],"请稍候")
        step="scan"
        near=nearby(wifi_profiles.station())
        name="XJ-Mail-"+binascii.hexlify(machine.unique_id()[-2:]).decode().upper()
        secret=binascii.hexlify(os.urandom(6)).decode().upper()
        token=binascii.hexlify(os.urandom(12)).decode()
        options="".join('<option value="'+escaped(n.decode())+'"></option>' for n in sorted(near))
        with open("/wifi-form.html") as f:form=f.read().replace("@OPTIONS@",options).replace("@TOKEN@",token)
        # The ESP32 port accepts AP settings only while active. Reopen the
        # configured network before listening so only its WPA2 clients can submit.
        gc.collect()
        step="enable";ap.active(True)
        step="configure"
        ap.config(ssid=name,security=network.AUTH_WPA2_PSK,key=secret,max_clients=1)
        step="reopen"
        ap.active(False);ap.active(True)
        step="verify"
        if ap.config("security")!=network.AUTH_WPA2_PSK:raise OSError("AP authentication")
        if ap.ifconfig()[0]!=ADDRESS:ap.ifconfig((ADDRESS,"255.255.255.0",ADDRESS,ADDRESS))
        step="listen";listener=socket.socket();listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        listener.bind((ADDRESS,80));listener.listen(1)
        poll=select.poll();poll.register(listener,select.POLLIN)
        stage=1;shown=0;seen=False;start=time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(),start)<LIMIT_MS:
            if stage!=shown:
                step="display"
                if stage==1:
                    display.page("1  扫码连挂件",[(228,name),(253,"密码 "+secret)],"↑退出  ○ 下一步",
                                 "WIFI:T:WPA;S:"+name+";P:"+secret+";;")
                else:
                    display.page("2  扫码填 Wi-Fi",[(228,"也可在浏览器输入"),(253,"http://"+ADDRESS)],"↑退出  ○ 上一码","http://"+ADDRESS)
                shown=stage
            step="wait"
            key=keys.read()
            if key==1:break
            if key==3:stage=3-stage
            connected=ap.isconnected()
            if connected and not seen:seen=True;stage=2
            if poll.poll(25):
                client,_=listener.accept()
                try:result=handle(client,near,token,form)
                except (OSError,ValueError,UnicodeError):pass
                finally:client.close()
                if result:
                    time.sleep_ms(450);break
        if not result and time.ticks_diff(time.ticks_ms(),start)>=LIMIT_MS:error="配网已超时"
    except (OSError,ValueError,RuntimeError,MemoryError) as exc:
        print("XJ_PHONE_SETUP",step,type(exc).__name__,exc.args[0] if exc.args and isinstance(exc.args[0],int) else "")
        error="手机配网未能打开"
    finally:
        if listener:listener.close()
        ap.active(False)
    if result:
        from wifi_profiles import label
        from lettering import width
        dest=label(result[0])
        while width(dest)>202:dest=dest[:-1]
        display.page("收到网络设置",[(76,dest),(130,"若用这台手机的热点"),(157,"现在打开个人热点"),(211,"准备好后按确认")],"↑取消  ○ 开始连接")
        start=time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(),start)<LIMIT_MS:
            key=keys.read()
            if key==1:break
            if key==3:
                display.page("正在连接",[(120,"正在验证 Wi-Fi")],"请稍候")
                wifi_worker.queue(*result);machine.reset()
            time.sleep_ms(20)
        if time.ticks_diff(time.ticks_ms(),start)>=LIMIT_MS:error="配网已超时"
    wifi_worker.end_phone(error)
    machine.reset()
