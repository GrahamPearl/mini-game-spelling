#!/usr/bin/env python3
"""CAPS Reading Quest classroom server v1.0 (Python 3.8+, standard library only).

Usage:  python3 server.py [--port 8000] [--data /path/to/data-folder] [--reset-teacher-pin]
Learners open  http://<this-computer>:PORT/      Teacher opens  http://<this-computer>:PORT/teacher
"""
import json, os, sys, time, secrets, hashlib, hmac, socket, threading, shutil, datetime, random, re, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

VERSION = "1.0"
APP = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(APP, "web")

def arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv): return sys.argv[i + 1]
    return default

CFG = {}
if os.path.exists(os.path.join(APP, "config.json")):
    try: CFG = json.load(open(os.path.join(APP, "config.json"), encoding="utf-8"))
    except Exception: print("config.json is not valid JSON and was ignored.")
DATA_DIR = os.path.abspath(arg("--data", CFG.get("data_dir", os.path.join(APP, "data"))))
os.makedirs(DATA_DIR, exist_ok=True)
DATA = os.path.join(DATA_DIR, "data.json"); BANK = os.path.join(DATA_DIR, "bank.json"); LOGF = os.path.join(DATA_DIR, "server.log")
LOCK = threading.RLock(); TOK = {}; FAILS = {}
EDIT = ("name", "cls", "pin", "hl", "fal", "off", "pl")          # learner fields the teacher may edit
MERGE = ("classes", "thr", "assign", "plc", "sba", "comments")    # shared settings the teacher may edit
SEC_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer"}

def log(msg):
    try:
        with open(LOGF, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError: pass

def hpin(pin, salt): return hashlib.sha256((salt + str(pin)).encode()).hexdigest()
def new_data():
    salt = secrets.token_hex(8)
    return {"v": 1, "salt": salt, "pin_hash": hpin("1234", salt), "year": str(datetime.date.today().year), "school": CFG.get("school", ""),
            "classes": [], "learners": [], "thr": {"acc": 50, "days": 14, "hint": 60, "flu": 75}, "assign": [], "plc": {}, "sba": {},
            "comments": {}, "assessments": [], "archive": {}, "badgelib": []}
def load():
    if os.path.exists(DATA):
        with open(DATA, encoding="utf-8") as f: d = json.load(f)
    else: d = new_data()
    for k, v in new_data().items(): d.setdefault(k, v)
    return d
D = load()
def save():
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(D, f)
    os.replace(tmp, DATA)
def backup(reason):
    if not os.path.exists(DATA): return
    bd = os.path.join(DATA_DIR, "backups"); os.makedirs(bd, exist_ok=True)
    shutil.copy2(DATA, os.path.join(bd, "data-%s-%s.json" % (time.strftime("%Y%m%d-%H%M%S"), reason)))
    for old in sorted(os.listdir(bd))[:-40]:
        try: os.remove(os.path.join(bd, old))
        except OSError: pass
def locked(key, limit, window):
    now = time.time(); FAILS[key] = [t for t in FAILS.get(key, []) if now - t < window]; return len(FAILS[key]) >= limit
def fail(key): FAILS.setdefault(key, []).append(time.time())
def mint(role, who, hours):
    now = time.time()
    for k in [k for k, v in TOK.items() if v[2] < now]: TOK.pop(k, None)
    t = secrets.token_hex(16); TOK[t] = (role, who, now + hours * 3600); return t

def me(l):
    grade = next((c["grade"] for c in D["classes"] if c["id"] == l["cls"]), "")
    tr = [l.get("hl", "EN-HL"), l.get("fal")]
    asg = [a for a in D["assign"] if a.get("cls") == l["cls"] and a.get("track") in tr and (not a.get("who") or a["who"] == l["name"])]
    return {"id": l["id"], "name": l["name"], "cls": l["cls"], "grade": grade, "hl": l.get("hl"), "fal": l.get("fal"),
            "stats": l.get("st", {}), "pl": l.get("pl"), "points": l.get("points", 0), "assign": asg, "badges": l.get("badges", []),
            "plc": any(D["plc"].get(l["cls"] + t) for t in tr),
            "assess": [{"id": a["id"], "title": a["title"], "n": len(a["items"]), "limit": a["limit"]} for a in D["assessments"]
                       if a["status"] == "open" and a["cls"] == l["cls"] and a["track"] in tr and l["id"] not in a["results"]]}

def progress(l, b):
    t = b.get("track", "EN-HL")
    if t not in (l.get("hl"), l.get("fal")): return
    if "placed" in b: l["pl"] = max(1, min(12, int(b["placed"]))); return
    lvl = str(max(1, min(12, int(b.get("level", 1)))))
    acc = max(0.0, min(100.0, float(b.get("acc", 0)))); sec = max(0.0, min(3600.0, float(b.get("sec", 0))))
    hints = max(0, min(3, int(b.get("hints", 0)))); mist = max(0, min(50, int(b.get("mistakes", 0)))); used = 1 if hints else 0
    s = l.setdefault("st", {}).setdefault(t, {}).setdefault(lvl, {"n": 0, "acc": 0, "sec": 0, "hints": 0})
    s["acc"] = (s["acc"] * s["n"] + acc) / (s["n"] + 1); s["sec"] = (s["sec"] * s["n"] + sec) / (s["n"] + 1)
    s["n"] += 1; s["hints"] += used
    l.setdefault("lv", {}).setdefault(t, {})[lvl] = round(s["acc"])
    l["att"] = l.get("att", 0) + 1; l["hu"] = l.get("hu", 0) + used
    l["hint"] = round(100 * l["hu"] / l["att"]); l["last"] = datetime.date.today().isoformat()
    l["points"] = l.get("points", 0) + max(0, min(500, int(b.get("earned", 0))))
    h = l.setdefault("hist", []); h.append({"d": time.strftime("%Y-%m-%d %H:%M"), "t": t, "l": int(lvl), "a": round(acc), "s": round(sec), "h": hints, "m": mist, "p": str(b.get("p", ""))[:110]})
    del h[:-80]
    sk = re.sub(r"[^a-z]", "", str(b.get("skill", "")).lower())[:12]
    if sk:
        k = l.setdefault("sk", {})
        if sk in k or len(k) < 20:
            s = k.setdefault(sk, {"n": 0, "acc": 0})
            s["acc"] = (s["acc"] * s["n"] + acc) / (s["n"] + 1); s["n"] += 1

def export():
    d = {k: v for k, v in D.items() if k not in ("pin_hash", "salt", "archive", "badgelib")}
    today = datetime.date.today(); out = []
    for l in D["learners"]:
        x = {k: v for k, v in l.items() if k != "hist"}
        x["days"] = (today - datetime.date.fromisoformat(l["last"])).days if l.get("last") else l.get("days", 0)
        out.append(x)
    d["learners"] = out; d["archiveYears"] = sorted(D["archive"])
    return d

def merge(inc, replace):
    old = {l["id"]: l for l in D["learners"]}; out = []
    for l in inc.get("learners", []):
        if not isinstance(l, dict) or not l.get("id"): continue
        o = old.get(l["id"])
        if replace or not o: nl = dict(l)
        else:
            nl = dict(o); nl.update({k: l[k] for k in EDIT if k in l})
        nl["pin"] = str(nl.get("pin", ""))
        if o and o.get("pin") != nl["pin"]: FAILS.pop("L" + l["id"], None)
        out.append(nl)
    D["learners"] = out
    for k in MERGE:
        if k in inc: D[k] = inc[k]
    if isinstance(inc.get("school"), str): D["school"] = inc["school"][:80]
    save()

def promote(b):
    classes, mv, ny = b.get("classes"), b.get("moves") or {}, str(b.get("year", ""))
    if not (ny.isdigit() and len(ny) == 4): return "Enter the new year as four digits"
    if not isinstance(classes, list): return "Class list missing"
    ids = [c.get("id") for c in classes if isinstance(c, dict)]
    if len(ids) != len(set(ids)) or not all(re.fullmatch(r"Grade [1-7]", str(c.get("grade", ""))) and c.get("id") for c in classes): return "Each class needs a unique name and a grade between 1 and 7"
    active = [l for l in D["learners"] if not l.get("off")]
    for l in active:
        m = mv.get(l["id"])
        if m != "__leave__" and m not in ids: return "No valid destination for " + l["name"]
    backup("pre-promotion")
    D["archive"][D["year"]] = {"year": D["year"], "classes": D["classes"], "sba": D["sba"], "assessments": D["assessments"], "comments": D["comments"],
        "learners": [{k: l.get(k) for k in ("id", "name", "cls", "hl", "fal", "lv", "flu", "fluency", "pl", "points", "att", "hint")} for l in active]}
    for l in active:
        if mv[l["id"]] == "__leave__": l["off"] = True; l["left"] = D["year"]
        else:
            l["cls"] = mv[l["id"]]
            for k in ("days", "hint", "att", "hu", "last", "hist"): l.pop(k, None)
    D["classes"] = classes; D["year"] = ny; D["sba"] = {}; D["assessments"] = []; D["assign"] = []; D["plc"] = {}; D["comments"] = {}
    save(); log("Year-end promotion applied: now " + ny); return None

def norm(t): return re.sub(r"[^a-z0-9' ]", " ", str(t).lower()).split()

def pairs_of(it):  # PHASE3
    # match: "left>right;left>right"   sort: "Bucket:item~item;Bucket:item~item"  ->  [(item, target), ...]
    out = []
    if it["type"] == "match":
        for x in it["answer"].split(";"):
            l, _, r = x.partition(">")
            if l.strip() and r.strip(): out.append((l.strip(), r.strip()))
    else:
        for b in it["answer"].split(";"):
            n, _, rest = b.partition(":")
            out += [(x.strip(), n.strip()) for x in rest.split("~") if x.strip() and n.strip()]
    return out

def mark(it, r):
    """Marks one answer (0..1) on the server so answers never reach the learner's device."""
    t = it["type"]; r = "" if r is None else str(r)
    if t == "tiles": return 1.0 if re.sub(r"[^A-Za-z]", "", r).upper() == it["answer"].upper() else 0.0
    if t == "choice": return 1.0 if r.strip() == it["answer"].strip() else 0.0
    if t == "order":
        a = it["answer"]; want = a.split("~") if "~" in a else a.split(); got = r.split("~") if r else []
        return sum(1 for i, w in enumerate(want) if i < len(got) and got[i] == w) / max(1, len(want))
    if t == "dictation":
        a, b = norm(r), norm(it["answer"])
        return sum(1 for i, w in enumerate(b) if i < len(a) and a[i] == w) / max(1, len(b))
    if t == "proof":
        fx = {x.split(">")[0].lower(): x.split(">")[1].lower() for x in it["answer"].split(";") if ">" in x}
        orig, got = norm(it.get("passage", "")), norm(r)
        right = sum(1 for i, w in enumerate(orig) if w in fx and i < len(got) and got[i] == fx[w])
        bad = sum(1 for i, w in enumerate(orig) if w not in fx and i < len(got) and got[i] != w)
        return max(0.0, (right - bad) / max(1, len(fx)))
    if t in ("match", "sort"):  # PHASE3: partial credit per correct pair
        want = dict(pairs_of(it)); got = {}
        for x in r.split(";"):
            l, _, rt = x.partition(">"); got[l.strip()] = rt.strip()
        return sum(1 for l, rt in want.items() if got.get(l) == rt) / max(1, len(want))
    return 0.0

BANKD = json.load(open(BANK, encoding="utf-8")) if os.path.exists(BANK) else []
def import_bank(text):
    seen = {(i["level"], i["type"], i["prompt"], i.get("passage", ""), i["answer"]): i for i in BANKD}; n = upd = 0
    for ln in text.splitlines():
        p = [x.strip() for x in ln.split("|")]
        if len(p) < 4 or not p[0].isdigit() or not 1 <= int(p[0]) <= 12: continue
        ty = {"c": "choice", "d": "dictation", "p": "proof", "o": "order", "m": "match", "s": "sort"}.get(p[1][:1].lower(), "tiles")  # patch_order, PHASE3
        ans = re.sub(r"[^A-Za-z]", "", p[3]).upper() if ty == "tiles" else p[3]
        wr = [w.strip() for w in re.split(r"[;~]", p[6]) if w.strip()] if len(p) > 6 else []
        psg = p[5].replace("\\n", "\n") if len(p) > 5 else ""
        if not p[2] or not ans or (ty == "choice" and not wr) or (ty in ("match", "sort") and len(pairs_of({"type": ty, "answer": ans})) < 2): continue
        key = (int(p[0]), ty, p[2], psg, ans)
        sk = re.sub(r"[^a-z]", "", (p[7] if len(p) > 7 else "").lower())[:12]
        if key in seen:
            if sk and not seen[key].get("skill"): seen[key]["skill"] = sk; upd += 1
            continue
        n += 1
        seen[key] = {"id": "b" + secrets.token_hex(4), "level": int(p[0]), "type": ty, "prompt": p[2], "answer": ans,
                     "hint": p[4] if len(p) > 4 else "", "passage": psg, "wrong": wr, "skill": sk}
        BANKD.append(seen[key])
    if n or upd:
        with open(BANK, "w", encoding="utf-8") as f: json.dump(BANKD, f)
    return n

SK_HINTS = (("Literal question", "literal"), ("Inference question", "inference"), ("Evaluation question", "evaluation"),
            ("Vocabulary question", "vocab"), ("Main-idea question", "main"), ("Decide using ONLY", "tf"),
            ("Cause-and-effect question", "cause"), ("Point-of-view question", "pov"), ("Fact-or-opinion question", "fact"),
            ("Purpose question", "purpose"), ("Title question", "title"), ("Word-structure question", "morphology"),
            ("Root question", "roots"), ("Register question", "register"))

def skill_of(i):
    if i.get("skill"): return i["skill"]
    h = i.get("hint") or ""
    return next((k for pre, k in SK_HINTS if h.startswith(pre)), "")

def sid(i):                                  # real passages (100+ characters) group their questions into a set
    ps = i.get("passage") or ""
    return hashlib.md5(ps.encode()).hexdigest()[:8] if i["type"] == "choice" and len(ps) >= 100 else ""

def pick(pool, n, keep=True):                # random items; a passage set is never split
    g, units = {}, []
    for i in pool:
        s = sid(i) if keep else ""
        if s:
            if s not in g: g[s] = []; units.append(g[s])
            g[s].append(i)
        else: units.append([i])
    random.shuffle(units); res = []
    for u in units:
        if len(res) >= n: break
        res.extend(u)
    return res

def fluency_extras(r):  # PHASE3: running-record fields from the teacher dashboard; malformed parts are skipped
    x = {}
    try:
        mc = r.get("mc")
        if isinstance(mc, dict): x["mc"] = {k: max(0, min(500, int(mc.get(k, 0)))) for k in ("S", "O", "I", "SC")}
        mis = r.get("mis")
        if isinstance(mis, list): x["mis"] = [{"w": str(m.get("w", ""))[:30], "c": m["c"]} for m in mis[:60] if isinstance(m, dict) and m.get("c") in ("S", "O", "I", "SC")]
        for k, lo, hi in (("retell", 0, 4), ("expr", 1, 4)):
            if k in r: x[k] = max(lo, min(hi, int(r[k])))
        for k in ("rr", "sc", "lvl"):
            if k in r: x[k] = str(r[k])[:20]
        if r.get("note"): x["note"] = str(r["note"])[:200]
    except (ValueError, TypeError, AttributeError): pass
    return x

def tid(h):
    e = TOK.get(h.headers.get("Authorization", "")[7:])
    return e

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj=None, ctype="application/json", raw=None, cache="no-store", extra=None):
        body = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        for k, v in {**SEC_HEADERS, **(extra or {})}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20_000_000: return {}
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}
    def auth(self, role):
        e = TOK.get(self.headers.get("Authorization", "")[7:])
        return e[1] if e and e[2] > time.time() and e[0] == role else None
    def static(self, rel):
        full = os.path.realpath(os.path.join(WEB, rel))
        if not full.startswith(os.path.realpath(WEB) + os.sep) or not os.path.isfile(full): return self.send(404, {"error": "Not found"})
        ct = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if full.endswith(".woff2"): ct = "font/woff2"
        with open(full, "rb") as f:
            self.send(200, ctype=ct + ("; charset=utf-8" if ct.startswith("text/") else ""), raw=f.read(), cache="no-store" if rel.endswith(".html") else "public, max-age=86400")
    def do_GET(self):
        try: self.route_get()
        except Exception as e: log("GET error %s: %r" % (self.path, e)); self.send(500, {"error": "Server error"})
    def do_POST(self):
        try: self.route_post()
        except Exception as e: log("POST error %s: %r" % (self.path, e)); self.send(500, {"error": "Server error"})
    def do_PUT(self):
        try: self.route_put()
        except Exception as e: log("PUT error %s: %r" % (self.path, e)); self.send(500, {"error": "Server error"})
    def deny(self): self.send(401, {"error": "Teachers only"}); return True
    def route_get(self):
        u = urlparse(self.path); p = unquote(u.path); q = parse_qs(u.query)
        if p in ("/", "/index.html"): return self.static("index.html")
        if p in ("/teacher", "/teacher.html"): return self.static("teacher.html")
        if p.startswith("/vendor/"): return self.static(p[1:])
        with LOCK:
            if p == "/api/health": return self.send(200, {"ok": True, "version": VERSION, "year": D["year"]})
            if p == "/api/classes": return self.send(200, D["classes"])
            if p == "/api/roster":
                c = q.get("cls", [""])[0]
                return self.send(200, sorted(({"id": l["id"], "name": l["name"]} for l in D["learners"] if l["cls"] == c and not l.get("off")), key=lambda x: x["name"]))
            if p == "/api/badges":
                if not (self.auth("learner") or self.auth("teacher")): return self.deny()
                return self.send(200, D["badgelib"])
            if p == "/api/practice":
                l = next((x for x in D["learners"] if x["id"] == self.auth("learner")), None)
                if not l: return self.send(401, {"error": "Sign in first"})
                lv = q.get("level", [""])[0]; n = q.get("n", ["10"])[0]; n = max(1, min(30, int(n))) if n.isdigit() else 10
                pool = [i for i in BANKD if lv.isdigit() and i["level"] == int(lv)]
                return self.send(200, {"items": [dict(i, skill=skill_of(i)) for i in pick(pool, n)]})
            if p == "/api/me":
                l = next((x for x in D["learners"] if x["id"] == self.auth("learner")), None)
                return self.send(200, me(l)) if l else self.send(401, {"error": "Sign in first"})
            if p.startswith("/api/") and p not in ("/api/classes",):
                if not self.auth("teacher"): return self.deny()
                if p == "/api/data": return self.send(200, export())
                if p == "/api/learner":
                    l = next((x for x in D["learners"] if x["id"] == q.get("id", [""])[0]), None)
                    return self.send(200, {"id": l["id"], "st": l.get("st", {}), "hist": l.get("hist", [])}) if l else self.send(404, {"error": "Unknown learner"})
                if p == "/api/backup":
                    return self.send(200, raw=json.dumps(D).encode(), extra={"Content-Disposition": 'attachment; filename="caps-backup-%s.json"' % time.strftime("%Y%m%d-%H%M")})
                if p == "/api/bank/stats":
                    c = {}
                    for i in BANKD: c[str(i["level"])] = c.get(str(i["level"]), 0) + 1
                    return self.send(200, {"total": len(BANKD), "levels": c})
                if p == "/api/bank/draw":
                    lv = {int(x) for x in q.get("levels", [""])[0].split(",") if x.isdigit()}; ty = {x for x in q.get("types", [""])[0].split(",") if x}
                    n = q.get("n", ["10"])[0]; n = max(1, min(100, int(n))) if n.isdigit() else 10
                    pool = [i for i in BANKD if (not lv or i["level"] in lv) and (not ty or i["type"] in ty)]
                    keep = q.get("sets", ["1"])[0] == "1"
                    its = pick(pool, n, True) if keep else random.sample(pool, min(n, len(pool)))
                    return self.send(200, {"pool": len(pool), "items": [dict(i, skill=skill_of(i)) for i in its]})
        self.send(404, {"error": "Not found"})
    def route_post(self):
        p = urlparse(self.path).path; b = self.body()
        with LOCK:
            if p == "/api/login":
                l = next((x for x in D["learners"] if x["id"] == b.get("id") and not x.get("off")), None); key = "L" + str(b.get("id"))
                if not l: return self.send(404, {"error": "Unknown learner"})
                if locked(key, 5, 900): return self.send(429, {"error": "Too many tries. Ask your teacher to reset your PIN."})
                if str(b.get("pin")) != str(l.get("pin")): fail(key); return self.send(401, {"error": "Wrong PIN. Try again."})
                FAILS.pop(key, None); return self.send(200, {"token": mint("learner", l["id"], 8), "me": me(l)})
            if p == "/api/teacher/login":
                key = "T" + self.client_address[0]
                if locked(key, 10, 600): return self.send(429, {"error": "Too many tries. Wait 10 minutes."})
                if not hmac.compare_digest(hpin(b.get("pin", ""), D["salt"]), D["pin_hash"]): fail(key); log("Failed teacher login from " + self.client_address[0]); return self.send(401, {"error": "Wrong PIN"})
                FAILS.pop(key, None); return self.send(200, {"token": mint("teacher", "t", 12)})
            if p == "/api/progress":
                l = next((x for x in D["learners"] if x["id"] == self.auth("learner")), None)
                if not l: return self.send(401, {"error": "Sign in first"})
                try: progress(l, b)
                except (ValueError, TypeError): return self.send(400, {"error": "Bad data"})
                save(); return self.send(200, {"ok": True})
            if p in ("/api/assess/start", "/api/assess/submit"): return self.learner_assess(p, b)
            if not self.auth("teacher"): return self.deny()
            if p == "/api/badge/lib": return self.badge_lib(b)
            if p == "/api/badge/award": return self.badge_award(b)
            if p == "/api/teacher/pin":
                pin = str(b.get("pin", ""))
                if not (pin.isdigit() and 4 <= len(pin) <= 8): return self.send(400, {"error": "PIN must be 4 to 8 digits"})
                D["pin_hash"] = hpin(pin, D["salt"]); save(); log("Teacher PIN changed"); return self.send(200, {"ok": True})
            if p == "/api/bank": n = import_bank(str(b.get("text", ""))); return self.send(200, {"added": n, "total": len(BANKD)})
            if p == "/api/promote":
                err = promote(b); return self.send(400, {"error": err}) if err else self.send(200, {"ok": True})
            if p == "/api/restore":
                if not isinstance(b, dict) or "learners" not in b or "classes" not in b or "pin_hash" not in b: return self.send(400, {"error": "That is not a CAPS backup file"})
                backup("pre-restore"); D.clear(); D.update(b)
                for k, v in new_data().items(): D.setdefault(k, v)
                save(); log("Backup restored"); return self.send(200, {"ok": True})
            if p == "/api/fluency":
                l = next((x for x in D["learners"] if x["id"] == b.get("id")), None); r = b.get("rec")
                if not l or not isinstance(r, dict): return self.send(404, {"error": "Unknown learner"})
                try: rec = {"d": str(r.get("d", ""))[:10], "pid": str(r.get("pid", ""))[:20], "t": str(r.get("t", ""))[:60], "wcpm": int(r["wcpm"]), "acc": int(r["acc"]),
                            "secs": int(r["secs"]), "err": int(r["err"]), "att": int(r["att"]), "band": str(r.get("band", ""))[:30]}
                except (KeyError, ValueError, TypeError): return self.send(400, {"error": "Bad data"})
                rec.update(fluency_extras(r)); l["fluency"] = (l.get("fluency", []) + [rec])[-40:]; l["flu"] = rec["wcpm"]; save(); return self.send(200, {"ok": True})
            if p == "/api/assess": return self.teacher_assess(b)
        self.send(404, {"error": "Not found"})
    def route_put(self):
        u = urlparse(self.path)
        if u.path != "/api/data": return self.send(404, {"error": "Not found"})
        if not self.auth("teacher"): return self.deny()
        replace = parse_qs(u.query).get("replace", ["0"])[0] == "1"; inc = self.body()
        with LOCK: merge(inc, replace)
        self.send(200, {"ok": True})
    def badge_lib(self, b):
        op = b.get("op")
        if op == "add":
            img = str(b.get("img", "")); name = str(b.get("name", "")).strip()[:40]
            if not re.match(r"data:image/(png|jpeg|webp|svg\+xml);base64,", img) or len(img) > 400_000:
                return self.send(400, {"error": "Use a PNG, JPG, WEBP or SVG image under 300 KB"})
            if not name: return self.send(400, {"error": "Badge needs a name"})
            D["badgelib"].append({"id": "B" + secrets.token_hex(3), "name": name, "img": img, "cat": str(b.get("cat", "General"))[:20]})
        elif op == "delete":
            D["badgelib"] = [x for x in D["badgelib"] if x["id"] != b.get("id")]
        else: return self.send(400, {"error": "Bad request"})
        save(); return self.send(200, {"ok": True})

    def badge_award(self, b):
        bd = next((x for x in D["badgelib"] if x["id"] == b.get("badge")), None)
        ids = set(b.get("ids")) if isinstance(b.get("ids"), list) else set()
        if not bd: return self.send(404, {"error": "Unknown badge"})
        why = str(b.get("why", "")).strip()[:80]; n = 0
        for l in D["learners"]:
            if l["id"] not in ids or l.get("off"): continue
            bl = l.setdefault("badges", [])
            if b.get("op") == "revoke":
                for i in range(len(bl) - 1, -1, -1):
                    if bl[i]["bid"] == bd["id"]: del bl[i]; n += 1; break
            else:
                if any(a["bid"] == bd["id"] and a.get("why") == why for a in bl): continue   # no duplicate for the same reason
                bl.append({"bid": bd["id"], "name": bd["name"], "why": why, "d": datetime.date.today().isoformat()}); n += 1
        save(); log("Badge %s %s for %d learner(s)" % (bd["name"], b.get("op", "award"), n))
        return self.send(200, {"changed": n})

    def teacher_assess(self, b):
        A = D["assessments"]; op = b.get("op")
        if op == "save":
            a = b.get("assessment") or {}
            items = [i for i in a.get("items", []) if isinstance(i, dict) and i.get("type") in ("tiles", "choice", "dictation", "proof", "order", "match", "sort") and i.get("answer")][:60]
            if not str(a.get("title", "")).strip() or not items or not a.get("cls"): return self.send(400, {"error": "A title, a class and at least one item are needed"})
            ex = next((x for x in A if x["id"] == a.get("id")), None)
            if ex and ex["results"]: return self.send(400, {"error": "Results exist, so this assessment can no longer be edited"})
            try: lim = max(0, min(180, int(a.get("limit", 0))))
            except (ValueError, TypeError): lim = 0
            rec = {"id": ex["id"] if ex else "A" + secrets.token_hex(4), "title": str(a["title"]).strip()[:80], "cls": a["cls"], "track": a.get("track", "EN-HL"),
                   "term": a.get("term", "T1"), "limit": lim, "showResult": bool(a.get("showResult", True)), "status": "draft",
                   "items": [{"id": "q%d" % k, "level": i.get("level"), "type": i["type"], "prompt": i.get("prompt", ""), "passage": i.get("passage", ""),
                              "answer": i["answer"], "wrong": i.get("wrong", []),
                              "skill": re.sub(r"[^a-z]", "", str(i.get("skill", "")).lower())[:12]} for k, i in enumerate(items)], "results": {}, "started": {}}
            if ex: A[A.index(ex)] = rec
            else: A.append(rec)
            save(); return self.send(200, {"id": rec["id"]})
        a = next((x for x in A if x["id"] == b.get("id")), None)
        if not a: return self.send(404, {"error": "Not found"})
        if op == "status" and b.get("status") in ("draft", "open", "closed"): a["status"] = b["status"]; log("Assessment %s -> %s" % (a["title"], a["status"]))
        elif op == "delete": A.remove(a)
        else: return self.send(400, {"error": "Bad request"})
        save(); return self.send(200, {"ok": True})
    def learner_assess(self, p, b):
        l = next((x for x in D["learners"] if x["id"] == self.auth("learner")), None)
        if not l: return self.send(401, {"error": "Sign in first"})
        a = next((x for x in D["assessments"] if x["id"] == b.get("id")), None)
        if not a or a["status"] != "open" or a["cls"] != l["cls"] or a["track"] not in (l.get("hl"), l.get("fal")): return self.send(403, {"error": "This assessment is not open for you"})
        if l["id"] in a["results"]: return self.send(403, {"error": "You have already completed this assessment"})
        now = time.time()
        if p.endswith("start"):
            st = a["started"].setdefault(l["id"], now); save()
            rnd = random.Random(l["id"] + a["id"]); items = []
            for it in a["items"]:
                o = {"id": it["id"], "type": it["type"], "prompt": it["prompt"], "passage": it.get("passage", "")}
                if it["type"] == "choice": ch = [it["answer"]] + list(it.get("wrong", [])); rnd.shuffle(ch); ch = ["True", "False", "Not stated"] if sorted(ch) == ["False", "Not stated", "True"] else ch; o["choices"] = ch
                if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech
                if it["type"] in ("match", "sort"):  # PHASE3: shuffled pieces only, never the answer
                    pr = pairs_of(it); o["left"] = [l for l, _ in pr]; rnd.shuffle(o["left"])
                    o["targets"] = list(dict.fromkeys(r for _, r in pr))
                    if it["type"] == "match": rnd.shuffle(o["targets"])
                if it["type"] == "order":
                    pcs = it["answer"].split("~") if "~" in it["answer"] else it["answer"].split(); o["pieces"] = pcs[:]
                    for _ in range(8):
                        rnd.shuffle(o["pieces"])
                        if o["pieces"] != pcs: break
                items.append(o)
            return self.send(200, {"title": a["title"], "limit": a["limit"], "remaining": max(0, int(st + a["limit"] * 60 - now)) if a["limit"] else 0, "items": items})
        ans = b.get("answers") if isinstance(b.get("answers"), dict) else {}
        det = {it["id"]: round(mark(it, ans.get(it["id"])), 3) for it in a["items"]}
        sc = round(sum(det.values()), 2); mx = len(a["items"]); pct = round(100 * sc / mx)
        late = bool(a["limit"] and now > a["started"].get(l["id"], now) + a["limit"] * 60 + 30)
        a["results"][l["id"]] = {"score": sc, "max": mx, "pct": pct, "late": late, "det": det, "date": datetime.date.today().isoformat()}
        save(); return self.send(200, {"score": sc, "max": mx, "pct": pct, "show": a["showResult"]})

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except Exception: return "127.0.0.1"
    finally: s.close()

def daily_backup():
    while True:
        time.sleep(86400)
        with LOCK: backup("daily")

if __name__ == "__main__":
    if "--reset-teacher-pin" in sys.argv:
        D["pin_hash"] = hpin("1234", D["salt"]); save(); log("Teacher PIN reset from the command line")
        print("\n  Teacher PIN reset to 1234. Start the server and change it in Settings.\n"); sys.exit(0)
    port = int(arg("--port", CFG.get("port", sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8000)))
    backup("start")
    bdir = os.path.join(APP, "banks"); added = 0
    if os.path.isdir(bdir):
        for f in sorted(os.listdir(bdir)):
            if f.endswith(".txt"): added += import_bank(open(os.path.join(bdir, f), encoding="utf-8").read())
    try: srv = ThreadingHTTPServer(("0.0.0.0", port), H)
    except OSError:
        print("\n  Port %d is already in use. Close the other copy of the server, or start with:  python3 server.py --port 8080\n" % port); sys.exit(1)
    threading.Thread(target=daily_backup, daemon=True).start()
    ip = lan_ip(); log("Server started on port %d (data in %s)" % (port, DATA_DIR))
    print("\n  CAPS Reading Quest server v%s is running  (activity bank: %d items%s)\n" % (VERSION, len(BANKD), ", %d newly loaded" % added if added else ""))
    print("  Learners open :  http://%s:%d/" % (ip, port))
    print("  Teacher opens :  http://%s:%d/teacher     (first-run PIN 1234: change it in Settings)" % (ip, port))
    print("  Data folder   :  %s\n  Stop with Ctrl+C.\n" % DATA_DIR)
    try: srv.serve_forever()
    except KeyboardInterrupt: print("\n  Stopped."); backup("stop")
