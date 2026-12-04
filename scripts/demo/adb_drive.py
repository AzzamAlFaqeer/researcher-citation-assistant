#!/usr/bin/env python3
"""Drive an installed Android app through adb + uiautomator, no test code in
the app. Flutter exposes widget labels through semantics, which uiautomator
reads as text / content-desc. Usage: adb_drive.py steps.json
Step forms (JSON objects):
  {"wait": 2.0}                       pause (seconds)
  {"tap": "label"}                    tap first node whose text/desc contains label
  {"type": ["field label", "text"]}   tap the field, then type ASCII text
  {"typefirst": "text"}               type into the first EditText on screen
  {"swipe": "up"|"down"}              scroll the screen
  {"back": true}                      Android back
  {"tapxy": [x, y]}
  {"mark": "name"}                    print a marker line into the log
A step that cannot find its target is logged (with visible labels) and skipped.
"""
import json, re, subprocess, sys, time, unicodedata, xml.etree.ElementTree as ET

_INVIS = re.compile('[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u0640]')
def norm(x):
    x = unicodedata.normalize('NFKC', x or '')
    x = ''.join(c for c in unicodedata.normalize('NFD', x) if not unicodedata.combining(c))
    x = re.sub('[\u0622\u0623\u0625]', '\u0627', x).replace('\u0649', '\u064a').replace('\u0629', '\u0647')
    return re.sub(r'[^\w\u00b7]+', '', x).lower()

def adb(*a, out=False):
    r = subprocess.run(["adb", *a], capture_output=True, text=True)
    return r.stdout if out else None

def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb("exec-out", "cat", "/sdcard/ui.xml", out=True) or ""
    try:
        root = ET.fromstring(xml[xml.index("<"):])
    except Exception:
        return []
    res = []
    for n in root.iter("node"):
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds", ""))
        if not m: continue
        x1, y1, x2, y2 = map(int, m.groups())
        res.append({"text": n.get("text", ""), "desc": n.get("content-desc", ""),
                    "cls": n.get("class", ""), "cx": (x1 + x2) // 2, "cy": (y1 + y2) // 2,
                    "w": x2 - x1, "h": y2 - y1})
    return res

def find(label, tries=6, bottom=False):
    for _ in range(tries):
        hits = [n for n in nodes() if norm(label) in norm(n["text"]) or norm(label) in norm(n["desc"])]
        if hits:
            return max(hits, key=lambda n: n["cy"]) if bottom else hits[0]
        time.sleep(1)
    return None

def tap(n):
    adb("shell", "input", "tap", str(n["cx"]), str(n["cy"]))

def size():
    o = adb("shell", "wm", "size", out=True) or ""
    m = re.search(r"(\d+)x(\d+)", o)
    return (int(m.group(1)), int(m.group(2))) if m else (1080, 1920)

import os
PKG = os.environ.get("APP_PKG", "")
OUT = os.environ.get("DEMO_OUT", "")

def app_focused():
    o = adb("shell", "dumpsys", "window", out=True) or ""
    for line in o.splitlines():
        if "mCurrentFocus" in line:
            return (PKG in line) if PKG else True
    return False

def shot(name):
    if not OUT: return
    os.makedirs(os.path.join(OUT, "shots"), exist_ok=True)
    with open(os.path.join(OUT, "shots", name + ".png"), "wb") as f:
        f.write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)

def dumpnodes(name):
    if not OUT: return
    os.makedirs(os.path.join(OUT, "shots"), exist_ok=True)
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    adb("pull", "/sdcard/ui.xml", os.path.join(OUT, "shots", name + ".xml"))

W, H = size()

def recover(why=""):
    """Dismiss ANR dialogs and bring the app back if it lost focus."""
    for _ in range(3):
        if app_focused(): return True
        ns = nodes()
        w = [x for x in ns if x["text"] == "Wait" or x["desc"] == "Wait"]
        if w: tap(w[0]); print("dismissed ANR (Wait)", flush=True); time.sleep(3); continue
        print("RECOVER app not focused", why, flush=True)
        adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
        time.sleep(5)
    return app_focused()

_steps = json.load(open(sys.argv[1]))
_i = 0
_search_retry = 0
while _i < len(_steps):
    s = _steps[_i]; _i += 1
    if PKG and not ("wait" in s or "mark" in s or "pick" in s) and not app_focused():
        recover(str(list(s.values())[0])[:30])
    if "wait" in s:
        time.sleep(s["wait"])
    elif "mark" in s:
        print("MARK", s["mark"], "app_focused=%s" % app_focused(), flush=True)
        shot(s["mark"])
    elif "pick" in s:
        name = s["pick"]
        confirm = s.get("confirm", ["Select", "Open", "Choose", "Done"])
        def cands():
            res = [x for x in nodes() if (norm(name) in norm(x["text"]) or norm(name) in norm(x["desc"]))
                   and "preview" not in x["desc"].lower() and "expand" not in x["desc"].lower()]
            if not res and s.get("any"):
                allx = [x for x in nodes() if s["any"] in (x["text"] + x["desc"]).lower()
                        and "preview" not in x["desc"].lower() and "expand" not in x["desc"].lower()]
                allx.sort(key=lambda x: (x["cy"], x["cx"]))
                i = min(s.get("index", 0), len(allx) - 1)
                res = [allx[i]] if allx and i >= 0 else []
            return res
        n = None
        def poll(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                c = cands()
                if c: return c[0]
                time.sleep(1.5)
            return None
        n = poll(10)
        for rnd in range(3):
            if n: break
            for root in ["Downloads", "Images", "Documents", "Recent"]:
                # open the drawer (if not already open), pick the root, then wait for the slow listing
                if not find(root, tries=1):
                    r = find("Show roots", tries=1)
                    if r: tap(r); time.sleep(2)
                r = find(root, tries=2)
                if r: tap(r); print("root", root, flush=True)
                n = poll(14)
                if n: break
            if n: break
            # last resort this round: search by file name
            sr = find("Search", tries=1)
            if sr:
                tap(sr); time.sleep(1.5)
                adb("shell", "input", "text", name.replace(" ", "%s")[:40]); time.sleep(1)
                adb("shell", "input", "keyevent", "KEYCODE_ENTER")
                n = poll(10)
                if n: print("found via search", flush=True)
        dumpnodes("picker-" + name)
        if not n:
            print("MISSING pick", name, [(x["text"] or x["desc"])[:30] for x in nodes() if x["text"] or x["desc"]][:30], flush=True)
        else:
            print("picking node", (n["text"] or n["desc"])[:40], flush=True)
            tap(n); time.sleep(2.5)
            def _strategies():
                def _dpad():
                    adb("shell", "input", "keyevent", "KEYCODE_DPAD_DOWN"); time.sleep(0.6)
                    adb("shell", "input", "keyevent", "KEYCODE_DPAD_CENTER")
                yield "dpad", _dpad
                yield "shortpress", lambda: adb("shell", "input", "swipe", str(n["cx"]), str(n["cy"]), str(n["cx"]), str(n["cy"]), "60")
                yield "touchscreen", lambda: adb("shell", "input", "touchscreen", "tap", str(n["cx"]), str(n["cy"]))
                yield "mouse", lambda: adb("shell", "input", "mouse", "tap", str(n["cx"]), str(n["cy"]))
                yield "enter", lambda: adb("shell", "input", "keyevent", "KEYCODE_ENTER")
                yield "retap", lambda: tap(n)
                yield "doubletap", lambda: (tap(n), time.sleep(0.15), tap(n))
                yield "leftarea", lambda: adb("shell", "input", "tap", str(n["cx"] - 150), str(max(n["cy"] - 250, 300)))
                def _lp():
                    adb("shell", "input", "swipe", str(n["cx"]), str(n["cy"]), str(n["cx"]), str(n["cy"]), "900"); time.sleep(1.5)
                    for lab in ["Open", "Select", "Done"]:
                        cn = [x for x in nodes() if lab.lower() == (x["text"] + x["desc"]).strip().lower()]
                        if cn: tap(cn[-1]); return
                yield "longpress", _lp
                def _lv():
                    lv = find("List view", tries=1)
                    if lv: tap(lv); time.sleep(1.5)
                    c4 = cands()
                    if c4: tap(c4[0])
                yield "listview", _lv
            _strat = _strategies()
            for attempt in range(14):
                if app_focused(): print("picker closed, app focused", flush=True); break
                if attempt >= 1:
                    try:
                        nm, fn = next(_strat); print("strategy", nm, flush=True); fn(); time.sleep(2.5); shot("strategy-" + nm)
                        if app_focused(): print("picker closed via", nm, flush=True); break
                    except StopIteration: pass
                done = False
                for c2 in confirm:
                    cn = [x for x in nodes() if norm(c2) == norm(x["text"]) or norm(c2) == norm(x["desc"])]
                    if cn: tap(cn[-1]); done = True; print("confirm", c2, flush=True); break
                if not done:
                    c3 = cands()
                    if c3: tap(c3[0])
                time.sleep(2.5)
            else:
                print("PICKER STILL OPEN", flush=True); shot("picker-stuck-" + name)
        time.sleep(1.0)
    elif "tap" in s:
        n = find(s["tap"], tries=2 if s.get("scroll") else 6, bottom=bool(s.get("bottom")))
        for _ in range(5 if s.get("scroll") else 0):
            if n: break
            adb("shell", "input", "swipe", str(W//2), str(int(H*.75)), str(W//2), str(int(H*.35)), "400")
            time.sleep(1.2)
            n = find(s["tap"], tries=1)
        if n: tap(n); print("tapped", s["tap"], flush=True)
        else: print("MISSING tap", s["tap"], [(x["text"] or x["desc"])[:30] for x in nodes() if x["text"] or x["desc"]][:25], flush=True)
        time.sleep(s.get("settle", 1.8))
        if s.get("tap") == "Search" and PKG and not app_focused() and _search_retry < 3:
            _search_retry += 1
            print("Search lost focus; recovering and retrying", flush=True)
            if recover("after-search"):
                _i = max(0, _i - 3)   # re-run clear/type/wait + Search
    elif "type" in s:
        label, text = s["type"][:2]
        idx = s["type"][2] if len(s["type"]) > 2 else 0
        n = find(label, tries=3)
        if not n:
            ed = [x for x in nodes() if "EditText" in x["cls"]]
            n = ed[idx] if len(ed) > idx else None
        if n:
            tap(n); time.sleep(0.6)
            adb("shell", "input", "text", text.replace(" ", "%s"))
            adb("shell", "input", "keyevent", "KEYCODE_BACK"); print("typed into", label, flush=True)
        else: print("MISSING field", label, flush=True)
        time.sleep(1.0)
    elif "clear" in s:
        label = s["clear"][0]; idx = s["clear"][1] if len(s["clear"]) > 1 else 0
        n = find(label, tries=3)
        if not n:
            ed = [x for x in nodes() if "EditText" in x["cls"]]
            n = ed[idx] if len(ed) > idx else None
        if n:
            tap(n); time.sleep(0.6)
            adb("shell", "input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * 70))
            adb("shell", "input", "keyevent", "KEYCODE_BACK"); print("cleared", label, flush=True)
        else: print("MISSING clear", label, flush=True)
        time.sleep(1.0)
    elif "typefirst" in s:
        e = [n for n in nodes() if "EditText" in n["cls"]]
        if e:
            tap(e[0]); time.sleep(0.6)
            adb("shell", "input", "text", s["typefirst"].replace(" ", "%s"))
            adb("shell", "input", "keyevent", "KEYCODE_BACK")
        else: print("MISSING EditText", flush=True)
        time.sleep(1.0)
    elif "swipe" in s:
        a, b = (int(H*.7), int(H*.3)) if s["swipe"] == "up" else (int(H*.3), int(H*.7))
        adb("shell", "input", "swipe", str(W//2), str(a), str(W//2), str(b), "500")
        time.sleep(1.5)
    elif "back" in s:
        adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
    elif "tapxy" in s:
        adb("shell", "input", "tap", str(s["tapxy"][0]), str(s["tapxy"][1])); time.sleep(1.5)
