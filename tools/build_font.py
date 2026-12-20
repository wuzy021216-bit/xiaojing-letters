"""Build the 20 px handheld bitmaps from NotoSansCJK-Regular.ttc (pan-CJK)."""
import sys
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'game'))
import lettering as spec


def build(source):
    folder = ROOT / 'art' / 'packed'
    fonts = {}
    def glyph(ch):
        mono = spec.advance(ch) == 10
        for pt in range(17 if mono else 19, 9, -1):
            key = (pt, mono)
            if key not in fonts:
                fonts[key] = ImageFont.truetype(str(source), pt, index=7 if mono else 2)
            font = fonts[key]
            left, top, right, bottom = font.getbbox(ch, anchor='ls')
            if right-left <= spec.advance(ch) and bottom-top <= spec.CELL:
                break
        else:
            raise ValueError('Oversize glyph ' + ch)
        cell = Image.new('1', (spec.CELL, spec.CELL))
        x = (spec.advance(ch) - (right-left)) // 2 - left
        y = min(spec.CELL-bottom, max(-top, 16 if mono else 17))
        ImageDraw.Draw(cell).text((x,y), ch, font=font, fill=1, anchor='ls')
        return cell.tobytes()

    for name, chars in zip(spec.FONT_FILES,
                           (map(chr, range(spec.HAN_START, spec.HAN_END)), spec.SYMBOLS)):
        data = b''.join(map(glyph, chars))
        (folder / name).write_bytes(data)
        print(name, len(data)//spec.GLYPH_BYTES, 'glyphs')


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv)>1 else '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
