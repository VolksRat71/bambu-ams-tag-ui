"""AMS tag writer: http://127.0.0.1:8737 . Local page over write_tag.py and the Bambu tag library."""
import collections,glob,ipaddress,json,os,re,ssl,subprocess,sys,threading,time,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
H=os.path.dirname(os.path.abspath(__file__)); PORT=int(os.environ.get('AMS_PORT',8737)); STATE=os.environ.get('AMS_STATE',H+'/spools.json')
def valid(d,k):
    return len(d)==1024 and len(k)==192 and d[0]^d[1]^d[2]^d[3]==d[4] and d[5:8].hex()=='080400' and all(
        d[s*64+54:s*64+58].hex()=='87878769' and d[s*64+48:s*64+54]==k[s*6:s*6+6] and d[s*64+58:s*64+64]==k[96+s*6:102+s*6] for s in range(16)) and all(
        any(d[b*16:b*16+16]) for b in range(42,63) if b%4!=3)
def load():
    C=collections.defaultdict(list)
    for p in sorted(glob.glob(H+'/library/*/*/*/*/hf-mf-*-dump.bin')):
        try: d=open(p,'rb').read(); k=open(p.replace('-dump.bin','-key.bin'),'rb').read()
        except OSError: continue
        if not valid(d,k): continue
        two=d[268:272][::-1].hex()[:6] if d[256:258]==b'\2\0' and d[258]>1 else ''  # second color of dual-color filament
        two=d[260:264][::-1].hex()[:6] if two else ''
        C[tuple(p.split('/')[-5:-2])].append((d[80:83].hex(),two,os.path.dirname(p)))
    out=[]
    for (m,t,n),v in sorted(C.items()):
        (hx,two),_=collections.Counter(x[:2] for x in v).most_common(1)[0]
        out.append(dict(material=m,type=t,name=n,hex='#'+hx,hex2='#'+two if two else '',dirs=[x[2] for x in v if x[:2]==(hx,two)]))
    return out
CFG=os.path.expanduser('~/.config/p1s')
def ams():
    if not os.path.exists(CFG+'/printer.json'): return dict(setup=True,error='Add your printer first.')
    try: p=subprocess.run([sys.executable,'-I',H+'/ams.py'],capture_output=True,text=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as e: return dict(error=f'Could not check the printer: {type(e).__name__}')
    if p.returncode: return dict(error=(p.stderr.strip().splitlines() or ['Printer check failed'])[-1])
    return dict(slots=json.loads(p.stdout.splitlines()[-1]))
class WrongPrinter(Exception): pass
def printer(q):
    ip=str(ipaddress.IPv4Address(q['ip'].strip())); sn=q['serial'].strip().upper(); code=q['code'].strip()
    if not ipaddress.ip_address(ip).is_private or not re.fullmatch('[A-Z0-9]{10,20}',sn) or not re.fullmatch('[A-Za-z0-9]{8}',code): raise ValueError
    try: old=json.load(open(CFG+'/printer.json'))
    except FileNotFoundError: old=None
    # Trusted on first use, then pinned: a new address must still be the same printer before the code is saved for it.
    cert=ssl.get_server_certificate((ip,8883),timeout=6); der=ssl.PEM_cert_to_DER_cert(cert); pin=CFG+'/p1s_cert.pem'
    if sn.encode() not in der: raise WrongPrinter('The device at that address is not the printer with this serial number. Check both. Nothing was saved.')
    if old and old['serial']==sn and os.path.exists(pin) and ssl.PEM_cert_to_DER_cert(open(pin).read())!=der:
        raise WrongPrinter('This printer has a different security certificate than before, so nothing was saved. Only if you reset or repaired it yourself: delete ~/.config/p1s/p1s_cert.pem and connect again.')
    k=subprocess.run(['security','-i'],input=f'add-generic-password -U -a bblp -s bambu-p1s-access-code -w {code}\n',capture_output=True,text=True)
    if k.returncode: raise OSError
    os.makedirs(CFG,mode=0o700,exist_ok=True); open(pin,'w').write(cert)
    with open(os.open(CFG+'/printer.json',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w') as f: json.dump(dict(ip=ip,serial=sn),f)
CAT=load(); LOCK=threading.Lock(); JOB=dict(running=False,lines=[],result='',spool=None)
try: SPOOLS=json.load(open(STATE))
except FileNotFoundError: SPOOLS=[]
def save():
    with open(STATE+'.tmp','w') as f: json.dump(SPOOLS,f,indent=1)
    os.replace(STATE+'.tmp',STATE)
def tag(uid): return next(((c,d) for c in CAT for d in c['dirs'] if os.path.basename(d)==uid),None)
def took(sp,uid):  # the chip is being erased now, so its old spool has one less
    if sp.get('reuse')==uid: return  # counted before the last try was interrupted
    sp.update(reuse=uid,unfinished=True)
    old=next((s for s in SPOOLS if s['uid']==uid),None)
    if old:
        old['sides']=max(0,old['sides']-1)
        if not old['sides'] and not old['unfinished']: SPOOLS.remove(old)
    save()
def work(sp,reuse=None):
    last=''; reuse=reuse or sp.get('reuse'); held=None
    try:
        p=subprocess.Popen([sys.executable,'-I',H+'/write_tag.py',sp['dir'],*([tag(reuse)[1]] if reuse else [])],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        for l in p.stdout:
            last=l.strip() or last; JOB['lines'].append(l.strip())
            if l.startswith('reusing '):
                with LOCK: took(sp,reuse)
        p.wait()
    except Exception as e: last=f'STOP: {e}'
    uid=next((l.split()[1] for l in JOB['lines'] if re.fullmatch('tag [0-9A-F]{8}',l)),None)
    if last.startswith('STOP: ') and uid and uid!=reuse and (t:=tag(uid)):  # a finished chip looks like the wrong kind of chip, so name it instead
        held=uid; last='STOP: This chip already holds %s %s.'%(t[0]['type'],t[0]['name'])
    with LOCK:
        if last.startswith('PASS') or last.startswith('ALREADY') and sp['unfinished']: sp['sides']+=1; sp['unfinished']=False; sp.pop('reuse',None); res='PASS'
        elif last.startswith('ALREADY'): res='ALREADY'
        else:
            res=last or 'STOP: writer gave no output'
            if last.startswith('NOT FINISHED'): sp['unfinished']=True
        if not sp['sides'] and not sp['unfinished']: SPOOLS.remove(sp)
        save(); JOB.update(running=False,result=res,held=held)
class S(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,code,body,ct='application/json'):
        b=body if isinstance(body,bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type',ct); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(b)
    def local(self): return self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')
    def do_GET(self):
        if not self.local(): return self.send(403,{})
        if self.path=='/': return self.send(200,open(H+'/index.html','rb').read(),'text/html; charset=utf-8')
        if self.path=='/catalog': return self.send(200,[{k:v for k,v in c.items() if k!='dirs'} for c in CAT])
        if self.path=='/state':
            with LOCK: return self.send(200,dict(job=JOB,spools=SPOOLS[::-1]))
        if self.path=='/spool.bin': return self.send(200,open(H+'/spool-model/spool.bin','rb').read(),'application/octet-stream')
        if self.path=='/proxmark': return self.send(200,dict(ok=bool(glob.glob('/dev/tty.usbmodem*')),printer=os.path.exists(CFG+'/printer.json')))
        if self.path=='/ams': return self.send(200,ams())
        self.send(404,{})
    def do_POST(self):
        # other websites must not be able to trigger a write
        if not self.local() or self.headers.get('Origin') not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}') or self.headers.get('Content-Type')!='application/json': return self.send(403,{})
        try:
            q=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length',0)),4096)))
            if self.path=='/printer':
                try: printer(q); return self.send(200,{})
                except WrongPrinter as e: return self.send(409,dict(error=str(e)))
                except OSError as e: return self.send(502,dict(error='macOS is blocking the app from your network. Turn on AMS Tag Writer in System Settings, Privacy & Security, Local Network.' if e.errno==65 else 'Could not reach the printer at that address, or save the code.'))
            with LOCK:
                if self.path!='/write': return self.send(404,{})
                if JOB['running']: return self.send(409,dict(error='Already writing'))
                reuse=q.get('reuse')
                if reuse is not None and not (isinstance(reuse,str) and tag(reuse)): raise ValueError
                if 'spool' in q: sp=next(s for s in SPOOLS if s['id']==q['spool'])
                else:
                    i=q['color']; assert isinstance(i,int) and 0<=i<len(CAT)
                    c=CAT[i]; used={s['uid'] for s in SPOOLS}; free=[d for d in c['dirs'] if os.path.basename(d) not in used]
                    if not free: return self.send(409,dict(error='Every tag for this color is already used. Add a side to an existing spool instead.'))
                    sp=dict(id=time.time_ns()//1000000,dir=free[0],uid=os.path.basename(free[0]),type=c['type'],name=c['name'],hex=c['hex'],hex2=c['hex2'],sides=0,unfinished=False); SPOOLS.append(sp)
                JOB.update(running=True,lines=[],result='',held=None,spool=sp['id']); save()
            threading.Thread(target=work,args=(sp,reuse)).start(); self.send(200,dict(spool=sp['id']))
        except (ValueError,KeyError,StopIteration,AssertionError,TypeError,AttributeError): self.send(400,dict(error='Bad request'))
if __name__=='__main__':
    url=f'http://127.0.0.1:{PORT}'
    if not CAT: sys.exit('The tag library is missing. Run ./install.sh first.')
    try: srv=ThreadingHTTPServer(('127.0.0.1',PORT),S)
    except OSError: print('Already running at',url); webbrowser.open(url); sys.exit()
    print(f'AMS tag writer: {url}  ({len(CAT)} colors). Close this window to quit.',flush=True)
    if not os.environ.get('AMS_SIM'): webbrowser.open(url)
    srv.serve_forever()
