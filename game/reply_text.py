"""Keep the original choices and add a distinct third voice to older letters and chats."""

def letter(options,body):
    values=[]
    for item in options or ():
        if isinstance(item,str) and item.strip() and item not in values:
            values.append(item)
        if len(values)==3:return values
    if any(w in body for w in ("饭","吃","便当","锅","早餐")):extra="下回回家，咱俩一起做。"
    elif any(w in body for w in ("酒","杯垫","吧台")):extra="你自己最喜欢哪一种？"
    elif any(w in body for w in ("睡","被","枕")):extra="等你睡醒了再慢慢说。"
    elif any(w in body for w in ("胡同","巷","窗","拍")):extra="看见你眼里的北京了。"
    elif any(w in body for w in ("朋友","认识","约")):extra="听你说起对方，我也挺高兴。"
    else:extra="这件小事，我替你记着。"
    for line in (extra,"有空再讲给我听。","我在这头听着呢。","很高兴收到你的信。"):
        if line not in values:values.append(line)
        if len(values)==3:break
    return values

def branches(rows):
    options=list(rows)
    if len(options)<3:
        for line,echo in (("我在听，再讲一点？","嗯，让我想想从哪儿讲起。"),
                          ("就喜欢听你说这些。","那我以后碰见了还跟你讲。"),
                          ("隔着手机也能想到你的表情。","被你猜到了，我刚才真的笑了。")):
            if all(row[0]!=line for row in options):options.append((line,echo))
            if len(options)==3:break
    return options

def late(rows):
    options=list(rows)
    for line in ("现在才看到，想你啦。","这条我收到了，回头聊。","等你空了再说。"):
        if len(options)>=3:break
        if line not in options:options.append(line)
    return options
