"""Authenticate before allocating the game's display and sound buffers."""
import binascii,json

TAG=b"XJ-WIFI1\x00"
PHONE=b"XJ-PHONE1\x00"
BACK=b"XJ-PHONE-DONE\x00"
SCAN=b"XJ-SCAN1\x00"
def start_phone():
    import machine
    machine.RTC().memory(PHONE)

def start_scan():
    import machine
    machine.RTC().memory(SCAN)

def end_phone(message):
    import machine
    machine.RTC().memory(BACK+message.encode())

def queue(name,auth,password,bssid):
    import machine
    fields=[binascii.hexlify(name).decode(),auth,password,binascii.hexlify(bssid).decode() if bssid else ""]
    machine.RTC().memory(TAG+json.dumps(fields).encode())

def cancel():
    import machine
    rtc=machine.RTC()
    data=rtc.memory()
    if data in (PHONE,SCAN) or data.startswith(TAG):rtc.memory(b"")

def scan_networks():
    import wifi_profiles,time
    rows=[]
    try:
        radio=wifi_profiles.station();radio.active(True)
        try:radio.disconnect()
        except (OSError,RuntimeError):pass
        for _ in range(3):
            rows=radio.scan()
            if rows:break
            time.sleep_ms(250)
    except (OSError,RuntimeError,MemoryError):pass
    return b"","scan",rows

def associate(wlan,name,password,bssid,cancelled):
    import gc,time
    wlan.active(True)
    try:wlan.disconnect()
    except (OSError,RuntimeError):pass
    time.sleep_ms(500)
    previous_pm=None
    try:
        try:
            previous_pm=wlan.config("pm");wlan.config(pm=wlan.PM_NONE)
        except (OSError,ValueError,RuntimeError,AttributeError):pass
        for _ in range(3):
            if cancelled():return "已取消连接"
            if bssid:break
            gc.collect()
            try:
                matches=[r for r in wlan.scan() if r[0]==name and bool(r[4])==bool(password)]
                if matches:bssid=max((row[3],row[1]) for row in matches)[1]
            except (OSError,RuntimeError):pass
            if not bssid:time.sleep_ms(300)
        gc.collect()
        if bssid:wlan.connect(name,password,bssid=bssid)
        else:wlan.connect(name,password)
        for _ in range(160):
            if cancelled():return "已取消连接"
            if wlan.isconnected() and wlan.ifconfig()[0]!="0.0.0.0":return ""
            time.sleep_ms(125)
        status=wlan.status()
        if status in (-3,202,204):return "认证失败，请核对密码"
        if status in (-2,201):return "没找到这个网络"
        return "连接超时，请核对热点和密码"
    finally:
        if previous_pm is not None:
            try:wlan.config(pm=previous_pm)
            except (OSError,ValueError,RuntimeError,AttributeError):pass

def run_pending():
    import machine
    rtc=machine.RTC();raw=rtc.memory()
    if raw==PHONE:
        rtc.memory(b"")
        import phone_setup
        return phone_setup.run()
    if raw==SCAN:
        rtc.memory(b"")
        return scan_networks()
    if raw.startswith(BACK):
        rtc.memory(b"")
        return b"",None,raw[len(BACK):].decode()
    if not raw.startswith(TAG):return None
    # The pending password only survives the warm restart. Consume it before using the radio.
    rtc.memory(b"")
    import wifi_profiles
    machine.Pin(21,machine.Pin.OUT,value=1)
    name_hex,auth,password,address=json.loads(raw[len(TAG):].decode())
    name=binascii.unhexlify(name_hex);bssid=binascii.unhexlify(address) if address else None
    wlan=wifi_profiles.station()
    adc=machine.ADC(machine.Pin(0));adc.atten(machine.ADC.ATTN_11DB)
    try:error=associate(wlan,name,password,bssid,lambda:adc.read_uv()<150000)
    except (OSError,RuntimeError,ValueError,MemoryError):error="连接失败，请重试"
    if not error:
        try:wifi_profiles.remember(name,password)
        except (OSError,ValueError):error="无法保存，请重试"
    if error:
        try:
            wlan.disconnect()
            previous=wifi_profiles.saved()
            if previous:wlan.connect(previous[0][0],previous[0][1])
            else:wlan.active(False)
        except (OSError,ValueError,RuntimeError):pass
    return name,auth,error
