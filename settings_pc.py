"""OpenAI credential for the personal PC. No API secrets in game files."""
from pathlib import Path
import os,ctypes,sys
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk
FOLDER=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'XiaojingLettersCommunity'
CONFIG=FOLDER/'OpenAI'/'openai.dpapi'

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.c_void_p)]
def protect(data,decode=False):
    if sys.platform!='win32': raise OSError('Windows DPAPI required')
    source=ctypes.create_string_buffer(data)
    inp=Blob(len(data),ctypes.cast(source,ctypes.c_void_p))
    out=Blob()
    lib=ctypes.WinDLL('crypt32',use_last_error=True)
    fn=lib.CryptUnprotectData if decode else lib.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:return ctypes.string_at(out.data,out.size)
    finally:
        ctypes.memset(out.data,0,out.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(out.data))
def load_settings():
    try:
        token=protect(CONFIG.read_bytes(),True).decode('ascii')
    except (OSError,ValueError):
        return {}
    return {"key":token} if token.startswith('sk-') else {}
def save_key(token):
    if not (token.startswith("sk-") and token.isascii() and 32<=len(token)<=512 and all(32<ord(c)<127 for c in token)):
        return False
    CONFIG.parent.mkdir(exist_ok=True,parents=True)
    data=protect(token.encode('ascii'))
    if protect(data,True).decode('ascii')!=token:raise OSError("crypto")
    tmp=CONFIG.with_suffix('.tmp')
    tmp.write_bytes(data)
    tmp.replace(CONFIG)
    if load_settings().get('key')!=token:return False
    import json
    mark=CONFIG.parent/'request.json'
    try:
        if json.loads(mark.read_bytes()).get('state') in ('HTTP_401','HTTP_403','HTTP_404','QUOTA'):
            mark.unlink()
    except (ValueError,OSError,AttributeError):pass
    return True
def main():
    if sys.platform!='win32':
        print('联网配置需要 Windows。其他系统可以使用离线试玩。')
        return False
    win=tk.Tk();win.title('小鲸来信 · 填写 OpenAI Key')
    win.resizable(False,False);win.minsize(510,300)
    saved=[False]
    panel=ttk.Frame(win,padding=24);panel.grid()
    ttk.Label(panel,text='给小鲸配置 OpenAI API',font=('Microsoft YaHei UI',16,'bold')).grid(row=0,column=0,columnspan=2,sticky='w')
    ttk.Label(panel,text='请使用单独的项目密钥，允许调用 Chat Completions。\n密钥由 Windows 为当前用户加密保存，不写入挂件或更新包。',justify='left').grid(row=1,column=0,columnspan=2,pady=(8,16),sticky='w')
    ttk.Label(panel,text='OpenAI API Key').grid(row=2,column=0,columnspan=2,sticky='w')
    entry=ttk.Entry(panel,show='•',width=66,exportselection=False);entry.grid(row=3,column=0,columnspan=2,sticky='ew',pady=(5,8))
    ttk.Label(panel,text='保存后允许联网时向 OpenAI 发送游戏近况，生成小鲸的生活。\nGPT-6.3 Astra（Extra High），API 按用量单独计费。',justify='left').grid(row=4,column=0,columnspan=2,sticky='w',pady=5)
    msg=ttk.Label(panel,text='请只在此处粘贴，不要发到聊天里。',foreground='#23617d')
    msg.grid(row=5,column=0,columnspan=2,sticky='w',pady=(7,16))
    def done(*_):
        if saved[0]:return
        k=entry.get().strip()
        try:
            if not save_key(k):
                msg.configure(text='请检查格式，应为完整的 OpenAI 项目密钥。');return
        except Exception:
            msg.configure(text='Windows 加密保存未完成，请重新尝试。');return
        saved[0]=True
        entry.delete(0,'end');entry.configure(state='disabled')
        msg.configure(text='已在本机加密保存。窗口会自动关闭。')
        win.after(1400,win.destroy)
    ttk.Button(panel,text='稍后再填',command=win.destroy).grid(row=6,column=0,sticky='w')
    ttk.Button(panel,text='加密保存并允许联网',command=done).grid(row=6,column=1,sticky='e')
    win.bind('<Return>',done);win.bind('<Escape>',lambda _:win.destroy())
    win.update_idletasks();win.geometry('+%d+%d'%((win.winfo_screenwidth()-win.winfo_width())//2,(win.winfo_screenheight()-win.winfo_height())//2))
    win.attributes('-topmost',True);win.lift();win.bell()
    def front():
        if not entry.get():win.deiconify();win.lift();entry.focus_force()
    win.after(850,front);win.after(7000,front)
    entry.focus_force()
    win.mainloop()
    return saved[0]
if __name__=='__main__':main()
