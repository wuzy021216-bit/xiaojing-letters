"""People Xiao Jing has actually met. The permanent directory lives in small save files."""

PAGE_SIZE = 6
PLAYER_CARD = ("我", "小鲸的家长", "小鲸离家去了北京。夜班收工，钥匙刚插进门锁，她就想给你发一句“到家啦”。")
EMPTY_BIO = "小鲸还没细说这个人，等她下次聊起吧。"
ROLES = ("同事", "同班调酒师", "调酒师", "室友", "邻居", "房东", "店长", "老板", "店员", "常客", "朋友")


def clean(value, limit):
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def old_card(value):
    # Older updates put both name and identity in one free-form string.
    text = clean(value, 75)
    if text.endswith("。"):
        text = text[:-1].rstrip()
    for opening, closing in (("（", "）"), ("(", ")")):
        if opening in text and text.endswith(closing):
            name, role = text[:-1].split(opening, 1)
            break
    else:
        for sep in ("，", ",", "：", ":", "、", "｜", "|", " / ", " - ", "·", "—", " "):
            if sep in text:
                name, role = text.split(sep, 1)
                if sep in ("·", " ") and not any(r in text for r in ROLES):
                    continue
                break
        else:
            for role in ROLES:
                if text.startswith(role) and text[len(role):][:1] in ("小", "阿", "老"):
                    return [text[len(role):], role, ""]
            return [text, "", ""]
    name, role = name.strip(), role.strip()
    if (name in ROLES or (role[:1] in ("小", "阿", "老") and any(name.endswith(r) for r in ROLES))) and 0 < len(role) <= 12:
        name, role = role, name
    return [name or text, role, ""]


def upgrade(state):
    if "contactN" in state:
        return
    legacy = state.get("people", [])
    state["contactN"] = 0
    state["people"] = []
    for item in legacy:
        record(state, item)


def record(state, value):
    upgrade(state)
    if isinstance(value, dict):
        card = [clean(value.get("name"), 32), clean(value.get("role"), 38), clean(value.get("bio"), 120)]
    elif isinstance(value, str):
        card = old_card(value)
    else:
        return
    name, role, bio = card
    if name in ("", "我", "玩家", "家长", "小鲸的家长", "爸爸", "妈妈", "无", "无新朋友", "无新熟人", "暂无", "没有", "未知", "未具名", "null", "None"):
        return
    recent = []
    prefix = name + "（"
    for label in state["people"]:
        if label == name or label.startswith(prefix):
            if not role and label.startswith(prefix):
                role = label[len(prefix):-1]
        else:
            recent.append(label)
    recent.append(name + ("（" + role + "）" if role else ""))
    state["people"] = recent[-10:]
    state.setdefault("contactEdits", []).append([name, role, bio])
    if "road" in state:
        import life
        links=state["links"]
        if name not in links:
            active=[label.split("（")[0] for label in state["people"]]
            for old in list(links):
                if old not in active:del links[old]
            links[name]=[life.dayof(state["at"]),"初识","还在慢慢了解。",0,-1,0]
    return True


def prepare(store, state):
    # Assign IDs before the state checkpoint. Replaying a partially published
    # checkpoint writes the same records to the same slots.
    pending = state.setdefault("contactOut", [])
    for name, role, bio in state["contactEdits"]:
        for change in pending:
            if change[1][0] == name:
                number, previous = change
                break
        else:
            change = None
            number, previous = store.find_contact(name, state["contactN"])
        if previous:
            role = previous[1] if previous[1] and role in previous[1] else role
            card = [name, role, previous[2] or bio]
            if role and name in state["people"]:
                state["people"][state["people"].index(name)] = name + "（" + role + "）"
            if card == previous:
                continue
        else:
            state["contactN"] += 1
            number = state["contactN"]
            card = [name, role, bio]
        if change:
            change[1] = card
        else:
            pending.append([number, card])
    del state["contactEdits"]


def page_count(total):
    return max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)


def selected_number(index, total):
    page, row = divmod(index, PAGE_SIZE + 1)
    number = page * PAGE_SIZE + row + 1
    return number if row < PAGE_SIZE and number <= total else 0
