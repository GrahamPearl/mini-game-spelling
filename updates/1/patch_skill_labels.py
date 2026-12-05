#!/usr/bin/env python3
"""patch_skill_labels.py: adds friendly names for the skills used by the Phase 1 banks
(morphology, roots, register) to the learner screen and the teacher dashboard.
Run from the project folder AFTER patch_tasks.py:   python3 patch_skill_labels.py
"""
import sys, shutil
EDITS = {
    "web/index.html":   ('homophones: "Homophones", reference: "Dictionary skills" };',
                         'homophones: "Homophones", reference: "Dictionary skills", morphology: "Word structure", roots: "Word roots", register: "Register" };'),
    "web/teacher.html": ('homophones:"Homophones",reference:"Dictionary skills"};',
                         'homophones:"Homophones",reference:"Dictionary skills",morphology:"Word structure",roots:"Word roots",register:"Register"};'),
}
data = {p: open(p, encoding="utf-8").read() for p in EDITS}
for p, (old, new) in EDITS.items():
    if new in data[p]: sys.exit("%s is already patched. Nothing to do." % p)
    if data[p].count(old) != 1: sys.exit("Cannot patch %s: run patch_tasks.py first (anchor not found)." % p)
for p, (old, new) in EDITS.items():
    shutil.copy2(p, p + ".prelabels.bak")
    open(p, "w", encoding="utf-8").write(data[p].replace(old, new))
    print("Patched", p)
