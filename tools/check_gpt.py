"""Offline test of the paired client. No access to credentials, internet or serial hardware."""
import sys,tempfile,json,time,base64,hashlib
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import usb_update as u
stamp=u.story.slot(int(time.time()))
day=u.life.dayof(int(time.time()))
class Fake:
    identity="demo-device"
    def __init__(self):
        self.q=[]
        self.bytes=b''
        self.lost=True
        self.sealed=False
    def write(self,line):
        items=line.decode('ascii').strip().split()
        if items[0]=='XJGHELLO':
            assert items[2:]==['gpt-6.3-astra','xhigh']
            c={'run':1,'bubble_target':{'id':17},'chat_day':day}
            r='XJ_IDLE '+str(stamp) if self.sealed else 'XJG_REQUEST '+json.dumps(['1-%s-2'%stamp,c])
        elif items[0]=='XJGPART':
            idx=int(items[1])
            if not idx:self.bytes=b''
            if self.lost:
                self.lost=False
                raise OSError()
            self.bytes+=base64.b64decode(items[2]);r='XJG_ACK '+str(idx+1)
        elif items[0]=='XJGCANCEL':return
        elif items[0]=='XJGEND':
            assert items[2]==hashlib.sha256(self.bytes).hexdigest()
            obj=json.loads(self.bytes)
            assert (obj['model'],obj['effort'])==('gpt-6.3-astra','xhigh')
            assert b'Authorization' not in self.bytes and b'sk-' not in self.bytes
            assert json.loads(self.bytes)['story']['bubble']=='快给闹钟也放个假。'
            self.sealed=True
            r='XJG_QUEUED '+str(stamp)
        elif items[0]=='XJGINFO':
            r='XJG_INFO %s 1 1 1 1 24 100000 USB'%stamp
        else:raise AssertionError(items[0])
        self.q.append((r+'\n').encode())
    def readline(self):return self.q.pop(0)
    def close(self):pass
    def __enter__(self):return self
    def __exit__(self,*e):pass

def run():
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        u.settings_pc.CONFIG=folder/'test.dpapi'
        u.CACHE=folder/'test.pending'
        u.MARK=folder/'request.json'
        with patch.dict(u.os.environ,{'OPENAI_API_KEY':''}),patch.object(u,'connect',return_value=Fake()),patch.object(u.requests,'get',side_effect=u.requests.RequestException),patch.object(u.requests,'post') as post,patch.object(u.time,'sleep'):
            assert u.update()=='NO_KEY' and not post.called
            token='sk-'+'z'*50
            assert u.settings_pc.save_key(token)
            assert token.encode() not in u.settings_pc.CONFIG.read_bytes()
            post.return_value.status_code=401
            assert u.update()=='HTTP_401'
            assert u.update()=='CHECK_LAST_HTTP_401' and post.call_count==1
            assert u.settings_pc.save_key(token+'x')
            post.return_value.status_code=200
            post.return_value.json.return_value={'model':'gpt-6.3-astra','choices':[{'finish_reason':'length','message':{'content':''}}]}
            assert u.update()=='LENGTH'
            assert post.call_args.kwargs['json']['reasoning_effort']=='xhigh'
            assert u.update()=='CHECK_LAST_LENGTH' and post.call_count==2
            post.return_value.json.return_value={'model':'gpt-6.3-astra','usage':{'completion_tokens':900,'completion_tokens_details':{'reasoning_tokens':125},'unused':'not-for-logs'},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(dict(bubble='快给闹钟也放个假。',letter=dict(body='测试'*80)))}}]}
            assert u.update(retry=True)=='RECONNECT'
            for request in post.call_args_list:
                assert request.args[0]=='https://api.openai.com/v1/chat/completions' and not request.kwargs['allow_redirects']
                body=request.kwargs['json']
                assert body['model']=='gpt-6.3-astra' and body['reasoning_effort']=='xhigh'
                assert body['max_completion_tokens']==32768 and body['store'] is False
            assert u.CACHE.exists()
            measured=json.loads((folder/'usage.json').read_bytes())
            assert measured['model']=='gpt-6.3-astra' and measured['effort']=='xhigh' and measured['usage']==dict(completion_tokens=900,reasoning_tokens=125)
            cached=u.CACHE.read_bytes()
            old=json.loads(u.settings_pc.protect(cached,True))
            assert old['model']=='gpt-6.3-astra' and old['effort']=='xhigh'
            u.keep(dict(old,model='previous-model'))
            assert u.cached(old['id']) is None
            u.CACHE.write_bytes(cached)
            assert u.update()=='XJG_APPLIED '+str(stamp)
            assert post.call_count==3 and u.marker()['state']=='DONE' and not u.CACHE.exists()
            assert u.update()=='ALREADY_UPDATED' and post.call_count==3
            print('PASS no credentials, auth failure, change key, truncation, retry, cable loss, cache, transfer, verify, no duplicate')
if __name__=='__main__':
    if sys.platform=='win32':
        run()
    else:
        # A mock store for this process only. No substitute for DPAPI in the app.
        def test_store(data,decode=False):
            return base64.b64decode(data) if decode else base64.b64encode(data)
        print("Non-Windows: simulated DPAPI, no credential security test")
        with patch.object(u.settings_pc,'protect',side_effect=test_store):
            run()
