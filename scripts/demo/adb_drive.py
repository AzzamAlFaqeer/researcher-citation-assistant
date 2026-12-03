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

W, H = size()
for s in json.load(open(sys.argv[1])):
    if "wait" in s:
        time.sleep(s["wait"])
    elif "mark" in s:
        print("MARK", s["mark"], flush=True)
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
