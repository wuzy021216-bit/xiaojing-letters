"""Isolated checks of the OpenAI-only route, including art delivery across midnight."""
import sys, json, tempfile, time
from pathlib import Path
from unittest.mock import patch,Mock
r=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(r),str(r/"game")]
import story,life,storage,postcards,openai_pc,album_ui
def run():
    body=story.story_request({'city':'北京'})
    prompt=body['messages'][0]['content']
    assert all(term in prompt for term in ('art','shapes','letter','chats','friend','shelf','bubble','outing'))
    with patch.object(openai_pc.requests,'post') as network:
        for url,params in [
            ('https://example.org/v1/chat/completions',body),
            ('https://api.openai.com.example.org/v1/chat/completions',body),
            (story.MODEL_URL,dict(body,model='another-model')),
            (story.MODEL_URL,dict(body,reasoning_effort='low')),
            (story.MODEL_URL,dict(body,store=True))]:
            try:openai_pc.submit(url,params,'dummy')
            except ValueError:pass
            else:raise AssertionError('bad endpoint or parameters accepted')
        assert not network.called
    for model in ('unrelated-model',None,'gpt-6.3-astra-alt'):
        resp=Mock();resp.json.return_value={'model':model}
        try:openai_pc.result(resp)
        except ValueError:pass
        else:raise AssertionError('wrong output model accepted')
    with tempfile.TemporaryDirectory() as work:
        store=storage.Store(work)
        t=life.start(20806)+18*3600
        s=life.fresh(t,42)
        tag=story.compact(s)['bubble_target']
        drawing=[[1,5,10,8,88,88],[0,1,21,18,75,80],[0,2,29,16,35,82],
                 [1,2,49,44,67,62],[2,0,41,26,65,26],[3,3,32,71,54,71,43,51]]
        text='我在下班路上捡到一本蓝色手账，里面粘了一张歪歪扭扭的小船。交给店员了。'
        letter={'body':text,'title':'纸船','picture':'desk','replies':['收好。','原来如此。','好可爱。'],
                'art':{'subject':'book','focus':'蓝色手账','shapes':drawing}}
        ans={'model':'gpt-6.3-astra','choices':[{'finish_reason':'stop','message':{'content':json.dumps({'bubble':'仔细些，别把书页弄折。','letter':letter},ensure_ascii=False)}}]}
        result=story.decode(ans,tag,life.dayof(t))
        assert story.apply(s,result,story.slot(t))
        store.save(s);s=store.load()
        assert s['draft'][4]['shapes']==drawing
        life.advance(s,life.start(20807));store.save(s)
        found=next(m for m in store.recent_letters(1,s['mailN']) if m['title']=='纸船')
        card=found['print']
        assert card['subject']=='book' and card['shapes']==drawing
        canvas=Mock()
        album_ui.draw(canvas,found,Mock())
        canvas.illustration.assert_called_once()
        assert store.letter(found['id'])['print']==card
        assert postcards.sketch([[1,0,0,0,110,20]]*6) is None
        print("PASS provider lock, invalid endpoints, wrong model, letter and image in same response, delivery, redraw and persistence")
if __name__=='__main__':run()
