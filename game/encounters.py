"""A cloud-authored introduction happens only during the actual Beijing activity."""
import life

def venue(s,t):
    if s["gone"]:return ""
    if life.current_outing(s,t):return "outing"
    place=life.place(s,t)
    if place=="bar":return "bar"
    if s.get("gig")==life.dayof(t) and 11<=life.hour(t)<16:return ""
    return "lane" if place=="lane" else ""

def invitations(s):
    if s.get("meetPlan") or s.get("meetLetter"):return []
    t=s["at"];d=life.dayof(t)
    gap=1 if not s.get("contactN") and not s["people"] else 5+(s["born"]%3)
    if d-s.get("metDay",s["born"])<gap:return []
    # Only offer places reachable on the actual rota, including days off and rain.
    found=[];previous=""
    for step in range(33):
        at=t if step==0 else (t//3600+step)*3600
        where=venue(s,at)
        if where and where!=previous and not any(row[1]==where for row in found):
            event=life.current_outing(s,at)
            found.append([at,where,(event[2] or event[1]) if event else "工作的酒吧" if where=="bar" else "北京胡同"])
        previous=where
    return found

def plan(s,obj):
    if not isinstance(obj,dict):return
    windows=invitations(s)
    name=obj.get("name");role=obj.get("role");detail=obj.get("scene")
    if not all(isinstance(v,str) and v.strip() for v in (name,role,detail)):return
    name=name.strip()[:12];role=role.strip()[:20];detail=detail.strip()[:100]
    if name in ("我","小鲸","爸爸","妈妈","玩家","家长","无","暂无","朋友","同事","路人","无名") or any(v.split("（")[0]==name for v in s["people"]):return
    for at,where,place in windows:
        if obj.get("venue")!=where:continue
        bio=obj.get("bio");bio=bio.strip()[:75] if isinstance(bio,str) and bio.strip() else detail
        s["meetPlan"]=[at,where,place,name,role,bio,detail]
        if at<=s["at"]:arrive(s)
        return

def arrive(s):
    at,where,place,name,role,bio,detail=s["meetPlan"]
    if s["at"]<at:return
    del s["meetPlan"]
    if s["at"]>=at+3600 or venue(s,s["at"])!=where:return
    if where=="outing":
        event=life.current_outing(s,s["at"])
        if (event[2] or event[1])!=place:return
    import contacts
    if not contacts.record(s,{"name":name,"role":role,"bio":bio}):return
    day=life.dayof(s["at"]);s["metDay"]=day
    import journey
    journey.snap(s,day,7 if where=="bar" else 5,"认识了"+name)
    life.log(s,"在"+place+"认识"+name)
    life.remember(s,"在"+place+"认识了"+name+"（"+role+"）。"+detail)
    body=detail if name in detail else "今天认识了"+name+"。"+detail
    s["meetLetter"]=[day,"想跟你说说"+name,body]

def send(s,day):
    when,title,body=s["meetLetter"]
    if day<=when:return
    life.send_letter(s,when,title,body,["你俩是怎么聊起来的？","听着挺投缘的。","下次见到还有什么新鲜事，记得跟我讲。"])
    del s["meetLetter"]
