"""The Mac app: the wizard in its own window. Quitting it stops the local server."""
import os,runpy,subprocess,sys,threading
if len(sys.argv)>2 and sys.argv[1]=='--run' and sys.argv[2] in ('ams','write_tag'):  # the downloaded app has no separate Python, so it runs its helpers itself
    script=os.path.join(sys._MEIPASS,sys.argv[2]+'.py'); sys.argv=[script,*sys.argv[3:]]; runpy.run_path(script,run_name='__main__'); sys.exit()
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app,webview
from AppKit import NSApplication,NSBundle,NSImage
if app.FROZEN: os.environ['PATH']=os.path.join(NSBundle.mainBundle().resourcePath(),'bin')+':/usr/bin:/bin:/usr/sbin:/sbin'  # the Proxmark program that ships in the app
url=f'http://127.0.0.1:{app.PORT}'
try: srv=app.ThreadingHTTPServer(('127.0.0.1',app.PORT),app.S); threading.Thread(target=srv.serve_forever,daemon=True).start()
except OSError:  # never show a page this app did not start: it could be anything, asking for the access code
    subprocess.run(['osascript','-e','display alert "AMS Tag Writer is already running" message "Close the other copy first. If it is open in a Terminal window, close that window."'])
    sys.exit('port in use')
NSBundle.mainBundle().infoDictionary()['CFBundleName']='AMS Tag Writer'
if not app.FROZEN: NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(app.H+'/mac/icon.icns'))
page=lambda t,p:f'<!doctype html><meta charset="utf-8"><style>:root{{color-scheme:light dark}}body{{font:17px/1.5 system-ui;display:grid;place-content:center;height:90vh;text-align:center;padding:0 40px;background:light-dark(#f4f4f1,#191a1b)}}h1{{font-size:28px;margin:0 0 8px}}p{{margin:0;max-width:46ch}}</style><h1>{t}</h1><p role="status">{p}</p>'
w=webview.create_window('AMS Tag Writer',url if app.CAT else None,html=None if app.CAT else page('Getting the tag data','About 30 MB, only this once. It can take a minute.'),width=1080,height=860,min_size=(420,560))
def first_run():
    if app.CAT: return
    try: app.get_library(); app.CAT=app.load(); assert app.CAT
    except Exception as e:
        print('tag data:',repr(e),flush=True); return w.load_html(page('Could not get the tag data','Check your internet connection, then quit and open the app again.'))
    w.load_url(url)
def closing():
    if app.JOB['running']:  # quitting mid-write would lose track of a half-written chip
        threading.Thread(target=w.evaluate_js,args=("say('Still writing. Wait for it to finish before you quit.','bad')",)).start(); return False
w.events.closing+=closing
print('window open',url,flush=True)
webview.start(first_run,private_mode=False,storage_path=os.path.expanduser('~/Library/Application Support/AMS Tag Writer'))
