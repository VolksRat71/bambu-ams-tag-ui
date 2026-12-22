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
    elif 'info' in q:
            k=re.search(r'-k (\\w+)',q); k=k[1] if k else F  # like a real chip: a locked one does not say it is rewritable
            print('[+] Magic capabilities... Gen 2 / CUID' if c['cuid'] and k==m[3][:12] and m[3][12:20]!='87878769' else '[=] <n/a>')
    else:
        b=int(re.search(r'--blk (\\d+)',q)[1]); k=re.search(r'-k (\\w+)',q)[1]; t=m[b//4*4+3]; isb=' -b ' in q
        if k!=(t[20:] if isb else t[:12]): print('[#] Auth error'); continue
        lock=t[12:20]=='87878769'
        if 'rdbl' in q:
            h=m[b] if b%4!=3 else '0'*12+t[12:20]+'0'*12
            print('[=]  %d | %s | x'%(b,' '.join(h[i:i+2] for i in range(0,32,2))))
        elif b%4==3 and lock and isb: m[b]=t[:12]+re.search(r'-d (\\w+)',q)[1].upper()[12:20]+t[20:]; print('[+] Write ( ok )')  # key B may change the access bits only
        elif lock or isb or (b==0 and not c['cuid']): print('[-] Write ( fail )')
        else: m[b]=re.search(r'-d (\\w+)',q)[1].upper(); print('[+] Write ( ok )')
json.dump(c,open(p,'w'))
'''); os.chmod(T+'/pm3',0o755)
def chip(uid='11223344',drop=.15,cuid=True):
    m=['0'*32]*64; b=bytes.fromhex(uid); m[0]=(uid+'%02x'%(b[0]^b[1]^b[2]^b[3])+'080400'+'0'*16).upper()
    for s in range(16): m[s*4+3]='F'*12+'FF078069'+'F'*12
    json.dump(dict(m=m,drop=drop,cuid=cuid),open(CH,'w'))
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
    import app; full=lambda s:open(f"{app.tag(s['uid'])[1]}/hf-mf-{s['uid']}-dump.bin",'rb').read().hex().upper(); dump=full(a); assert ''.join(json.load(open(CH))['m'])==dump
    s=run({'spool':a['id']}); assert s['job']['result']=='ALREADY' and s['spools'][0]['sides']==1,s   # same chip left on
    s=run({'color':i}); assert 'already holds PLA Basic Beige' in s['job']['result'] and len(s['spools'])==1,s           # never overwrite a finished chip
    chip('55667788'); s=run({'spool':a['id']}); assert s['spools'][0]['sides']==2; assert ''.join(json.load(open(CH))['m'])==dump
    chip('99AABBCC'); s=run({'color':i}); assert s['spools'][0]['uid']!=a['uid']                       # new spool, new ID
    # reuse: a finished Beige chip becomes another filament, and Beige loses one chip
    mem=lambda:''.join(json.load(open(CH))['m'])
    def setchip(**k): c=json.load(open(CH)); c.update(k); json.dump(c,open(CH,'w'))
    def put(s,**k): x=full(s); setchip(m=[x[n:n+32] for n in range(0,2048,32)],**k)
    get=lambda s,id:next((p for p in s['spools'] if p['id']==id),None)
    g=next(n for n,c in enumerate(cat) if c['name']=='Black' and c['type']=='ASA')
    assert a['need']==2 and req('/write',{'color':g,'need':3})[0]==400
    put(a); s=run({'color':g}); assert s['job']['held']==a['uid'] and 'already holds PLA Basic Beige' in s['job']['result'] and mem()==full(a) and len(s['spools'])==2,s
    s=run({'color':g,'reuse':a['uid']}); assert s['job']['result']=='PASS',s; n=s['spools'][0]
    assert n['type']=='ASA' and n['sides']==1 and 'reuse' not in n and get(s,a['id'])['sides']==get(s,a['id'])['need']==1 and mem()==full(n),s
    put(a,cuid=False); s=run({'spool':n['id'],'reuse':a['uid']})                                       # a real Bambu tag is put back as it was
    assert 'left as it was' in s['job']['result'] and mem()==full(a) and get(s,a['id'])['sides']==1 and get(s,n['id'])['sides']==1,s
    put(a,cuid=True); c=json.load(open(CH)); f=c['m'][7]                                                # interrupted: some sectors blank, one open, the rest still locked
    for q in (0,2,5): c['m'][q*4+3]='F'*12+'FF078069'+'F'*12
    c['m'][7]=f[:12]+'FF078069'+f[20:]; json.dump(c,open(CH,'w'))
    s=run({'spool':n['id'],'reuse':a['uid']}); assert s['job']['result']=='PASS' and mem()==full(n) and get(s,n['id'])['sides']==2 and not get(s,a['id']),s  # Beige has no chips left
    assert req('/write',{'color':g,'reuse':'../../x'})[0]==400 and req('/write',{'color':g,'reuse':5})[0]==400
    chip(drop=1); s=run({'color':i}); assert 'no chip' in s['job']['result'] and len(s['spools'])==2
    assert req('/write',{'color':i},Origin='http://evil.example')[0]==403 and req('/catalog',Host='evil.example')[0]==403 and req('/write',{'color':99999})[0]==400
    for bad in ({'ip':'8.8.8.8','serial':'A'*15,'code':'12345678'},{'ip':'192.168.1.9','serial':'A'*15,'code':'1234 -x y'},{'ip':5}): assert req('/printer',bad)[0]==400
    assert req('/printer',{'ip':'192.168.1.9'},Origin='http://evil.example')[0]==403
    print('all tests pass')
finally: srv.kill(); shutil.rmtree(T)
