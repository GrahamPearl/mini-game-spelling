#!/usr/bin/env python3
"""patch_tasks.py: UI + server changes that make the low-effort content tasks work.

Run from the project folder (the one containing server.py):
    python3 patch_tasks.py

What it adds
  1. Learner practice now draws from the server bank (/api/practice), so the 3,000+ items
     and the new grammar / homophone / cloze / dictionary / passage banks reach learners.
  2. Passage sets stay together (in practice and in the assessment builder).
  3. True / false / not stated always shows in that fixed order.
  4. Cloze "Word bank" prompts show the bank as chips above the sentence.
  5. Skill tags (literal, inference, grammar, homophones...) from the bank:
     shown to the learner, saved per learner, and summarised on the teacher
     Diagnostics tab and in assessment results.
  6. Tags the two new language-skills bank files with a skill column.

Backups are saved as <file>.pretasks.bak. Nothing is written unless every edit matches.
"""
import re, sys, glob, shutil

S, X, T = "server.py", "web/index.html", "web/teacher.html"
F = {p: open(p, encoding="utf-8").read() for p in (S, X, T)}
if "def pick(" in F[S]:
    sys.exit("server.py already contains this patch. Nothing to do.")

def sub(p, old, new):
    n = F[p].count(old)
    if n != 1: sys.exit("Cannot patch %s: anchor found %d times: %r" % (p, n, old[:80]))
    F[p] = F[p].replace(old, new)

def at_end(p, text):                       # just before the last </script>
    i = F[p].rfind("</script>")
    F[p] = F[p][:i] + text + "\n" + F[p][i:]

# ---------------------------------------------------------------- server.py
# 1. bank import: optional 8th column "skill"; re-importing a file adds skills to existing items
sub(S, '    seen = {(i["level"], i["type"], i["prompt"], i.get("passage", ""), i["answer"]) for i in BANKD}; n = 0',
       '    seen = {(i["level"], i["type"], i["prompt"], i.get("passage", ""), i["answer"]): i for i in BANKD}; n = upd = 0')
sub(S, r'''        if key in seen: continue
        seen.add(key); n += 1
        BANKD.append({"id": "b" + secrets.token_hex(4), "level": int(p[0]), "type": ty, "prompt": p[2], "answer": ans,
                      "hint": p[4] if len(p) > 4 else "", "passage": psg, "wrong": wr})''',
r'''        sk = re.sub(r"[^a-z]", "", (p[7] if len(p) > 7 else "").lower())[:12]
        if key in seen:
            if sk and not seen[key].get("skill"): seen[key]["skill"] = sk; upd += 1
            continue
        n += 1
        seen[key] = {"id": "b" + secrets.token_hex(4), "level": int(p[0]), "type": ty, "prompt": p[2], "answer": ans,
                     "hint": p[4] if len(p) > 4 else "", "passage": psg, "wrong": wr, "skill": sk}
        BANKD.append(seen[key])''')
sub(S, '    if n:\n        with open(BANK, "w", encoding="utf-8") as f: json.dump(BANKD, f)',
       '    if n or upd:\n        with open(BANK, "w", encoding="utf-8") as f: json.dump(BANKD, f)')

# 2. helpers: skill tag, passage sets, set-aware picking
sub(S, "def tid(h):\n", r'''SK_HINTS = (("Literal question", "literal"), ("Inference question", "inference"), ("Evaluation question", "evaluation"),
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

def tid(h):
''')

# 3. GET /api/practice (learner)
sub(S, '            if p == "/api/me":\n', r'''            if p == "/api/practice":
                l = next((x for x in D["learners"] if x["id"] == self.auth("learner")), None)
                if not l: return self.send(401, {"error": "Sign in first"})
                lv = q.get("level", [""])[0]; n = q.get("n", ["10"])[0]; n = max(1, min(30, int(n))) if n.isdigit() else 10
                pool = [i for i in BANKD if lv.isdigit() and i["level"] == int(lv)]
                return self.send(200, {"items": [dict(i, skill=skill_of(i)) for i in pick(pool, n)]})
            if p == "/api/me":
''')

# 4. assessment builder: keep sets together and pass the skill tag through
sub(S, 'return self.send(200, {"pool": len(pool), "items": random.sample(pool, min(n, len(pool)))})',
       'keep = q.get("sets", ["1"])[0] == "1"\n'
       '                    its = pick(pool, n, True) if keep else random.sample(pool, min(n, len(pool)))\n'
       '                    return self.send(200, {"pool": len(pool), "items": [dict(i, skill=skill_of(i)) for i in its]})')
sub(S, '"answer": i["answer"], "wrong": i.get("wrong", [])} for k, i in enumerate(items)]',
       '"answer": i["answer"], "wrong": i.get("wrong", []),\n'
       '                              "skill": re.sub(r"[^a-z]", "", str(i.get("skill", "")).lower())[:12]} for k, i in enumerate(items)]')

# 5. true / false / not stated keeps a fixed order in assessments
sub(S, 'rnd.shuffle(ch); o["choices"] = ch',
       'rnd.shuffle(ch); ch = ["True", "False", "Not stated"] if sorted(ch) == ["False", "Not stated", "True"] else ch; o["choices"] = ch')

# 6. store a running average per skill when practice is reported
sub(S, "    del h[:-80]\n", r'''    del h[:-80]
    sk = re.sub(r"[^a-z]", "", str(b.get("skill", "")).lower())[:12]
    if sk:
        k = l.setdefault("sk", {})
        if sk in k or len(k) < 20:
            s = k.setdefault(sk, {"n": 0, "acc": 0})
            s["acc"] = (s["acc"] * s["n"] + acc) / (s["n"] + 1); s["n"] += 1
''')

# ---------------------------------------------------------------- web/index.html (learner)
sub(X, "function startLevel(levelNum) {", "function startLevelLocal(levelNum) {")
sub(X, "const shuffled = [...(item.choices || [item.answer])].sort(() => Math.random() - 0.5);",
       'const base = [...(item.choices || [item.answer])], FIXED = ["True", "False", "Not stated"];\n'
       '            const shuffled = (base.length === 3 && FIXED.every(x => base.includes(x))) ? FIXED : base.sort(() => Math.random() - 0.5);')
sub(X, 'document.getElementById("clue-text").textContent = item.prompt;', "renderBank(item);")
sub(X, 'document.getElementById("hud-item-num").textContent = idx + 1;',
       'if (item.skill) document.getElementById("hud-skill-tag").textContent += " \\u2022 " + (SKILL_LABEL[item.skill] || item.skill);\n'
       '            document.getElementById("hud-item-num").textContent = idx + 1;')
sub(X, "st.errorTags[meta.errorTag] = (st.errorTags[meta.errorTag] || 0) + state.mistakes;",
       "const et = item.skill ? (SKILL_LABEL[item.skill] || item.skill) : meta.errorTag; st.errorTags[et] = (st.errorTags[et] || 0) + state.mistakes;")
sub(X, "earned, p: it.prompt });", 'earned, p: it.prompt, skill: it.skill || "" });')
at_end(X, r'''
        // ===== Server practice bank, word-bank chips, skill tags =====
        const SKILL_LABEL = { literal: "Literal", inference: "Inference", evaluation: "Evaluation", vocab: "Vocabulary", main: "Main idea", tf: "True / false / not stated", cause: "Cause and effect", pov: "Point of view", fact: "Fact and opinion", purpose: "Purpose", title: "Titles", grammar: "Grammar", homophones: "Homophones", reference: "Dictionary skills" };

        function renderBank(item) {
            const clue = document.getElementById("clue-text");
            let box = document.getElementById("bank-chips");
            if (!box) { box = document.createElement("div"); box.id = "bank-chips"; box.className = "flex flex-wrap justify-center gap-2 mb-2"; clue.parentNode.insertBefore(box, clue); }
            const m = /^Word bank:\s*(.+?)\.\s*Choose the best word:\s*(.+)$/.exec(item.prompt);
            if (m) {
                box.innerHTML = m[1].split(",").map(w => `<span class="px-3 py-1 rounded-xl bg-white border-2 border-indigo-300 font-display font-bold text-sm text-indigo-800">${escapeHtml(w.trim())}</span>`).join("");
                box.classList.remove("hidden"); clue.textContent = m[2];
            } else { box.innerHTML = ""; box.classList.add("hidden"); clue.textContent = item.prompt; }
        }

        async function startLevel(levelNum) {
            if (typeof SRV !== "undefined" && SRV.token) {
                try {
                    const r = await fetch(`/api/practice?level=${levelNum}&n=${SESSION_ITEMS}`, { headers: srvHead() });
                    const j = r.ok ? await r.json() : { items: [] };
                    if (j.items && j.items.length) {
                        state.placement = null; showBanner("");
                        state.selectedLevel = levelNum;
                        state.levelQueue = j.items.map(it => ({ id: "s" + it.id, level: it.level, type: it.type, prompt: it.prompt, hint: it.hint,
                            passage: it.passage || undefined, answer: it.answer, skill: it.skill || "",
                            choices: it.type === "choice" ? [it.answer, ...(it.wrong || [])] : undefined, distractors: it.level < 3 ? 2 : 3 }));
                        state.queueIndex = 0;
                        renderLevelMap(); loadActivityItem(0);
                        return;
                    }
                } catch (e) {}
            }
            startLevelLocal(levelNum);
        }''')

# ---------------------------------------------------------------- web/teacher.html
sub(T, '+panel("Guided-reading groups",', '+skillPanel()+panel("Guided-reading groups",')
sub(T, "/api/bank/draw?levels=${lv}&types=${ty}&n=${+f.n||10}", "/api/bank/draw?levels=${lv}&types=${ty}&n=${+f.n||10}&sets=${f.sets===false?0:1}")
sub(T, '<label><input type="checkbox" ${f.sr?"checked":""} onchange="ui.f.sr=this.checked"> Show score to learner</label>',
       '<label><input type="checkbox" ${f.sr?"checked":""} onchange="ui.f.sr=this.checked"> Show score to learner</label>'
       '<label><input type="checkbox" ${f.sets!==false?"checked":""} onchange="ui.f.sets=this.checked"> Keep passage questions together</label>')
sub(T, '<h3 class="font-bold text-sm mt-3">Item analysis (% correct)</h3>${ia}',
       '${skillSum(a,subs)}<h3 class="font-bold text-sm mt-3">Item analysis (% correct)</h3>${ia}')
at_end(T, r'''
// ===== Skills by question type =====
const SKL={literal:"Literal",inference:"Inference",evaluation:"Evaluation",vocab:"Vocabulary",main:"Main idea",tf:"True / false / not stated",cause:"Cause and effect",pov:"Point of view",fact:"Fact and opinion",purpose:"Purpose",title:"Titles",grammar:"Grammar",homophones:"Homophones",reference:"Dictionary skills"};
function skillPanel(){const t={};pool().forEach(l=>Object.entries(l.sk||{}).forEach(([k,v])=>{const o=t[k]=t[k]||{n:0,s:0,w:0};o.n+=v.n;o.s+=v.acc*v.n;if(v.acc<S.thr.acc)o.w++}));
 const rows=Object.entries(t).sort((a,b)=>a[1].s/a[1].n-b[1].s/b[1].n).map(([k,o])=>{const a=Math.round(o.s/o.n);return `<tr class="border-t"><td class="py-1 font-bold">${SKL[k]||esc(k)}</td><td>${o.n}</td><td class="font-black ${a>=80?"text-emerald-600":a>=50?"text-amber-700":"text-rose-600"}">${a}%</td><td class="text-xs text-slate-500">${o.w} learner(s) below ${S.thr.acc}%</td></tr>`}).join("");
 return panel("Skills by question type (weakest first)",rows?`<table class="w-full text-sm"><tr class="text-xs text-slate-400 text-left"><th>Skill</th><th>Items</th><th>Average</th><th></th></tr>${rows}</table>`:"<p class='text-sm text-slate-500'>No skill-tagged practice recorded yet.</p>")}
function skillSum(a,subs){if(!subs.length)return"";const t={};a.items.forEach(it=>{if(!it.skill)return;const o=t[it.skill]=t[it.skill]||{n:0,s:0};o.n++;o.s+=subs.reduce((x,r)=>x+(r.det[it.id]||0),0)/subs.length});
 const e=Object.entries(t);return e.length?`<h3 class="font-bold text-sm mt-3">By skill (% correct)</h3><div class="flex flex-wrap gap-2 text-xs font-bold">${e.map(([k,o])=>{const v=Math.round(100*o.s/o.n);return `<span class="px-2 py-1 rounded-lg ${v>=80?"bg-emerald-200":v>=50?"bg-amber-200":"bg-rose-200"}">${SKL[k]||esc(k)}: ${v}%</span>`}).join("")}</div>`:""}''')

# ---------------------------------------------------------------- bank files: add a skill column
HOM = set("they're their there too to two hear here write right sea see wear where won one buy by piece peace weather whether "
          "brake break knew new threw through its it's whose who's you're your principal principle stationery stationary "
          "except accept affect effect compliment complement".split())
def skill_for(c):
    pr, ans = c[2], c[3]
    if c[1].strip() == "tiles": return "homophones"
    if pr.startswith("Word bank:"): return "vocab"
    if re.search(r"alphabetical|[Gg]uide words|dictionary|thesaurus", pr): return "reference"
    if ans.lower() in HOM and "flew" not in pr: return "homophones"
    return "grammar"

tagged = {}
for path in glob.glob("banks/*language_skills*.txt"):
    out, n = [], 0
    for ln in open(path, encoding="utf-8").read().split("\n"):
        c = ln.split(" | ")
        if c[0].strip().isdigit() and len(c) == 7:
            c.append(skill_for(c)); n += 1
        out.append(" | ".join(c))
    tagged[path] = ("\n".join(out), n)

# ---------------------------------------------------------------- safety check, then write
compile(F[S], S, "exec")
for p in F:
    shutil.copy2(p, p + ".pretasks.bak")
    open(p, "w", encoding="utf-8").write(F[p])
for path, (txt, n) in tagged.items():
    shutil.copy2(path, path + ".pretasks.bak")
    open(path, "w", encoding="utf-8").write(txt)
    print("Tagged %d items in %s" % (n, path))
print("Patched %s, %s and %s (backups: *.pretasks.bak)." % (S, X, T))
print("Restart the server: it re-reads the banks and adds the skill tags to items already stored.")
