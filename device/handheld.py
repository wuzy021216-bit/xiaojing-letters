import time,os,gc,sys,select,machine
from machine import ADC,Pin
import storage,netlink
import wifi_profiles
from screen import Canvas
from speaker import Speaker

def run(wifi_result=None,quiet=False):
    global game,screen
    began=time.ticks_ms()
    Pin(21,Pin.OUT,value=0)
    conf=wifi_profiles.configured()
    if wifi_result is not None:
        if wifi_result[0] and wifi_result[1]!='scan' and not wifi_result[2]:
            netlink.prepare_clock(conf,7000,True)
        netlink.return_to_game(False,wifi_result)
    if netlink.resume_wifi:wifi_result=wifi_profiles.take_view()
    if not netlink.checked_boot:
        netlink.prepare_clock(conf,2600 if netlink.valid_time(netlink.unix()) else 4500)
        if netlink.radio_used:netlink.return_to_game(quiet)
    wifi_profiles.stop_station()
    gc.collect()
    import life,story
    from player import Player
    st,prior=storage.game_store()
    board_time=netlink.unix()
    known=netlink.valid_time(board_time)
    initial=board_time if known else (prior["at"] if prior else 1797811200)
    speaker=Speaker()
    dark=bool(quiet)
    speaker.sleep(dark)
    screen=None if dark else Canvas(speaker.pump)
    progress_visible=False
    def catchup(t,target):
        nonlocal progress_visible
        if dark or screen is None:return
        screen.fill(0xf6f7)
        screen.text(35,128,"正在补记小鲸的生活",0x194b,0xf6f7)
        screen.text(50,164,life.date(life.dayof(t))+" → "+life.date(life.dayof(target)),0x236d,0xf6f7)
        screen.present();progress_visible=True
    def draw(ms,animation=False):
        nonlocal progress_visible
        if progress_visible:screen.hide_until_frame();progress_visible=False
        try:
            if animation:game.animate(screen,ms)
            else:game.draw(screen,ms)
        except MemoryError:
            screen.discard_frame();gc.collect()
            print('XJ_REPAINT',game.page,gc.mem_free())
            try:game.draw(screen,time.ticks_ms())
            except MemoryError:
                screen.discard_frame();gc.collect()
                game.msg('这一页暂时未能显示。按确认返回菜单。','pages')
                game.draw(screen,time.ticks_ms())
    seed=int.from_bytes(os.urandom(3),"big")
    # No elapsed days should accrue between packaging and a first clock fix.
    new_board=prior is None or prior.get("await_first_clock",False)
    if new_board:
        prior=life.fresh(initial,seed)
        if not known:prior["await_first_clock"]=True
    game=Player(st,initial,seed,False,known,prior,catchup)
    def make_wifi():
        from wifi_setup import WifiSetup
        import wifi_worker
        return WifiSetup(game,conf,wifi_worker.queue,None)
    game.wifi_factory=make_wifi
    if not game.s.get('gpt_at') and not conf.get('openai_key'):
        game.s['syncmsg']='GPT 等待 USB 联网'
    power_action=None
    def request_power(action):
        nonlocal power_action
        power_action=action;game.go("power_wait",1 if action=="restart" else 0)
        game.pulse(now(),time.ticks_ms());game.save()
    game.power=request_power
    def now():
        t=netlink.unix()
        return t if netlink.valid_time(t) else game.s["at"]
    def accept_time(t):
        if not netlink.valid_time(t):return False
        if abs(t-netlink.unix())>1 and not netlink.write_clock(t):return False
        if not game.clock_ready and game.page=="clock":game.go("home")
        was_ready=game.clock_ready;game.clock_ready=True
        if not was_ready:
            if game.s.get("await_first_clock"):
                # Recreate only the unpublished clock placeholder. A real
                # player's state is never cleared when the RTC loses power.
                gc.collect()
                st.calendar=[bytearray(),bytearray()]
                game.s=Player(st,t,seed,False,True,None).s
                game.wall_time=game.dialogue_since=t
                game.dialogue_index=(t//10)%3
                game.city_key=None
            import chats
            chats.enable(game.s,t)
        game.pulse(netlink.unix(),time.ticks_ms(),was_ready and not dark)
        game.dirty=True
        return True
    game.set_clock=accept_time
    if game.s.get("await_first_clock"):game.open_clock("home")
    del prior
    gc.collect()
    resumable=("weeks","home","now","pages","contacts","person","archive","letters","mail","attachment","games","shop","good","settings","sound","account","bag","icons","config","chat","chat_choice","chat_notice")
    resume=game.s.pop("resume_ui",None)
    calendar=game.s.pop("resume_week",None)
    if resume:
        selected_good=game.s.pop('resume_good',None)
        detail_page=game.s.pop('resume_detail',0)
        if resume[0] in resumable and not game.s["alerts"]:
            page,index,game.house,game.shop_page,letter,leaf=resume
            if calendar:
                kind,week,num=calendar
                game.open_book(kind)
                if week in game.book.summary:game.book.select(game,week,num)
                if page=="letters":index=game.book.cursor if game.book.items else 0
            if page in ("weeks","letters") and not game.book:
                page="archive";index=0
            if page in ("chat","chat_choice"):
                import chat_ui
                chat_id,part=game.s.pop("resume_chat",[0,0])
                chat_ui.load(game,min(chat_id,game.s.get("chatN",0)))
                if game.chat_entry:
                    game.chat_page=min(part,len(chat_ui.pages(game))-1)
                page="chat";index=0
            if page in ("mail","attachment"):
                game.mail=st.letter(letter)
                if not game.mail:page="archive"
                game.letter_pg=leaf
                if game.mail and game.mail.get("album"):
                    game.album_pg=game.s.pop("resume_album",0)%len(game.mail["album"])
            if page=='good':
                if selected_good in life.MONEY or selected_good in game.s['shelf']:game.good=selected_good
                else:page='shop';index=0
            game.go(page,index);game.detail_pg=detail_page;choices=game.choices()
            if choices:game.i=min(index,len(choices)-1)
        game.save()
    if wifi_result and not game.s["alerts"]:
        game.go("wifi");game.wifi.result(wifi_result)
    game.attach_audio(speaker)
    adc=ADC(Pin(0));adc.atten(ADC.ATTN_11DB)
    work=[False]
    usb_in=sys.stdin.buffer
    usb=select.poll();usb.register(usb_in,select.POLLIN);usbline=bytearray();usb_token=""
    usb_active=0;usb_seq=0; last_touch=time.ticks_ms()
    def trim():
        game.release_views()
        if screen is not None:
            screen.discard_frame()
            screen.tile_cache=[]
        gc.collect()
        game.dirty=True
    # Make the display buffers available during catch-up, including when asleep.
    game.before_hour=trim
    def schedule_sync(manual,clock_only,t):
        if game.page=="attachment" and game.mail and game.mail.get("album"):
            game.s["resume_album"]=game.album_pg
        game.s["resume_ui"]=[game.page,game.i,game.house,game.shop_page,game.mail["id"] if game.mail else 0,getattr(game,"letter_pg",0)]
        if game.page=="chat_notice":game.s["resume_ui"][:2]=list(game.chat_back)
        elif game.page in ("chat","chat_choice"):
            game.s["resume_chat"]=[game.chat_entry["id"],game.chat_page]
        if game.book:
            b=game.book
            row=game.i if game.page=="letters" else b.cursor
            game.s["resume_week"]=[b.kind,b.week,b.items[row] if row<len(b.items) else 0]
        game.s['resume_detail']=game.detail_pg
        req="clock" if clock_only else "manual" if manual else "idle"
        game.s["sync_requested"]=req
        if not clock_only:game.s["net_try"]=t;game.s["syncmsg"]="正在联网更新"
        game.save()
        work[0]=req
    def wake(ms):
        global screen
        nonlocal dark,last_touch
        if screen is None:
            gc.collect()
            screen=Canvas(speaker.pump)
        game.pulse(now(),ms,False)
        dark=False;last_touch=ms
        speaker.sleep(False);game.notify_mail();game.dirty=True
    def sync(manual=False,clock_only=False):
        if manual:gc.collect()
        t=now();stamp=story.slot(t)
        if work[0]:return
        if not game.clock_ready and not clock_only:
            if manual:game.s["syncmsg"]="请连接 Wi-Fi 校时，或在设置中选择校准时间。"
            return
        if not clock_only and (game.s["gone"] or game.s["at"]>t+2):return
        if not conf.get("ssid"):
            game.s["syncmsg"]="待配置 Wi-Fi";return
        if not clock_only and game.s["slot"]==stamp:
            if manual:game.s["syncmsg"]="本时段已更新"
            return
        if not manual:
            if not dark or game.page not in resumable or game.page=="good":return
            last_try=game.s.get("net_try",0)
            if not clock_only and story.slot(last_try)==stamp and 0<=t-last_try<3600:return
        if not manual and not clock_only and not conf.get('openai_key') and game.s.get('wx_slot')==stamp:return
        if not clock_only and usb_active>=t:
            if manual:game.s["syncmsg"]="GPT 正在通过 USB 更新"
            return
        try:
            trim()
            schedule_sync(manual,clock_only,t)
        except (MemoryError,OSError):
            gc.collect()
            for k in ('resume_ui','resume_chat','resume_detail','resume_week','sync_requested'):game.s.pop(k,None)
            game.s["net_try"]=t
            game.s["syncmsg"]="空间不足，稍后重试"
            game.dirty=True
    game.sync=sync
    previous=0;stable=0;change=time.ticks_ms();last_pulse=0
    ignore_wake_key=netlink.skipped_by_key or machine.reset_cause()==machine.DEEPSLEEP_RESET
    if not dark:draw(time.ticks_ms())
    first_frame=time.ticks_diff(time.ticks_ms(),began) if not dark else -1
    last_loop=time.ticks_ms();max_gap=0;last_clock_try=last_loop
    # Arm only after startup, migration, and any network job have completed.
    # The game loop has no synchronous network I/O. A stall restarts from
    # the last committed save, without resetting the clock or player data.
    watchdog=None
    if sys.implementation.name=="micropython":
        try:watchdog=machine.WDT(timeout=60000)
        except (AttributeError,OSError,ValueError,RuntimeError):pass
    gc.collect()
    last_gc=last_loop
    print("XJ_READY",game.s["run"],game.s["mailN"],gc.mem_free())
    while True:
        if watchdog:watchdog.feed()
        ms=time.ticks_ms()
        max_gap=max(max_gap,time.ticks_diff(ms,last_loop));last_loop=ms
        mv=adc.read_uv()//1000
        raw=1 if mv<150 else 2 if mv<447 else 3 if mv<1900 else 0
        if ignore_wake_key:
            if raw==0:ignore_wake_key=False
            raw=0
        if raw!=previous:previous=raw;change=ms
        if raw!=stable and time.ticks_diff(ms,change)>=30:
            stable=raw
            if raw:
                last_touch=ms
                if dark:
                    wake(ms)
                else:
                    if raw==3 and game.page not in ("run","sort"):gc.collect()
                    if game.s.get("await_first_clock") and game.page!="clock":
                        game.open_clock("home")
                    else:
                        game.key(("","up","down","ok")[raw],ms)
        for _ in range(200):
            if not usb.poll(0):break
            c=usb_in.read(1)
            if not c:break
            if c[0]!=10:
                if len(usbline)<400 and c[0]<128:usbline.append(c[0])
                continue
            line=usbline.decode().strip();usbline=bytearray()
            if line=="XJSTATUS":
                print("XJ_STATUS",game.page,game.s["run"],game.s["wallet"],game.s["cash"],game.s["mailN"],game.s["unread"],game.s.get("direct_at",0),game.s["syncmsg"])
            elif line=="XJBUILD":
                try:
                    with open("/game-version") as version:release=version.read().strip()
                except OSError:release="USB"
                print("XJ_BUILD",release,game.s.get("chatN",0),len(game.s.get("chatPlans",())))
            elif line=="XJCLOCK":
                print("XJ_CLOCK",netlink.unix(),game.wall_time,life.clock(game.wall_time),life.place(game.s,game.wall_time) if game.clock_ready else "pending",game.page)
            elif line=="XJHEALTH":
                gc.collect()
                print("XJ_HEALTH",int(bool(watchdog)),machine.reset_cause(),gc.mem_free(),int(dark),game.page)
            elif line=="XJPERF":
                print("XJ_PERF",first_frame,max_gap,gc.mem_free(),netlink.last_clock_sync,game.page)
                max_gap=0
            elif line=="XJAI":
                print("XJ_AI","OpenAI",story.MODEL,story.REASONING_EFFORT,story.COMPLETION_LIMIT,
                      "WiFi" if conf.get("openai_key") else "USB",game.s.get("gpt_model","-"),game.s.get("gpt_effort","-"))
            elif line=="XJGINFO":
                stat=os.statvfs('/')
                print("XJG_INFO",game.s['slot'],game.s.get('gpt_at',0),game.s.get("shelfday",-1),game.s.get('chatUnread',0),game.s.get("contactN",0),len(game.s.get('forecast',())),stat[0]*stat[3],game.s.get("gpt_via","-"))
            elif line.startswith("XJHELLO "):print("XJ_IDLE","GPT_ONLY")
            elif line.startswith("XJGHELLO ") or line.startswith("XJTIME "):
                if line.startswith("XJGHELLO ") and line.split()[2:]!=[story.MODEL,story.REASONING_EFFORT]:
                    print("XJG_FAILED","client");continue
                if work[0] or game.page in ('run','sort','wifi','power_wait'):print("XJ_WAIT");continue
                try:
                    valid=accept_time(int(line.split()[1]))
                except (ValueError,IndexError,OverflowError):valid=False
                if not valid:print("XJ_BAD_TIME");continue
                if line.startswith("XJTIME "):print("XJ_TIME",netlink.unix());continue
                if game.s["slot"]==story.slot(now()) or game.s["gone"] or game.s["at"]>now()+2:print("XJ_IDLE",game.s["slot"])
                else:
                    try:
                        trim()
                        import gpt_bridge
                        usb_active=now()+440;usb_run=game.s["run"];usb_slot=story.slot(now());usb_seq=0
                        usb_token=str(usb_run)+"-"+str(usb_slot)+"-"+str(ms)
                        gpt_bridge.send_context(game,st,usb_token)
                    except (MemoryError,OSError,ValueError) as exc:
                        usb_token="";usb_active=0;gc.collect();print("XJG_FAILED",type(exc).__name__)
            elif line=="XJGCANCEL":
                usb_token="";usb_active=0;usb_seq=0;print("XJG_CANCELLED")
            elif line.startswith("XJGPART ") or line.startswith("XJGEND "):
                try:
                    if not usb_token or usb_active<now() or game.s["run"]!=usb_run or story.slot(now())!=usb_slot or game.s["gone"] or game.s["slot"]==usb_slot:
                        raise ValueError('stale')
                    if line.startswith("XJGPART "):
                        usb_seq=gpt_bridge.receive(line,usb_seq)
                        print("XJG_ACK",usb_seq)
                    else:
                        trim()
                        gpt_bridge.seal(line,usb_seq)
                        game.s["gpt_usb"]=[usb_token,usb_run,usb_slot]
                        game.save()
                        print("XJG_QUEUED",usb_slot)
                        machine.reset()
                except Exception as exc:
                    game.s.pop("gpt_usb",None)
                    usb_token="";usb_active=0;gc.collect();print("XJG_FAILED",type(exc).__name__)
        if game.page=="wifi":game.wifi.poll(ms)
        if power_action and game.page!="power_wait":power_action=None
        if power_action and not raw and not stable:
            action=power_action;power_action=None
            game.pulse(now(),ms)
            if game.page=="power_wait":
                import standby
                try:
                    if standby.enter(action,screen,speaker) is False:
                        adc=ADC(Pin(0));adc.atten(ADC.ATTN_11DB)
                        power_action=action
                except (ValueError,OSError,RuntimeError,MemoryError) as exc:
                    sys.print_exception(exc)
                    adc=ADC(Pin(0));adc.atten(ADC.ATTN_11DB)
                    screen.lcd.wake();screen.hide_until_frame()
                    speaker.sleep(False)
                    if action=="restart":game.msg("重启失败，存档已保存。","power")
                    else:game.msg("待机启动失败，存档已保存。","pages")
        if time.ticks_diff(ms,last_pulse)>180 or game.page=="run":
            last_pulse=ms;t=now();game.pulse(t,ms,not dark)
            idle_ms=time.ticks_diff(ms,last_touch)
            if not dark and not raw and idle_ms>=60000 and game.page not in ("run","sort","alert"):
                shelf_due=(game.page=="shop" and not game.shop_page and game.clock_ready and conf.get("ssid")
                           and game.s["shelfday"]!=life.dayof(t) and game.s["slot"]!=story.slot(t)
                           and t>usb_active and t-game.s.get("net_try",0)>=3600)
                if idle_ms>150000 or shelf_due:
                    dark=True;screen.hide_until_frame();speaker.sleep(True)
            if dark and game.clock_ready and t>usb_active and game.s["slot"]!=story.slot(t):
                if conf.get("openai_key") or game.s.get("wx_slot")!=story.slot(t):sync()
            if dark and t>usb_active and conf.get('ssid') and time.ticks_diff(ms,last_clock_try)>=300000 and netlink.clock_due(netlink.unix()):
                last_clock_try=ms;sync(clock_only=True)
        if game.page=="alert" and dark:
            wake(ms);game.cue("alert")
        speaker.pump()
        if not dark:
            if game.dirty:draw(ms)
            elif game.page=="home":draw(ms,True)
        if game.page=="wifi" and game.wifi.restart_pending:
            game.save()
            machine.reset()
        if work[0]:
            speaker.sleep(True)
            if work[0]=="manual":
                screen.fill(0xff55)
                screen.text(48,136,"正在联网更新",0x194b,0xff55)
                screen.text(25,166,"正在更新天气和生活",0x31ce,0xff55)
                screen.present()
            machine.reset()
        if time.ticks_diff(ms,last_gc)>500 and not raw and game.page!="run":
            last_gc=ms
            if sys.implementation.name=="micropython" and gc.mem_free()<8000:gc.collect()
        time.sleep_ms(4 if game.page=="run" else 15)
