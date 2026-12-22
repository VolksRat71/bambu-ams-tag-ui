"""python3 test_tags.py : drives the app and writer against a simulated chip that drops 15% of commands."""
import json,os,shutil,subprocess,sys,tempfile,time,urllib.request,urllib.error
H=os.path.dirname(os.path.abspath(__file__)); T=tempfile.mkdtemp(); CH=T+'/chip.json'
open(T+'/pm3','w').write('#!'+sys.executable+'''
import json,os,random,re,sys
p=os.environ['AMS_SIM']; c=json.load(open(p)); F='F'*12
for q in sys.argv[2].split('; '):
    if random.random()<c['drop']: print("[#] Can't select card"); continue
    m=c['m']; U=m[0][:8]
    if 'reader' in q: print('[+]  UID: '+' '.join(U[i:i+2] for i in (0,2,4,6))+' ')
    elif 'info' in q: print('[+] Magic capabilities... Gen 2 / CUID')
    else:
        b=int(re.search(r'--blk (\\d+)',q)[1]); k=re.search(r'-k (\\w+)',q)[1]; t=m[b//4*4+3]; isb=' -b ' in q
        if k!=(t[20:] if isb else t[:12]): print('[#] Auth error'); continue
        lock=t[12:20]=='87878769'
        if 'rdbl' in q:
            h=m[b] if b%4!=3 else '0'*12+t[12:20]+'0'*12
            print('[=]  %d | %s | x'%(b,' '.join(h[i:i+2] for i in range(0,32,2))))
        elif lock: print('[-] Write ( fail )')
        else: m[b]=re.search(r'-d (\\w+)',q)[1].upper(); print('[+] Write ( ok )')
json.dump(c,open(p,'w'))
'''); os.chmod(T+'/pm3',0o755)
def chip(uid='11223344',drop=.15):
    m=['0'*32]*64; b=bytes.fromhex(uid); m[0]=(uid+'%02x'%(b[0]^b[1]^b[2]^b[3])+'080400'+'0'*16).upper()
    for s in range(16): m[s*4+3]='F'*12+'FF078069'+'F'*12
    json.dump(dict(m=m,drop=drop),open(CH,'w'))
def test_pin():  # the access code is only ever saved for the printer that was pinned
    import app,base64
    saved=[]; pem=lambda b:'-----BEGIN CERTIFICATE-----\n'+base64.b64encode(b).decode()+'\n-----END CERTIFICATE-----\n'
    app.CFG=T+'/cfg'; app.subprocess=type('X',(),dict(run=staticmethod(lambda *a,**k:(saved.append(1),type('R',(),dict(returncode=0)))[1])))
    A,B='A'*15,'B'*15; real=app.ssl.get_server_certificate; live={}; app.ssl.get_server_certificate=lambda a,timeout:pem(live['c'])
    def go(ip,sn,c):
        live['c']=c; n=len(saved)
        try: app.printer(dict(ip=ip,serial=sn,code='12345678'))
        except app.WrongPrinter: assert len(saved)==n; return False
        return json.load(open(T+'/cfg/printer.json'))==dict(ip=ip,serial=sn)
    assert not go('192.168.1.9',A,b'someone else')                    # first use: must carry the serial
    assert go('192.168.1.9',A,b'x'+A.encode()) and go('192.168.1.8',A,b'x'+A.encode())  # same printer, new address
    assert not go('192.168.1.7',A,b'fake'+A.encode())                 # same serial, different certificate
    assert json.load(open(T+'/cfg/printer.json'))['ip']=='192.168.1.8'
    assert go('192.168.1.6',B,b'x'+B.encode())                        # a genuinely different printer
    app.ssl.get_server_certificate=real
test_pin()
env=dict(os.environ,PATH=T+':'+os.environ['PATH'],AMS_SIM=CH,AMS_PORT='8738',AMS_STATE=T+'/s.json'); U='http://127.0.0.1:8738'
def req(path,body=None,**h):
    r=urllib.request.Request(U+path,None if body is None else json.dumps(body).encode(),{'Content-Type':'application/json','Origin':U,**h})
    try: x=urllib.request.urlopen(r); return x.status,json.load(x)
    except urllib.error.HTTPError as e: return e.code,None
def run(body):
    assert req('/write',body)[0]==200
    while (s:=req('/state')[1])['job']['running']: time.sleep(.1)
    return s
srv=subprocess.Popen([sys.executable,H+'/app.py'],env=env,stdout=subprocess.DEVNULL)
try:
    for _ in range(100):
        try: cat=req('/catalog')[1]; break
        except OSError: time.sleep(.1)
    i=next(n for n,c in enumerate(cat) if c['name']=='Beige' and c['type']=='PLA Basic')
    chip(); s=run({'color':i}); assert s['job']['result']=='PASS',s; a=s['spools'][0]; assert a['sides']==1,s
    dump=open(f"{a['dir']}/hf-mf-{a['uid']}-dump.bin",'rb').read().hex().upper(); assert ''.join(json.load(open(CH))['m'])==dump
    s=run({'spool':a['id']}); assert s['job']['result']=='ALREADY' and s['spools'][0]['sides']==1,s   # same chip left on
    s=run({'color':i}); assert 'already holds PLA Basic Beige' in s['job']['result'] and len(s['spools'])==1,s           # never overwrite a finished chip
    chip('55667788'); s=run({'spool':a['id']}); assert s['spools'][0]['sides']==2; assert ''.join(json.load(open(CH))['m'])==dump
    chip('99AABBCC'); s=run({'color':i}); assert s['spools'][0]['uid']!=a['uid']                       # new spool, new ID
    chip(drop=1); s=run({'color':i}); assert 'no chip' in s['job']['result'] and len(s['spools'])==2
    assert req('/write',{'color':i},Origin='http://evil.example')[0]==403 and req('/catalog',Host='evil.example')[0]==403 and req('/write',{'color':99999})[0]==400
    for bad in ({'ip':'8.8.8.8','serial':'A'*15,'code':'12345678'},{'ip':'192.168.1.9','serial':'A'*15,'code':'1234 -x y'},{'ip':5}): assert req('/printer',bad)[0]==400
    assert req('/printer',{'ip':'192.168.1.9'},Origin='http://evil.example')[0]==403
    print('all tests pass')
finally: srv.kill(); shutil.rmtree(T)
