#!/usr/bin/env python3
"""CAPS Reading Quest classroom server (Python 3.8+, no packages needed).
Run:   python3 server.py [port]        (default port 8000)
Keep server.py, index.html and teacher-dashboard.html in one folder. Data is saved to data.json."""
import json, os, sys, time, secrets, hashlib, hmac, socket, threading, shutil, datetime, random, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data.json")
PAGES = {"/": "index.html", "/index.html": "index.html", "/teacher": "teacher-dashboard.html", "/teacher-dashboard.html": "teacher-dashboard.html"}
LOCK = threading.RLock(); TOK = {}; FAILS = {}
OWN = ("lv", "st", "last", "att", "hu", "flu", "fluency", "days", "hint", "points")  # progress fields the server owns
EDIT = ("name", "cls", "pin", "hl", "fal", "off", "pl")                  # fields the teacher may edit

def hpin(pin, salt): return hashlib.sha256((salt + str(pin)).encode()).hexdigest()
def new_data():
    salt = secrets.token_hex(8)
    return {"v": 1, "salt": salt, "pin_hash": hpin("1234", salt), "classes": [], "learners": [],
            "thr": {"acc": 50, "days": 14, "hint": 60, "flu": 75}, "assign": [], "plc": {}, "sba": {}}
def load():
    if os.path.exists(DATA):
        with open(DATA, encoding="utf-8") as f: return json.load(f)
    return new_data()
D = load()
D.setdefault("assessments", [])
BANK = os.path.join(HERE, "bank.json")
BANKD = json.load(open(BANK, encoding="utf-8")) if os.path.exists(BANK) else []
def save():
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(D, f)
    os.replace(tmp, DATA)
def locked(key, limit, window):
    now = time.time(); FAILS[key] = [t for t in FAILS.get(key, []) if now - t < window]; return len(FAILS[key]) >= limit
def fail(key): FAILS.setdefault(key, []).append(time.time())
def mint(role, who, hours):
    t = secrets.token_hex(16); TOK[t] = (role, who, time.time() + hours * 3600); return t

def me(l):
    grade = next((c["grade"] for c in D["classes"] if c["id"] == l["cls"]), "")
    tr = [l.get("hl", "EN-HL"), l.get("fal")]
    asg = [a for a in D["assign"] if a.get("cls") == l["cls"] and a.get("track") in tr and (not a.get("who") or a["who"] == l["name"])]
    return {"id": l["id"], "name": l["name"], "cls": l["cls"], "grade": grade, "hl": l.get("hl"), "fal": l.get("fal"),
            "stats": l.get("st", {}), "pl": l.get("pl"), "points": l.get("points", 0), "assign": asg,
            "plc": any(D["plc"].get(l["cls"] + t) for t in tr),
            "assess": [{"id": a["id"], "title": a["title"], "n": len(a["items"]), "limit": a["limit"]} for a in D["assessments"]
                       if a["status"] == "open" and a["cls"] == l["cls"] and a["track"] in tr and l["id"] not in a["results"]]}

def progress(l, b):
    t = b.get("track", "EN-HL")
    if t not in (l.get("hl"), l.get("fal")): return
    if "placed" in b: l["pl"] = max(1, min(12, int(b["placed"]))); return
    lvl = str(max(1, min(12, int(b.get("level", 1)))))
    acc = max(0.0, min(100.0, float(b.get("acc", 0)))); sec = max(0.0, min(3600.0, float(b.get("sec", 0))))
    used = 1 if int(b.get("hints", 0)) > 0 else 0
    s = l.setdefault("st", {}).setdefault(t, {}).setdefault(lvl, {"n": 0, "acc": 0, "sec": 0, "hints": 0})
    s["acc"] = (s["acc"] * s["n"] + acc) / (s["n"] + 1); s["sec"] = (s["sec"] * s["n"] + sec) / (s["n"] + 1)
    s["n"] += 1; s["hints"] += used
    l.setdefault("lv", {}).setdefault(t, {})[lvl] = round(s["acc"])
    l["att"] = l.get("att", 0) + 1; l["hu"] = l.get("hu", 0) + used
    l["hint"] = round(100 * l["hu"] / l["att"]); l["last"] = datetime.date.today().isoformat()
    l["points"] = l.get("points", 0) + max(0, min(500, int(b.get("earned", 0))))

def export():
    d = {k: v for k, v in D.items() if k not in ("pin_hash", "salt")}
    today = datetime.date.today()
    d["learners"] = [dict(l, days=(today - datetime.date.fromisoformat(l["last"])).days if l.get("last") else l.get("days", 0)) for l in D["learners"]]
    return d

def merge(inc, replace):
    old = {l["id"]: l for l in D["learners"]}; out = []
    for l in inc.get("learners", []):
        if not isinstance(l, dict) or not l.get("id"): continue
        o = old.get(l["id"])
        if replace or not o: nl = dict(l)
        else: nl = dict(o); nl.update({k: l[k] for k in EDIT if k in l})
        nl["pin"] = str(nl.get("pin", ""))
        if o and o.get("pin") != nl["pin"]: FAILS.pop("L" + l["id"], None)
        out.append(nl)
    D["learners"] = out
    for k in ("classes", "thr", "assign", "plc", "sba"):
        if k in inc: D[k] = inc[k]
    save()

def norm(t): return re.sub(r"[^a-z0-9' ]", " ", str(t).lower()).split()

def mark(it, r):
    """Marks one answer (0..1). Answers never leave the server for choice, tiles or proofreading items."""
    t = it["type"]; r = "" if r is None else str(r)
    if t == "tiles": return 1.0 if re.sub(r"[^A-Za-z]", "", r).upper() == it["answer"].upper() else 0.0
    if t == "choice": return 1.0 if r.strip() == it["answer"].strip() else 0.0
    if t == "dictation":
        a, b = norm(r), norm(it["answer"])
        return sum(1 for i, w in enumerate(b) if i < len(a) and a[i] == w) / max(1, len(b))
    if t == "proof":
        fx = {x.split(">")[0].lower(): x.split(">")[1].lower() for x in it["answer"].split(";") if ">" in x}
        orig, got = norm(it.get("passage", "")), norm(r)
        right = sum(1 for i, w in enumerate(orig) if w in fx and i < len(got) and got[i] == fx[w])
        bad = sum(1 for i, w in enumerate(orig) if w not in fx and i < len(got) and got[i] != w)
        return max(0.0, (right - bad) / max(1, len(fx)))
    return 0.0

def import_bank(text):
    seen = {(i["level"], i["type"], i["prompt"], i.get("passage", ""), i["answer"]) for i in BANKD}; n = 0
    for ln in text.splitlines():
        p = [x.strip() for x in ln.split("|")]
        if len(p) < 4 or not p[0].isdigit() or not 1 <= int(p[0]) <= 12: continue
        ty = {"c": "choice", "d": "dictation", "p": "proof"}.get(p[1][:1].lower(), "tiles")
        ans = re.sub(r"[^A-Za-z]", "", p[3]).upper() if ty == "tiles" else p[3]
        wr = [w.strip() for w in re.split(r"[;~]", p[6]) if w.strip()] if len(p) > 6 else []
        psg = p[5] if len(p) > 5 else ""
        if not p[2] or not ans or (ty == "choice" and not wr): continue
        key = (int(p[0]), ty, p[2], psg, ans)
        if key in seen: continue
        seen.add(key); n += 1
        BANKD.append({"id": "b" + secrets.token_hex(4), "level": int(p[0]), "type": ty, "prompt": p[2], "answer": ans,
                      "hint": p[4] if len(p) > 4 else "", "passage": psg, "wrong": wr})
    if n:
        with open(BANK, "w", encoding="utf-8") as f: json.dump(BANKD, f)
    return n

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj=None, ctype="application/json", raw=None):
        body = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000: return {}
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}
    def auth(self, role):
        e = TOK.get(self.headers.get("Authorization", "")[7:])
        return e[1] if e and e[2] > time.time() and e[0] == role else None
    def extra_get(self, u):
        p = u.path; q = parse_qs(u.query)
        if p not in ("/api/bank/stats", "/api/bank/draw"): return False
        if not self.auth("teacher"): self.send(401, {"error": "Teachers only"}); return True
        if p == "/api/bank/stats":
            c = {}
            for i in BANKD: c[str(i["level"])] = c.get(str(i["level"]), 0) + 1
            self.send(200, {"total": len(BANKD), "levels": c}); return True
        lv = {int(x) for x in q.get("levels", [""])[0].split(",") if x.isdigit()}
        ty = {x for x in q.get("types", [""])[0].split(",") if x}
        n = q.get("n", ["10"])[0]; n = max(1, min(100, int(n))) if n.isdigit() else 10
        pool = [i for i in BANKD if (not lv or i["level"] in lv) and (not ty or i["type"] in ty)]
        self.send(200, {"pool": len(pool), "items": random.sample(pool, min(n, len(pool)))}); return True

    def extra_post(self, p, b):
        teacher = self.auth("teacher")
        if p in ("/api/bank", "/api/assess", "/api/fluency"):
            if not teacher: self.send(401, {"error": "Teachers only"}); return True
            if p == "/api/bank":
                n = import_bank(str(b.get("text", ""))); self.send(200, {"added": n, "total": len(BANKD)}); return True
            if p == "/api/fluency":
                l = next((x for x in D["learners"] if x["id"] == b.get("id")), None); r = b.get("rec")
                if not l or not isinstance(r, dict): self.send(404, {"error": "Unknown learner"}); return True
                try: rec = {"d": str(r.get("d", ""))[:10], "pid": str(r.get("pid", ""))[:20], "t": str(r.get("t", ""))[:60], "wcpm": int(r["wcpm"]), "acc": int(r["acc"]),
                            "secs": int(r["secs"]), "err": int(r["err"]), "att": int(r["att"]), "band": str(r.get("band", ""))[:30]}
                except (KeyError, ValueError, TypeError): self.send(400, {"error": "Bad data"}); return True
                l["fluency"] = (l.get("fluency", []) + [rec])[-40:]; l["flu"] = rec["wcpm"]; save(); self.send(200, {"ok": True}); return True
            A = D["assessments"]; op = b.get("op")
            if op == "save":
                a = b.get("assessment") or {}
                items = [i for i in a.get("items", []) if isinstance(i, dict) and i.get("type") in ("tiles", "choice", "dictation", "proof") and i.get("answer")][:60]
                if not str(a.get("title", "")).strip() or not items or not a.get("cls"): self.send(400, {"error": "A title, a class and at least one item are needed"}); return True
                ex = next((x for x in A if x["id"] == a.get("id")), None)
                if ex and ex["results"]: self.send(400, {"error": "Results exist, so this assessment can no longer be edited"}); return True
                try: lim = max(0, min(180, int(a.get("limit", 0))))
                except (ValueError, TypeError): lim = 0
                rec = {"id": ex["id"] if ex else "A" + secrets.token_hex(4), "title": str(a["title"]).strip()[:80], "cls": a["cls"], "track": a.get("track", "EN-HL"),
                       "term": a.get("term", "T1"), "limit": lim, "showResult": bool(a.get("showResult", True)), "status": "draft",
                       "items": [{"id": "q%d" % k, "level": i.get("level"), "type": i["type"], "prompt": i.get("prompt", ""), "passage": i.get("passage", ""),
                                  "answer": i["answer"], "wrong": i.get("wrong", [])} for k, i in enumerate(items)], "results": {}, "started": {}}
                if ex: A[A.index(ex)] = rec
                else: A.append(rec)
                save(); self.send(200, {"id": rec["id"]}); return True
            a = next((x for x in A if x["id"] == b.get("id")), None)
            if not a: self.send(404, {"error": "Not found"}); return True
            if op == "status" and b.get("status") in ("draft", "open", "closed"): a["status"] = b["status"]
            elif op == "delete": A.remove(a)
            else: self.send(400, {"error": "Bad request"}); return True
            save(); self.send(200, {"ok": True}); return True
        if p in ("/api/assess/start", "/api/assess/submit"):
            i = self.auth("learner"); l = next((x for x in D["learners"] if x["id"] == i), None)
            if not l: self.send(401, {"error": "Sign in first"}); return True
            a = next((x for x in D["assessments"] if x["id"] == b.get("id")), None)
            if not a or a["status"] != "open" or a["cls"] != l["cls"] or a["track"] not in (l.get("hl"), l.get("fal")):
                self.send(403, {"error": "This assessment is not open for you"}); return True
            if l["id"] in a["results"]: self.send(403, {"error": "You have already completed this assessment"}); return True
            now = time.time()
            if p.endswith("start"):
                st = a["started"].setdefault(l["id"], now); save()
                rnd = random.Random(l["id"] + a["id"]); items = []
                for it in a["items"]:
                    o = {"id": it["id"], "type": it["type"], "prompt": it["prompt"], "passage": it.get("passage", "")}
                    if it["type"] == "choice": ch = [it["answer"]] + list(it.get("wrong", [])); rnd.shuffle(ch); o["choices"] = ch
                    if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech
                    items.append(o)
                self.send(200, {"title": a["title"], "limit": a["limit"], "remaining": max(0, int(st + a["limit"] * 60 - now)) if a["limit"] else 0, "items": items}); return True
            ans = b.get("answers") if isinstance(b.get("answers"), dict) else {}
            det = {it["id"]: round(mark(it, ans.get(it["id"])), 3) for it in a["items"]}
            sc = round(sum(det.values()), 2); mx = len(a["items"]); pct = round(100 * sc / mx)
            late = bool(a["limit"] and now > a["started"].get(l["id"], now) + a["limit"] * 60 + 30)
            a["results"][l["id"]] = {"score": sc, "max": mx, "pct": pct, "late": late, "det": det, "date": datetime.date.today().isoformat()}
            save(); self.send(200, {"score": sc, "max": mx, "pct": pct, "show": a["showResult"]}); return True
        return False

    def do_GET(self):
        u = urlparse(self.path); p = u.path
        if p in PAGES:
            try:
                with open(os.path.join(HERE, PAGES[p]), "rb") as f: return self.send(200, ctype="text/html; charset=utf-8", raw=f.read())
            except OSError: return self.send(404, {"error": "Page file missing next to server.py"})
        with LOCK:
            if self.extra_get(u): return
            if p == "/api/classes": return self.send(200, D["classes"])
            if p == "/api/roster":
                c = parse_qs(u.query).get("cls", [""])[0]
                return self.send(200, sorted(({"id": l["id"], "name": l["name"]} for l in D["learners"] if l["cls"] == c and not l.get("off")), key=lambda x: x["name"]))
            if p == "/api/data":
                return self.send(200, export()) if self.auth("teacher") else self.send(401, {"error": "Sign in first"})
            if p == "/api/me":
                i = self.auth("learner"); l = next((x for x in D["learners"] if x["id"] == i), None)
                return self.send(200, me(l)) if l else self.send(401, {"error": "Sign in first"})
        self.send(404, {"error": "Not found"})
    def do_POST(self):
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
                if not hmac.compare_digest(hpin(b.get("pin", ""), D["salt"]), D["pin_hash"]): fail(key); return self.send(401, {"error": "Wrong PIN"})
                FAILS.pop(key, None); return self.send(200, {"token": mint("teacher", "t", 12)})
            if p == "/api/teacher/pin":
                if not self.auth("teacher"): return self.send(401, {"error": "Sign in first"})
                pin = str(b.get("pin", ""))
                if not (pin.isdigit() and 4 <= len(pin) <= 8): return self.send(400, {"error": "PIN must be 4 to 8 digits"})
                D["pin_hash"] = hpin(pin, D["salt"]); save(); return self.send(200, {"ok": True})
            if p == "/api/progress":
                i = self.auth("learner"); l = next((x for x in D["learners"] if x["id"] == i), None)
                if not l: return self.send(401, {"error": "Sign in first"})
                try: progress(l, b)
                except (ValueError, TypeError): return self.send(400, {"error": "Bad data"})
                save(); return self.send(200, {"ok": True})
            if self.extra_post(p, b): return
        self.send(404, {"error": "Not found"})
    def do_PUT(self):
        u = urlparse(self.path)
        if u.path != "/api/data": return self.send(404, {"error": "Not found"})
        if not self.auth("teacher"): return self.send(401, {"error": "Sign in first"})
        replace = parse_qs(u.query).get("replace", ["0"])[0] == "1"; inc = self.body()
        with LOCK: merge(inc, replace)
        self.send(200, {"ok": True})

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except Exception: return "127.0.0.1"
    finally: s.close()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    if os.path.exists(DATA):
        os.makedirs(os.path.join(HERE, "backups"), exist_ok=True)
        shutil.copy2(DATA, os.path.join(HERE, "backups", "data-" + time.strftime("%Y%m%d-%H%M%S") + ".json"))
    ip = lan_ip()
    print(f"\n  CAPS Reading Quest server running\n  Learners open:  http://{ip}:{port}/\n  Teacher opens:  http://{ip}:{port}/teacher   (first-run PIN 1234: change it in Settings)\n  Stop with Ctrl+C. Data file: {DATA}\n")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
