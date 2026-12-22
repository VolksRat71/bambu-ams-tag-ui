"""Print the AMS slots as JSON, read over the local network (no cloud).

Printer IP and serial: ~/.config/p1s/printer.json. Its pinned certificate: ~/.config/p1s/p1s_cert.pem.
Access code: macOS Keychain, item bambu-p1s-access-code. The app's Connect step saves all three."""
import json, os, ssl, subprocess, sys, time
import paho.mqtt.client as mqtt

CFG_DIR = os.path.expanduser("~/.config/p1s")
try:
    _cfg = json.load(open(os.path.join(CFG_DIR, "printer.json")))      # {"ip": "...", "serial": "..."}: your printer
except FileNotFoundError:
    sys.exit("Add your printer in the Connect step first.")
IP, SN = _cfg["ip"], _cfg["serial"]
# The printer's own certificate is the only trust anchor for the MQTT TLS
# handshake, so the access code is only ever sent to that printer. If the printer is reset or replaced, re-fetch:
#   echo | openssl s_client -connect <printer-ip>:8883 | openssl x509 > ~/.config/p1s/p1s_cert.pem
CERT = os.path.join(CFG_DIR, "p1s_cert.pem")
try:
    code = subprocess.run(["security", "find-generic-password", "-a", "bblp", "-s", "bambu-p1s-access-code", "-w"],
                          capture_output=True, text=True, check=True).stdout.strip()
except subprocess.CalledProcessError:
    sys.exit("The access code is missing. Add your printer again in the Connect step.")
ctx = ssl.create_default_context(cafile=CERT)
ctx.check_hostname = False                      # the cert names the serial, not the IP; the pin is the check
ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN  # trust the pinned leaf itself
got = {}

def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{SN}/report")
    c.publish(f"device/{SN}/request", json.dumps({"pushing": {"sequence_id": "1", "command": "pushall"}}))

def on_message(c, u, m):
    d = json.loads(m.payload).get("print", {})
    got.update(d)   # the pushall reply carries everything; deltas only add to it

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", code)
c.tls_set_context(ctx)
c.on_connect, c.on_message = on_connect, on_message
try:
    c.connect(IP, 8883)
except ssl.SSLCertVerificationError:
    sys.exit("printer certificate doesn't match the pinned one; not sending the access code. Only if you reset or repaired it yourself: delete ~/.config/p1s/p1s_cert.pem and connect again.")
except OSError as e:
    sys.exit("macOS is blocking the app from your network. Turn on AMS Tag Writer in System Settings, Privacy & Security, Local Network." if e.errno == 65 else "could not reach the printer. Check that it is on, and on the same network.")
c.loop_start()
t = time.time()
while not ("gcode_state" in got and "ams" in got) and time.time() - t < 15:
    time.sleep(0.3)
c.loop_stop()
if "gcode_state" not in got:
    sys.exit("no report in 15 s: wrong code, printer asleep, or not on the LAN")
if "ams" not in got:
    print("(no AMS data in the reply; slots unknown)")
print(json.dumps([dict(slot=f"A{int(a['id']) * 4 + int(t['id']) + 1}" if int(a['id']) == 0 else f"AMS {int(a['id']) + 1}, slot {int(t['id']) + 1}",
    empty=not t.get('tray_type'), type=t.get('tray_sub_brands') or t.get('tray_type') or '', hex='#' + (t.get('tray_color') or '')[:6],
    uid=(t.get('tag_uid') or '').strip('0') and t['tag_uid'][:8]) for a in got.get('ams', {}).get('ams', []) for t in a.get('tray', [])]))
