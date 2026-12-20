"""Use a fresh radio heap for the model and apply its answer once after reboot."""
import gc
import netlink,storage,wifi_profiles

BODY='/life-model-body'

def queue(s,context,stamp,t,quiet,forecast_count,weather_error):
    import story
    if forecast_count and context.get('meet_windows'):
        import encounters
        context['meet_windows']=encounters.invitations(s)
    body=story.story_request(context)
    body['stream']=True
    storage.write(BODY,body)
    job={'phase':'ready','model':story.MODEL,'effort':story.REASONING_EFFORT,'run':s['run'],'stamp':stamp,'at':t,'until':story.slot_end(stamp),
         'bubble':context['bubble_target']['id'],'day':context['chat_day'],'quiet':quiet,
         'weather_count':forecast_count,'weather_error':weather_error}
    storage.write(netlink.MODEL_JOB,job)

def receive(job):
    from story_stream import MODEL_URL,MODEL,REASONING_EFFORT
    if job.get('model')!=MODEL or job.get('effort')!=REASONING_EFFORT:
        job['phase']='apply';job['error']='旧版请求已停止'
        storage.write(netlink.MODEL_JOB,job)
        return
    if job['phase']=='sending':
        # The service may already have accepted the previous request.
        job['error']='上次联网中断';job['phase']='apply'
        storage.write(netlink.MODEL_JOB,job)
        return
    if job['phase']!='ready':return
    job['phase']='sending'
    storage.write(netlink.MODEL_JOB,job)
    try:
        t=netlink.unix()
        if not job['at']-2<=t<job['until']:raise ValueError('更新时段已过')
        if job['quiet']:
            from machine import Pin
            Pin(21,Pin.OUT,value=0)
            netlink.idle_key=netlink.network_key()
        conf=wifi_profiles.configured()
        if not conf.get('openai_key'):raise ValueError('未设置 Key')
        try:netlink.join(conf)
        except OSError:
            if wifi_profiles.station().status() in (202,-3):raise
            wifi_profiles.stop_station()
            netlink.check_wake()
            # Reassociate after the weather worker restarts the radio. No API request has been sent.
            netlink.join(conf)
        gc.collect()
        result=netlink.request(MODEL_URL,'/openai-ca.der',key=conf['openai_key'],body_path=BODY)
        job['answer']=result['choices'][0]['message']['content']
    except netlink.WakeForInput:
        job['quiet']=False;job['error']='已返回游戏'
    except Exception as exc:job['error']=netlink.fault(exc)
    finally:
        netlink.idle_key=None
        wifi_profiles.stop_station()
    job['phase']='apply'
    storage.write(netlink.MODEL_JOB,job)
    if netlink.radio_used:netlink.return_to_game(job['quiet'])

def finish(job,store,s,t):
    import life,story
    from scheduled import catch_up
    applied=False
    error=job.get('error','')
    stamp=job['stamp']
    if s and s['run']==job['run'] and s['slot']!=stamp and netlink.valid_time(t):
        try:
            story.restore_state(s,store)
            catch_up(store,s,t)
            if (not error and s['run']==job['run'] and not s['gone'] and
                    s['at']<=t+2 and story.slot(t)==stamp):
                data=story.decode_text(job['answer'],{'id':job['bubble']},job['day'])
                applied=story.apply(s,data,stamp)
        except (KeyError,ValueError,TypeError) as exc:error=netlink.fault(exc)
        if applied:
            s['gpt_at']=t;s['gpt_via']='Wi-Fi'
            s['gpt_model']=story.MODEL;s['gpt_effort']=story.REASONING_EFFORT
            s['direct_at']=t;s['syncmsg']='GPT 直连已更新 '+life.clock(t)
        else:s['syncmsg']=netlink.failure_label(error) if error else '下个时段继续更新'
        s['net_try']=t;s['net_result']=[error,job['weather_error'],t,job['weather_count']]
        store.save(s)
    print('XJ_SYNC','AI_OK' if applied else 'AI_WAIT','WX_OK' if job['weather_count'] else 'WX_WAIT',error,job['weather_error'])
    storage.remove(BODY)
    storage.remove(netlink.MODEL_JOB)
