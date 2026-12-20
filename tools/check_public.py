"""Offline release checks. Use only disposable saves, fake ports and local artwork."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'game')]
import desktop, minigames, ambient, lettering, life, storage, settings_pc
import build_chats, usb_update


def test_port():
    def fake(device,vid=0x303a,sn='test-module'):
        return SimpleNamespace(device=device,vid=vid,serial_number=sn)
    choose=usb_update.select_board
    a,b,other=fake('COM4'),fake('COM9',sn='other-board'),fake('COM8',vid=0x1234)
    assert choose([a,other])[0]=='COM4'
    assert choose([a,other,b],'com9')==choose([b])
    assert choose([a])[1]!=choose([b])[1]
    assert choose([a])[1]==choose([fake('COM3')])[1]
    for ports,error in (([a,b],'MULTIPLE'),([fake('COM3',sn=None)],'NO_SERIAL')):
        try: choose(ports)
        except usb_update.SelectionError as exc: assert str(exc)==error
        else: raise AssertionError(error)
    try: choose([other],'COM8')
    except OSError: pass
    else: raise AssertionError('A non-Espressif board was accepted.')
    sp=Mock()
    port=sp.Serial.return_value
    with patch.object(usb_update,'serial',sp),patch.object(usb_update,'list_ports',SimpleNamespace(comports=lambda:[a])),patch.dict(usb_update.os.environ,{'XJ_PORT':''}):
        with patch.object(usb_update,'read',return_value=''):
            assert usb_update.update(clock_only=True)=='NO_ACK'
            port.write.assert_called_once_with(b'XJGINFO\n')
            port.close.assert_called_once()
        with patch.object(usb_update,'read',return_value='XJG_INFO -1 0 1 0 0 0 USB'):
            assert usb_update.connect().identity==choose([a])[1]
        with patch.object(usb_update,'connect',return_value=SimpleNamespace()),patch.object(usb_update.time,'sleep'):
            class Wrong:
                identity=choose([b])[1]
                def __enter__(self):return self
                def __exit__(self,*args):pass
            usb_update.connect.return_value=Wrong()
            assert usb_update.verify(10,choose([a])[1])=='WRONG_BOARD'


def test_motion():
    v=desktop.Canvas()
    n=0
    for key in ('desk','desk_night','sleep','sleep_day','lane','lane_night','bar','bar_day'):
        v.scenery(key,39,ambient.crop_top(key),172,-1)
        base=v.frame.tobytes()
        v.animate(key,0)
        for index in range(v.clip.count):
            v.animate(key,index)
            for x,y,w,h,*_ in v.parts:
                assert x+w<=240 and y+h<=172
            n+=1
        v.animate(key,-1)
        assert v.frame.tobytes()==base
    v.clip.close()
    for level in range(1,9):
        for obstacle in (0,1):
            test=minigames.new(level,0,0,obstacle)
            minigames.step(test,3000)
            assert test['hit']
            safe=minigames.new(level,0,0,obstacle)
            minigames.step(safe,216000//minigames.speed(level)-450)
            safe.update(action=obstacle,action_at=safe['time'])
            minigames.step(safe,3000)
            assert safe['cleared'] and not safe['hit']
    print('PASS',n,'animation frames, 8 levels with both obstacles')


def test_content():
    assets=ROOT/'art'/'packed'
    lines=(ROOT/'content'/'chats.tsv').read_text('utf-8').splitlines()
    assert build_chats.build(lines)==(assets/'chats.bin').read_bytes()
    for name,count in zip(lettering.FONT_FILES,(lettering.HAN_END-lettering.HAN_START,len(lettering.SYMBOLS))):
        assert (assets/name).stat().st_size == count*lettering.GLYPH_BYTES
    for name in (ROOT/'sounds').glob('*.wav'):
        with wave.open(str(name),'rb') as audio:
            assert audio.getnframes()>0
    with TemporaryDirectory() as temp, patch.object(settings_pc,'CONFIG',Path(temp)/'unset'), patch.dict(usb_update.os.environ,{'OPENAI_API_KEY':'sk-'+'x'*42}), patch.object(desktop.requests,'get',side_effect=AssertionError), patch.object(desktop.requests,'post',side_effect=AssertionError):
        assert settings_pc.load_settings()=={}
        t=life.start(20800)+13*3600
        p=desktop.Player(storage.Store(temp),t,777,True)
        p.offline=True
        v=desktop.Canvas()
        for i,page in enumerate(('home','pages','games','archive','settings','shop','account')):
            p.go(page)
            p.draw(v,i*100)
            assert v.frame.size==(240,320)
        p.save()
        assert storage.Store(temp).load()['run']==p.s['run']
    print('PASS',len(lines),'chat cards, fonts, sound data, 7 screens and fresh save')


if __name__=='__main__':
    test_port()
    test_motion()
    test_content()
    print('PASS port selection, protocol check, reconnect identity, isolated credentials')
