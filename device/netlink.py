"""Small authenticated HTTPS client on the ESP32; keep keys out of logs."""
import time,socket,gc,struct,os
import wifi_profiles

EPOCH=946684800 if time.gmtime(0)[0]==2000 else 0
def unix(): return int(time.time())+EPOCH

def valid_time(t):
    return 1760000000 <= t < 4102444800

def write_clock(t):
    if not valid_time(t):return False
    import machine
    a=time.gmtime(t-EPOCH)
    machine.RTC().datetime((a[0],a[1],a[2],a[6],a[3],a[4],a[5],0))
    return abs(unix()-t)<=2

def fault(exc):
    message=" ".join(str(exc).split())
    return type(exc).__name__+" "+message[:140]

def start_wifi(conf):
    global radio_used
    if not conf.get("ssid"): raise ValueError("Wi-Fi 未配置")
    radio_used=True
    wlan=wifi_profiles.station();wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(conf["ssid"],conf.get("password",""))
    return wlan

def join(conf):
    check_wake()
    wlan=start_wifi(conf)
    if not wlan.isconnected():
        for _ in range(45 if idle_key is not None else 100):
            check_wake()
            if wlan.isconnected():break
            time.sleep_ms(160)
        if not wlan.isconnected():
            if wlan.status() in (202,-3):raise OSError("Wi-Fi 认证失败")
            raise OSError("Wi-Fi 未连接")
    return wlan

def ntp_time(response):
    if len(response)<48 or response[0]>>6==3 or response[0]&7!=4 or not 1<=response[1]<=15:
        return 0
    seconds=struct.unpack_from(">I",response,40)[0]
    if not seconds:return 0
    t=seconds-2208988800
    if t<0:t+=1<<32  # NTP era rollover in 2036.
    return t if valid_time(t) else 0

def set_clock():
    # This blocking fallback runs only in the separate content-update worker.
    for host in ("ntp.aliyun.com","ntp.tencent.com","time.cloudflare.com"):
        check_wake()
        udp=None
        try:
            addr=socket.getaddrinfo(host,123,0,socket.SOCK_DGRAM)[0][-1]
            udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);udp.settimeout(2)
            msg=bytearray(48);msg[0]=0x1b;udp.sendto(msg,addr);response=udp.recv(48)
            t=ntp_time(response)
            if write_clock(t):return True
        except Exception: pass
        finally:
            if udp:udp.close()
    return False

# Numeric public NTP addresses avoid waiting on DNS at boot.
TIME_SERVERS=("203.107.6.88","162.159.200.1","162.159.200.123")

class ClockRecovery:
    """Advance a time request without blocking the boot worker's cancel key."""
    def __init__(self,conf):
        self.conf=conf
        self.wlan=None
        self.online=False
        self.reset_needed=False
        self.check_at=self.wifi_at=self.ntp_at=time.ticks_ms()
        self.udp=None;self.server=0;self.token=None

    def wifi_ready(self,ms):
        if not self.conf.get("ssid"):return False
        if time.ticks_diff(ms,self.check_at)<0:return self.online
        self.check_at=time.ticks_add(ms,1000)
        try:
            connected=self.wlan is not None and self.wlan.isconnected()
            if connected and not self.online:self.ntp_at=ms;self.server=0
            self.online=connected
            if not self.online and time.ticks_diff(ms,self.wifi_at)>=0:
                self.wifi_at=time.ticks_add(ms,45000)
                self.wlan=start_wifi(self.conf)
        except (OSError,RuntimeError,ValueError,MemoryError) as exc:
            self.online=False
            if isinstance(exc,MemoryError) or "memory" in str(exc).lower() or "0x0102" in str(exc):
                self.reset_needed=True
        return self.online

    def close_query(self):
        if self.udp is not None:
            self.udp.close();self.udp=None
        self.token=None

    def poll(self,ms):
        if not self.wifi_ready(ms):
            self.close_query();return False
        if self.udp is None and time.ticks_diff(ms,self.ntp_at)<0:return False
        host=TIME_SERVERS[self.server]
        try:
            if self.udp is None:
                self.udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
                self.udp.setblocking(False)
                msg=bytearray(48);msg[0]=0x23
                self.token=struct.pack(">I",(unix()+2208988800)&0xffffffff)+os.urandom(4)
                msg[40:48]=self.token
                self.udp.sendto(msg,(host,123))
                self.deadline=time.ticks_add(ms,2000)
                return False
            if time.ticks_diff(ms,self.deadline)<0:
                try:data,peer=self.udp.recvfrom(48)
                except OSError:return False
                if peer[0]!=host or peer[1]!=123 or data[24:32]!=self.token:return False
                stamp=ntp_time(data)
                if stamp and write_clock(stamp):
                    self.close_query();self.server=0
                    self.ntp_at=time.ticks_add(ms,12*3600*1000)
                    return True
        except (OSError,ValueError,MemoryError):pass
        self.close_query();self.server=(self.server+1)%len(TIME_SERVERS)
        self.ntp_at=time.ticks_add(ms,45000 if self.server==0 else 0)
        return False

# Network and LCD DMA share a very small native heap on the C3. Do clock work in
# the lightweight boot/idle worker and release the radio before drawing pages.
checked_boot=False
last_clock_sync=0
idle_key=None
skipped_by_key=False
radio_used=False
resume_wifi=False
UI_BOOT=b'XJPLAY2'
MODEL_JOB='/life-model-job'

def return_to_game(quiet=False,wifi_result=None):
    # Switching WLAN off does not release the driver heap on this firmware.
    # The RTC marker survives a warm restart and is consumed exactly once.
    import machine
    flags=int(quiet) | (2 if skipped_by_key else 0)
    if wifi_result is not None:
        try:
            wifi_profiles.save_view(wifi_result)
            flags|=4
        except OSError:pass
    machine.RTC().memory(UI_BOOT+bytes((flags,)))
    machine.reset()

def take_ui_boot():
    import machine
    global checked_boot,skipped_by_key,resume_wifi
    rtc=machine.RTC();mark=rtc.memory()
    if len(mark)!=len(UI_BOOT)+1 or not mark.startswith(UI_BOOT):return None
    rtc.memory(b'');flags=mark[-1]
    checked_boot=True;skipped_by_key=bool(flags&2);resume_wifi=bool(flags&4)
    load_clock_stamp()
    return bool(flags&1)

class WakeForInput(BaseException):
    pass

def network_key():
    from machine import ADC,Pin
    key=ADC(Pin(0));key.atten(ADC.ATTN_11DB)
    return key

def check_wake():
    global skipped_by_key
    if idle_key is not None and idle_key.read_uv()<1900000:
        skipped_by_key=True
        raise WakeForInput()

def load_clock_stamp():
    global last_clock_sync
    import storage
    saved=storage.read('/net-clock',0)
    last_clock_sync=saved if type(saved) is int else 0

def clock_due(t):
    return not valid_time(t) or not 0<=t-last_clock_sync<43200

def record_clock():
    global last_clock_sync
    import storage
    last_clock_sync=unix()
    try:storage.write('/net-clock',last_clock_sync)
    except OSError:pass

def prepare_clock(conf,limit=2600,force=False):
    global checked_boot,skipped_by_key
    checked_boot=True
    load_clock_stamp()
    if not conf.get('ssid') or (not force and not clock_due(unix())):return False
    key=network_key()
    watch=ClockRecovery(conf);begin=time.ticks_ms()
    try:
        while time.ticks_diff(time.ticks_ms(),begin)<limit:
            if key.read_uv()<1900000:
                skipped_by_key=True
                return True
            if watch.poll(time.ticks_ms()):
                record_clock();print('XJ_NET_CLOCK',last_clock_sync);break
            time.sleep_ms(35)
    finally:
        watch.close_query();wifi_profiles.stop_station();gc.collect()
    return False

def request(url,ca,body=None,key=None,body_path=None):
    import https_client
    return https_client.request(url,ca,body,key,body_path)

def fetch_weather(context):
    import story,life
    forecast=None;weather_error=""
    try:
        data=request(story.WEATHER_URL,"/weather-ca.der")
        tmp={"forecast":[]};story.apply_weather(tmp,data);forecast=tmp["forecast"]
        context["next_weather"]=forecast;context["weather"]=life.weather(tmp,unix())
        del data,tmp
    except Exception as exc: weather_error=fault(exc)
    return forecast,weather_error

def fetch(conf,context,need_clock):
    import story
    join(conf)
    if need_clock:set_clock()
    forecast,weather_error=fetch_weather(context)
    gc.collect()
    if not conf.get("openai_key"):return forecast,None,"未设置 Key",weather_error
    try:
        body=story.story_request(context);body["stream"]=True
        out=request(story.MODEL_URL,"/openai-ca.der",body,conf["openai_key"])
        return forecast,story.decode(out,context.get("bubble_target"),context.get("chat_day")),"",weather_error
    except Exception as exc:
        return forecast,None,fault(exc),weather_error

def failure_label(err):
    for code,label in (("HTTP 401","密钥无效"),("HTTP 403","没有访问权限"),("HTTP 429","用量或额度受限"),
                       ("HTTP 404","模型不可用"),("GPT length","输出过长"),("MemoryError","内存不足"),
                       ("Wi-Fi","未连上网络"),("ECONNRESET","连接中断"),("104","连接中断"),
                       ("超时","请求超时"),("finish","输出未完成"),("incomplete","输出未完成")):
        if code in err:return "GPT "+label+"，可用 USB"
    return "GPT 未更新，可用 USB"
