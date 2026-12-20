"""Loaded only when the USB bridge actually commits a generation."""
import life,chats
from story import slot,words,gift_description,keep_lines

def apply(s,obj,stamp,update_dialogue=True):
    if s["gone"] or slot(s["at"])!=stamp or s["slot"]==stamp: return False
    if "giftItems" not in s:life.restore_inventory(s)
    d=life.dayof(s["at"])
    notes=obj.get('gift_notes')
    if isinstance(notes,dict):
        for k in s['shelf']:
            if k in s.get('custom',{}) and k not in s.get('gift_notes',{}):
                note=gift_description(notes,k)
                if note:s.setdefault('gift_notes',{})[k]=note
    opening=obj.get("arrival")
    if isinstance(opening,dict) and s["run"]==1 and s["mailN"]==1 and s["unread"]==1 and d==s["born"]+1:
        replies=opening.get("replies")
        if words(opening,"body",180) and isinstance(replies,list) and len(replies) in (2,3) and all(isinstance(x,str) for x in replies):
            import postcards,reply_text
            pic=opening.get("picture","room")
            mail={"id":1,"run":1,"d":s["born"],"title":words(opening,"title",12) or "到北京了","body":words(opening,"body",180),"choices":reply_text.letter([r[:35] for r in replies],opening["body"]),"pic":pic if pic in ("room","desk","lane","bar","sleep","ticket") else "","event":0,"read":False,"reply":-1}
            postcards.seal(s,mail,opening.get("art"))
            s["outbox"].append(mail)
            import letter_notes
            letter_notes.record(s,mail)
    encounter=obj.get("encounter")
    pending=s.get("meetPlan")
    reserved=pending[3] if pending else words(encounter,"name",12).strip() if isinstance(encounter,dict) else ""
    goal=words(obj,"goal",56)
    if goal and (not reserved or reserved not in goal):
        if s.get("road",[0])[0] or "“" in s["goal"] or "「" in s["goal"]:s["wish"]=goal
        else:s["goal"]=goal
    friend=obj.get("friend")
    if friend:
        import contacts
        people=friend if isinstance(friend,list) else (friend,)
        for person in people:
            name=person.get("name") if isinstance(person,dict) else person
            if not name or name in (reserved,"小鲸"):continue
            known=list(s["people"])
            contacts.record(s,person)
            if s["people"]!=known and not any(v.split("（")[0]==name for v in known):s["metDay"]=d
    memory=words(obj,"memory",76)
    if not reserved or reserved not in memory:life.remember(s,memory)
    action=obj.get("plan","rest")
    if action in ("rest","friend","extra","camera"): s["plan"]=action; s["pland"]=d
    question=obj.get("question","")
    if question in ("home","work","friend","warehouse","job"):
        s["askkind"]=question
        advice=obj.get("advice")
        if isinstance(advice,dict) and type(advice.get("days")) is int:
            will=advice.get("will")
            if isinstance(will,list) and len(will)==4 and all(type(v) is bool for v in will):
                s["offered"]=[question,max(1,min(3,advice["days"])),words(advice,"title",13),words(advice,"body",150),will]
    event=obj.get("outing")
    if isinstance(event,dict) and words(event,"title",24) and type(event.get("start")) is int and type(event.get("end")) is int:
        existing=s.get("outing")
        if (not existing or existing[0]!=d) and obj.get("_chat_day",d)==d and 0<=event["start"]<event["end"]<=24 and event["end"]>life.hour(s["at"]):
            s["outing"]=[d,words(event,"title",24),words(event,"place",20),event["start"],event["end"]]
            life.attend_outing(s)
    chats.track_activity(s,s["at"])
    if isinstance(encounter,dict):
        import encounters
        encounters.plan(s,encounter)
    chats.apply(s,obj,reserved)
    letter=obj.get("letter")
    if isinstance(letter,dict):
        replies=letter.get("replies"); body=words(letter,"body",230)
        import letter_notes
        if body and (not reserved or reserved not in body) and isinstance(replies,list) and len(replies) in (2,3) and all(isinstance(x,str) and x for x in replies) and not letter_notes.used(s,body):
            pic=letter.get("picture","")
            note=[words(letter,"title",14) or "给家里的信",body,[r[:42] for r in replies],pic if pic in ("lane","bar","room","desk","sleep","ticket") else ""]
            if note[3]:
                import postcards
                description=postcards.hint(letter.get("art"),body)
                if description:note.append(description)
            life.queue_letter(s,note)
    if s["shelfday"]!=d:
        new=obj.get("new_gift"); custom=s.setdefault("custom",{}); new_id=None
        if isinstance(new,dict):
            name=words(new,"name",9).strip()
            if name and type(new.get("price")) is int and type(new.get("size")) is int and new.get("art") in ("badge","album","plush","phone","scarf","cards","tea","camera","cup"):
                identity=life.product_name(name)
                for k in list(life.GIFT_KEYS)+list(custom):
                    if life.product_name(life.GOODS[k][0])==identity:
                        new_id=k;break
                if new_id is None and len(custom)<80:
                    new_id="a"+name
                    custom[new_id]=[name,max(2,min(8999,new["price"])),max(1,min(12,new["size"])),new["art"]]
                    life.GOODS[new_id]=custom[new_id]
                note=gift_description(new,'description')
                if new_id in custom and note and new_id not in s.get('gift_notes',{}):
                    s.setdefault('gift_notes',{})[new_id]=note
        proposed=obj.get("shelf")
        candidates=[new_id if k=="new" else k for k in proposed if isinstance(k,str)] if isinstance(proposed,list) else []
        s["shelf"]=life.daily_shelf(s,d,candidates);s["shelfday"]=d
    if update_dialogue:keep_lines(s,obj)
    s["slot"]=stamp; s["syncmsg"]="GPT 已更新 "+life.clock(s["at"]); return True
