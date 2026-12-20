"""Recent ordinary letters, offline drafts and the old repeated-template repair."""
import hashlib,binascii
import life

LIMIT=8

def fingerprint(body):
    text=''.join(body.split())
    for mark in '，。！？、,.!?':text=text.replace(mark,'')
    return binascii.hexlify(hashlib.sha256(text.encode()).digest()[:8]).decode()

def used(s,body):
    sig=fingerprint(body)
    return any(row[1]==sig for row in s.get('recentLetters',()))

def record(s,mail):
    rows=s.setdefault('recentLetters',[])
    number=mail['id']
    if rows and rows[-1][0]==number:rows.pop()
    rows.append([number,fingerprint(mail['body']),mail['title'],mail['body'][:26]])
    if len(rows)>LIMIT:rows.pop(0)

def local_draft(s,d):
    from letter_templates import EXTRA
    samples=life.SAMPLES+EXTRA
    first=life.pick(s,len(samples))
    for off in range(len(samples)):
        a=samples[(first+off)%len(samples)]
        if a[4]=='bar' and life.weekday(d)<2:continue
        if a[0]=='床边的光' and life.ymd(d)[1] not in (12,1,2):continue
        if a[0] in ('回来的路','北京的天色') and life.weekday(d)<2:continue
        if not used(s,a[1]):return [a[0],a[1],[a[2],a[3]],a[4]]

def restore(s,store):
    if 'recentLetters' in s:return
    s['recentLetters']=[]
    previous=None
    for mail in store.recent_letters(max(1,s['mailN']-LIMIT),s['mailN']):
        if mail.get('event'):
            previous=None
            continue
        title=mail['title']
        if (previous and mail['run']==previous['run'] and mail['d']==previous['d']+1
                and mail['body']==previous['body']
                and any(a[0]==title and a[1]==mail['body'] for a in life.SAMPLES)):
            from letter_templates import FOLLOWUPS
            mail=dict(mail)
            mail['title'],mail['body'],mail['pic']=FOLLOWUPS[title]
            mail.pop('print',None)
            import postcards
            postcards.seal(s,mail)
            s['outbox'].append(mail)
        record(s,mail)
        previous=mail
