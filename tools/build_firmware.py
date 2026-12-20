"""Build and verify the XJ image from a pristine FoloToy MicroPython runtime."""
import argparse
from hashlib import md5, sha256
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import littlefs
import board_assets

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'build' / 'FoloToy-AI-Passport-full.bin'
BASE_HASH = '2b09a9ee8d1595af244f50699363377517960f38fd146d56d5de98a0cf58e68f'
BASE_SIZE = 2490608
FLASH = 8 * 1024 * 1024
START = 0x300000
VERSION = '2026122101'
LFS_OPTIONS = dict(block_size=4096, block_count=1280, read_size=32, prog_size=32,
                   cache_size=512, lookahead_size=32, disk_version=0x00020000)
DEVICE_MODULES = ('album_tiles gpt_bridge handheld https_client model_job netlink '
                  'phone_setup room_art scheduled screen setup_qr speaker standby '
                  'wifi_profiles wifi_setup wifi_worker').split()
GAME_MODULES = ('album_ui ambient chapters chat_samples chat_ui chats contact_ui contacts '
                'days encounters friendship journey letter_notes letter_templates lettering '
                'life mailbox_ui minigames model_prompt player postcards print_art reply_text '
                'runner_masks scene_clip storage story story_apply story_stream weekbook').split()
STATIC = ('main.py','wifi-form.html','openai-ca.der','weather-ca.der')


def require(ok, label):
    if not ok:raise ValueError(label)


def verify_esp(buf, start, end):
    require(buf[start]==0xe9 and 1<=buf[start+1]<=16,'ESP image header')
    require((buf[start+3]>>4)==3 and buf[start+12:start+14]==b'\x05\x00','Expected 8 MiB ESP32-C3')
    cursor=start+24
    checksum=0xef
    for _ in range(buf[start+1]):
        size=struct.unpack_from('<I',buf,cursor+4)[0]
        cursor+=8
        require(cursor+size<=end,'ESP segment bounds')
        for byte in buf[cursor:cursor+size]:checksum^=byte
        cursor+=size
    cursor=(cursor+16)&~15
    require(buf[cursor-1]==checksum,'ESP image checksum')
    require(buf[start+23]==1 and cursor+32<=end,'ESP footer')
    require(sha256(buf[start:cursor]).digest()==buf[cursor:cursor+32],'ESP image digest')


def runtime_check(base):
    require(len(base)==BASE_SIZE and sha256(base).hexdigest()==BASE_HASH,
            'Use the pristine supported FoloToy runtime. Device dumps are not accepted.')
    table=base[0x8000:0x9000]
    rows=[]
    for pos in range(0,4096,32):
        marker,kind,sub,off,size,label,flags=struct.unpack_from('<HBBII16sI',table,pos)
        if marker==0xebeb:
            require(md5(table[:pos],usedforsecurity=False).digest()==table[pos+16:pos+32],'Partition MD5')
            break
        require(marker==0x50aa and flags==0,'Partition marker')
        require(size>0 and off>=0x9000 and off+size<=FLASH,'Partition bounds')
        rows.append((label.rstrip(b'\0').decode(),off,size,kind,sub))
    else:raise ValueError('Missing partition footer')
    require(rows==[('nvs',0x9000,0x6000,1,2),('phy_init',0xf000,4096,1,1),
                   ('factory',65536,START-65536,0,0),('vfs',START,FLASH-START,1,129)],'Partition layout')
    require(base[0x9000:65536]==b'\xff'*0x7000,'Unexpected NVS or PHY data')
    verify_esp(base,0,0x8000)
    verify_esp(base,65536,len(base))


def compile_project(stage, compiler):
    for folder,names in [('device',DEVICE_MODULES),('game',GAME_MODULES)]:
        for name in names:
            src=ROOT/folder/(name+'.py')
            dest=stage/(name+'.mpy')
            require(not dest.exists(),'Duplicate module')
            options=['-march=rv32imc'] if name=='album_tiles' else []
            subprocess.run(compiler+['-O2','-msmall-int-bits=31','-s',src.name]+options+
                           ['-o',str(dest),str(src)],check=True)
            require(dest.read_bytes()[:4]==(b'M\x06\x2f\x1f' if options else b'M\x06\0\x1f'),
                    'Incorrect .mpy target '+name)
    for name in STATIC:
        shutil.copyfile(ROOT/'device'/name,stage/name)
    (stage/'game-version').write_bytes(VERSION.encode())
    board_assets.build(stage)


def make_volume(files):
    volume=littlefs.LittleFS(**LFS_OPTIONS)
    for name in ('art','sounds','save'):volume.mkdir('/'+name)
    for name,content in sorted(files.items()):
        with volume.open('/'+name,'wb') as stream:stream.write(content)
    volume.unmount()
    return bytes(volume.context.buffer)


def validate(image, files=None):
    require(len(image)==FLASH,'Full 8 MiB merged image required')
    runtime_check(image[:BASE_SIZE])
    require(image[BASE_SIZE:START]==b'\xff'*(START-BASE_SIZE),'Unrecognized padding')
    context=littlefs.UserContext(buffsize=0)
    context.buffer=bytearray(image[START:])
    fs=littlefs.LittleFS(context=context,mount=False,**LFS_OPTIONS)
    fs.mount()
    try:
        items={};dirs=set()
        for path,folders,names in fs.walk('/'):
            dirs.add(path)
            for name in names:
                key=(path.rstrip('/')+'/'+name).lstrip('/')
                with fs.open('/'+key,'rb') as f:items[key]=f.read()
        require(dirs=={'/','/art','/sounds','/save'} and not fs.listdir('/save'),'Unexpected data directory')
        require({k for k in items if '/' not in k}==set(STATIC)|{'game-version'}|
                {m+'.mpy' for m in DEVICE_MODULES+GAME_MODULES},'Unexpected device files')
        require(items['game-version']==VERSION.encode(),'Version')
        require(len(items['art/han20.bin'])==20992*60 and len(items['art/symbols20.bin'])==125*60,'Glyph bank')
        require(len(items['art/keepsakes.bin'])==120964 and items['art/keepsakes.bin'][:4]==b'XJP2','Photos')
        require(items['art/chats.bin'][:4]==b'XJ1Z','Dialogue')
        require(len(items['art/road.idx'])==40832 and len(items['art/road_tiles.idx'])==32772,'Runner')
        require(all(items.values()),'Empty file')
        if files is not None:require(items==files,'Readback differs from build input')
        free=(fs.block_count-fs.used_block_count)*4096
        require(free>=512*1024,'Too little free space for saves')
        print('Verified',len(items),'files, empty save,',free,'bytes free')
    finally:fs.unmount()
    return sha256(image).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,help='Verified official merged MicroPython runtime')
    parser.add_argument('--mpy-cross',type=Path,help='Optional explicit compiler path')
    parser.add_argument('--verify',type=Path,help='Validate an existing full image')
    args=parser.parse_args()
    if args.verify:
        print(validate(args.verify.read_bytes()))
        return
    if not args.runtime:parser.error('--runtime is required to build')
    base=args.runtime.read_bytes()
    if len(base)==FLASH:
        # Accept only a verified public release as a source of the pinned runtime.
        # The existing file system is never copied into a new build.
        validate(base)
        base=base[:BASE_SIZE]
    runtime_check(base)
    compiler=[str(args.mpy_cross)] if args.mpy_cross else [sys.executable,'-m','mpy_cross']
    with tempfile.TemporaryDirectory() as temp:
        stage=Path(temp)
        compile_project(stage,compiler)
        files={f.relative_to(stage).as_posix():f.read_bytes() for f in stage.rglob('*') if f.is_file()}
        image=base.ljust(START,b'\xff')+make_volume(files)
        digest=validate(image,files)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    temp=OUTPUT.with_suffix('.tmp')
    temp.write_bytes(image)
    require(temp.read_bytes()==image,'Disk verification failed')
    temp.replace(OUTPUT)
    OUTPUT.with_suffix('.sha256').write_bytes((digest+'  '+OUTPUT.name+'\n').encode())
    print(OUTPUT.name,digest)


if __name__=='__main__':main()
