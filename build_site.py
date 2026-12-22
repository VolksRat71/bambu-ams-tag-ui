"""Build the public guide in docs/ from the app's own page. Run after changing index.html: .venv/bin/python build_site.py"""
import datetime,json,os,shutil,app
D=app.H+'/docs'; os.makedirs(D,exist_ok=True); s=open(app.H+'/index.html').read()
URL='https://volksrat71.github.io/bambu-ams-tag-ui/'; REPO='https://github.com/VolksRat71/bambu-ams-tag-ui'
TITLE='Bambu AMS RFID tags for third-party filament: step-by-step guide'
DESC='Make a Bambu Lab AMS recognize any filament spool. What RFID chips and writer to buy, how to match your color, and exactly where to stick each tag.'
HEAD=f'''<meta name="description" content="{DESC}"><title>{TITLE}</title><link rel="canonical" href="{URL}">
<meta property="og:type" content="website"><meta property="og:url" content="{URL}"><meta property="og:title" content="{TITLE}"><meta property="og:description" content="{DESC}"><meta property="og:image" content="{URL}preview.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">'''
FAQ=[('Can the Bambu AMS recognize third-party filament?','Yes, if the spool carries an exact copy of a real Bambu tag. The AMS then fills in the filament type and color by itself. You pick the closest match from the colors Bambu sells.'),
('Which RFID chips work in the AMS?','MIFARE Classic 1K stickers of the type called CUID or Gen 2, 25 mm across. Gen 1 chips are rejected, and NTAG213, 215 and 216 are a different kind of chip.'),
('Where does the RFID tag go on the spool?','The center of the chip sits 56 mm from the center of the hole. On a spool with a 55 mm hole and a 25 mm chip, that leaves a 16 mm gap between the hole and the chip.'),
('Do I need a tag on both sides?','Only if you want to use any slot. Slots 1 and 3 read the right side of the spool, and slots 2 and 4 read the left.'),
('Can I make a tag with a custom color?','No. Bambu signs the data on its tags, so only exact copies work.'),
('Does it work on Windows or Linux?','Not yet. This guide works in any browser, but the app that writes the chips needs a Mac with an M1 chip or newer.'),
('Can I reuse a chip on a different spool?','Yes, if you wrote it yourself. The app erases it and writes the new filament. Real Bambu tags cannot be changed.'),
('Do I need a Proxmark3?','For this app, yes. A Proxmark3 Easy with Iceman firmware is what it was built and tested with.')]
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:60]); s=s.replace(a,b)
r('const WEB=false','const WEB=true')
i=s.index('<meta name="description"'); j=s.index('</title>')+8; s=s[:i]+HEAD+s[j:]
r('<h1>AMS Tag Writer</h1>',f'<h1>RFID tags for any filament in a Bambu Lab AMS</h1>')
r('You buy it once.</p>','You buy it once.</p><p class="card" style="margin-top:14px"><b>You also need a Mac.</b> The app that writes the chips does not run on Windows or Linux yet, so check this before you buy anything.</p>')
r('</div><div id="foot">','<aside style="margin-top:44px;border-top:1px solid var(--line)"><h2 style="font-size:24px">Common questions</h2>'+''.join(f'<h3 style="margin-top:18px">{q}</h3><p>{a}</p>' for q,a in FAQ)+f'<p class="dim" style="margin-top:24px">Free and open source: <a href="{REPO}">see the code on GitHub</a>. Not made or endorsed by Bambu Lab.</p></aside></div><div id="foot">')
open(D+'/index.html','w').write(s)
json.dump([{k:v for k,v in c.items() if k!='dirs'} for c in app.CAT],open(D+'/catalog.json','w'),separators=(',',':'))
open(D+'/sitemap.xml','w').write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{URL}</loc><lastmod>{datetime.date.today()}</lastmod></url></urlset>\n')
shutil.copy(app.H+'/spool-model/spool.bin',D); open(D+'/.nojekyll','w').close(); print(len(app.CAT),'colors')
