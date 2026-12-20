"""Paired, idempotent PC-assisted OpenAI updates. No API key over USB."""
import base64,hashlib,json,sys,time,os
from pathlib import Path
import requests
try:
    import serial
    from serial.tools import list_ports
    PortError=serial.SerialException
except ImportError:
    serial=list_ports=None
    PortError=OSError
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"game")]
import settings_pc,story,life,openai_pc
CACHE=settings_pc.CONFIG.parent/'pending.dpapi'
MARK=settings_pc.CONFIG.parent/'request.json'

def issue(exc):
    if isinstance(exc,requests.exceptions.SSLError):return "TLS_ERROR"
    if isinstance(exc,requests.exceptions.ProxyError):return "PROXY_ERROR"
    if isinstance(exc,requests.exceptions.ConnectTimeout):return "CONNECT_TIMEOUT"
    if isinstance(exc,requests.exceptions.ReadTimeout):return "READ_TIMEOUT"
    return "NETWORK_ERROR"

def generate(conf,body,ident):
    import threading
    print('已读到挂件进度，正在等待 GPT-6.3 Astra（Extra High）。请保持窗口开启、数据线连接，直至显示完成。',flush=True)
    stop=threading.Event()
    def progress():
        started=time.monotonic()
        while not stop.wait(15):
            print('仍在等待 GPT 回复，已过 %d 秒。'%int(time.monotonic()-started),flush=True)
    threading.Thread(target=progress,daemon=True).start()
    mark(ident,'REQUESTED')
    try:
        return openai_pc.submit(story.MODEL_URL,body,conf['key'])
    except requests.RequestException as e:
        code=issue(e)
        mark(ident,code)
        return code
    except KeyboardInterrupt:
        mark(ident,'INTERRUPTED')
        raise
    finally:
        stop.set()
class SelectionError(Exception):
    pass

def select_board(ports, requested=''):
    candidates = [p for p in ports if p.vid == 0x303a and
                  (not requested or p.device.casefold() == requested.casefold())]
    if not candidates:raise OSError('no matching board')
    if len(candidates)>1:raise SelectionError('MULTIPLE')
    board=candidates[0]
    number=(board.serial_number or '').strip().lower().replace(':','')
    if not number:raise SelectionError('NO_SERIAL')
    identity=hashlib.sha256(('xiaojing/'+number).encode()).hexdigest()[:16]
    return board.device,identity

def connect():
    if serial is None:raise SelectionError('NO_DRIVER')
    device,identity=select_board(list_ports.comports(),os.getenv('XJ_PORT','').strip())
    port=serial.Serial(port=None,baudrate=115200,timeout=.45,write_timeout=4)
    port.dtr=port.rts=False
    port.port=device
    port.open()
    try:
        port.reset_input_buffer()
        send(port,'XJGINFO')
        fields=read(port,('XJG_INFO ',),time.monotonic()+3).split()
        if len(fields)<3 or not all(x.lstrip('-').isdigit() for x in fields[1:3]):
            raise SelectionError('NO_ACK')
        port.identity=identity
        return port
    except BaseException:
        port.close()
        raise

def send(port,command):
    port.write((command+'\n').encode('ascii'))
def read(port,prefixes,deadline):
    buf=bytearray()
    while time.monotonic()<deadline:
        line=port.readline()
        if not line:continue
        buf.extend(line)
        if len(buf)>38000:raise ValueError('bad length')
        if not line.endswith(b'\n'):continue
        msg=buf.decode('utf8','replace').strip();buf.clear()
        if msg.startswith(prefixes):return msg
        if msg.startswith(('XJG_FAILED','XJ_BAD_TIME','Traceback','MemoryError')):raise ValueError('board')
    return ''
def context(port,time_only=False,timeout=11):
    end=time.monotonic()+timeout;last=-5
    while time.monotonic()<end:
        now=time.monotonic()
        if now-last>3:
            stamp=str(int(time.time()))
            send(port,"XJTIME "+stamp if time_only else "XJGHELLO "+stamp+" "+story.MODEL+" "+story.REASONING_EFFORT)
            last=now
        line=read(port,('XJ_TIME ','XJ_IDLE','XJG_REQUEST ','XJ_WAIT'),min(end,now+2.9))
        if line.startswith('XJ_TIME ') and time_only and abs(time.time()-int(line.split()[1]))<5:return '已校准，北京时间 '+life.clock(int(time.time()))
        if line.startswith('XJ_IDLE'):
            return 'ALREADY_UPDATED' if line.split()[-1]==str(story.slot(int(time.time()))) else 'NOT_READY'
        if line.startswith('XJ_WAIT'):return 'BUSY'
        if line.startswith('XJG_REQUEST ') and not time_only:
            tok,c=json.loads(line[12:]);return tok,c
    return 'NO_ACK'
def marker():
    try:return json.loads(MARK.read_bytes())
    except (OSError,ValueError):return {}
def mark(id,state):
    MARK.parent.mkdir(parents=True,exist_ok=True)
    tmp=MARK.with_suffix('.new')
    tmp.write_text(json.dumps(dict(id=id,state=state,ts=int(time.time()),model=story.MODEL,effort=story.REASONING_EFFORT)),'utf-8')
    tmp.replace(MARK)
def cached(id):
    try:
        saved=json.loads(settings_pc.protect(CACHE.read_bytes(),True))
        if saved['id']==id and saved.get('model')==story.MODEL and saved.get('effort')==story.REASONING_EFFORT:return saved
    except (KeyError,OSError,ValueError):pass
def keep(data):
    CACHE.parent.mkdir(exist_ok=True,parents=True)
    tmp=CACHE.with_suffix('.new')
    tmp.write_bytes(settings_pc.protect(json.dumps(data,ensure_ascii=False).encode()))
    tmp.replace(CACHE)
def apply_packet(port,tok,result):
    packet=json.dumps(dict(token=tok,model=result['model'],effort=result['effort'],story=result['story'],forecast=result['forecast']),ensure_ascii=False,separators=(',',':')).encode()
    if not 0<len(packet)<=88*192:raise ValueError('size')
    for i,pos in enumerate(range(0,len(packet),192)):
        send(port,'XJGPART %d %s'%(i,base64.b64encode(packet[pos:pos+192]).decode()))
        if read(port,('XJG_ACK ',),time.monotonic()+4)!='XJG_ACK '+str(i+1):raise OSError('transfer')
    send(port,'XJGEND %d %s'%(i+1,hashlib.sha256(packet).hexdigest()))
    try:
        line=read(port,('XJG_QUEUED ',),time.monotonic()+6)
        return line.startswith('XJG_QUEUED ')
    except PortError:return False
def verify(stamp,identity,timeout=40):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        time.sleep(1.3)
        try:
            with connect() as p:
                if p.identity!=identity:return 'WRONG_BOARD'
                send(p,'XJGINFO')
                line=read(p,('XJG_INFO ',),time.monotonic()+2)
                if not line:continue
                fields=line.split()
                if int(fields[1])==stamp and int(fields[2])>0 and fields[-1]=='USB':return 'XJG_APPLIED '+str(stamp)
                return 'NOT_APPLIED'
        except (OSError,ValueError,SelectionError):pass
    return 'CHECK_PENDING'
def update(timeout=400,clock_only=False,retry=False):
    try:
        return _update(timeout,clock_only,retry)
    except SelectionError as e:
        return str(e)
    except requests.RequestException:
        return 'NETWORK_ERROR'
    except (OSError,PortError):
        return 'RECONNECT' if CACHE.exists() else 'DISCONNECTED'
    except (ValueError,IndexError,KeyError,TypeError,AttributeError):
        return 'INVALID_PACKET'
def _update(timeout,clock_only,retry):
    conf={} if clock_only else settings_pc.load_settings()
    if not clock_only and not conf.get('key'):return 'NO_KEY'
    port=connect();sending=False;received=False
    try:
        answer=context(port,clock_only,min(timeout,12))
        if isinstance(answer,str):return answer
        received=True;tok,cxt=answer
        stamp=int(tok.split('-')[1])
        ident=[port.identity,cxt['run'],stamp,cxt['chat_day'],cxt['bubble_target']['id']]
        if story.slot(int(time.time()))!=stamp:return 'EXPIRED'
        record=marker();result=cached(ident)
        if not result:
            same=record.get('id')==ident
            if same and not retry:return 'CHECK_LAST_'+record.get('state','UNKNOWN')
            forecast=[]
            try:
                r=requests.get(story.WEATHER_URL,timeout=10,allow_redirects=False);r.raise_for_status()
                tmp={'forecast':[]};story.apply_weather(tmp,r.json());forecast=tmp['forecast']
                if len(forecast)==24:
                    cxt['next_weather']=forecast;cxt['weather']=life.weather(tmp,int(time.time()))
            except (ValueError,KeyError,TypeError,requests.RequestException):pass
            if len(forecast)!=24:forecast=[]
            body=story.story_request(cxt)
            if story.MODEL_URL!='https://api.openai.com/v1/chat/completions':raise ValueError('endpoint')
            r=generate(conf,body,ident)
            if isinstance(r,str):return r
            if r.status_code!=200:
                code='HTTP_'+str(r.status_code)
                try:
                    if r.json()['error']['code']=='insufficient_quota':code='QUOTA'
                except Exception:pass
                mark(ident,code);return code
            try:
                payload=openai_pc.result(r)
                counts=payload.get('usage') or {} if isinstance(payload,dict) else {}
                # Only retain numeric usage counters; never record prompts or response text here.
                if isinstance(counts,dict) and type(counts.get('completion_tokens')) is int:
                    details=counts.get('completion_tokens_details')
                    usage={k:counts[k] for k in ('prompt_tokens','completion_tokens','total_tokens') if type(counts.get(k)) is int}
                    if isinstance(details,dict) and type(details.get('reasoning_tokens')) is int:
                        usage['reasoning_tokens']=details['reasoning_tokens']
                    try:
                        (MARK.parent/'usage.json').write_text(json.dumps(dict(slot=stamp,at=int(time.time()),model=body['model'],effort=body['reasoning_effort'],usage=usage)),'utf8')
                    except OSError:pass
                reply=story.decode(payload,cxt.get('bubble_target'),cxt.get('chat_day'))
                lines=story.clean_lines(reply)
                if not lines:raise ValueError('bubble')
                reply['bubble']=lines[0]
                if len(json.dumps(reply,ensure_ascii=False,separators=(',',':')).encode())>11264:raise ValueError('reply size')
            except (TypeError,ValueError,KeyError,IndexError) as e:
                code={'GPT length':'LENGTH','GPT model mismatch':'MODEL_MISMATCH'}.get(str(e),'INVALID_REPLY')
                mark(ident,code);return code
            result={'id':ident,'story':reply,'forecast':forecast,'model':body['model'],'effort':body['reasoning_effort']}
            keep(result);mark(ident,'READY')
            print('GPT 已回复，正在通过 USB 写入挂件。',flush=True)
        else:print('正在恢复加密缓存，无需再次请求 GPT。',flush=True)
        if story.slot(int(time.time()))!=stamp or life.dayof(int(time.time()))!=cxt['chat_day']:return 'EXPIRED'
        apply_packet(port,tok,result);sending=True
    finally:
        if received and not sending:
            try:send(port,'XJGCANCEL')
            except OSError:pass
        port.close()
    print('已发送数据，正在等待挂件重启并核实存档。',flush=True)
    status=verify(stamp,ident[0])
    if status.startswith('XJG_APPLIED'):
        mark(ident,'DONE')
        CACHE.unlink(missing_ok=True)
    return status
TIPS={'MODEL_MISMATCH':'返回模型不符，已停止写入。不会自动切换服务商或模型。','NO_KEY':'请先运行「OpenAI 联网设置」填写密钥。','ALREADY_UPDATED':'本时段已经更新，无需再次请求。','HTTP_401':'OpenAI 密钥无效或已撤销。','HTTP_403':'当前连接或项目没有访问权限。','HTTP_429':'请求受限，请稍后再试。','QUOTA':'请检查 OpenAI API 余额和额度。','HTTP_404':'当前项目无法使用此模型。','BUSY':'请先退出小游戏或配网。','NO_ACK':'挂件没有回应，请检查数据线、开机状态和游戏版本。','LENGTH':'上次回复达到长度上限，未写入。重试仍使用 GPT-6.3 Astra（Extra High）。','INVALID_REPLY':'回复不完整，存档未改变。','NOT_APPLIED':'未收到写入确认，再次执行会优先使用已保存的回复。','CHECK_PENDING':'挂件正在重启，再次执行会先核对状态。','DISCONNECTED':'未找到配对挂件，或串口正被占用。'}
TIPS.update({'HTTP_400':'请求参数未被接受，已保留原存档。','RECONNECT':'本机有已保存的回复。接好数据线后重新运行 GPT联网.cmd。','NOT_READY':'挂件时间或当前轮次暂时不允许更新。','INVALID_PACKET':'未通过数据校验，未确认写入。请重新运行 GPT联网.cmd。','EXPIRED':'生成期间跨天或超过本时段，旧剧情未写入。','NETWORK_ERROR':'网络连接中断，未确认本次请求结果。','NO_KEY':'请运行 联网配置.cmd 或 GPT联网.cmd 填写密钥。'})
TIPS.update({'CONNECT_TIMEOUT':'电脑连接 OpenAI 超时。','TLS_ERROR':'与 OpenAI 的加密连接失败。请核对系统时间和网络。','PROXY_ERROR':'电脑当前代理连接失败。','READ_TIMEOUT':'等待 OpenAI 回复超时，结果未知。','REQUESTED':'上一次请求没有收到结果。','INTERRUPTED':'上一次请求已中断。'})
TIPS.update({'MULTIPLE':'有多个候选设备，请只连接一台小鲸挂件，或先设置 XJ_PORT。','NO_DRIVER':'缺少 pyserial，请先安装 requirements.txt。','NO_SERIAL':'串口无设备编号，无法安全区分存档。','WRONG_BOARD':'重连后检测到另一台设备，未确认写入。'})
def resume():
    print('之前没有收到完整回复，挂件本时段还没有更新。',flush=True)
    print('再次生成可能产生额外 API 费用。只需在这里输入 Y 或直接按回车取消。',flush=True)
    try:
        if input('是否重新生成一次？[Y/回车] ').strip().lower() not in ('y','yes'):return None
    except (EOFError,KeyboardInterrupt):return None
    return update(retry=True)
def run():
    clock='--clock-only' in sys.argv;once=clock or '--once' in sys.argv
    retry='--retry' in sys.argv
    while True:
        try:status=update(clock_only=clock,retry=retry)
        except requests.RequestException:status='OpenAI 连接失败，未确认本次请求结果。'
        except (OSError,PortError):status='DISCONNECTED'
        except Exception as e:status='未完成，已保留原存档。'+type(e).__name__
        if once and not retry and not clock and status in {'CHECK_LAST_'+code for code in ('REQUESTED','INTERRUPTED','NETWORK_ERROR','READ_TIMEOUT','CONNECT_TIMEOUT','TLS_ERROR','PROXY_ERROR','LENGTH','INVALID_REPLY')}:
            print(TIPS.get(status[11:],'上次请求未完成。'),flush=True)
            try:status=resume()
            except Exception as e:
                print('上次的存档已保留。请检查连接。',type(e).__name__)
                return
            if status is None:
                print('已取消，没有再次请求。')
                return
        label=TIPS.get(status,status)
        if status.startswith('XJG_APPLIED'):label='已在挂件上核实 GPT 更新。'
        if status.startswith('CHECK_LAST_'):
            prior=status[len('CHECK_LAST_'):]
            label='本时段已尝试，未重复调用。'+TIPS.get(prior,'上次状态 '+prior)+' 如需再次生成，运行 手动重试.cmd，可能额外计费。'
        print(time.strftime('%m-%d %H:%M'),label,flush=True)
        if once or status=='NO_KEY':return
        retry=False
        time.sleep(150 if status!='DISCONNECTED' else 15)
if __name__=='__main__':run()
