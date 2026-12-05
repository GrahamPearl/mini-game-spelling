#!/usr/bin/env python3
"""Apply badges-patch.md to server.py, web/index.html and web/teacher.html.

Run from the project folder (the one containing server.py):
    python3 apply_badges.py [path/to/badges-patch.md]
Backups are saved as <file>.bak. Nothing is written unless every edit matches.
"""
import re, sys, shutil, textwrap

MD = sys.argv[1] if len(sys.argv) > 1 else "badges-patch.md"
S, X, T = "server.py", "web/index.html", "web/teacher.html"

# 1. Read the code blocks from the patch document, grouped by section id (1a, 2c, ...)
B, key, fence, cur = {}, None, False, []
for ln in open(MD, encoding="utf-8").read().split("\n"):
    m = re.match(r"###\s+(\d[a-z])\.", ln)
    if m and not fence:
        key = m.group(1); B[key] = []; continue
    if ln.startswith("```"):
        if fence: B[key].append("\n".join(cur))
        fence, cur = not fence, []
        continue
    if fence: cur.append(ln)

F = {p: open(p, encoding="utf-8").read() for p in (S, X, T)}
if "badge_lib" in F[S]:
    sys.exit("server.py already contains the badge code. Nothing to do.")

def sub(p, old, new):
    n = F[p].count(old)
    if n != 1: sys.exit("Cannot patch %s: anchor found %d times: %r" % (p, n, old[:70]))
    F[p] = F[p].replace(old, new)

def rep(p, k, i=0):                      # FIND/REPLACE pair number i in section k
    sub(p, B[k][2 * i], B[k][2 * i + 1])

def after(p, anchor, text):  sub(p, anchor, anchor + text)
def before(p, anchor, text): sub(p, anchor, text + anchor)

def at_end(p, text):                     # just before the last </script>
    i = F[p].rfind("</script>")
    F[p] = F[p][:i] + text + "\n" + F[p][i:]

# 2. server.py
rep(S, "1a"); rep(S, "1b"); rep(S, "1c")
before(S, '            if p == "/api/me":\n', B["1d"][0] + "\n")
after(S, '\n            if not self.auth("teacher"): return self.deny()\n', B["1e"][0] + "\n")
before(S, "    def teacher_assess(self, b):\n", B["1f"][0] + "\n\n")

# 3. web/teacher.html
rep(T, "2a", 0); rep(T, "2a", 1); rep(T, "2b")
at_end(T, B["2c"][0])

# 4. web/index.html
before(X, "    </style>\n", "        " + B["3a"][0].replace("\n", "\n        ") + "\n")
m = re.search(r"<span>Tile Assets</span>\s*</button>", F[X])
if not m: sys.exit("Cannot find the Tile Assets button in index.html")
F[X] = F[X][:m.end()] + "\n                " + B["3b"][0] + F[X][m.end():]
j = F[X].rfind("\n", 0, F[X].index("<script>")) + 1
F[X] = F[X][:j] + B["3c"][0] + "\n\n" + F[X][j:]
sub(X, B["3d"][0], B["3d"][1])
sub(X, '["play", "heatmap", "fluency", "teacher", "assets"].forEach(v => {', B["3d"][2])
sub(X, 'if (mode === "play") renderLevelMap();', 'if (mode === "play") renderLevelMap();\n            ' + B["3d"][3])
at_end(X, B["3e"][0])
after(X, "SRV.assess = me.assess || []; if (SRV.assess.length) asPrompt();\n",
      textwrap.indent(B["3f"][0], "            ") + "\n")

# 5. Safety check, then write
compile(F[S], S, "exec")
for p in F:
    shutil.copy2(p, p + ".bak")
    open(p, "w", encoding="utf-8").write(F[p])
print("Badges patch applied to %s, %s and %s (backups: *.bak)." % (S, X, T))
print("Restart the server, then follow the test checklist in badges-patch.md.")
