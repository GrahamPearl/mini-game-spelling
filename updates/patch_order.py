#!/usr/bin/env python3
"""patch_order.py: adds the new "order" item type (Phase 1 tasks 1.4 and 1.5).

  * Sentence unscramble: tap the words into order. Bank answer = the correct sentence.
  * Sequencing: tap sentences into order. Bank answer = sentences joined with ~
  * Works in learner practice, in formal assessments (marked on the server, partial credit
    for each piece in the right place) and in the teacher's assessment builder.

Run from the project folder AFTER patch_tasks.py (and patch_skill_labels.py):
    python3 patch_order.py
Backups are saved as <file>.preorder.bak. Nothing is written unless every edit matches.
"""
import sys, shutil

S, X, T = "server.py", "web/index.html", "web/teacher.html"
F = {p: open(p, encoding="utf-8").read() for p in (S, X, T)}
if "patch_order" in F[S]:
    sys.exit("The order type is already installed. Nothing to do.")
if "def pick(" not in F[S] or "SKILL_LABEL" not in F[X]:
    sys.exit("Run patch_tasks.py first (this patch builds on it).")

def sub(p, old, new):
    n = F[p].count(old)
    if n != 1: sys.exit("Cannot patch %s: anchor found %d times: %r" % (p, n, old[:80]))
    F[p] = F[p].replace(old, new)

def at_end(p, text):
    i = F[p].rfind("</script>")
    F[p] = F[p][:i] + text + "\n" + F[p][i:]

# ------------------------------------------------------------------ server.py
sub(S, '{"c": "choice", "d": "dictation", "p": "proof"}.get(p[1][:1].lower(), "tiles")',
       '{"c": "choice", "d": "dictation", "p": "proof", "o": "order"}.get(p[1][:1].lower(), "tiles")  # patch_order')
sub(S, '    if t == "dictation":\n', r'''    if t == "order":
        a = it["answer"]; want = a.split("~") if "~" in a else a.split(); got = r.split("~") if r else []
        return sum(1 for i, w in enumerate(want) if i < len(got) and got[i] == w) / max(1, len(want))
    if t == "dictation":
''')
sub(S, 'i.get("type") in ("tiles", "choice", "dictation", "proof")', 'i.get("type") in ("tiles", "choice", "dictation", "proof", "order")')
sub(S, 'if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech',
       'if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech\n'
       '                if it["type"] == "order":\n'
       '                    pcs = it["answer"].split("~") if "~" in it["answer"] else it["answer"].split(); o["pieces"] = pcs[:]\n'
       '                    for _ in range(8):\n'
       '                        rnd.shuffle(o["pieces"])\n'
       '                        if o["pieces"] != pcs: break')

# ------------------------------------------------------------------ web/teacher.html
sub(T, 'const ATYPES=["tiles","choice","dictation","proof"];', 'const ATYPES=["tiles","choice","dictation","proof","order"];')
sub(T, 'reference:"Dictionary skills"', 'reference:"Dictionary skills",syntax:"Sentence building",sequence:"Sequencing"')

# ------------------------------------------------------------------ web/index.html
sub(X, 'reference: "Dictionary skills"', 'reference: "Dictionary skills", syntax: "Sentence building", sequence: "Sequencing"')

sub(X, "<!-- INTERACTION MODE B: COMPREHENSION CHOICE -->", r'''<!-- INTERACTION MODE D: WORD / SENTENCE ORDER -->
            <div id="interaction-order-area" class="hidden w-full max-w-3xl flex flex-col items-center">
                <div id="order-slots" class="w-full flex flex-wrap items-center justify-center gap-2 sm:gap-2.5 min-h-[72px] p-3 rounded-3xl bg-amber-100/70 border-2 border-dashed border-amber-300 mb-3"></div>
                <div class="w-full bg-amber-50/90 rounded-3xl border-2 border-amber-200 p-4 mb-4 shadow-inner">
                    <div class="text-center text-[11px] font-extrabold uppercase tracking-wider text-amber-700/80 mb-2.5">Tap the pieces in the right order</div>
                    <div id="order-pool" class="flex flex-wrap items-center justify-center gap-2.5 min-h-[68px]"></div>
                </div>
                <div class="flex flex-wrap items-center justify-center gap-2.5">
                    <button onclick="clearOrder()" class="btn-chunky px-4 py-2.5 rounded-2xl bg-slate-200 hover:bg-slate-300 text-slate-700 font-display font-bold text-sm shadow-[0_3px_0_#94A3B8]"><i class="fa-solid fa-rotate-left mr-1"></i> Clear</button>
                    <button onclick="submitOrder()" class="btn-chunky px-7 py-2.5 rounded-2xl bg-gradient-to-b from-emerald-400 to-emerald-600 text-white font-display font-bold text-base shadow-[0_4px_0_#047857]"><i class="fa-solid fa-check-circle mr-1"></i> Check Answer</button>
                </div>
            </div>
            <!-- INTERACTION MODE B: COMPREHENSION CHOICE -->''')

sub(X, "setupTextArea(item);", "setupTextArea(item); setupOrderArea(item);")
sub(X, '} else if (item.type === "choice") {',
       '} else if (item.type === "order") {\n'
       '                tilesArea.classList.add("hidden"); choiceArea.classList.add("hidden");\n'
       '            } else if (item.type === "choice") {')
sub(X, '} else if (it.type === "proof") {', '} else if (it.type === "order") {\n'
       '                    txt = orderHint();\n'
       '                } else if (it.type === "proof") {')
sub(X, r'${it.type === "proof" ? it.answer.replace(/;/g, ", ").replace(/>/g, " \u2192 ") : it.answer}', "${fmtAns(it)}")
sub(X, r'${item.type === "proof" ? item.answer.replace(/;/g, ", ").replace(/>/g, " \u2192 ") : item.answer}', "${fmtAns(item)}")
sub(X, 'else if (it.type === "proof") h +=', 'else if (it.type === "order") h += asOrderHtml(it);\n            else if (it.type === "proof") h +=')

at_end(X, r'''
        // ===== Word / sentence ordering (patch_order) =====
        const orderParts = a => a.indexOf("~") > -1 ? a.split("~") : a.split(" ");
        const fmtAns = x => x.type === "proof" ? x.answer.replace(/;/g, ", ").replace(/>/g, " \u2192 ") : x.type === "order" ? x.answer.split("~").join(" / ") : x.answer;

        function setupOrderArea(item) {
            const area = document.getElementById("interaction-order-area");
            area.classList.toggle("hidden", item.type !== "order");
            if (item.type === "order") setupOrder(item);
        }
        function setupOrder(item) {
            const target = orderParts(item.answer), seq = item.answer.indexOf("~") > -1;
            let pool, tries = 0;
            do { pool = target.map((t, i) => ({ id: i, text: t })).sort(() => Math.random() - 0.5); }
            while (target.length > 1 && pool.every((p, i) => p.text === target[i]) && ++tries < 10);
            state.order = { target, seq, pool, placed: [], lock: false };
            renderOrder();
        }
        function renderOrder() {
            const o = state.order, slots = document.getElementById("order-slots"), poolEl = document.getElementById("order-pool");
            slots.classList.toggle("flex-col", o.seq); slots.classList.toggle("flex-wrap", !o.seq);
            const chip = (p, fn) => `<button type="button" onclick="${fn}" class="letter-tile px-4 py-3 rounded-2xl font-display font-bold text-lg text-slate-900 cursor-pointer ${o.seq ? "w-full text-left" : ""}">${escapeHtml(p.text)}</button>`;
            slots.innerHTML = o.placed.length ? o.placed.map((p, k) => chip(p, `orderRemove(${k})`)).join("") : '<span class="text-amber-700/80 font-bold text-sm">Your answer goes here</span>';
            poolEl.innerHTML = o.pool.filter(p => !o.placed.includes(p)).map(p => chip(p, `orderPlace(${p.id})`)).join("");
        }
        function orderPlace(id) {
            if (state.isSolved) return;
            const o = state.order, p = o.pool.find(x => x.id === id);
            if (!p || o.placed.includes(p)) return;
            o.placed.push(p); playTone("pop"); renderOrder();
        }
        function orderRemove(k) {
            const o = state.order;
            if (state.isSolved || (o.lock && k === 0)) return;
            o.placed.splice(k, 1); playTone("remove"); renderOrder();
        }
        function clearOrder() {
            if (state.isSolved) return;
            const o = state.order; o.placed = o.lock ? o.placed.slice(0, 1) : []; renderOrder();
        }
        function submitOrder() {
            if (state.isSolved) return;
            const o = state.order, f = document.getElementById("feedback-message");
            if (o.placed.length < o.target.length) {
                f.textContent = "Place every piece first."; f.className = "h-6 mt-2.5 text-sm font-extrabold text-rose-600 text-center"; return;
            }
            const bad = o.placed.map((p, i) => p.text !== o.target[i]);
            if (!bad.some(Boolean)) { completeCurrentTask(); return; }
            state.mistakes++; playTone("wrong");
            f.textContent = "Not quite. The red pieces are in the wrong place.";
            f.className = "h-6 mt-2.5 text-sm font-extrabold text-rose-600 text-center";
            const kids = document.getElementById("order-slots").children;
            bad.forEach((b, i) => { if (b && kids[i]) { kids[i].classList.remove("tile-wrong"); void kids[i].offsetWidth; kids[i].classList.add("tile-wrong"); } });
            if (state.mistakes >= 2) revealScaffoldHint(true);
        }
        function orderHint() {
            const o = state.order, first = o.pool.find(p => p.text === o.target[0]);
            o.placed = first ? [first] : []; o.lock = true; renderOrder();
            return `Tier 2 \u2022 The first piece is placed for you: "${o.target[0]}". Now build the rest!`;
        }

        // Formal assessments: pieces arrive shuffled from the server; the answer is the chosen pieces joined by ~
        function asOrderHtml(it) {
            AS.ord = AS.ord || {};
            const ch = AS.ord[it.id] || [];
            const placed = ch.map((idx, k) => `<button class="${BIG}" onclick="asOrd('${it.id}',${k},true)">${escapeHtml(it.pieces[idx])}</button>`).join(" ");
            const left = it.pieces.map((t, idx) => ch.includes(idx) ? "" : `<button class="${BIG}" onclick="asOrd('${it.id}',${idx},false)">${escapeHtml(t)}</button>`).join(" ");
            return `<p class="text-xs font-bold text-slate-500 mb-1">Tap the pieces in the right order.</p><div class="flex flex-wrap gap-2 mb-3 p-2 border-2 border-dashed border-amber-300 rounded-2xl min-h-[72px]">${placed}</div><div class="flex flex-wrap gap-2 mb-2">${left}</div><button class="${BIG}" onclick="asOrdClear('${it.id}')">Clear</button>`;
        }
        function asOrd(id, i, remove) {
            AS.ord = AS.ord || {};
            const a = AS.ord[id] = AS.ord[id] || [], it = AS.items.find(x => x.id === id);
            if (remove) a.splice(i, 1); else a.push(i);
            AS.ans[id] = a.map(j => it.pieces[j]).join("~");
            asRender();
        }
        function asOrdClear(id) { AS.ord = AS.ord || {}; AS.ord[id] = []; AS.ans[id] = ""; asRender(); }''')

# ------------------------------------------------------------------ safety check, then write
compile(F[S], S, "exec")
for p in F:
    shutil.copy2(p, p + ".preorder.bak")
    open(p, "w", encoding="utf-8").write(F[p])
print("Order type installed in %s, %s and %s (backups: *.preorder.bak)." % (S, X, T))
print("Copy the new bank files into banks/ and restart the server.")
