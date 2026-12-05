# CAPS Reading Quest: schedule of additional content tasks

Effort scale: **Low = 1-3 hours, Medium = a day, High = several days (3-5).**
"Content" means new bank items and the small code needed to make them work.
Order is by value for effort. Dependencies are listed so nothing is started too early.

Status key: DONE = delivered and patched, NEXT = start now, LATER = scheduled.

---

## Phase 0: foundation (DONE)

| Task | Effort | Status | What was delivered |
|---|---|---|---|
| Multi-question passage sets (L4-L12) | Low | DONE | `caps_activity_bank_comprehension_sets_4-12.txt` (72 items) |
| True / false / not stated | Low | DONE | Two passages in the same file |
| Grammar and language structures | Low | DONE | ~95 items in `caps_activity_bank_language_skills_4-12.txt` |
| Homophones and confused words | Low | DONE | 44 choice + 9 spelling items |
| Cloze with word bank | Low | DONE | 16 items, L6-L9 |
| Dictionary and thesaurus skills | Low | DONE | 12 items |
| UI and server support for the above | Low | DONE | `patch_tasks.py` (practice endpoint, sets, word-bank chips, skill tags) |

**Do this first:** run `patch_tasks.py`, restart the server, and test one practice round and one assessment per the checklist at the end of this file.

---

## Phase 1: week 1 (about 3 working days)

| # | Task | Effort | Depends on | Content to write | Code to add |
|---|---|---|---|---|---|
| 1.1 | **Content top-up for Foundation (L1-L3)** grammar and homophones | Low (2 h) | patch_tasks | 40 items: plurals, past tense, there/their, capital letters | None, bank rows only |
| 1.2 | **Passage sets for L5, L6 and L9** (none yet at L5 and L9; one at L6) | Low (3 h) | patch_tasks | 6 passages x 5 questions = 30 items | None |
| 1.3 | **Extra true / false / not stated sets** at L8-L10 | Low (2 h) | patch_tasks | 4 passages x 6 statements = 24 items | None |
| 1.4 | **Sentence unscramble** (tap words into order) | Medium (1 day) | patch_tasks | 60 sentences, L3-L10 | New item type `order`: bank letter `o`, answer = correct sentence; client tile UI reusing the tile pool with words; server `mark()` exact word-order match |
| 1.5 | **Sequencing story events** | Medium (same build as 1.4) | 1.4 | 20 stories x 4-5 sentences, L4-L9 | Same `order` type, prompt "Put the sentences in order", answer joined with `~` |

Phase total: roughly 3 days. 1.4 and 1.5 share one build, so do them together.

---

## Phase 2: week 2 (about 4 working days)

| # | Task | Effort | Depends on | Content to write | Code to add |
|---|---|---|---|---|---|
| 2.1 | **Tap-to-identify in text** (noun, verb, adjective, punctuation) | Medium (1 day) | patch_tasks | 40 short texts with target words, L5-L10 | Type `tap`: reuse proofreading tap UI; answer = list of words; server marks by comparing sets |
| 2.2 | **Short written response with teacher rubric** | Medium (1 day) | patch_tasks | 30 prompts (retell, summarise in 2 sentences, opinion with reason), L4-L12; 4-level rubric text | Type `write`: textarea, stored on the server unmarked; teacher scoring screen 0-4; score feeds SBA marks |
| 2.2a | Rubric and marking guide for teachers | Low (2 h) | 2.2 | One page per phase | Print view in the teacher dashboard |
| 2.3 | **Silent reading rate with comprehension check** | Medium (1 day) | patch_tasks | 12 passages at 60-250 words with 3 questions each, with a word count per passage | Timed reading screen; words per minute only counted when 2 of 3 answers are right; saved to the learner record |
| 2.4 | **Listening comprehension** | Medium (1 day) | patch_tasks | 15 passages of 60-120 words with 4 questions | Type `listen`: browser reads the passage aloud (twice at most), passage hidden during questions |

Phase total: roughly 4 days.

---

## Phase 3: week 3 (about 4 working days)

| # | Task | Effort | Depends on | Content to write | Code to add |
|---|---|---|---|---|---|
| 3.1 | **Teacher-led running record** (miscue types) | Medium (1 day) | Fluency screen | 6 more oral passages at graded levels; miscue guide | Extend the fluency screen: after tapping a word, choose substitution / omission / insertion / self-corrected; retell and expression scores; saved per record |
| 3.2 | **Matching pairs** (word-meaning, prefix-root, cause-effect) | Medium (1 day) | patch_tasks | 40 sets of 4-5 pairs | Type `match`: two columns, tap to pair; marking by pair set |
| 3.3 | **Word sort** (fact or opinion, formal or informal) | Medium (1 day) | 3.2 | 25 sorts of 6-8 items | Type `sort`: reuse the matching UI with two or three buckets |
| 3.4 | **Poetry and figurative language** | Medium (1 day) | patch_tasks | 12 original poems (to avoid copyright) with 4 questions each | None beyond passage sets; poems need line breaks, so allow `\n` in passages |

Phase total: roughly 4 days.

---

## Phase 4: weeks 4-5 (several days each)

| # | Task | Effort | Depends on | Content to write | Code to add |
|---|---|---|---|---|---|
| 4.1 | **Visual literacy** (poster, cartoon, graph, advert) | High (4 days) | Badge image upload | 30 images with 3 questions each, ideally original or licensed | Image upload for teachers, image field on bank items, image display above the question |
| 4.2 | **Picture-word and phonemic awareness (Grades 1-2)** | High (5 days) | 4.1 image plumbing | 60 pictures; 60 audio prompts or a consistent browser voice | Image-choice item type; audio playback; offline file packaging |
| 4.3 | **Adaptive item selection** | High (3-4 days) | Skill tags (done), 3 weeks of real learner data | None | Server picks next items from recent errors by skill and level; rolling mastery measure; teacher on/off switch |
| 4.4 | **Speech-recognition read-aloud** | High (4-5 days) | 3.1 | None | Browser speech API; accent testing with real learners before relying on it |

Do 4.3 only after the earlier phases have produced data. Keep 4.4 as optional until tested on real South African accents.

---

## Cross-cutting work (spread across phases)

| Task | Effort | When |
|---|---|---|
| Mastery calculation change (rolling 10 attempts instead of lifetime average) | Low (2 h) | Phase 1 |
| Stop auto-advancing to the next level without 80% mastery | Low (1 h) | Phase 1 |
| Word-level diff for dictation marking (server and client) | Medium (half a day) | Phase 2 |
| Afrikaans and isiZulu activity content (Foundation first) | High (ongoing; needs a language specialist) | Start in Phase 3 |
| Per-skill rows on the parent report | Low (3 h) | After Phase 2 |

---

## Effort summary

| Phase | Calendar | Items | Rough effort |
|---|---|---|---|
| 0 | Done | 7 | Delivered |
| 1 | Week 1 | 5 | ~3 days |
| 2 | Week 2 | 5 | ~4 days |
| 3 | Week 3 | 4 | ~4 days |
| 4 | Weeks 4-5 | 4 | ~16-18 days |
| Cross-cutting | Alongside | 5 | ~3 days plus language content |

Content writing dominates the effort for most tasks. A realistic pace for one person is 40-60 well-checked items per day, so budget review time for every bank file, preferably by a teacher in the target grade.

---

## Acceptance checklist for `patch_tasks.py`

1. Restart the server. The console reports the activity bank item count; new items are not duplicated on a second restart.
2. Sign in as a learner on Level 7 and play one round. Passage questions appear together; true / false / not stated always shows True, False, Not stated in that order.
3. Open a Level 6 round. A cloze question shows the word bank as chips above the sentence.
4. The header tag shows the skill (for example "Inference" or "Grammar").
5. In the teacher dashboard, Diagnostics shows a "Skills by question type" panel after a few answers.
6. Build an assessment with "Keep passage questions together" ticked. The drawn items show passages grouped, and results show a "By skill" strip.
7. Check `data/bank.json`: items from the new language-skills file have a `skill` value.
