# Claude.ai Instruction Guide: Extending "Alphabet Builder" with Typing Fluency & Grammar (Grades 3–5)

Copy and paste the prompt below into **Claude.ai**, attaching your current `index.html` file for **Alphabet Builder**.

---

## Prompt to Copy & Paste into Claude.ai

```text
I am attaching my single-file HTML/CSS/JS web application ("Alphabet Builder — Grade 3 Spelling Quest"). Please extend this application into a comprehensive Grade 3–5 Literacy Suite that adds **Typing Fluency Training** and **Sentence Structure & Grammar Challenges**, plus a **Teacher Literacy Heatmap & Student Feedback** system—while keeping the Craftpix Asset Drop-In Editor, Web Speech API Text-to-Speech, and single-file HTML structure intact.

Please implement the following upgrades cleanly inside the single HTML file:

### 1. Three Integrated Student Challenge Modes (Mode Switcher in Student Play View)
Keep the existing **Spelling Quest** mode and add two new interactive modes that share the Craftpix tile aesthetic and scoring engine:

1. **Mode A: Spelling Quest (Grades 3–5 Expanded)**
   - Add a **Grade Level filter (`Grade 3`, `Grade 4`, `Grade 5`, `All Grades`)** alongside difficulty tiers (`Easy 1x`, `Medium 1.5x`, `Hard 2x`).
   - Expand the default built-in dictionary to 24+ curated words spanning Grades 3–5, including prefixes/suffixes (*unbelievable, transportation, microscope, championship, environment, punctuation*).
   - Add an optional **"Syllable Breakdown"** hint button (e.g., `EN • VI • RON • MENT`) that costs a small accuracy point trade-off if used.

2. **Mode B: Typing Fluency Studio (Keyboard Mastery)**
   - Designed to build touch-typing speed and accuracy using the teacher's active dictionary words and short Grade 3–5 sentences.
   - Disable mouse-clicking tiles in this mode; students type directly on their physical keyboard.
   - Display each character as a Craftpix-styled tile that lights up **green** on an accurate keystroke, **red with a shake** on a typo, and highlights the **next target key** on a clean visual on-screen keyboard guide (color-coded by left/right hand home-row zones).
   - Track and display live **WPM (Words Per Minute)**, **Keystroke Accuracy %**, and award points based on `WPM × Accuracy % × Difficulty Multiplier`.

3. **Mode C: Grammar & Sentence Builder**
   - Includes two alternating challenge types editable by the teacher:
     - **Sentence Scramble (Syntax & Punctuation):** Presents scrambled word cards (including capitalized starter words and end punctuation tokens `.` `?` `!`). Students click or drag/arrange the word blocks in the right grammatical order to form a complete Grade 3–5 sentence, with Web Speech reading the completed sentence aloud upon success.
     - **Grammar Cloze (Parts of Speech & Verb Tense):** Presents a Grade 3–5 sentence with a missing word and a target grammar badge (e.g., *Past Tense Verb*, *Adjective*, *Conjunction*, *Pronoun*, *Possessive Noun*), offering 4 tactile multiple-choice word tiles (1 correct + 3 plausible grammatical distractors) plus a brief grammar rule explanation when answered.

### 2. Teacher Content Manager & Literacy Skill Heatmap
- Expand the **Teacher Dictionary** tab into a **Teacher Curriculum & Analytics Hub** with sub-tabs:
  1. **Spelling & Typing Words:** Existing CRUD + Bulk Import, now tagged with **Grade Level (3, 4, 5)** and **Syllables**.
  2. **Grammar & Sentence Bank:** Pre-loaded with 15+ Grade 3–5 sentences for both *Sentence Scramble* and *Grammar Cloze*, with a form allowing teachers to add/edit/delete custom grammar challenges.
  3. **Literacy Skill Heatmap & Student Feedback:**
     - A color-coded heatmap evaluating student performance across **Spelling Accuracy**, **Typing Speed (WPM)**, **Typing Keystroke Accuracy**, **Sentence Structure (Syntax)**, and **Parts of Speech / Grammar** across Grades 3–5.
     - Highlight weak patterns (e.g., *Double Consonants*, *Silent Letters*, *Verb Tense*, *Word Order*, *Home-Row Typos*).
     - Include a **Student End-of-Session Reflection Card** (confidence stars + quick tags like *"Fast typing!"*, *"Tricky silent letters"*, *"Grammar rules"* + optional note) visible to the teacher with **CSV Export**.

### 3. Constraints & Preservation
- Keep the entire application in **one single `.html` file** with Tailwind CSS and Font Awesome CDN links preserved.
- Ensure all custom PNG/SVG letter tiles uploaded in the **Craftpix Asset Drop-In Editor** automatically render across Spelling Quest, Typing Fluency Studio, and Sentence Builder initials.
```