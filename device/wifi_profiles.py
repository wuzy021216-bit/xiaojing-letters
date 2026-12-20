"""Read network settings without exposing credentials for retired providers."""
import binascii
import storage

BASE = "/connection.json"
BANK = "/wifi-networks"
LAST_VIEW = "/wifi-result-view"
_station = None

def station():
    global _station
    if _station is None:
        import network
        _station = network.WLAN(network.STA_IF)
    return _station

def stop_station():
    # Constructing a WLAN just to switch it off starts the ESP32 Wi-Fi driver.
    if _station is not None and _station.active():
        _station.active(False)

def raw_name(ssid):
    return ssid.encode() if isinstance(ssid,str) else bytes(ssid)

def label(ssid):
    try:
        value=raw_name(ssid).decode()
        return "".join(ch if ch>=" " and ch!="\x7f" else "?" for ch in value)
    except UnicodeError:
        return "网络 "+binascii.hexlify(raw_name(ssid)).decode()

def _read(base):
    revision=0; networks=[]
    for slot in (0,1):
        data=storage.read(BANK+str(slot))
        if not isinstance(data,list) or len(data)!=2 or type(data[0]) is not int or data[0]<=revision:continue
        try:
            decoded=[(binascii.unhexlify(name),password) for name,password in data[1]]
            if any(not 0<len(name)<=32 or not isinstance(password,str) for name,password in decoded):continue
        except (ValueError,TypeError):continue
        revision,networks=data[0],decoded
    old=base.get("ssid")
    if old:
        raw=raw_name(old)
        if not any(name==raw for name,_ in networks):networks.append((raw,base.get("password","")))
    return revision,networks

def saved():
    return _read(storage.read(BASE,{}) or {})[1]

def configured():
    base=storage.read(BASE,{}) or {}
    _,networks=_read(base)
    active={}
    if networks:active["ssid"],active["password"]=networks[0]
    if base.get("openai_key"):active["openai_key"]=base["openai_key"]
    return active

def save_view(result):
    # The radio task restarts before returning to the menu. Only display data
    # goes in this temporary file, including scan rows with non-UTF-8 names.
    name,auth,detail=result
    if auth=='scan':
        detail=[[binascii.hexlify(row[0]).decode(),binascii.hexlify(row[1]).decode(),
                 row[3],row[4]] for row in detail if row[0]]
    storage.write(LAST_VIEW,[binascii.hexlify(name).decode(),auth,detail])

def take_view():
    view=storage.read(LAST_VIEW)
    storage.remove(LAST_VIEW)
    if not view:return b'',None,'请重新打开联网设置'
    name,auth,detail=view
    if auth=='scan':
        detail=[(binascii.unhexlify(ssid),binascii.unhexlify(address),0,strength,security,0)
                for ssid,address,strength,security in detail]
    return binascii.unhexlify(name),auth,detail

def remember(ssid,password):
    raw=raw_name(ssid)
    if not 0<len(raw)<=32:raise ValueError("网络名称长度无效")
    revision,known=_read(storage.read(BASE,{}) or {})
    updated=[(raw,password)]+[(name,pw) for name,pw in known if name!=raw]
    if revision and updated==known:return
    data=[[binascii.hexlify(name).decode(),pw] for name,pw in updated]
    # Only replace the older bank. Interruption leaves the last working network intact.
    storage.write(BANK+str((revision+1)%2),[revision+1,data])
