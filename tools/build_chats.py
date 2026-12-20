"""Compile the editable offline dialogue into the handheld XJ1 bank."""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'game'))
import chats


def build(lines):
    index=bytearray()
    body=bytearray()
    if not 0 < len(lines) <= 222:
        raise ValueError('Invalid card count')
    for line in lines:
        mode,card=line.split('\t',1)
        if len(mode)!=1 or not mode.isascii() or not card:
            raise ValueError('Invalid card')
        index.extend(mode.encode())
        index.extend((4+7*len(lines)+len(body)).to_bytes(2,'little'))
        index.extend(bytes.fromhex(chats.signature(card.split(' ')[0])))
        body.extend((card+'\n').encode())
    return b'XJ1'+bytes([len(lines)])+index+body


if __name__=='__main__':
    cards=(root/'content'/'chats.tsv').read_text('utf8').splitlines()
    (root/'art'/'packed'/'chats.bin').write_bytes(build(cards))
    print(len(cards),'cards')
