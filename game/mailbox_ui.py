"""The two drawers of the family mailbox, drawn at the pendant's native size."""
from player import BLUE,GOLD,INK,MANILA,PALE,PAPER,RED,TEAL,WOOD,width

ENVELOPE=(("r",PALE,0,0,72,57),("r",TEAL,4,10,66,41),("r",PALE,7,13,60,35),
          ("l",TEAL,7,13,36,27),("l",TEAL,7,14,36,28),
          ("l",TEAL,65,13,36,27),("l",TEAL,65,14,36,28),
          ("r",RED,55,2,17,18),("r",GOLD,58,5,11,12))
BUBBLES=(("r",PALE,0,0,72,57),("r",WOOD,22,22,47,27),("r",WOOD,55,47,9,7),
         ("r",TEAL,0,4,54,32),("r",TEAL,4,34,10,8),
         ("r",PALE,13,18,4,4),("r",PALE,24,18,4,4),("r",PALE,35,18,4,4))

def draw(p,v,top,text,foot):
    top("读信","小鲸家")
    for n,(name,count) in enumerate((("信件",p.s["unread"]),("消息",p.s.get("chatUnread",0)))):
        x=8+114*n;y=71;on=p.i==n
        v.rect(x+2,y+3,109,148,MANILA);v.rect(x,y,109,148,WOOD)
        v.rect(x+2,y+2,105,144,PALE)
        v.illustration(x+17,y+16,72,57,ENVELOPE if n==0 else BUBBLES)
        bg=TEAL if on else PALE
        v.rect(x+3,y+80,103,34,bg)
        text(x+(109-width(name))//2,y+86,name,PALE if on else INK,bg)
        label=(str(count)+" 未读") if count else ("共 "+str(p.s["mailN"] if n==0 else p.s.get("chatN",0)))
        text(x+(109-width(label))//2,y+119,label,RED if count else BLUE,PALE)
    selected=p.i==2
    v.rect(55,244,130,33,TEAL if selected else PAPER)
    text(71,250,"回小鲸家",PALE if selected else BLUE,TEAL if selected else PAPER)
    foot("↑↓ 选择  ○ 打开")
