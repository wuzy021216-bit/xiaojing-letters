"""Fixed character cells shared by the handheld font packer and both players."""
CELL = 20
STRIDE = ((CELL + 7) // 8) * 8
GLYPH_BYTES = CELL * STRIDE // 8
FONT_FILES = ('han20.bin', 'symbols20.bin')
HAN_START, HAN_END = 0x4e00, 0xa000
EXTRA = '。、，：；？！《》“”‘’（）【】·↑↓○￥—…°☆★♪✓→'
SYMBOLS = ''.join(chr(i) for i in range(32, 127)) + EXTRA
EXTRA_CODES = tuple(ord(ch) for ch in EXTRA)

def advance(ch):
    return CELL // 2 if 32 <= ord(ch) < 127 else CELL

def byte_width(raw):
    total=0
    for b in raw:
        if b<128 or b>=192:total+=CELL//2 if 32<=b<127 else CELL
    return total

def width(text):
    return byte_width(text.encode())

def codes(raw):
    # Iterating Unicode strings on MicroPython permanently interns each new
    # character. Decode the already-valid UTF-8 to integer glyph IDs instead.
    remaining=0;code=0
    for b in raw:
        if b<128:yield b
        elif b<192:
            code=(code<<6)|(b&63);remaining-=1
            if not remaining:yield code
        elif b<224:code=b&31;remaining=1
        elif b<240:code=b&15;remaining=2
        else:code=b&7;remaining=3

def font_slot(ch):
    return code_slot(ord(ch))

def code_slot(code):
    if HAN_START <= code < HAN_END:
        return 0, (code - HAN_START) * GLYPH_BYTES
    if 32<=code<127:index=code-32
    elif code in EXTRA_CODES:index=95+EXTRA_CODES.index(code)
    else:index=ord('?')-32
    return 1,index*GLYPH_BYTES
