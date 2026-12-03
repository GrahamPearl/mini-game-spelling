# Project Extension Brief: CAPS Reading Quest (Grades 1–7)

## 1. Context & Architecture Constraints
- **Base Prototype:** Standalone single-file HTML/CSS/JavaScript web application (`index.html`) using Tailwind CSS CDN, Font Awesome, Web Speech API (`speechSynthesis`), and Web Audio API.
- **Target Deployment:** Browser-based classroom tool (must continue running cleanly as a self-contained single-file HTML/JS bundle without requiring a Node build step, while supporting JSON import/export for offline/network persistence).
- **Curriculum Alignment:** South African CAPS Home Language & First Additional Language (HL/FAL) Reading & Viewing progression across Grades 1–7:
  - **Phase 1: Foundation Phase (Grades 1–3)** — Levels 1–4
  - **Phase 2: Intermediate Phase (Grades 4–5)** — Levels 5–8
  - **Phase 3: Senior Phase (Grades 6–7)** — Levels 9–12

## 2. Core Functional Requirements to Extend

### A. Expand the 12-Level CAPS Reading Content Bank
Expand `DEFAULT_ACTIVITIES` from 1–2 sample items per level to **at least 6–8 curriculum-authentic items per level (72–96 items total)** using South African contexts, flora/fauna, geography, and age-appropriate vocabulary:
1. **Level 1 (Phonics & Sound-Spelling):** CVC/CCVC words, short/long vowels, onset-rime families.
2. **Level 2 (High-Frequency & Sight Words):** CAPS Foundation Phase sight word lists in contextual sentences.
3. **Level 3 (Blends, Digraphs & Word Families):** `sh`, `ch`, `th`, `wh`, `ph`, `str`, `spr`, `-ight`, `-ould`.
4. **Level 4 (Sentence Cloze & Literal Meaning):** 2–3 sentence micro-stories with literal missing-word construction.
5. **Level 5 (Syllables, Prefixes & Suffixes):** Multi-syllabic breakdown and affix construction (`un-`, `re-`, `dis-`, `mis-`, `-ful`, `-less`, `-tion`, `-ly`).
6. **Level 6 (Context Clues & Synonyms/Antonyms):** 3–4 sentence paragraphs requiring learners to deduce and spell target vocabulary from context.
7. **Level 7 (Fact vs. Opinion & Direct Retrieval):** Informational paragraphs with explicit detail retrieval and fact/opinion discrimination.
8. **Level 8 (Inference & Figurative Basics):** Short narratives testing implied meaning, similes, metaphors, and common idioms.
9. **Level 9 (Morphemes, Roots & Register):** Greek/Latin roots (`bio`, `geo`, `tele`, `spect`, `port`, `scrib`) and formal vs. informal register shifts.
10. **Level 10 (Main Idea, Summarizing & Text Purpose):** Multi-sentence informational/persuasive passages testing central theme and author's purpose.
11. **Level 11 (Cause-Effect & Point of View):** Logical connectors (`consequently`, `however`, `despite`) and identifying narrator/author attitude.
12. **Level 12 (Critical Evaluation & Synthesis):** Evaluating bias, persuasive techniques, unsupported generalizations, and synthesizing two short statements.

### B. Enhanced Scaffolding & Diagnostic Placement Engine
- Add a **5-Minute Baseline Placement Check** (1 adaptive item per phase) that automatically places a new learner at their optimal starting level (1–12) regardless of chronological grade.
- Enhance the **Adaptive Hint Ladder** inside `revealScaffoldHint()` to provide 2 progressive tiers of scaffolding before revealing the answer:
  - *Tier 1 Hint:* Structural/strategic cue (e.g., syllable count, signal word highlight, or passage sentence focus).
  - *Tier 2 Hint:* Elimination of 2 wrong choices (in `choice` mode) or auto-locking the first letter/morpheme (in `tiles` mode).

### C. Upgrade the Teacher Heatmap & Class Analytics
- Add **Grade / Class Filtering** and **Sorting** (sort by Name, Total Mastery, or Needs Support) to `#view-heatmap`.
- Add **Cell Click Inspection Modal/Popover** on the heatmap matrix so clicking `L6` for a specific learner displays their exact attempt history, average response time vs. phase benchmark, hint reliance %, and specific missed prompts.
- Add **CSV Export** alongside the existing JSON export so teachers can open learner progression scores directly in Excel/Google Sheets for CAPS SBA (School-Based Assessment) recording.
- Preserve full editing capabilities in the **Activity Bank** tab (allowing teachers to edit existing items, add custom multiple-choice distractors, and bulk-import activities via CSV/pipe-delimited text).

## 3. Coding & Deliverable Instructions for Claude.ai
1. Return the complete, updated single-file `index.html` with zero external dependencies beyond existing CDNs.
2. Ensure all new data structures remain backward-compatible with `localStorage` keys (`caps_rq_activities_v1`, `caps_rq_learners_v1`, `caps_rq_assets_v1`).
3. Keep UI components child-friendly, responsive on both classroom desktops and tablets, and accessible via both touch/mouse and physical keyboard.