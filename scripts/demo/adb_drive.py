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

def find(label, tries=6, bottom=False, exact=False):
    labels = [norm(x) for x in label.split("|") if x.strip()]
    for _ in range(tries):
        if exact:
            hits = [n for n in nodes() if any(l == norm(n["text"].strip()) or l == norm(n["desc"].strip()) for l in labels)]
        else:
            hits = [n for n in nodes() if any(l in norm(n["text"]) or l in norm(n["desc"]) for l in labels)]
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

def app_ok():
    """Lenient focus check for the guard: the app, its keyboard, or a transient null focus is fine."""
    o = adb("shell", "dumpsys", "window", out=True) or ""
    for line in o.splitlines():
        if "mCurrentFocus" in line:
            return (PKG in line or "InputMethod" in line or "null" in line) if PKG else True
    return True

def ime_shown():
    o = adb("shell", "dumpsys", "input_method", out=True) or ""
    return "mInputShown=true" in o or "isInputViewShown=true" in o

def close_ime():
    """Close the soft keyboard only if it is showing; a blind BACK would leave the app."""
    if ime_shown():
        adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.8)
        if not app_ok():
            print("BACK left the app; relaunching", flush=True)
            adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(3)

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
        time.sleep(1.5)
        if app_ok(): return True
        ns = nodes()
        w = [x for x in ns if x["text"] == "Wait" or x["desc"] == "Wait"]
        if w: tap(w[0]); print("dismissed ANR (Wait)", flush=True); time.sleep(3); continue
        fl = [l.strip() for l in (adb("shell", "dumpsys", "window", out=True) or "").splitlines() if "mCurrentFocus" in l]
        print("RECOVER app not focused", why, fl[:1], flush=True)
        adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
        time.sleep(5)
    return app_focused()

_steps = json.load(open(sys.argv[1]))
_i = 0
_search_retry = 0
_last_open = ""
while _i < len(_steps):
    s = _steps[_i]; _i += 1
    if PKG and not ("wait" in s or "mark" in s or "pick" in s) and not app_ok():
        recover(str(list(s.values())[0])[:30])
    if "wait" in s:
        time.sleep(s["wait"])
    elif "mark" in s:
        print("MARK", s["mark"], "app_focused=%s" % app_focused(), flush=True)
        shot(s["mark"])
    elif "pick" in s:
        name = s["pick"]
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
        def poll(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                c = cands()
                if c: return c[0]
                time.sleep(1.0)
            return None
        def picker_open():
            return not app_focused()
        def try_select(n):
            """dpad first (the strategy that works), then the others."""
            strategies = [
                ("dpad", lambda: (adb("shell", "input", "keyevent", "KEYCODE_DPAD_DOWN"), time.sleep(0.6), adb("shell", "input", "keyevent", "KEYCODE_DPAD_CENTER"))),
                ("shortpress", lambda: n and adb("shell", "input", "swipe", str(n["cx"]), str(n["cy"]), str(n["cx"]), str(n["cy"]), "60")),
                ("touchscreen", lambda: n and adb("shell", "input", "touchscreen", "tap", str(n["cx"]), str(n["cy"]))),
                ("enter", lambda: adb("shell", "input", "keyevent", "KEYCODE_ENTER")),
                ("retap", lambda: n and tap(n)),
            ]
            for nm, fn in strategies:
                print("strategy", nm, flush=True)
                fn(); time.sleep(3)
                if app_focused():
                    print("picker closed via", nm, flush=True); return True
            return False
        ok = False
        for attempt in range(3):
            if attempt:
                # leave whatever state the picker is in, then reopen it from the app
                for _ in range(5):
                    if app_focused(): break
                    adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
                print("PICK retry", attempt, "app_focused=%s" % app_focused(), flush=True)
                if _last_open:
                    o = find(_last_open, tries=3)
                    if o: tap(o); time.sleep(4)
            # Stay in the opening view (Recent) first and give MediaStore time to list the file.
            n = poll(30 if attempt == 0 else 20)
            if not n:
                # Not listed: go to Downloads and wait again (the listing loads slowly).
                if not find("Downloads", tries=1):
                    r = find("Show roots", tries=1)
                    if r: tap(r); time.sleep(2)
                r = find("Downloads", tries=2)
                if r: tap(r); print("root Downloads", flush=True)
                n = poll(25)
            dumpnodes("picker-" + name)
            empty = any("no items" in (x["text"] + x["desc"]).lower() for x in nodes())
            if not n and empty:
                print("picker lists No items (attempt %d)" % attempt, flush=True)
                print(adb("shell", "ls", "-l", "/sdcard/Download", "/sdcard/Pictures", out=True) or "", flush=True)
                shot("picker-empty-%d" % attempt)
                if attempt < 2:
                    time.sleep(5)
                    continue          # back out, reopen the picker, give the index time
                print("still empty on the last attempt: trying blind dpad anyway", flush=True)
            print("picking node" if n else "MISSING pick node (blind dpad)", name, flush=True)
            if n: tap(n); time.sleep(2.5)
            if app_focused() or try_select(n):
                ok = True; break
            shot("picker-stuck-%d" % attempt)
        if not ok:
            print("PICKER STILL OPEN", flush=True)
            for _ in range(5):
                if app_focused(): break
                adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
        time.sleep(1.0)
    elif "lang" in s:
        # {"lang": [wanted_label, toggle_label]}: if the wanted (English) label is not on screen,
        # tap the toggle once and verify. Never loops back and forth.
        want, tog = s["lang"][0], s["lang"][1]
        if find(want, tries=2): print("lang ok", want, flush=True)
        else:
            tn = find(tog, tries=2, exact=True)
            if tn: tap(tn); time.sleep(2.5)
            print("lang toggled" if tn else "LANG no toggle", "->", "ok" if find(want, tries=2) else "still missing", flush=True)
    elif "tap" in s:
        n = find(s["tap"], tries=2 if s.get("scroll") else 6, bottom=bool(s.get("bottom")), exact=bool(s.get("exact")))
        for _ in range(5 if s.get("scroll") else 0):
            if n: break
            adb("shell", "input", "swipe", str(W//2), str(int(H*.75)), str(W//2), str(int(H*.35)), "400")
            time.sleep(1.2)
            n = find(s["tap"], tries=1, exact=bool(s.get("exact")))
        if n: tap(n); print("tapped", s["tap"], flush=True); _last_open = s["tap"]
        else: print("MISSING tap", s["tap"], [(x["text"] or x["desc"])[:30] for x in nodes() if x["text"] or x["desc"]][:25], flush=True)
        time.sleep(s.get("settle", 1.8))
        if str(s.get("tap")).startswith("Search") and PKG and not app_focused() and _search_retry < 3:
            _search_retry += 1
            print("Search lost focus; recovering and retrying", flush=True)
            if recover("after-search"):
                _i = max(0, _i - 3)   # re-run clear/type/wait + Search
    elif "type" in s:
        label, text = s["type"][:2]
        idx = s["type"][2] if len(s["type"]) > 2 else 0
        def field():
            ed = [x for x in nodes() if "EditText" in x["cls"]]
            if ed: return ed[idx] if len(ed) > idx else ed[0], ed
            return find(label, tries=3), ed
        def field_text():
            return [x["text"] for x in nodes() if "EditText" in x["cls"]]
        adb("shell", "settings", "put", "secure", "show_ime_with_hard_keyboard", "1")
        done = False
        for attempt in range(4):
            n, ed = field()
            if not n: print("MISSING field", label, flush=True); break
            tap(n); time.sleep(1.5)
            if not ime_shown():
                tap(n); time.sleep(1.5)       # second tap opens the IME if the first only focused
            print("ime_shown=%s" % ime_shown(), "attempt", attempt, flush=True)
            if attempt >= 2:
                for ch in text:               # per-character key events
                    adb("shell", "input", "text", "%s" if ch == " " else ch); time.sleep(0.05)
            else:
                adb("shell", "input", "text", text.replace(" ", "%s"))
            time.sleep(1.0)
            ft = field_text()
            key = norm(text.split()[0])
            if any(key in norm(t) for t in ft):
                done = True; print("field filled:", [t[:40] for t in ft], flush=True); break
            print("field empty after typing", ft, "-> retry", flush=True)
            shot("type-fail-%d" % attempt)
        close_ime(); print("typed into" if done else "TYPING FAILED", label, flush=True)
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
            time.sleep(0.5); close_ime(); print("cleared", label, flush=True)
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
