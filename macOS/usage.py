import json, os, re, subprocess, sys, time, datetime
from pathlib import Path
home=Path.home()
def antigravity():
    root=home/'.gemini/antigravity/daemon'
    candidates=[]
    for path in root.glob("hub_*.json"):
        try: candidates.append((path.stat().st_mtime,path))
        except OSError: continue
    files=[p for _,p in sorted(candidates,reverse=True)]
    for path in files[:4]:
        try:
            if path.is_symlink() or path.stat().st_uid!=os.getuid(): continue
            d=json.loads(path.read_bytes())
            port=int(path.stem.split('_')[1])
            pid=int(d['pid'])
            token=d['csrfToken']
            if not 0<port<65536 or pid<=1 or not re.fullmatch(r'[a-zA-Z0-9._=-]{1,256}',token): continue
            cmd=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','comm='],text=True,timeout=3).strip()
            server=Path(cmd)
            if not (server.name=='agy' or (re.fullmatch(r'language_server(?:_[a-zA-Z0-9_-]+)?',server.name) and '/Antigravity.app/Contents/Resources/' in cmd)): continue
            ports=subprocess.check_output(['/usr/sbin/lsof','-nP','-a','-p',str(pid),'-iTCP:'+str(port),'-sTCP:LISTEN'],text=True,timeout=4)
            if not re.search(r'127\.0\.0\.1:'+str(port)+r' \(LISTEN\)',ports): continue
            url=f'http://127.0.0.1:{port}/exa.language_server_pb.LanguageServerService/RetrieveUserQuotaSummary'
            headers="Content-Type: application/json\nConnect-Protocol-Version: 1\nX-Codeium-Csrf-Token: "+token+"\n"
            data=json.dumps({"metadata":{"ideName":"antigravity","extensionName":"antigravity","locale":"en","ideVersion":"unknown"}})
            r=subprocess.run(['/usr/bin/curl','-q','--noproxy','*','--http2-prior-knowledge','-fsS','--max-time','6','-H','@-','--data-binary',data,url],input=headers,text=True,capture_output=True,timeout=8)
            if r.returncode: continue
            return json.loads(r.stdout)
        except Exception: continue
    return {}

def epoch(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()

def gemini():
    raw=antigravity()
    results={}
    for group in raw.get('response',{}).get('groups',[]):
        for bucket in group.get('buckets',[]):
            k={'gemini-5h':'short','gemini-weekly':'week'}.get(bucket.get('bucketId'))
            if not k: continue
            reset=epoch(bucket['resetTime']) if bucket.get('resetTime') else None
            frac=bucket.get('remainingFraction')
            if frac is None and reset: frac=0
            if isinstance(frac,(int,float)) and 0<=frac<=1:
                results[k]={'pct':100*frac,'reset':reset}
    if results: return dict(results,at=time.time())
    return None

def codex():
    root=home/'.codex/sessions'
    files=[]
    # Resumed sessions can be in older date folders.
    for base,dirs,names in os.walk(root):
        for n in names:
            if not n.startswith('rollout-') or not n.endswith('.jsonl'): continue
            p=Path(base)/n
            try:
                if not p.is_symlink(): files.append((p.stat().st_mtime,p))
            except OSError: pass
    latest=None
    for mtime,p in sorted(files,reverse=True)[:16]:
        if latest and mtime<latest['at']-2: break
        if mtime<time.time()-8*86400: break
        try:
            with p.open('rb') as fh:
                fh.seek(max(0,fh.seek(0,2)-2097152))
                lines=fh.read().splitlines()
            for line in reversed(lines):
                if b'"type":"token_count"' not in line[:200] or b'"rate_limits"' not in line: continue
                try:
                    event=json.loads(line)
                    if event.get('type')!='event_msg' or event['payload'].get('type')!='token_count': continue
                    rl=event['payload'].get('rate_limits') or {}
                    if rl.get('limit_id') not in ('codex',None): continue
                    at=epoch(event['timestamp'])
                    if latest and at<=latest['at']: break
                    result={}
                    for slot in ('primary','secondary'):
                        w=rl.get(slot) or {}
                        k={300:'short',10080:'week'}.get(w.get('window_minutes'))
                        used=w.get('used_percent')
                        if k and isinstance(used,(int,float)) and 0<=used<=100 and (w.get('resets_at') is None or isinstance(w['resets_at'],(int,float)) and 0 < w['resets_at'] < 1e11):
                            result[k]={'pct':100-used,'reset':w.get('resets_at')}
                    if result:
                        latest=dict(result,at=at)
                        break
                except (ValueError, TypeError, AttributeError, KeyError, OverflowError):
                    continue
        except (ValueError,OSError,KeyError,TypeError): continue
    return latest

def live_limits(data, now):
    if data.get('limitId') not in ('codex',None): return None
    result={'at':now,'source':'cli'}
    for slot in ('primary','secondary'):
        w=data.get(slot) or {}
        key={300:'short',10080:'week'}.get(w.get('windowDurationMins'))
        used,reset=w.get('usedPercent'),w.get('resetsAt')
        if (key and type(used) in (int,float) and 0<=used<=100
                and type(reset) in (int,float) and now<reset<1e11):
            result[key]={'pct':100-used,'reset':reset}
    return result if 'short' in result and 'week' in result else None

def query_codex():
    # Only communicate with the installed CLI over stdio. Never open auth files.
    import select
    paths=['/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex',
           '/Applications/Codex.app/Contents/Resources/codex',
           '/opt/homebrew/bin/codex','/usr/local/bin/codex']
    cli=next((p for p in paths if os.access(p,os.X_OK)),None)
    if not cli: return None
    proc=subprocess.Popen([cli,'app-server'],cwd='/',stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    deadline=time.monotonic()+9
    def send(method,params,number=None):
        msg={'method':method,'params':params}
        if number is not None: msg['id']=number
        proc.stdin.write(json.dumps(msg).encode()+b'\n')
        proc.stdin.flush()
    def receive(number):
        buffer=b''
        while time.monotonic()<deadline and len(buffer)<1048576:
            if not select.select([proc.stdout],[],[],max(0,deadline-time.monotonic()))[0]: break
            chunk=os.read(proc.stdout.fileno(),65536)
            if not chunk: break
            buffer+=chunk
            while b'\n' in buffer:
                line,buffer=buffer.split(b'\n',1)
                event=json.loads(line)
                if event.get('id')==number and 'method' not in event:
                    return event.get('result')
        return None
    try:
        send('initialize',{'clientInfo':{'name':'localquota','version':'1.6.3'}},1)
        if receive(1) is None: return None
        send('initialized',{})
        send('account/rateLimits/read',{},2)
        response=receive(2) or {}
        limits=(response.get('rateLimitsByLimitId') or {}).get('codex') or response.get('rateLimits')
        return live_limits(limits or {},time.time())
    finally:
        proc.stdin.close()
        try: proc.wait(timeout=0.6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()

def read_codex(mode):
    snapshot=codex()
    now=time.time()
    stale=not snapshot or now-snapshot['at']>300 or any(
        ((snapshot.get(key) or {}).get('reset') or 0)<=now for key in ('short','week'))
    if mode=='live' or (mode=='auto' and stale):
        try: return query_codex() or snapshot
        except (OSError,ValueError,TypeError,AttributeError,subprocess.SubprocessError): pass
    return snapshot

if __name__=='__main__':
    out={}
    for name,fn in [('codex',codex),('gemini',gemini)]:
        if len(sys.argv)>1 and sys.argv[1]!=name: continue
        try: out[name]=read_codex(sys.argv[2]) if name=='codex' and len(sys.argv)>2 else fn()
        except Exception: out[name]=None
    print(json.dumps(out,allow_nan=False))
