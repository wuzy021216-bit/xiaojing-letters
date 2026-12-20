"""The name list and biography pages on the three-button display."""
import contacts
from player import INK, BLUE, TEAL, WOOD, PALE, lines


def draw(p, v, top, text, row, foot):
    total = 1 + p.s.get("contactN", 0)
    slots = contacts.PAGE_SIZE
    page, selected = divmod(p.i, slots + 1)
    if p.page == "contacts":
        pages = contacts.page_count(total)
        counter = str(total) + "人"
        if pages > 1:
            counter += "  %d/%d" % (page + 1, pages)
        top("小鲸关系网", counter)
        first = page * slots + 1
        count = min(slots, total - first + 1)
        records = p.store.contact_page(page) if count > 1 else {}
        for offset in range(count):
            # One fixed family card precedes the archived ID sequence.
            number = first + offset - 1
            if not number:
                card = contacts.PLAYER_CARD
            elif offset == 0:
                card = p.store.contact(number)
            else:
                card = records.get(str(number))
            row(46 + offset * 34, card[0] if card else "简介待恢复", selected == offset)
        row(252, "返回菜单", selected == count)
        foot("↓ 下一页  ○ 返回" if selected == count and page + 1 < pages else "↑↓ 选择  ○ 确认")
        return

    number = contacts.selected_number(p.i, total)
    card = contacts.PLAYER_CARD if number == 1 else None
    if number > 1:
        card = p.store.contact(number - 1)
    if not card:
        top("人物简介")
        text(16, 102, "这份简介暂未找到。", BLUE)
        foot("○ 返回名单")
        return
    name, role, bio = card
    rows = [(line, TEAL) for line in lines(name, 194)]
    if role:
        rows.extend((line, BLUE) for line in lines(role, 194))
    if number==1:
        if p.s.get("keeps"):rows.append(("她记得你说过", TEAL))
        import life
        for d,topic,quote in reversed(p.s.get("keeps",())):
            rows.extend((line, INK) for line in lines(life.date(d)+" "+quote,194))
    else:
        link=p.s.get("links",{}).get(name)
        if link:
            import life
            rows.append((life.date(link[0])+" "+link[1], TEAL))
            rows.extend((line, INK) for line in lines(link[2],194))
        else:rows.append(("初识", TEAL))
    rows.append(("", INK))
    rows.extend((line, INK) for line in lines(bio or contacts.EMPTY_BIO, 194))
    per_page = 9
    pages = (len(rows) + per_page - 1) // per_page
    leaf = p.detail_pg % pages
    top("人物简介", "%d/%d" % (leaf + 1, pages) if pages > 1 else "")
    v.rect(9, 48, 222, 233, WOOD)
    v.rect(10, 49, 220, 231, PALE)
    v.rect(10, 49, 4, 231, TEAL)
    for j, (line, color) in enumerate(rows[leaf * per_page:(leaf + 1) * per_page]):
        if line:
            text(21, 61 + 24 * j, line, color, PALE)
    foot("↑↓翻页  ○返回名单" if pages > 1 else "○ 返回名单")
