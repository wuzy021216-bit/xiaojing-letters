"""Exercise chat variety in isolated saves without a serial connection or API call."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'game'))
import life,storage,story,chats,chat_samples

D=20782
T=life.start(D)+8*3600

def check_year():
    seen=[]
    with TemporaryDirectory() as tmp:
        s=life.fresh(T,42)
        st=storage.Store(tmp)
        for i in range(365):
            life.advance(s,life.start(D+i+1)-1)
            assert s['chatN']==i+1 and len(s['chatOut'])==1,(i,s['chatN'],s['run'])
            msg=s['chatOut'][0]
            line=msg['messages'][0][2]
            assert chats.normalized(line) not in seen[-chats.HISTORY:],(i,line)
            assert '#' not in line and 1<=len(line)<=32
            assert len(set(chats.reply_options(msg,False)))==3
            assert len(set(chats.reply_options(msg,True)))==3
            for k in range(3):
                for live in (True,False):
                    copy=deepcopy(msg)
                    assert chats.answer(copy,k,live,msg['t']+1)
                    assert copy['phase']==2 and len(copy['messages'])==2+int(live)
                    assert copy['messages'][-1][2]==(msg['replies'][k][1] if live else msg['late'][k])
            seen.append(chats.normalized(line))
            assert len(s['chatSigs'])==1+9*min(i+1,chats.HISTORY)
            assert len(s['recentChats'])==min(i+1,chats.PREVIEW)
            st.save(s)
            st=storage.Store(tmp)
            s=st.load()
            assert s['recentChats'][-1]==line and chats.repeated(s,line)
            assert st.chat(i+1)['messages'][0][2]==line
        later=life.fresh(s['at']+life.DAY,91,s)
        assert later['chatSigs']==s['chatSigs'] and chats.repeated(later,line)
        print('YEAR',len(seen),'unique',len(set(seen)),'window',chats.HISTORY,'reloaded',s['chatN'])

def check_gpt():
    old="我突然想不起，咱家拌面是先放醋还是先放麻酱？"
    close="我突然想不起，咱家拌面是先放醋还是先放麻酱呀？"
    script={"minute":720,"line":"新杯垫晒干了，有一股橘子味。",
            "replies":[["闻着香吗？","像刚剥开的橘子。"],["什么颜色？","淡黄的。"],["是木头的吗？","是软木做的。"]],
            "late":["我也想闻闻。","记得别晒太久。","桌子这下干爽了。"]}
    s=life.fresh(T,99)
    chats.record(s,old)
    assert chats.repeated(s,old[:-1]+" ！") and chats.repeated(s,close)
    bad=deepcopy(script);bad["replies"][1][0]=bad["replies"][0][0]
    assert chats.script(bad) is None
    bad=deepcopy(script);bad["late"][1]=bad["late"][0]
    assert chats.script(bad) is None
    chats.apply(s,{"chats":{"today":dict(script,line=close),"tomorrow":script}})
    assert set(chats.needed(s))=={"today"}
    ctx=story.compact(s)
    assert ctx["recent_chats"]==[old] and ctx["pending_chats"]==[script['line']]
    chats.apply(s,{"chats":{"today":script}})
    assert set(chats.needed(s))=={"today"}
    new="我的钥匙串上多了一颗小星星。"
    chats.apply(s,{"chats":{"today":dict(script,line=new)}})
    assert not chats.needed(s)
    life.advance(s,T+6*3600)
    assert s["chatOut"][-1]["messages"][0][2]==new
    life.advance(s,T+life.DAY+6*3600)
    assert s["chatOut"][-1]["messages"][0][2]==script["line"]
    s=life.fresh(T,98)
    event={"title":"旧书市集","place":"小书店","start":14,"end":17}
    assert story.apply(s,{"chats":{"today":script,"tomorrow":script,"bonus":script},"outing":event},story.slot(T))
    assert chats.upcoming(s)==[script["line"]]
    # Legacy saves can contain a locked duplicate that predates validation.
    chats.record(s,script['line'])
    life.advance(s,life.start(D+1)-1)
    assert s["chatN"]==2 and len(set(s["recentChats"]))==3
    assert event['title'] in s["recentChats"][-1]
    gift=life.fresh(T,10)
    gift['journal']=[[T,'收到蓝色围巾']]
    assert '蓝色围巾' in chat_samples.choose(gift,T,None,[])[0]
    assert 'G' not in chat_samples.conditions(gift,T-1)
    gift["journal"]=[[T,"收到新相机"]]
    assert '新相机' not in chat_samples.choose(gift,T,None,[])[0]
    templates=[]
    for name in ("展览会","小电影","天台音乐节","露天小摊","天桥画展","书市","讲座"):
        words=chat_samples.choose(gift,T,[D,name,"小书店"],[])
        assert words[0].replace(name,"#") not in templates
        templates.append(words[0].replace(name,"#"))
        chats.record(gift,words[0])
    assert sum("#" in line for line in templates)==6
    print('PASS duplicate scripts, punctuation, rewritten openings, re-sync, pending, bonus, late and parcel')

def check_migration():
    with TemporaryDirectory() as tmp:
        st=storage.Store(tmp)
        s=life.fresh(T,99)
        life.advance(s,life.start(D+9)-1)
        for key in ('chatSigs','recentChats','chatTopics'):s.pop(key,None)
        st.save(s)
        original=[st.chat(i) for i in range(1,10)]
        loaded=st.load()
        assert loaded['recentChats']==[row['messages'][0][2] for row in original]
        assert all(chats.repeated(loaded,line) for line in loaded['recentChats'])
        st.save(loaded)
        assert [st.chat(i) for i in range(1,10)]==original
        print("PASS old save migration, unchanged archive")

if __name__=='__main__':
    check_gpt()
    check_migration()
    check_year()
