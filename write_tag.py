"""Clone a Bambu dump to a CUID tag, tolerating dropouts: write, read back, retry; lock a sector only once its data is verified. Safe to rerun."""
import glob,os,re,shutil,subprocess,sys,time
F='F'*12; T0=time.time(); LIMIT=95
wrote=0
def pm3(cmds):
    global wrote
    if not cmds: return ''
    out=subprocess.run(['pm3','-c','; '.join(cmds)],capture_output=True,text=True,timeout=60).stdout
    if 'hf mf wrbl' in cmds[0]: wrote+=len(re.findall(r'Write \( ?ok ?\)',out))
    return out
def die(m): print(m,flush=True); sys.exit(1)
def say(*a): print(*a,flush=True)
if not os.environ.get('AMS_SIM'):
    if not shutil.which('pm3'): die('STOP: the Proxmark software is not installed. Run ./install.sh')
    if not glob.glob('/dev/tty.usbmodem*'): die('STOP: Proxmark is not plugged in')
    if subprocess.run(['pgrep','-f','bin/proxmark3 '],capture_output=True).stdout: die('STOP: another window is using the Proxmark')
dp=glob.glob(glob.escape(sys.argv[1])+'/hf-mf-*-dump.bin')[0]; D=open(dp,'rb').read(); K=open(dp.replace('-dump.bin','-key.bin'),'rb').read()
assert len(D)==1024 and len(K)==192 and D[0]^D[1]^D[2]^D[3]==D[4]
assert all(D[s*64+54:s*64+58].hex()=='87878769' for s in range(16))
blk=lambda b:D[b*16:b*16+16].hex().upper()
A=lambda s:K[s*6:s*6+6].hex().upper(); B=lambda s:K[96+s*6:102+s*6].hex().upper()
target=D[:4].hex().upper()
def read(bs,key,flag=''):
    out=pm3([f'hf mf rdbl --blk {b} {flag} -k {key(b//4)}' for b in bs]); got={}
    for b,h in re.findall(r'^\[=\]\s+(\d+) \| ((?:[0-9A-F]{2} ){16})',out,re.M): got[int(b)]=h.replace(' ','')
    return got
def uids(): return set(re.findall(r'UID: ((?:[0-9A-F]{2} ){4})',pm3(['hf 14a reader']*8)))
u=uids()
if not u: die('STOP: no chip found. Put one flat on the HF antenna')
if len(u)>1: die('STOP: more than one chip seen. Move the others away')
u=u.pop().replace(' ',''); say('tag',u)
if u!=target:
    for _ in range(6):
        i=pm3(['hf mf info'])
        if 'Gen 2 / CUID' in i: break
    else: die('STOP: could not confirm this is a CUID chip. Nudge it and retry')
    blank=set()
    for _ in range(6):
        blank|=set(read([s*4+3 for s in range(16) if s*4+3 not in blank],lambda s:F))
        if len(blank)==16: break
    if len(blank)<16: die(f'STOP: chip is already used, or not reading well ({len(blank)}/16 sectors blank)')
data=[b for b in range(1,64) if b%4!=3]; ok=set(); locked=set()
def timeup():
    if time.time()-T0>LIMIT: die(f'NOT FINISHED: {len(ok)}/48 data, {len(locked)}/16 locked. Nothing is wrongly locked; rerun.')
def check(bs):
    for key in (lambda s:F, A):
        for b,h in read([b for b in bs if b not in ok],key).items():
            if h==blk(b): ok.add(b)
def fill(bs):
    check(bs)
    while todo:=[b for b in bs if b not in ok]:
        timeup(); pm3([f'hf mf wrbl --blk {b} -k {F} -d {blk(b)}'+(' --force' if b==0 else '') for b in todo]); check(bs)
fill(data); say('data verified',len(ok),'/ 47')
fill([0]); say('UID block verified')
def checklock():
    t=[s*4+3 for s in range(16) if s not in locked]
    if not t: return
    a=read(t,A); b=read(t,B,'-b')
    locked.update(x//4 for x in t if a.get(x,'')[12:20]=='87878769' and x in b)
checklock()
while len(locked)<16:
    timeup(); pm3([f'hf mf wrbl --blk {s*4+3} -k {F} -d {A(s)}87878769{B(s)} --force' for s in range(16) if s not in locked]); checklock()
say('sectors locked, both keys tested',len(locked),'/ 16')
ok.clear()
while len(ok)<48:
    timeup()
    for b,h in read([b for b in [0]+data if b not in ok],A).items():
        if h!=blk(b): die(f'FAIL: block {b} differs')
        ok.add(b)
say('PASS: all 64 blocks match' if wrote else 'ALREADY: this chip was finished before',target,f'({time.time()-T0:.0f}s)')
