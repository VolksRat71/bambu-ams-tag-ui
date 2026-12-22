"""The Mac app: the wizard in its own window. Quitting it stops the local server."""
import json,os,sys,threading,urllib.request
H=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,H)
import app,webview
from AppKit import NSApplication,NSBundle,NSImage
url=f'http://127.0.0.1:{app.PORT}'; mine=True
if not app.CAT: sys.exit('The tag library is missing. Run ./install.sh first.')
try: srv=app.ThreadingHTTPServer(('127.0.0.1',app.PORT),app.S); threading.Thread(target=srv.serve_forever,daemon=True).start()
except OSError:
    mine=False; json.load(urllib.request.urlopen(url+'/state',timeout=5))['spools']  # already open elsewhere: show that one
NSBundle.mainBundle().infoDictionary()['CFBundleName']='AMS Tag Writer'
NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(H+'/mac/icon.icns'))
w=webview.create_window('AMS Tag Writer',url,width=1080,height=860,min_size=(420,560))
def closing():
    if mine and app.JOB['running']:  # quitting mid-write would lose track of a half-written chip
        threading.Thread(target=w.evaluate_js,args=("say('Still writing. Wait for it to finish before you quit.','bad')",)).start(); return False
w.events.closing+=closing
print('window open',url,'mine',mine,flush=True)
webview.start(private_mode=False,storage_path=os.path.expanduser('~/Library/Application Support/AMS Tag Writer'))
