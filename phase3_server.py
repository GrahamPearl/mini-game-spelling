"""
phase3_server.py - server-side support for the Phase 3 item types "match" and "sort".

Item encoding (same in the bank file and in the learner app):
    match: answer = "left>right;left>right;..."          (4-5 pairs, every left and every right unique)
    sort : answer = "Bucket:item~item;Bucket:item~item"  (2-3 buckets, 6-8 items)
Characters  | ; > ~  and a colon in a bucket name must not appear inside item text.
Passages may contain the two characters backslash-n; call unescape_passage() when loading the bank.

Integration points in server.py (4 small edits):
  1. Bank loader : accept types "match" and "sort"; read an optional 8th column as the skill;
                   run  passage = unescape_passage(passage).
  2. /api/practice : for match/sort return the item with  answer  unchanged (practice shows feedback
                     instantly, as for tiles/choice).  No other change needed.
  3. /api/assess/start : for match/sort send  learner_view(item)  instead of the raw item, so the
                         answer never reaches the learner device.
  4. /api/assess/submit : for match/sort use  mark(item, answers[item_id])  which returns 0..1
                          (partial credit per correct pair) in place of the 0/1 you use now.
Then, and only then, tick "match" and "sort" in the teacher dashboard's assessment builder.
"""
import random


def unescape_passage(p):
    return (p or "").replace("\\n", "\n")


def pairs_of(item):
    ans = item["answer"]
    if item["type"] == "match":
        out = []
        for p in ans.split(";"):
            left, _, right = p.partition(">")
            out.append((left.strip(), right.strip()))
        return out
    out = []
    for b in ans.split(";"):
        name, _, rest = b.partition(":")
        out += [(x.strip(), name.strip()) for x in rest.split("~")]
    return out


def learner_view(item):
    """What a learner device may see during an assessment (no answers)."""
    P = pairs_of(item)
    left = [l for l, _ in P]
    random.shuffle(left)
    targets = list(dict.fromkeys(r for _, r in P))
    if item["type"] == "match":
        random.shuffle(targets)
    return {"id": item["id"], "level": item["level"], "type": item["type"], "prompt": item["prompt"],
            "passage": item.get("passage", ""), "skill": item.get("skill", ""), "left": left, "targets": targets}


def mark(item, submitted):
    """submitted = 'left>target;left>target'. Returns the fraction of pairs that are correct (0..1)."""
    want = dict(pairs_of(item))
    got = {}
    for part in (submitted or "").split(";"):
        left, _, right = part.partition(">")
        got[left.strip()] = right.strip()
    ok = sum(1 for l, r in want.items() if got.get(l) == r)
    return round(ok / len(want), 2) if want else 0.0
