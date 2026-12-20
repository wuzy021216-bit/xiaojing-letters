"""Small USB packets; incoming content is staged outside the save."""
import os,gc,json,hashlib,binascii
import storage
PATH='/gpt-incoming'
def discard():
    storage.remove(PATH)
def send_context(game,st,token):
    import story,sys
    c=story.compact(game.s)
    c['old_memories']=st.recall(game.s)
    sys.stdout.write('XJG_REQUEST ')
    json.dump([token,c],sys.stdout)
    print()
def receive(line,seq):
    _,i,part=line.split()
    if int(i)!=seq or not 0<=seq<88 or len(part)>256:raise ValueError("packet")
    chunk=binascii.a2b_base64(part)
    with open(PATH,'ab' if seq else 'wb') as f:
        if f.write(chunk)!=len(chunk):raise OSError("short write")
    return seq+1
def seal(line,seq):
    _,count,sha=line.split()
    if seq!=int(count) or seq<1 or len(sha)!=64:raise ValueError("length")
    h=hashlib.sha256()
    with open(PATH,'rb') as f:
        while True:
            block=f.read(512)
            if not block:break
            h.update(block)
    if binascii.hexlify(h.digest()).decode()!=sha:raise ValueError("digest")
    os.sync()
def commit(st,s,t):
    import story,life
    from scheduled import catch_up
    token,run,slot=s.pop("gpt_usb")
    try:
        if run!=s['run'] or slot!=story.slot(t) or s['slot']==slot or s['gone'] or s['at']>t+2:
            raise ValueError("stale")
        data=storage.read(PATH)
        if not data or data.get('token')!=token:raise ValueError("invalid")
        if data.get("model")!=story.MODEL or data.get("effort")!=story.REASONING_EFFORT:
            raise ValueError("unmatched client")
        reply=data['story']
        if not isinstance(reply,dict) or not story.words(reply,'bubble',24):raise ValueError("empty")
        if reply.get('_chat_day')!=life.dayof(t):raise ValueError("new day")
        if s['at']<t:
            # A restart before the final commit may safely retry the staged data.
            s['gpt_usb']=[token,run,slot]
            catch_up(st,s,t)
            s.pop('gpt_usb',None)
        if run!=s['run'] or s['gone']:raise ValueError("new run")
        story.restore_state(s,st)
        forecast=data.get('forecast')
        if forecast and len(forecast)==24:
            s['forecast']=forecast
        gc.collect()
        if not story.apply(s,reply,slot):raise ValueError('stale')
        s['gpt_model']=story.MODEL;s['gpt_effort']=story.REASONING_EFFORT
        s['gpt_at']=t;s['gpt_via']='USB';s['syncmsg']='GPT 已更新 '+life.clock(t)
        s['net_try']=t;s['net_result']=['','' if forecast else 'cached',t,len(forecast or [])]
        st.save(s)
        print('XJG_APPLIED',slot,s['shelfday'])
    except Exception as e:
        # Never save a partially applied story. Reload the last committed snapshot.
        gc.collect()
        restored=st.load()
        if restored:
            s.clear();s.update(restored)
            s.pop('gpt_usb',None)
            if s.get('slot')!=slot:s['syncmsg']='GPT 内容未写入，请重试'
            st.save(s)
        print('XJG_FAILED',type(e).__name__)
    finally:discard()
