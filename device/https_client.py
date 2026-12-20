"""Only imported during a network job, before the game UI starts."""
import gc,socket,select,os,time,json,netlink
from netlink import check_wake

def read_exact(f,count):
    data=bytearray()
    while len(data)<count:
        block=f.read(min(1024,count-len(data)))
        if not block:raise OSError("incomplete HTTP")
        data.extend(block)
    return data

def send_all(tls,data):
    data=memoryview(data)
    while len(data):
        n=tls.write(data[:1024])
        if not n:raise OSError("发送中断")
        data=data[n:]

def http_chunks(reply,chunked,size):
    if chunked:
        while True:
            n=int(reply.readline().strip().split(b";")[0],16)
            if n==0:return
            if n<0:raise ValueError("invalid chunk length")
            while n:
                part=reply.read(min(n,512))
                if not part:raise OSError("incomplete HTTP chunk")
                n-=len(part);yield part
            if read_exact(reply,2)!=b"\r\n":raise OSError("invalid HTTP chunk")
    else:
        while size is None or size>0:
            part=reply.read(512 if size is None else min(512,size))
            if not part:
                if size:raise OSError("incomplete HTTP body")
                return
            if size is not None:size-=len(part)
            yield part

class Reply:
    def __init__(self,stream,seconds):
        self.stream=stream;self.buffer=b''
        self.poll=select.poll();self.poll.register(stream,select.POLLIN)
        self.until=time.ticks_add(time.ticks_ms(),seconds*1000)

    def fill(self):
        if self.buffer:return True
        while True:
            left=time.ticks_diff(self.until,time.ticks_ms())
            check_wake()
            if left<=0:raise OSError('等待服务器超时')
            if not self.poll.poll(min(left,100) if netlink.idle_key is not None else left):continue
            piece=self.stream.read(512)
            if piece is None:continue
            self.buffer=piece;return bool(piece)

    def read(self,n):
        if not self.fill():return b''
        part=self.buffer[:n];self.buffer=self.buffer[n:];return part

    def readline(self):
        result=bytearray()
        while self.fill():
            end=self.buffer.find(b'\n')+1
            if end:
                result.extend(self.buffer[:end]);self.buffer=self.buffer[end:];break
            result.extend(self.buffer);self.buffer=b''
            if len(result)>2048:raise OSError('响应头太长')
        return bytes(result)

def connect_tls(host,ca,timeout,prefix=b""):
    import tls as ssl
    check_wake()
    addr=socket.getaddrinfo(host,443,0,socket.SOCK_STREAM)[0][-1]
    gc.collect()
    raw=socket.socket();secure=None
    try:
        raw.settimeout(min(timeout,6) if netlink.idle_key is not None else timeout)
        raw.connect(addr);ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode=ssl.CERT_REQUIRED
        with open(ca,"rb") as root: trusted=root.read()
        ctx.load_verify_locations(trusted)
        del trusted
        gc.collect()
        secure=ctx.wrap_socket(raw,server_hostname=host)
        if prefix:send_all(secure,prefix)
        return raw,secure
    except BaseException:
        if secure:secure.close()
        raw.close()
        raise

def request(url,ca,body=None,key=None,body_path=None):
    host,path=url[8:].split("/",1)
    post=body_path is not None or body is not None
    streaming=body_path is not None or (body is not None and body.get("stream"))
    timeout=60 if post else 18
    method="POST" if post else "GET"
    prefix=(method+" /"+path+" HTTP/1.1\r\n").encode()
    if not url.startswith('https://'):raise ValueError("HTTPS required")
    if post and not key:raise ValueError("missing GPT key")
    if key and (not post or host!="api.openai.com" or path!="v1/chat/completions" or ca!="/openai-ca.der"):
        raise ValueError("unexpected GPT endpoint")
    if post and body is not None:
        from story_stream import check_request
        check_request(url,body)
    raw,tls=connect_tls(host,ca,timeout,prefix)
    try:
        payload=json.dumps(body).encode() if body is not None else b""
        length=os.stat(body_path)[6] if body_path else len(payload)
        accept="text/event-stream" if streaming else "application/json"
        hdr="Host: "+host+"\r\nConnection: close\r\nAccept: "+accept+"\r\n"
        if key: hdr+="Authorization: Bearer "+key+"\r\n"
        if length:hdr+="Content-Type: application/json\r\nContent-Length: "+str(length)+"\r\n"
        send_all(tls,(hdr+"\r\n").encode())
        if body_path:
            with open(body_path,'rb') as source:
                buf=memoryview(bytearray(768))
                while True:
                    n=source.readinto(buf)
                    if not n:break
                    check_wake()
                    send_all(tls,buf[:n])
        elif payload:send_all(tls,payload)
        del hdr,payload
        reply=Reply(tls,315 if post else 22)
        line=reply.readline()
        while line in (b"\n",b"\r\n"):line=reply.readline()
        bits=line.split() if line else []
        if len(bits)<2:
            print("XJ_HTTP",host,gc.mem_free(),"missing" if line is None else len(line))
            raise OSError("服务端未返回状态")
        status=int(bits[1]);chunked=False;size=None
        while True:
            line=reply.readline()
            if not line or line==b"\r\n":break
            name,_,value=line.partition(b":");name=name.lower()
            if name==b"transfer-encoding": chunked=b"chunked" in value.lower()
            if name==b"content-length":size=int(value.strip())
        if status!=200: raise ValueError("HTTP "+str(status))
        chunks=http_chunks(reply,chunked,size)
        if streaming:
            from story_stream import read_events
            return read_events(chunks)
        data=bytearray()
        for part in chunks:
            if len(data)+len(part)>24000:raise ValueError("响应太长")
            data.extend(part)
        return json.loads(data)
    finally:
        if tls: tls.close()
        raw.close()
