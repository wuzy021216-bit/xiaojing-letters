"""Run the two daily HTTPS updates before loading the display and its assets."""
import gc,time
import storage,netlink,wifi_profiles

def catch_up(store,s,t):
    import chats,life
    chats.enable(s,t)
    while s['at']<t:
        stop=min(t,life.start(life.dayof(s['at'])+1))
        life.advance(s,stop)
        store.save(s)

def refresh():
    resumed=netlink.take_ui_boot()
    job=storage.read(netlink.MODEL_JOB)
    if isinstance(job,dict) and 'phase' in job:
        import model_job
        model_job.receive(job)
    else:job=None
    store=storage.Store('/save');s=store.load()
    storage.boot_snapshot=(store,s)
    if s and s.get("gpt_usb"):
        import gpt_bridge
        gpt_bridge.commit(store,s,netlink.unix())
        return False
    if job:
        model_job.finish(job,store,s,netlink.unix())
        return bool(resumed and job['quiet'])
    if resumed is not None:return resumed
    requested=s.pop('sync_requested',False) if s else False
    if requested:store.save(s)
    if requested in ('idle','clock'):
        from machine import Pin
        Pin(21,Pin.OUT,value=0)
    if not requested or requested=='clock' or not netlink.valid_time(netlink.unix()):
        limit=8000 if requested=='clock' else 2600 if netlink.valid_time(netlink.unix()) else 4500
        pressed=netlink.prepare_clock(wifi_profiles.configured(),limit)
        if requested=='clock':
            if netlink.radio_used:netlink.return_to_game(not pressed)
            return not pressed
    else:
        netlink.checked_boot=True
        netlink.load_clock_stamp()
    if not requested:
        if netlink.radio_used:netlink.return_to_game()
        return False
    t=netlink.unix()
    if not netlink.valid_time(t):
        quiet=requested=='idle' and not netlink.skipped_by_key
        if netlink.radio_used:netlink.return_to_game(quiet)
        return quiet
    quiet=requested=='idle'
    try:
        if requested=='idle':netlink.idle_key=netlink.network_key()
        update(store,s,t)
    except netlink.WakeForInput:
        s['syncmsg']='联网待重试';store.save(s)
        quiet=False
    except Exception as exc:
        import sys
        sys.print_exception(exc)
    finally:
        netlink.idle_key=None
        wifi_profiles.stop_station()
    if netlink.radio_used:netlink.return_to_game(quiet)
    return quiet

def update(store,s,t):
    import life,story
    conf=wifi_profiles.configured()
    if not conf.get('ssid'):return
    story.restore_state(s,store)
    if s['slot']==story.slot(t) or s['gone']>t or s['at']>t+2:return
    s['net_try']=t;store.save(s)
    forecast=None;error='';werr=''
    try:
        netlink.join(conf)
        if netlink.clock_due(t) and netlink.set_clock():netlink.record_clock()
        t=netlink.unix();catch_up(store,s,t)
        if s['gone'] or s['at']>t+2:return
        stamp=story.slot(t)
        if s['slot']==stamp:return
        # USB-only GPT: weather fetches do not need the story, inbox or memories.
        context={}
        if conf.get("openai_key"):
            context=story.compact(s);context['old_memories']=store.recall(s)
        gc.collect()
        forecast,werr=netlink.fetch_weather(context)
        t=netlink.unix()
        if forecast:
            import chats
            s['forecast']=forecast;chats.track_activity(s,t)
        if conf.get('openai_key') and story.slot(t)==stamp:
            import model_job
            store.save(s)
            model_job.queue(s,context,stamp,t,netlink.idle_key is not None,len(forecast or []),werr)
            return
        if not conf.get('openai_key'):
            if forecast:s['wx_slot']=stamp
            s['syncmsg']='天气已更新，GPT 等待 USB' if forecast else '天气待重试，GPT 等待 USB'
            s['net_try']=t;s['net_result']=['USB',werr,t,len(forecast or [])]
            store.save(s)
            print('XJ_SYNC','GPT_USB','WX_OK' if forecast else 'WX_WAIT')
            return
    except Exception as exc:error=netlink.fault(exc)
    if error:s['syncmsg']=netlink.failure_label(error)
    if not error:s['syncmsg']='下个时段继续更新'
    s['net_try']=t;s['net_result']=[error,werr,t,len(forecast or [])];store.save(s)
    print('XJ_SYNC','AI_WAIT','WX_OK' if forecast else 'WX_WAIT',error,werr)
