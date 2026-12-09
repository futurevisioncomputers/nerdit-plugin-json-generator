# Lesson motion visuals ("nerdit-motion") — design

Date: 2026-12-09 · Owner decisions from the chat of the same day · Status: approved by the owner 2026-12-09

## 1. Why

Lessons explain processes with plain static diagrams: grey boxes, arrows, fixed hex colours, often
640 px wide and cramped on a phone. The owner wants students to *see the full process happen*:
colourful stages, boxes and arrows that appear in order, icons and small pictures in the boxes, so a
topic is understood faster. The owner's reference is an animated RAG infographic (three coloured
stages, each a row of boxes and arrows, revealed one after another).

Success: a student on a phone watches one visual and can retell the process in order. The site feels
more creative and more effective than plain diagrams, without feeling like decoration.

## 2. What the owner decided

- **Four visual styles, chosen by what the content is** (not by course category). The owner picked all
  four after seeing animated mockups (`.superpowers/brainstorm/736-1796797026/content/`
  `flowchart-a-icons.html` and `flowchart-alternatives.html` in the workspace root):

  | Style | id | What the section shows | Look |
  |---|---|---|---|
  | Stage bands | `bands` | the whole course or a lesson at a glance, in stages; an architecture | coloured stage bands stacked; inside each, boxes with icons joined by arrows |
  | Follow the data | `journey` | one thing moving through steps (a request, a value through an `if` chain, a loop item, a file opening and closing) | a winding coloured road; a token travels from station to station; a badge on the token changes ("raw data", "1,000 rows", "980 clean" …) |
  | Real data changes | `data` | concrete data being changed (cleaning, filtering, `groupby`, `merge`, an array plus 100) | the lesson's own example rows change in front of the student: a blank fills, a duplicate is struck out and removed, rows get tags, groups form, a new row gets a stamp |
  | Comic story | `story` | a real-life situation, the "why" of a lesson | panels with a person and a helper character, speech bubbles, small props, a stamp |

- **Every box carries an icon; key steps also carry a small picture** (an 80/20 split bar, dots with a
  fitted line, right/wrong squares, a result chip). No photos inside visuals — too small on a phone.
- **Phone first.** On a phone nothing scrolls sideways: stage bands put their boxes *down*, inside each
  band; on a tablet or laptop the boxes go *across*. The journey road always runs down the page.
- **Three rules**, all checked by the plugin's gate:
  1. **One look across all four styles:** the same course colours, the same icon set, the same fonts.
  2. **Limits per lesson:** at most one `story`, and only as the lesson's opening; at most one `bands`;
     `journey` and `data` only where a section really is a process or a data change.
  3. **The checker refuses a style used for the wrong kind of section**, the same way it checks figures today.
- **This replaces the old "two animated figures per course" cap** (figures.md template 18) for this kind
  of visual.
- **Pilot course:** *Python for Data Analysts – Core Skills* (`python-for-data-analysts-core-skills-1787570684568`,
  20 lessons, live). The owner exported its JSON; a copy is at
  `<workspace>/incoming/python-data-analysts/course-export.json`.
- **Pilot first** (standing owner rule): Lesson 1 only, all styles that fit it, previewed in the admin,
  owner OK, then the other 19 lessons.

## 3. Goals, non-goals, anti-goals

Goals
- A student on a 360 px phone can watch every visual without sideways scrolling, pause it, step through
  it and replay it.
- The AI writes these visuals for any topic from the lesson's own content; nobody hand-codes a visual.
- Old process figures in the pilot course are replaced where a section becomes a motion visual.
- New courses get the same visuals through the same plugin step.

Non-goals (this project)
- Explainer video export (the spec should not block reuse by `nerdit-story-video` later, but no video work now).
- Restyling the static figures that stay static (anatomy labels, Venn diagrams, decision tables).
- A public "type any topic, get a diagram" tool, or an admin editor for visuals.
- Converting old template-18 animated figures in other courses.

Anti-goals (it fails even if it works)
- Decoration that does not teach: **the finished frame must teach on its own** (reduced-motion learners
  and screenshots see only that frame).
- A slower lesson page on a phone, or a bigger catalogue: the lesson carries a few lines of JSON, never
  drawing code.
- Invented content: every label, number and row comes from the lesson (its text, code or output).
- A childish feel for intermediate learners: the comic stays a short opening, never the main explanation.
- Dark pages: visuals sit on light backgrounds (standing owner rule; code panels may stay dark).

## 4. Constraints found in the code

- The learner site (`nerdit/future-vision`) is Vite + React 19 on Firebase, not Next.js. It injects lesson
  HTML imperatively (`CourseView.tsx` `LessonContent`), re-runs `<script>` tags in the lesson
  (`runEmbeddedLessonScripts`) and already plays CSS-animated SVG figures (`utils/lessonAnimations.ts`:
  plays on scroll into view, tap to replay, reduced motion shows the final frame).
- **Precedent to copy:** lesson widgets are plain-JS engines in `future-vision/public/` loaded by
  `<script src="/nerdit-*.js">`, reading a JSON data block from the lesson. `nerdit-sim.js` already draws
  small pictures (flow, bars, table…) "from a few lines of data, so a lesson never carries drawing code".
  Contract docs live in the chapter generator's `references/` (`sim.md`, `runners/*.md`).
- The admin sanitizer (`nerdit-admin/src/utils/sanitizeLessonHtml.ts`) keeps `<script type="application/json">`
  data blocks and `<script src="/nerdit-*.js">` engines, and deletes a script whose text looks like a tag
  (write `<` before a letter as `<` in JSON, as `sim.md` says).
- Lesson CSS is canonical in the plugin (`skills/nerdit-chapter-generator/references/css8|9|10`), copied into
  both apps' `src/lesson-css/`; `node nerdit/scripts/check-lesson-sync.mjs` and both builds enforce the sync.
- Colours come from tokens only, never hex (`CORE.md` §7b).
- The picture icon set is `ICONS` in `skills/nerdit-chapter-generator/scripts/pictures.py` (18 icons today).
- `nerdit/future-vision` `build:deploy` runs `check-catalogue-size.mjs` (the 19 MB catalogue was behind the
  September Firestore egress bill).
- Existing-course visual work runs through `nerdit-lesson-illustrator` (`plan` then `apply`, input = admin
  export JSON, output = JSON for the admin's "Import JSON + Images"). Its rules: one objective per visual,
  the lesson's own names and values, the four teaching siblings around every inserted visual.
- Standing owner rules: content only through the plugin (no bypass scripts; rule and checker land
  together; verify on the real site); deploys, pushes and publishing need the owner's OK; lesson screen
  text stays English.

## 5. Approaches considered

1. **Spec in the lesson, drawn by a site engine — chosen** (owner left the "how" to Claude; Claude's pick).
   The lesson stores a short JSON spec; a new engine `/nerdit-motion.js` draws and animates it.
   + lesson stays small; one engine improves every course at once; phone/tablet layouts are easy;
   the checker validates a small spec; follows the `nerdit-sim` precedent.
   − needs site (and possibly admin) changes and deploys.
2. **Plugin draws the full animated SVG into the lesson** (extend template 18).
   + little site work. − large markup in every lesson (catalogue size), phone/tablet needs two drawings,
   any later design change means re-running every course.
3. **Rendered video clips per visual.** + any look. − heavy files, blurry text on phones, no step control,
   storage cost.

## 6. Design

### 6.1 Lesson markup (one contract file: `references/motion.md`)

```html
<div class="nerdit-motion" data-style="journey" data-motion="<lesson-unique id>">
  <script type="application/json" class="nerdit-motion-spec">{ …spec… }</script>
  <ol class="nerdit-motion-fallback"><li>Your file: sales_report.py</li>…</ol>
  <div class="nerdit-figure-caption">You write the file. The interpreter reads it and shows the result.</div>
</div>
<script src="/nerdit-motion.js"></script>   <!-- once per lesson, after the first visual -->
```

- The **fallback list** is the plain-text version (no JavaScript, search engines, screen readers); the engine
  hides it when it draws. It also makes the content checkable as text.
- Teaching siblings *(Claude's call)*: `journey` and `data` visuals get the illustrator's usual siblings
  (intro, reading steps, check question, caption). `story` openings and `bands` maps get only a one-line
  intro and the caption, so the opening stays short. Motion visuals do not count against any other
  visual limit (the illustrator has no quota; the §2 limits are their own).
- Size *(Claude's call)*: each spec at most 4 KB (checker); the engine at most about 40 KB unminified;
  the existing catalogue-size check is unchanged.

### 6.2 Spec per style (shape; field names are the builder's to finalise in `motion.md`)

- **bands** — `title`, `stages[]` (2–4) of `{label, note, steps[] (1–4) of {label, note, icon, picture?}}`.
  Stage colours come from the course tokens in order.
- **journey** — `traveller {label, icon}`, `stations[]` (3–7) of `{label, note, icon, badge, picture?}`.
  **Must support a decision** (the pilot course needs it: a mark of 72 fails `>= 80`, passes `>= 60`,
  gets "B"): a station may be a test with `{test, passes}` so the token visibly skips or takes a branch.
  **Must support a loop** (`for` items entering the body one at a time; `while` re-checking): a station
  group may repeat for listed items.
- **data** — `columns[]`, `rows[]` (≤ 8, from the lesson), `steps[]` (2–6) of `{caption, ops[]}`. Operations
  needed by this course: fill a cell, strike and remove a row, tag rows, highlight rows/columns/cells,
  change a value (e.g. +100), split rows into groups and show each group's result, add a new row,
  show a result table, join two small tables. Each step's caption is one short sentence.
- **story** — `cast[]` from a fixed character set drawn by the engine (a learner/analyst, a shop owner, a
  helper robot; colours from tokens), `panels[]` (2–4) of `{who, says, props[]}`. Names come from the
  course world (this course: Meera's shop in Surat, Diya).
- **icons** *(Claude's call)* — the engine carries its own SVG drawings (it is a static file on the site and
  cannot read plugin files). The plugin owns the list of icon **names** in one file,
  `references/motion-icons.json`; a check compares that list with the names the engine draws, so they
  cannot drift. Start from the current 18 picture icons and add what flowcharts need (e.g. file, terminal,
  play, loop, decision, group, merge). `render_pictures.py` is unchanged: it does not draw the new icons.
- **small pictures** — a fixed set: `split` bar, `dots-line`, `squares` (right/wrong), `chip`, `mini-table`,
  `code` chip. Numbers in them must appear in the lesson. *(Claude's call)* `picture` is optional on any box;
  the illustrator puts one on the steps that carry the idea, at most 3 per visual.
- **Closed lists** *(Claude's call)* — the style ids, the `data` operations, the icon names, the picture
  types and the cast are closed lists written in `motion.md` before the checker; the checker refuses
  anything else. Adding one later means updating `motion.md`, the engine and the checker together.
- **journey model, v1** *(Claude's call)* — stations in order; a station may be a decision `{test, passes}`
  (the token takes the passing branch and visibly skips the rest of the chain); a run of stations may
  repeat over listed items (a loop). No loop inside a decision and no decision inside a loop in v1 — the
  pilot course does not need it.

### 6.3 Engine behaviour (`/nerdit-motion.js` + lesson CSS)

- Plain JavaScript, no libraries (like the other engines; budget about the size of `nerdit-sim.js`).
  Animation by CSS classes / Web Animations; styles in the lesson CSS bundle.
- Plays when scrolled into view; controls: Play/Pause, Replay, Back/Next step, "Step n of m". Tap replays.
- `prefers-reduced-motion`: show the finished frame, keep Back/Next.
- Layout by the visual's own width: below about 600 px, `bands` boxes go down inside each band;
  above, across. `journey` road always vertical (wider, labels both sides on big screens). `data` table full
  width; `story` panels stacked.
- Accessible: `role="img"` + `aria-label` from the spec, keyboard-operable controls, readable at 360 px
  (labels ≥ 14 px, notes ≥ 12 px).
- Pace: one step every 1–1.5 s, a whole visual under about 10 s.
- Light background, course colour tokens only.

### 6.4 Plugin

- `nerdit-lesson-illustrator` gains motion items in its plan (`kind: "motion"`, `style`, the spec, the
  section/anchor it replaces or follows). `apply` inserts the markup, removes the old figure it replaces,
  and keeps the teaching siblings. The same step runs for new courses (the illustrator already runs after
  generation).
- New checker (gate step), e.g. `check_motion.py`: spec schema per style; the three rules (§2); icon and
  picture names from the closed lists; no hex colours; fallback list matches the spec; engine `<script>`
  present once; spec size.
- **What "traceable to the lesson" means** *(Claude's call)*:
  - **Strict (exact match in the lesson's text, code or output):** every number, every code fragment, every
    table cell and row value, every variable/column/file name.
  - **Loose (new words allowed):** speech bubbles, station notes, badges and step captions — the teaching
    words. Limits instead: short (a caption one sentence, a bubble at most about 15 words), and they may
    not contain a number, code fragment or name that fails the strict test.
  - Pass: a badge "2050" and a bubble "Meera adds morning and evening sales: 2050" (Lesson 1 prints 2050).
  - Fail: a badge "3 lines skipped" (Lesson 1 never states 3 skipped lines), or a `data` row
    `"Pune", 900` when the lesson's table has no such row.
- `references/motion.md` (contract) and a style-choice table in `references/style.md` (which content gets
  which style, with the pilot course's figures as examples).
- figures.md template 18 notes that motion visuals replace it for processes; the two-per-course cap no
  longer applies to motion visuals.
- Plugin version bump.

### 6.5 Site and admin

- `future-vision/public/nerdit-motion.js` + lesson CSS (synced to both apps).
- `CourseView` needs no new React code if the engine follows the `nerdit-sim` pattern; cleanup between
  lessons must stop timers/observers (builder to check how other engines handle a lesson change).
- **The admin preview must show motion visuals** (the owner reviews the pilot there). The admin has no
  `public/nerdit-*.js` copies today; the builder must find how admin preview loads engines and make
  motion visuals render there.

## 7. Pilot — Lesson 1 of the Python course

The export has 20 lessons and 30 old hand-drawn `nerdit-figure` SVGs (fixed hex colours, 640 px wide).
Candidates across the course (for the full run after the pilot):

- `journey`: L1 file → interpreter → output; L1 script runs top to bottom; L7 `if/elif/else` grade chain;
  L8 `for` items through the body; L8 `while` check–run–check; L13 `with` open → use → close;
  L15 CSV → `pd.read_csv` → DataFrame.
- `data`: L2 `"72"` → `int` → `float`; L9 comprehension adds 100 to each amount; L14 array + 100 and a
  True/False mask; L17 duplicates keep first/last; L18 `groupby` split → sum → combine; L19 `merge` joins;
  L16 `loc`/`iloc` selection.
- `bands`: course map in Lesson 1 (e.g. Python basics L1–6 · Logic and reuse L7–12 · Files and NumPy
  L13–14 · pandas analysis L15–19 · Visualise L20 — grouping is the illustrator's call, from the lesson list).
- `story`: lesson openings set in the course world (Meera's shop).
- Stay static: anatomy figures (L9, L10, L11, L16, L20), Venn diagrams (L5, L19), dictionary diagrams (L6),
  the L20 decision chart.

Pilot scope: Lesson 1's two process figures become `journey` visuals, plus a `story` opening and the
`bands` course map. Output: the full course JSON in which **only Lesson 1's content differs** from the
export (a check compares the other 19 lessons byte for byte, plus every lesson id and the questions).

How it reaches the site (from `nerdit-admin/docs/course-json-images-import-plan.md`): Course Data Manager
→ Import JSON + Images → load the existing course → upload the JSON (no images needed; everything is
inline) → prepare the draft → preview lessons. Nothing changes for learners until **Publish**, which the
owner presses after reviewing in the admin and on a phone. Publish keeps the course id, URL and settings
and saves a private backup; reimporting that backup restores the old course. Lesson ids stay the same,
so learner progress is untouched.

## 8. Order of work (for the plan)

1. Contract (`motion.md`), spec schemas, shared icon list.
2. Engine + lesson CSS, with a local test page covering all four styles at 360 px and 1024 px.
3. Checker + illustrator plan/apply support; tests.
4. Admin preview support.
5. Pilot Lesson 1 → import as draft → owner review on phone and in admin.
6. After owner OK: the other 19 lessons; deploys and plugin release only with the owner's OK.

## 9. Left to the builder

- Exact spec field names and the operation list for `data`, inside the shapes above.
- How the engine cleans up between lessons and how the admin preview loads it.
- Icon drawings and the character drawings (simple, flat, token colours, consistent with the mockups).
- Test approach for the engine (other engines' tests, if any, set the pattern).
