# Badges patch for CAPS Reading Quest (server mode)

Teacher uploads badge images, awards them to learners (by hand, by assessment score, or from suggestions).
Learners see a "My Badges" shelf and can print a certificate (browser "Save as PDF") or save the badge image.

Apply the edits in order. Each edit is "find this exact text, then change it as shown".
No new Tailwind classes are used (app.css is a pre-built subset), so no CSS rebuild is needed.

---------------------------------------------------------------------
## 1. server.py

### 1a. Add a badge library to the data
FIND
```python
"comments": {}, "assessments": [], "archive": {}}
```
REPLACE
```python
"comments": {}, "assessments": [], "archive": {}, "badgelib": []}
```
(`load()` already back-fills new keys with `setdefault`, so existing data.json files upgrade themselves.)

### 1b. Send each learner their badges
FIND
```python
"stats": l.get("st", {}), "pl": l.get("pl"), "points": l.get("points", 0), "assign": asg,
```
REPLACE
```python
"stats": l.get("st", {}), "pl": l.get("pl"), "points": l.get("points", 0), "assign": asg, "badges": l.get("badges", []),
```

### 1c. Keep the heavy image library out of the 30-second teacher sync
FIND
```python
d = {k: v for k, v in D.items() if k not in ("pin_hash", "salt", "archive")}
```
REPLACE
```python
d = {k: v for k, v in D.items() if k not in ("pin_hash", "salt", "archive", "badgelib")}
```

### 1d. GET /api/badges (teacher or learner)
In `route_get`, directly after the `/api/roster` block and before `if p == "/api/me":` add:
```python
            if p == "/api/badges":
                if not (self.auth("learner") or self.auth("teacher")): return self.deny()
                return self.send(200, D["badgelib"])
```

### 1e. POST routes (teacher only)
In `route_post`, directly after `if not self.auth("teacher"): return self.deny()` add:
```python
            if p == "/api/badge/lib": return self.badge_lib(b)
            if p == "/api/badge/award": return self.badge_award(b)
```

### 1f. Handlers
Add these two methods to class `H`, just above `def teacher_assess`:
```python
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
```
Awards store a name snapshot, so a certificate still prints correctly if the image is later deleted.
`PUT /api/data` only merges the fields in `EDIT`, so a teacher-side sync never overwrites awards.

---------------------------------------------------------------------
## 2. web/teacher.html

### 2a. Print CSS already exists (`#print-area`). Add the tab
FIND
```js
const TABS=[["overview","Overview"],
```
REPLACE
```js
const TABS=[["overview","Overview"],["badges","Badges"],
```
FIND (inside `render()`)
```js
{overview:vOver,learners:vLearn,
```
REPLACE
```js
{overview:vOver,badges:vBadges,learners:vLearn,
```

### 2b. Load the library after sign-in
FIND (inside `unlock()`)
```js
S=await api("GET","/api/data");document.getElementById("login").remove();
```
REPLACE
```js
S=await api("GET","/api/data");await loadBL();document.getElementById("login").remove();
```

### 2c. New code (paste before the closing `</script>`)
```js
// ===== Badges =====
let BL=[];
const STAR='data:image/svg+xml;utf8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44" fill="#fbbf24" stroke="#b45309" stroke-width="6"/><text x="50" y="64" font-size="42" text-anchor="middle">&#9733;</text></svg>');
const bImg=id=>(BL.find(b=>b.id===id)||{}).img||STAR;
async function loadBL(){if(!SERVER)return;try{BL=await api("GET","/api/badges")}catch(e){}}
const readURL=f=>new Promise(r=>{const x=new FileReader();x.onload=()=>r(x.result);x.readAsDataURL(f)});
const shrink=u=>new Promise(r=>{if(u.startsWith("data:image/svg"))return r(u);const i=new Image();i.onload=()=>{const s=Math.min(1,256/Math.max(i.width,i.height)),c=document.createElement("canvas");c.width=Math.round(i.width*s);c.height=Math.round(i.height*s);c.getContext("2d").drawImage(i,0,0,c.width,c.height);r(c.toDataURL("image/png"))};i.onerror=()=>r(u);i.src=u});
async function upBadges(files){let ok=0;for(const f of files){try{await api("POST","/api/badge/lib",{op:"add",cat:ui.bcat||"General",name:f.name.replace(/\.[^.]+$/,"").replace(/[_-]+/g," "),img:await shrink(await readURL(f))});ok++}catch(e){toast(f.name+": "+(e.error||"failed"))}}await loadBL();render();toast(ok+" badge(s) added")}
async function delBadge(id){if(!confirm("Delete this badge from the library? Awards already given keep their name."))return;try{await api("POST","/api/badge/lib",{op:"delete",id});await loadBL();render()}catch(e){toast("Failed")}}
async function awardTo(ids,why){const b=document.getElementById("bd-sel").value;if(!b)return toast("Choose a badge first");if(!ids.length)return toast("No learners selected");
 try{const r=await api("POST","/api/badge/award",{op:"award",badge:b,ids,why});await refresh();toast("Awarded to "+r.changed+" learner(s)")}catch(e){toast(e.error||"Failed")}}
const awardSel=()=>awardTo([...document.querySelectorAll(".bk:checked")].map(e=>e.value),document.getElementById("bd-why").value);
function awardAssess(){const a=(S.assessments||[]).find(x=>x.id===document.getElementById("bd-as").value),m=+document.getElementById("bd-min").value;if(!a)return toast("No assessment chosen");
 const ids=Object.entries(a.results).filter(([i,r])=>r.pct>=m).map(([i])=>i);if(!ids.length)return toast("Nobody reached "+m+"%");if(confirm(ids.length+" learner(s) scored "+m+"% or more. Award the badge?"))awardTo(ids,a.title+" ("+m+"%+)")}
function suggest(){return pool().filter(l=>Object.values(lv(l)).filter(a=>a>=80).length>=3||(l.flu&&l.flu>=(TARGET[gr()]||90)))}
function certHtml(name,a){return `<div class="rep" style="font-family:system-ui,sans-serif;text-align:center;border:8px double #f59e0b;padding:14mm 10mm;height:170mm;box-sizing:border-box"><div style="font-size:14px;color:#64748b">${esc(S.school||"")}</div><h1 style="font-size:34px;font-weight:900;margin:4px 0">Reading Quest Badge</h1><img src="${bImg(a.bid)}" style="height:70mm;margin:6mm auto;display:block"><h2 style="font-size:28px;margin:0">${esc(a.name)}</h2><p style="font-size:20px;margin:8px 0">awarded to <b>${esc(name)}</b></p><p style="font-size:16px;color:#475569;margin:0">${esc(a.why||"")}</p><p style="font-size:14px;margin-top:12mm">${a.d} &nbsp;&middot;&nbsp; Teacher signature: ____________________</p></div>`}
function printCerts(ids){const out=[];S.learners.filter(l=>ids.includes(l.id)).forEach(l=>(l.badges||[]).forEach(a=>out.push(certHtml(l.name,a))));if(!out.length)return toast("No badges to print");document.getElementById("print-area").innerHTML=out.join("");setTimeout(()=>window.print(),200)}
function vBadges(){if(!SERVER)return srvOnly("Badges");const p=classKids(),sg=suggest().map(l=>l.id);
 return panel("1. Badge library",`<p class="text-sm mb-2">Choose image files (PNG, JPG, WEBP or SVG). Large pictures are shrunk automatically. The file name becomes the badge name; you can upload many at once.</p><input type="file" multiple accept="image/png,image/jpeg,image/webp,image/svg+xml" onchange="upBadges(this.files)" class="text-xs font-bold mb-3"><div class="grid grid-cols-4 gap-3">${BL.map(b=>`<div class="bg-slate-50 rounded-2xl border-2 border-slate-200 p-2 text-center"><img src="${b.img}" class="w-20 h-20 object-contain mx-auto"><div class="text-xs font-bold">${esc(b.name)}</div><button class="text-rose-600 text-xs font-bold" onclick="delBadge('${b.id}')">delete</button></div>`).join("")||"<p class='text-sm text-slate-500'>No badges yet.</p>"}</div>`)
 +panel(`2. Award badges: ${cl().grade} ${ui.cls}`,`<div class="flex flex-wrap gap-2 items-end text-xs font-bold mb-3">Badge <select id="bd-sel" class="${inp}">${BL.map(b=>`<option value="${b.id}">${esc(b.name)}</option>`).join("")}</select>Reason <input id="bd-why" class="${inp}w-64" placeholder="e.g. Spelling test 90%"><button class="${btn}bg-emerald-500 text-white border-emerald-600" onclick="awardSel()">Award to ticked learners</button><button class="${btn}bg-white border-slate-300" onclick="document.querySelectorAll('.bk').forEach(e=>e.checked=${sg.length?"false":"true"});${sg.length?`${JSON.stringify(sg)}.forEach(i=>{const e=document.getElementById('bk-'+i);if(e)e.checked=true})`:""}">${sg.length?"Tick suggested ("+sg.length+")":"Tick all"}</button></div>
 <p class="text-xs text-slate-500 mb-2">Suggested = 3 or more levels at 80%+, or fluency at target.</p>
 <table class="w-full text-sm">${p.map(l=>`<tr class="border-t"><td class="py-1"><input type="checkbox" class="bk" id="bk-${l.id}" value="${l.id}"></td><td class="font-bold">${esc(l.name)}</td><td class="text-xs">${(l.badges||[]).map(a=>`<img src="${bImg(a.bid)}" title="${esc(a.name+" - "+(a.why||""))}" class="w-6 h-6 inline">`).join("")}</td><td class="text-right text-xs font-bold"><button class="text-sky-700" onclick="printCerts(['${l.id}'])">Print</button></td></tr>`).join("")}</table><button class="${btn}bg-sky-100 border-sky-300 mt-3" onclick="printCerts(${JSON.stringify(p.map(l=>l.id))})">Print all certificates for this class</button>`)
 +panel("3. Award from an assessment",`<div class="flex flex-wrap gap-2 items-end text-xs font-bold">Assessment <select id="bd-as" class="${inp}">${(S.assessments||[]).filter(a=>a.cls===ui.cls).map(a=>`<option value="${a.id}">${esc(a.title)}</option>`).join("")}</select>Everyone scoring at least <input id="bd-min" type="number" value="80" class="${inp}w-16">%<button class="${btn}bg-indigo-600 text-white border-indigo-700" onclick="awardAssess()">Award chosen badge</button></div><p class="text-xs text-slate-500 mt-2">Uses the badge selected in step 2.</p>`)}
```

---------------------------------------------------------------------
## 3. web/index.html (learner side)

### 3a. Print CSS (inside the existing `<style>`)
```css
#print-area{display:none}
@media print{body>*:not(#print-area){display:none!important}#print-area{display:block!important}.bcert{page-break-after:always}@page{size:A4 landscape;margin:10mm}}
```

### 3b. Nav button (after the "Tile Assets" button)
```html
<button onclick="switchMode('badges')" id="nav-badges" class="px-3.5 py-2 rounded-xl font-display font-semibold text-sm flex items-center gap-2 transition-all text-slate-600 hover:bg-white"><i class="fa-solid fa-medal"></i><span>My Badges <b id="badge-count">0</b></span></button>
```

### 3c. View (before the first `<script>`)
```html
<section id="view-badges" class="hidden relative z-10 flex-1 max-w-6xl w-full mx-auto px-4 py-6">
  <div class="bg-white/95 backdrop-blur-md rounded-[2rem] border-4 border-amber-300 shadow-2xl p-6">
    <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
      <h2 class="text-2xl sm:text-3xl font-display font-bold text-slate-800"><i class="fa-solid fa-medal text-amber-500 mr-2"></i>My Badges</h2>
      <button onclick="printBadges(null)" class="btn-chunky px-4 py-2 rounded-xl bg-sky-100 text-sky-800 border-2 border-sky-300 font-display font-bold text-sm"><i class="fa-solid fa-print mr-1"></i>Print all</button>
    </div>
    <div id="badge-shelf" class="grid grid-cols-2 sm:grid-cols-4 gap-3"></div>
  </div>
</section>
```

### 3d. Let learners reach the badges screen
In the `switchMode` override (the `SRV.on` block), change
```js
if (SRV.on) { m = "play"; ["heatmap",
```
to
```js
if (SRV.on) { if (m !== "badges") m = "play"; ["heatmap",
```
In the ORIGINAL `switchMode`, change the view list and add a render call:
```js
["play", "heatmap", "fluency", "teacher", "assets", "badges"].forEach(v => {
```
and after `if (mode === "play") renderLevelMap();` add
```js
if (mode === "badges") renderBadges();
```

### 3e. New code (paste before the closing `</script>`)
```js
// ===== Badges =====
let BL = [];
const STAR = "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44" fill="#fbbf24" stroke="#b45309" stroke-width="6"/><text x="50" y="64" font-size="42" text-anchor="middle">\u2605</text></svg>');
const badgeImg = id => (BL.find(b => b.id === id) || {}).img || STAR;
async function renderBadges() {
    if (SRV.token) {
        try {
            const r = await fetch("/api/me", { headers: srvHead() });
            if (r.ok) SRV.badges = (await r.json()).badges || [];
            const b = await fetch("/api/badges", { headers: srvHead() });
            if (b.ok) BL = await b.json();
        } catch (e) {}
    }
    const mine = SRV.badges || [];
    document.getElementById("badge-count").textContent = mine.length;
    document.getElementById("badge-shelf").innerHTML = mine.length ? mine.map((a, i) => `
        <div class="bg-amber-50 rounded-2xl border-2 border-amber-300 p-3 flex flex-col items-center text-center">
            <img src="${badgeImg(a.bid)}" class="w-20 h-20 object-contain mb-1">
            <div class="font-display font-bold text-sm">${escapeHtml(a.name)}</div>
            <div class="text-[11px] text-slate-500 mb-1">${escapeHtml(a.why || "")} ${a.d}</div>
            <div class="flex gap-2 text-xs font-extrabold"><button class="text-sky-700" onclick="printBadges(${i})">Print</button><a class="text-emerald-700" download="${escapeHtml(a.name)}.png" href="${badgeImg(a.bid)}">Save image</a></div>
        </div>`).join("") : '<p class="col-span-3 text-slate-500 font-bold">No badges yet. Keep reading and spelling!</p>';
    try { localStorage.setItem("caps_rq_seen_" + getActiveLearner().id, String(mine.length)); } catch (e) {}
}
function printBadges(idx) {
    const L = getActiveLearner(), mine = SRV.badges || [], list = idx == null ? mine : [mine[idx]];
    if (!list.length || !list[0]) return showToast("No badges to print yet.", "info");
    let pa = document.getElementById("print-area");
    if (!pa) { pa = document.createElement("div"); pa.id = "print-area"; document.body.appendChild(pa); }
    pa.innerHTML = list.map(a => `<div class="bcert" style="font-family:system-ui,sans-serif;text-align:center;border:8px double #f59e0b;padding:14mm 10mm;height:170mm;box-sizing:border-box"><h1 style="font-size:34px;font-weight:900;margin:0">Reading Quest Badge</h1><img src="${badgeImg(a.bid)}" style="height:70mm;margin:8mm auto;display:block"><h2 style="font-size:28px;margin:0">${escapeHtml(a.name)}</h2><p style="font-size:20px;margin:8px 0">awarded to <b>${escapeHtml(L.name)}</b></p><p style="font-size:16px;color:#475569;margin:0">${escapeHtml(a.why || "")}</p><p style="font-size:14px;margin-top:12mm">${a.d}</p></div>`).join("");
    setTimeout(() => window.print(), 200);
}
```

### 3f. "You earned a badge" message at sign-in
At the very end of `applyProfile(me)` (after `SRV.assess = ...`) add:
```js
SRV.badges = me.badges || [];
fetch("/api/badges", { headers: srvHead() }).then(r => r.json()).then(j => { BL = j; }).catch(() => {});
const seen = +(localStorage.getItem("caps_rq_seen_" + me.id) || 0);
if (SRV.badges.length > seen) { showToast(`You earned ${SRV.badges.length - seen} new badge(s)! Open My Badges.`, "success"); playTone("win"); }
```

---------------------------------------------------------------------
## 4. Test checklist
1. Start the server, sign in as teacher, open **Badges**, upload 3 images, confirm they appear.
2. Tick two learners, award with a reason, refresh: their badge icons show in the table.
3. Sign in as one of them on a learner device: toast appears, **My Badges** shows the badge.
4. Print: the print preview shows a landscape certificate; choose "Save as PDF".
5. Open an assessment with results, award at 80%+, confirm the count in the confirmation matches.
6. Delete the badge image from the library: the learner shelf shows the gold star, the name is kept.

Limits: badges are server mode only (local single-browser mode has no teacher award path). Each image is capped at about 300 KB, so a library of 100 badges adds up to roughly 30 MB to data.json at worst; shrinking to 256 px keeps typical badges near 20 KB.
