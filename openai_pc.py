"""Only the active OpenAI game model may receive game data and the PC key."""
import requests
from story_stream import check_request,check_model

def submit(url,body,key):
    check_request(url,body)
    if not key:raise ValueError('missing OpenAI credential')
    return requests.post(url,headers={'Authorization':'Bearer '+key},json=body,
                         timeout=(12,375),allow_redirects=False)

def result(response):
    payload=response.json()
    if not isinstance(payload,dict):raise ValueError('invalid OpenAI response')
    check_model(payload.get('model'))
    return payload
