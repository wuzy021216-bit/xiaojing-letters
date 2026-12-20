"""Start the actual device loop with a simulated RTC and neutral hardware."""
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'device'),str(ROOT/'game')]
from desktop import Canvas
import storage,life


class FirstFrame(Exception):
    pass


def run():
    with TemporaryDirectory() as tmp:
        now=[0]
        def set_time(t):
            now[0]=t
            return True
        board=Mock()
        board.ADC.return_value.read_uv.side_effect=FirstFrame()
        rtc=SimpleNamespace(checked_boot=True,resume_wifi=False,skipped_by_key=False,
            unix=lambda:now[0],valid_time=lambda x:x>=1760000000,write_clock=set_time)
        deps=dict(machine=board,netlink=rtc,screen=SimpleNamespace(Canvas=lambda callback:Canvas()),
                  speaker=Mock(),wifi_profiles=Mock(),select=Mock())
        deps['wifi_profiles'].configured.return_value={}
        with patch.dict(sys.modules,deps):
            import handheld as h
            h.time=SimpleNamespace(ticks_ms=lambda:12,ticks_diff=lambda a,b:a-b)
            h.gc=Mock()
            h.gc.mem_free.return_value=30000
            h.sys=SimpleNamespace(implementation=sys.implementation,stdin=Mock())
            def boot():
                store=storage.Store(tmp)
                with patch.object(storage,'game_store',return_value=(store,store.load())):
                    try:h.run()
                    except FirstFrame:return h.game
                raise AssertionError('Did not enter the game loop')
            assert boot().page=='clock'
            game=boot()
            assert game.s['await_first_clock']
            t=life.start(21333)+39200
            game.clock_value=t;game.i=3;game.key('ok',17)
            assert game.clock_ready and game.page=='home'
            assert game.s['at']==t and game.s['mailN']==1 and not game.s.get('await_first_clock')
            assert game.store.letter(1)['d']==life.dayof(t)-1
            game.s['wallet']=713
            game.save()
            now[0]=0
            game=boot()
            assert not game.clock_ready and not game.s.get('await_first_clock')
            assert game.set_clock(t+63) and game.s['wallet']==713
            game.save()
            assert boot().s['wallet']==713
            print('PASS first calibration, cold restart, recovery without losing progress')


if __name__=='__main__':run()
