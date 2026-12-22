"""Build the public guide in docs/ from the app's own page. Run after changing index.html: .venv/bin/python build_site.py"""
import json,os,shutil,app
D=app.H+'/docs'; os.makedirs(D,exist_ok=True); s=open(app.H+'/index.html').read()
assert s.count('const WEB=false')==1
open(D+'/index.html','w').write(s.replace('const WEB=false','const WEB=true'))
json.dump([{k:v for k,v in c.items() if k!='dirs'} for c in app.CAT],open(D+'/catalog.json','w'),separators=(',',':'))
shutil.copy(app.H+'/spool-model/spool.bin',D); open(D+'/.nojekyll','w').close(); print(len(app.CAT),'colors')
