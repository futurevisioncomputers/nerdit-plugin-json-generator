# Motion visuals: `nerdit-motion` (owner, 2026-12-09)

A motion visual shows a process **happening**: coloured stages, boxes and arrows that appear in
order, a token that travels, real rows that change. The lesson carries a few lines of JSON; the
site engine `/nerdit-motion.js` draws and animates it. `check_motion.py` (run by the gate, and on
its own for an exported course) enforces this file. `scripts/motion.py` holds the closed lists.

Read this file only for a lesson that gets a motion visual. Design:
`docs/superpowers/specs/2026-12-09-lesson-motion-visuals-design.md`.

## Which style (choose by what the section shows, never by course category)

| What the section shows | Style | Examples |
|---|---|---|
| The whole course or lesson at a glance, in stages; an architecture | `bands` | course map at the start of Lesson 1, system layers |
| One thing moving through steps | `journey` | file → interpreter → output; a mark through an `if/elif` chain; list items through a `for` loop; `with` open → use → close |
| Concrete data being changed | `data` | filling blanks, dropping duplicates, `groupby` split → sum → combine, `merge`, an array plus 100 |
| A real-life situation, the "why" of the lesson | `story` | the lesson opening set in the course world (Meera's shop) |

Stay static (a normal figure): labelled parts ("anatomy"), Venn diagrams, decision tables,
definitions, single values.

**A style is wrong for a section when:** a `story` is not before the lesson's first numbered
section; a lesson has a second `bands` or a second `story`; a `data` visual's rows are not in the
lesson; a `journey` has fewer than 3 stations. The checker refuses all four.

## The three rules

1. **One look:** course colour tokens only (the engine cycles `--nb`, `--green`, `--orange`,
   `--amber`), icons only from `motion-icons.json`, pictures only from the list below. Never a hex colour.
2. **Limits per lesson:** at most one `story` (only as the opening), at most one `bands`; `journey` and
   `data` only where the section really is a process or a data change. Motion visuals do not count
   against the two-animated-diagrams cap of figures.md §18.
3. **The checker refuses a style used for the wrong kind of section** (the list above).

The finished frame must teach on its own: learners who reduce motion, and screenshots, see only it.

## Markup

```html
<p class="nerdit-visual-intro" data-nerdit-img="python-setup-and-first-script-01-motion1">…one line…</p>
<div class="nerdit-motion" data-style="journey" data-nerdit-img="python-setup-and-first-script-01-motion1">
  <script type="application/json" class="nerdit-motion-spec">{ …spec… }</script>
  <ol class="nerdit-motion-fallback"><li>Your file: sales_report.py</li>…</ol>
  <div class="nerdit-figure-caption">You write the file. The interpreter reads it and shows the result.</div>
</div>
```

- `journey` and `data` then get a check question (`<div class="nerdit-predict">`), tagged with the
  same `data-nerdit-img`. `story` and `bands` get only the intro and the caption.
- No visual gets reading steps (`<ol class="nerdit-visual-read">`): the animation steps through the
  process itself, so a numbered list under it says the same thing twice. The checker refuses one.
- The fallback list is exactly `fallback_items(spec)`: bands `"{stage}: {step}"` per step, journey
  `"{label}: {note}"` per station, data each step's caption, story `"{name}: {says}"` per panel.
- The lesson illustrator writes this markup (`kind: "motion"` plan items, ids `<lessonId>-motion<n>`),
  places a story or course map with `position: "before-section"`, and puts a visual where an old
  figure was with `position: "replace-figure"` + `replaces` (the start of that figure's `aria-label`).
- Load the engine **once per lesson**, after the first motion block and its siblings:
  `<script src="/nerdit-motion.js"></script>`.
- Write the spec raw, except `<` before a letter, `/` or `!`: write it `\u003c` (the admin's
  sanitizer deletes a script whose text looks like a tag). At most 4096 bytes per spec.

## Spec

Every spec: `{"v": 1, "style": "...", "label": "<one sentence for screen readers>", …}`.

- **bands**: `title`; `stages` 2–4 × `{label, note, steps: 1–4 × {label, note, icon, picture?}}`.
- **journey**: `traveller {label, icon}`; `stations` 3–7 × `{label, note, icon, badge, picture?, test?, passes?, result?}`;
  optional `loop {from, to, items}` (station indexes, inclusive; one loop; no decision inside it).
  A station with `test` is a decision. When one has `passes: true`, the token shows its `result` and
  every later decision is skipped; it continues at the next non-decision station, if any.
  An `else` is a decision with `"test": "else", "passes": true`.
- **data**: `columns`; `rows` 1–8 (cells: text, number or null for a blank); `steps` 2–6 × `{caption, ops}`.
  Ops (closed): `fill {row,col,value}` · `strike {row}` (struck, then removed) · `tag {rows,tag}` ·
  `highlight {rows?,cols?}` · `set {row,col,value}` · `group {by, result:{columns,rows}}` ·
  `add {row, tag?}` · `result {columns,rows}` · `join {with:{columns,rows}, on, how, result}` (how: inner, left, right, outer).
- **story**: `cast` 1–3 × `{id, name}` (id: `analyst`, `owner`, `robot`; names from the course world);
  `panels` 2–4 × `{who, says, props}`; a prop is exactly one of `{icon}`, `{chip}`, `{stamp}`, `{picture}`.
- **picture** (closed): `split {parts:[{label,value},{label,value}]}` · `dots-line {}` ·
  `squares {right,total}` (total ≤ 10) · `chip {text}` · `mini-table {rows}` (≤ 3 × 3) · `code {text}`.
  Put a picture only on the steps that carry the idea, at most 3 per visual.

## Traceable to the lesson

- **Strict — must appear exactly in the lesson's text, code or output:** every number, every code
  fragment (`code` pictures, `test` expressions, anything with `(`, `.` between names, or `_`), every
  table cell, column and row value, every file and variable name.
- **Loose — new teaching words are fine:** captions (one sentence, ≤ 20 words), bubbles (≤ 15 words),
  notes and labels (≤ 12 words), badges (≤ 18 characters). They may not contain a strict item that
  fails the strict test.
- Pass: a badge `2050` and a bubble "Meera adds morning and evening sales: 2050" (Lesson 1 prints 2050).
- Fail: a badge `3 lines skipped` (the lesson never states 3), or a `data` row `["Pune", 900]` when the
  lesson's table has no such row.

## Example (Lesson 1, §1)

```json
{"v": 1, "style": "journey", "label": "Your file goes into the Python interpreter, which shows the output.",
 "traveller": {"label": "sales_report.py", "icon": "file"},
 "stations": [
  {"label": "Your file", "note": "sales_report.py", "icon": "file", "badge": "saved"},
  {"label": "Python interpreter", "note": "reads each line", "icon": "terminal", "badge": "reading"},
  {"label": "Output", "note": "on your screen", "icon": "screen", "badge": "Python is working"}]}
```
