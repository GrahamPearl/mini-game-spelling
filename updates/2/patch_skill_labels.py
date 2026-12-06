#!/usr/bin/env python3
"""patch_skill_labels.py: run AFTER patch_tasks.py, from the project folder.

1. Fixes skill detection on the server. The first version of patch_tasks.py missed hint prefixes
   with hyphens (main idea, cause and effect, point of view, fact or opinion, word structure) and
   true/false/not stated. This installs a complete lookup (safe to run if you already patched).
2. Adds friendly names for the Phase 1 skills (word structure, word roots, register) to the
   learner screen and the teacher dashboard.
"""
import sys, shutil

OLD_SK = '''def skill_of(i):
    if i.get("skill"): return i["skill"]
    m = re.match(r"(\\w+) question:", i.get("hint") or "")
    return m.group(1).lower() if m else ""
'''
NEW_SK = '''SK_HINTS = (("Literal question", "literal"), ("Inference question", "inference"), ("Evaluation question", "evaluation"),
            ("Vocabulary question", "vocab"), ("Main-idea question", "main"), ("Decide using ONLY", "tf"),
            ("Cause-and-effect question", "cause"), ("Point-of-view question", "pov"), ("Fact-or-opinion question", "fact"),
            ("Purpose question", "purpose"), ("Title question", "title"), ("Word-structure question", "morphology"),
            ("Root question", "roots"), ("Register question", "register"))

def skill_of(i):
    if i.get("skill"): return i["skill"]
    h = i.get("hint") or ""
    return next((k for pre, k in SK_HINTS if h.startswith(pre)), "")
'''
EDITS = {
    "server.py":        (OLD_SK, NEW_SK),
    "web/index.html":   ('homophones: "Homophones", reference: "Dictionary skills" };',
                         'homophones: "Homophones", reference: "Dictionary skills", morphology: "Word structure", roots: "Word roots", register: "Register" };'),
    "web/teacher.html": ('homophones:"Homophones",reference:"Dictionary skills"};',
                         'homophones:"Homophones",reference:"Dictionary skills",morphology:"Word structure",roots:"Word roots",register:"Register"};'),
}
data = {p: open(p, encoding="utf-8").read() for p in EDITS}
todo = []
for p, (old, new) in EDITS.items():
    if new in data[p]: print(p, "is already up to date."); continue
    if data[p].count(old) != 1: sys.exit("Cannot patch %s: run patch_tasks.py first (anchor not found)." % p)
    todo.append(p)
if "server.py" in todo: compile(data["server.py"].replace(OLD_SK, NEW_SK), "server.py", "exec")
for p in todo:
    shutil.copy2(p, p + ".prelabels.bak")
    open(p, "w", encoding="utf-8").write(data[p].replace(*EDITS[p]))
    print("Patched", p)
