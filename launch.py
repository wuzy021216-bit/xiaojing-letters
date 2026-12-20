"""Run from the extracted package or a clean source checkout."""
from pathlib import Path
import subprocess,sys,os
base=Path(__file__).resolve().parent
if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'demo'
    if mode=='setup':
        from settings_pc import main
        main()
    elif mode=='demo':
        import runpy
        runpy.run_path(str(base/'desktop.py'),run_name='__main__')
    else:
        sys.path.insert(0,str(base/'tools'))
        import settings_pc
        if mode!='clock' and not settings_pc.load_settings():
            print('请在「小鲸来信」窗口内填写密钥。保存后会继续同步。',flush=True)
            if not settings_pc.main() or not settings_pc.load_settings():raise SystemExit()
        import usb_update
        sys.argv=[sys.argv[0]]+{'clock':['--clock-only'],'sync':['--once'],'retry':['--retry','--once'],'watch':[]}[mode]
        if mode=='watch':print('连接挂件后定时检查，已完成的时段不会重新生成。关闭窗口即可停止。')
        elif mode=='sync':print('正在检查挂件。如本时段还没有更新，将请求一次 GPT 并核对写入结果。请保持连接。',flush=True)
        usb_update.run()
