"""Reopen a pre-update archive and exercise the next letter and shop refresh."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'game'))
import letter_notes,life,storage,story
from player import Player

def check(folder):
    store=storage.Store(folder)
    today=life.start(20787)+12*3600
    state=life.fresh(today,28)
    sample=life.SAMPLES[2]
    for day in (20785,20786):
        mail=life.send_letter(state,day,sample[0],sample[1],list(sample[2:4]),sample[4])
        mail.update(read=True,reply=0)
    state['unread']=1
    state.pop('recentLetters')
    state['shelf']=[];old_shelf_day=state['shelfday']
    state['pending']=[['badge',20788,0,12]]
    life.add_item(state,'phone',0,True)
    store.save(state)
    before=store.letter(2);later=store.letter(3)
    p=Player(store,today,99);s=p.s
    fixed=store.letter(3)
    assert store.letter(2)==before and fixed['body']!=before['body']
    assert all(fixed[k]==later[k] for k in ('id','d','run','read','reply','choices','event'))
    assert fixed['print']!=later['print'] and fixed['print']['focus'] in fixed['body']
    assert s['mailN']==3 and s['unread']==1 and s['shelfday']==old_shelf_day
    assert len(s['shelf'])==4 and not {'phone','badge'}.intersection(s['shelf'])
    s['wallet']=5000;s['shelf']=['cup']
    assert life.ship(s,'cup').startswith('已寄出') and len(s['shelf'])==4 and 'cup' not in s['shelf']
    slot=story.slot(today)
    obj={'shelf':['album','cards','tea','scarf'],'letter':{'title':'另一个标题','body':before['body'].replace('，','。'),'replies':['好呀。','知道了。']}}
    assert story.apply(s,obj,slot) and not s['draft']
    assert s['shelf']==obj['shelf'] and s['shelfday']==life.dayof(today)
    assert [fixed['title'],fixed['body'][:26]] in story.compact(s)['recent_letters']
    s['draft']=[sample[0],sample[1],list(sample[2:4]),sample[4]]
    life.advance(s,life.start(20788));p.save()
    assert store.letter(4)['body'] not in (before['body'],fixed['body'])
    p=Player(store,s['at'],43)
    assert store.letter(3)==fixed and p.s['recentLetters']==s['recentLetters']
    for day in range(20788,20848):
        draft=letter_notes.local_draft(s,day)
        if draft:
            assert not letter_notes.used(s,draft[1])
            life.send_letter(s,day,*draft);s['outbox'].clear()
        assert len(s['recentLetters'])<=letter_notes.LIMIT

if __name__=='__main__':
    with TemporaryDirectory() as folder:check(folder)
    print('PASS legacy letters and replies, keepsakes, repeated AI and local drafts, offline stock, daily AI shelf and sixty days of local selection')
