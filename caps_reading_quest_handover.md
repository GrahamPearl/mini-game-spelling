# CAPS Reading Quest: handover summary

Use this document to restart the work in a new chat. Attach it together with the project files (`server.py`, `web/index.html`, `web/teacher.html`, `banks/*.txt`, `content_schedule.md`) and say "continue from the handover".

## 1. What the project is

A reading and spelling program for South African Grades 1 to 7 (CAPS levels 1 to 12). It runs on one teacher computer.

- `server.py`: Python 3.8+ standard-library server. Stores data in `data/data.json`, loads banks from `banks/*.txt` into `data/bank.json`.
- `web/index.html`: learner app (sign-in by grade, class, name, PIN; practice; assessments; My Badges).
- `web/teacher.html`: teacher dashboard (Overview, Badges, Learners, Diagnostics, Assessments, Fluency, SBA Marks, Reports, Year-end, Settings). Server mode only.
- Bank file format (pipe-separated): `Level | Type | Prompt | Answer | Hint | Passage | Wrong options | Skill`.
- Item types: `tiles`, `choice`, `dictation`, `proof`, and now `order` (see section 3).

## 2. State at the end of this session

| Piece | Status |
|---|---|
| Teacher dashboard, SBA marks, reports, year-end, backups | Done and in the project files |
| Badges (server, teacher tab, learner shelf, certificates) | Done (`apply_badges.py`) |
| Practice from the server bank, passage sets kept together, fixed True/False/Not stated order, word-bank chips, skill tags, skills panels | Done (`patch_tasks.py`, then `patch_skill_labels.py`); present in the project's current `index.html`, `teacher.html`, `server.py` |
| New bank files (comprehension sets, language skills, foundation language, passage sets, true/false sets) | Generated; verify they are in the project's `banks/` folder and counted after a restart |
| `order` item type (word and sentence ordering, sequencing) | **Patch written (`patch_order.py`), not yet applied to the real project** |
| Order bank files (61 sentence-order, 20 sequencing) | Generated; unusable until `patch_order.py` is applied |

### Verification done on `patch_order.py`

- It applied cleanly to a mock project that reproduces the exact anchor lines of the real files.
- The complete resulting learner script and the appended block pass `node --check`.
- The server marking logic was tested: a perfect sequence scores 1.0, a partly correct one gets partial credit (0.5 and 0.33 in tests), an empty answer scores 0.
- **Not yet done:** running it on the real files and clicking through it in a browser. Treat it as untested in the browser.

## 3. What `patch_order.py` adds

Run it from the project folder after `patch_tasks.py` and `patch_skill_labels.py`. It refuses to run twice, checks that every anchor matches exactly once, and writes `*.preorder.bak` backups.

- **Server:** bank letter `o` maps to type `order`; marking compares each piece to its position (partial credit); assessments accept `order`; pieces are shuffled per learner (never left in the correct order).
- **Learner practice:** tap-to-order area. Sentence unscramble pieces are words; sequencing pieces are whole sentences (answer joined with `~`). Wrong pieces flash red; hint tier 2 places the first piece; tier 3 shows the answer.
- **Formal assessments:** same tap-to-order interface; answer is sent as the chosen pieces joined by `~`.
- **Teacher:** "order" added to the assessment builder; skill labels "Sentence building" and "Sequencing".

## 4. Next steps (in order)

1. **Apply and test the order type.**
   - Back up the project folder.
   - Copy the order bank files into `banks/`, run `python3 patch_order.py`, restart the server.
   - Check the startup count of items, then test in a browser: one sentence-order item and one sequencing item as a learner (correct, wrong, hints), then one in a formal assessment (including the teacher results and the "By skill" strip).
   - If an anchor fails, send the error line; do not edit the patch blindly.
2. **Confirm all new bank files are installed** and the counts match: comprehension sets 72, language skills 166, foundation language 56, passage sets 30, true/false sets 24, sentence order 61, sequencing 20.
3. **Teacher review of content before classroom use:** all Foundation (Levels 1 to 3) items and the Level 5, 6 and 9 passages, for grade fit and wording. Estimated pace for reviewed content is 40 to 60 items a day (an estimate, not measured).
4. **Phase 2 build items from `content_schedule.md` (Medium effort):** tap-to-identify, written response with a teacher rubric, silent reading rate, listening comprehension.
5. **Remaining content phases** (Phases 3 and 4 and the cross-cutting tasks) as laid out in `content_schedule.md`.
6. **Optional improvements:**
   - Word-level dictation diff and marking (current marking is positional).
   - Mastery based on recent attempts instead of the lifetime average, and stop levels auto-advancing without mastery.
   - Per-skill row on the parent report.
   - Keep error tags in server mode.
   - Write `data.json` less often (it is rewritten on every report).
   - Small bugs: speech language setting, an unused parameter, index-based remove.
7. **Engagement ideas, not started:** South African world map with level zones, Word Garden for missed words, streaks, class goal thermometer (no public leaderboards), companion pet, badge ladders, optional speech read-aloud, mini-games.

## 5. Caveats to keep in mind

- Built-in learner items (about 110) are still used when no server bank is available.
- In practice mode the answers are sent to the learner's browser, as with the built-in items. Formal assessments are marked on the server, and only dictation text is sent (the browser needs it to read aloud).
- Passage questions stay grouped only when the passage is 100 or more characters.
- Learner PINs are stored as readable text so the teacher can hand them out. Treat the `data` folder as private.
- Afrikaans and isiZulu tracks exist in the data but have no content yet.
- Not load-tested beyond one class set.

## 6. Files from this session (in `/mnt/user-data/outputs/`)

`badges-patch.md`, `apply_badges.py`, `patch_tasks.py`, `patch_skill_labels.py`, `patch_order.py`, `content_schedule.md`, and the `banks/` folder (comprehension sets 4-12, language skills 4-12, foundation language 1-3, passage sets 5-9, true/false sets 8-10, sentence order 3-10, sequencing 4-9).
