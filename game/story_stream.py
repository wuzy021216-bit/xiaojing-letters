"""Read an AI event stream without loading the world or its save."""
import json

MODEL_URL="https://api.openai.com/v1/chat/completions"
MODEL="gpt-6.3-astra"
REASONING_EFFORT="xhigh"
COMPLETION_LIMIT=32768

def check_request(url,body):
    if (url!="https://api.openai.com/v1/chat/completions" or
        body.get("model")!="gpt-6.3-astra" or body.get("reasoning_effort")!="xhigh"
        or body.get("max_completion_tokens")!=COMPLETION_LIMIT or body.get("store") is not False):
        raise ValueError("GPT request settings")

def check_model(name):
    if name==MODEL:return
    if isinstance(name,str) and name.startswith(MODEL+"-"):
        day=name[len(MODEL)+1:]
        if len(day)==10 and day[4]==day[7]=="-" and (day[:4]+day[5:7]+day[8:]).isdigit():return
    raise ValueError("GPT model mismatch")

def read_events(chunks):
    # A reasoning stream can be far larger than the ESP32 heap. Keep only final JSON.
    line=bytearray();answer=bytearray();finished=False
    for chunk in chunks:
        start=0
        while start<len(chunk):
            end=chunk.find(b"\n",start)
            stop=len(chunk) if end<0 else end
            if len(line)+stop-start>12288:raise ValueError("AI event too long")
            line.extend(chunk[start:stop])
            if end<0:break
            start=end+1
            raw=bytes(line).strip();line=bytearray()
            if not raw.startswith(b"data:"):continue
            data=raw[5:].strip()
            if data==b"[DONE]":
                if not finished or not answer.strip():raise ValueError("empty or incomplete GPT output")
                return {"choices":[{"message":{"content":answer.decode()}}]}
            event=json.loads(data)
            if event.get("error"):raise ValueError("AI stream error")
            if "model" in event:check_model(event["model"])
            choices=event.get("choices")
            if not choices:continue
            choice=choices[0];reason=choice.get("finish_reason")
            if reason is not None:
                if reason=="length":raise ValueError("GPT length")
                if reason!="stop":raise ValueError("GPT finish "+str(reason)[:30])
                finished=True
            piece=choice.get("delta",{}).get("content")
            if piece:
                encoded=piece.encode()
                if len(answer)+len(encoded)>10000:raise ValueError("AI output too long")
                answer.extend(encoded)
    raise ValueError("AI stream interrupted")
