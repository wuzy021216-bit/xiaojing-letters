"""Reproduce a cold boot at lunchtime with a 03:51 save and no hotspot."""
import sys,struct
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"game"),str(ROOT/"device")]
import life, storage, story, usb_update
from player import Player
with patch.dict(sys.modules,{"network":Mock(),"tls":Mock()}):
    import netlink, scheduled

# Wednesday in Beijing. The board stores UTC, including at local midnight.
DAY=20782
DAWN=life.start(DAY)+3*3600+51*60
NOON=life.start(DAY)+12*3600+19*60

def check_manual_and_settlement():
    with TemporaryDirectory() as folder:
        store=storage.Store(folder); p=Player(store,DAWN,37)
        p.clock_ready=False
        def set_time(t):
            p.clock_ready=True
            p.pulse(t,0)
            return True
        p.set_clock=set_time
        panel=Mock()
        p.draw(panel,0)
        labels=[call.args[2] for call in panel.text.call_args_list]
        assert "待校时" in labels and "上次记录" in labels
        assert not any(call.args[0]=="sleep" for call in panel.image.call_args_list)
        p.key("ok",0)
        assert p.page=="clock" and p.clock_value==DAWN
        p.key("down",0);p.key("ok",0)
        for _ in range(9):p.key("up",0)
        p.key("ok",0);p.key("down",0);p.key("ok",0)
        for _ in range(28):p.key("up",0)
        p.key("ok",0);p.key("down",0);p.key("ok",0)
        assert p.page=="home" and p.wall_time==NOON
        assert p.activity()=="在桌边看手机" and p.s["cash"]==4962
        assert p.s["wallet"]==200 and p.s["mailN"]==1
        # A small backward correction changes the screen without replaying noon.
        p.pulse(DAWN,1)
        # Tuesday was a rest day. At 03:51 Wednesday she is asleep at home.
        assert p.activity()=="正在家里睡觉" and p.s["at"]==NOON
        p.wall_time=DAWN+life.DAY
        assert p.activity()=="夜班后正在睡觉"
        p.pulse(NOON+60,2)
        p.save(); p=Player(store,NOON+60,37)
        assert p.s["cash"]==4962 and p.activity()=="在桌边看手机"
        p.open_clock("settings");p.key("ok",0);p.key("up",0)
        assert life.date(life.dayof(p.clock_value))==life.date(DAY+1)
        p.key("ok",0);p.key("up",0);p.key("ok",0)
        assert p.page=="settings" and p.wall_time==NOON+60
        assert life.clock(life.start(DAY+1))=="00:00"

def check_hotspot_recovery():
    ticks=SimpleNamespace(ticks_ms=lambda:0,ticks_add=lambda a,b:a+b,ticks_diff=lambda a,b:a-b)
    wifi=Mock(); wifi.isconnected.return_value=False
    udp=Mock();udp.recvfrom.side_effect=BlockingIOError
    def answer(token,host,t):
        packet=bytearray(48);packet[0]=0x24;packet[1]=2;packet[24:32]=token
        struct.pack_into('>I',packet,40,(t+2208988800)&0xffffffff)
        return bytes(packet),(host,123)
    with patch.object(netlink,"time",ticks),patch.object(netlink,'unix',return_value=NOON),patch.object(netlink,"start_wifi",return_value=wifi) as join,patch.object(netlink.socket,'socket',return_value=udp),patch.object(netlink.socket,'getaddrinfo',side_effect=AssertionError('blocking DNS in the UI')),patch.object(netlink,'write_clock',return_value=True) as write:
        recovery=netlink.ClockRecovery({"ssid":"test"})
        assert not recovery.poll(0) and not recovery.poll(44000)
        assert join.call_count==1 and not udp.sendto.called
        assert not recovery.poll(45000) and join.call_count==2
        wifi.isconnected.return_value=True
        for ms in range(46000,48200,100):assert not recovery.poll(ms)
        assert udp.sendto.call_count==2 and udp.close.call_count==1
        udp.setblocking.assert_called_with(False);udp.settimeout.assert_not_called()
        _,addr=udp.sendto.call_args.args
        udp.recvfrom.side_effect=[answer(b'0'*8,addr[0],NOON),answer(recovery.token,'192.0.2.2',NOON),answer(recovery.token,addr[0],NOON)]
        assert not recovery.poll(48200) and not recovery.poll(48300) and not write.called
        assert recovery.poll(48400);write.assert_called_once_with(NOON)
        assert not recovery.poll(91400) and udp.sendto.call_count==2
        assert not recovery.poll(48400+12*3600*1000) and udp.sendto.call_count==3
        wifi.isconnected.return_value=False
        assert not recovery.poll(49400+12*3600*1000) and recovery.udp is None
        wifi.isconnected.return_value=True
        assert not recovery.poll(50400+12*3600*1000) and udp.sendto.call_count==4
        assert netlink.ntp_time(answer(recovery.token,addr[0],2190000000)[0])==2190000000

def check_boot_reads():
    import json
    with TemporaryDirectory() as folder:
        store=storage.Store(folder);p=Player(store,NOON,37);p.save()
        with patch.object(netlink,'take_ui_boot',return_value=None),patch.object(storage,'Store',return_value=storage.Store(folder)),patch.object(netlink,'unix',return_value=NOON),patch.object(storage,'read',wraps=storage.read) as reads:
            assert not scheduled.refresh()
            same,s=storage.game_store();Player(same,NOON,37,loaded=s)
            slots=[c.args[0] for c in reads.call_args_list if c.args[0].rsplit('/',1)[-1] in ('save0','save1')]
            assert len(slots)==1 and storage.boot_snapshot is None,slots
        corrupt=Path(folder)/('save'+str(same.version%2));corrupt.write_text('[999, {', encoding='utf-8')
        restored=storage.Store(folder);assert restored.load()['v']==1 and restored.version==same.version-1
        # Preserve older files with an unusual, but valid, JSON prefix.
        corrupt.write_text(' '*60+json.dumps([2000,s]),encoding='utf-8')
        assert restored.load()['v']==1 and restored.version==2000

def check_clock_worker():
    conf={'ssid':b'XJTEST'}
    key=Mock();watch=Mock()
    for mode in ('success','unavailable','skip','current'):
        tick=[0]
        def advance(delay):tick[0]+=delay
        fake=SimpleNamespace(ticks_ms=lambda:tick[0],ticks_diff=lambda a,b:a-b,sleep_ms=advance)
        key.read_uv.return_value=0 if mode=='skip' else 3300000
        watch.reset_mock();watch.poll.side_effect=lambda t:mode=='success' and t>=70
        with patch.object(netlink,'time',fake),patch.object(netlink,'unix',return_value=NOON),patch.object(storage,'read',return_value=NOON if mode=='current' else 0),patch.object(storage,'write') as write,patch.object(netlink,'network_key',return_value=key),patch.object(netlink,'ClockRecovery',return_value=watch) as factory,patch.object(netlink.wifi_profiles,'stop_station') as release,patch.object(netlink,'skipped_by_key',False):
            assert netlink.prepare_clock(conf,140)==(mode=='skip')
            if mode=='current':
                factory.assert_not_called();continue
            factory.assert_called_once_with(conf);release.assert_called_once()
            assert tick[0]=={'success':70,'skip':0,'unavailable':140}[mode]
            if mode=='success':write.assert_called_once_with('/net-clock',NOON)
            else:write.assert_not_called()

def check_story_slots():
    import json,model_job
    s=life.fresh(DAWN,37); s["slot"]=story.slot(NOON);s["direct_at"]=0
    store=Mock();store.load.return_value=s;store.recall.return_value=[]
    with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'model_job':model_job,'scheduled':scheduled}),patch.object(model_job,'netlink',netlink),patch.object(model_job,'wifi_profiles',netlink.wifi_profiles),patch.object(model_job,'BODY',str(Path(tmp)/'body')),patch.object(netlink,'MODEL_JOB',str(Path(tmp)/'job')),patch.object(netlink,'take_ui_boot',return_value=None),patch.object(storage,"Store",return_value=store),patch.object(netlink.wifi_profiles,'configured',return_value={'ssid':'test','openai_key':'sample'}),patch.object(netlink,'prepare_clock',return_value=False) as clock,patch.object(netlink,'clock_due',return_value=False),patch.object(netlink,"join") as join,patch.object(netlink,'fetch_weather',return_value=(None,'')),patch.object(netlink,"request") as fetch:
        with patch.object(netlink,"unix",return_value=946684800):scheduled.refresh()
        assert store.load.called and clock.called and not join.called and not fetch.called
        with patch.object(netlink,"unix",return_value=NOON):
            s["sync_requested"]=True
            scheduled.refresh()
            assert not join.called and not fetch.called
            s["slot"]=story.slot(DAWN);s["direct_at"]=DAWN
            fetch.return_value={'choices':[{'message':{'content':json.dumps({'bubble':'阳光照进来。'})}}]}
            s["sync_requested"]=True
            scheduled.refresh();scheduled.refresh()
            assert fetch.call_count==1 and s["slot"]==story.slot(NOON) and s["cash"]==4962
            assert not Path(netlink.MODEL_JOB).exists() and not Path(model_job.BODY).exists()
            job={'phase':'sending','stamp':s['slot']-1,'run':s['run'],'quiet':False,'weather_error':'','weather_count':0}
            storage.write(netlink.MODEL_JOB,job)
            scheduled.refresh()
            assert fetch.call_count==1 and not Path(netlink.MODEL_JOB).exists()

def check_network_restart():
    from tempfile import TemporaryDirectory
    hardware=Mock();marker=[b'foreign']
    def memory(*value):
        if value:marker[0]=value[0]
        return marker[0]
    hardware.RTC.return_value.memory.side_effect=memory
    with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'machine':hardware}),patch.object(netlink.wifi_profiles,'LAST_VIEW',str(Path(tmp)/'result')),patch.object(netlink,'skipped_by_key',True):
        assert netlink.take_ui_boot() is None and marker[0]==b'foreign'
        for quiet,result in ((True,None),(False,(b'old-wifi',3,'')),(False,(b'','scan',[(b'\xffname',b'123456',4,-48,3,0)]))):
            netlink.return_to_game(quiet,result)
            assert netlink.take_ui_boot()==quiet and netlink.skipped_by_key
            assert netlink.resume_wifi==(result is not None)
            if result:
                view=netlink.wifi_profiles.take_view()
                assert view[:2]==result[:2]
                if result[1]=='scan':assert view[2][0][:2]==result[2][0][:2] and view[2][0][3:]==result[2][0][3:]
                else:assert view==result
            assert netlink.take_ui_boot() is None

def check_usb_without_key():
    for only in (False,True):
        port=Mock();port.readline.return_value=("XJ_TIME %d\n"%NOON).encode()
        with patch.object(usb_update.settings_pc,"load_settings",return_value={}) as settings,patch.object(usb_update,"connect",return_value=port),patch.object(usb_update.time,"time",return_value=NOON),patch.object(usb_update.requests,"post") as model:
            if only:
                assert usb_update.update(2,True).endswith("12:19")
                port.write.assert_called_once_with(("XJTIME %d\n"%NOON).encode())
            else:
                assert usb_update.update(2,False)=="NO_KEY" and not port.write.called
            assert settings.call_count==int(not only) and not model.called

if __name__=="__main__":
    check_manual_and_settlement();check_hotspot_recovery();check_clock_worker();check_boot_reads();check_story_slots();check_usb_without_key();check_network_restart()
    print("PASS cold boot, both clock directions, noon settlement, hotspot retries, completed slots and offline USB")
