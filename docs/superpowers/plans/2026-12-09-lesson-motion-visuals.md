# Lesson Motion Visuals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lessons show processes as animated, phone-first visuals in four styles (stage bands, follow the data, real data changes, comic story), written by the plugin as a small JSON spec and drawn by a site engine; piloted on Lesson 1 of *Python for Data Analysts – Core Skills*.

**Architecture:** A lesson carries `<div class="nerdit-motion">` with a JSON spec and a plain-text fallback list; `/nerdit-motion.js` (plain JS, no libraries, canonical copy in the plugin like `nerdit-sim.js`) draws and animates it. A Python module + gate checker enforces the spec, the three rules and traceability; the lesson illustrator plans and inserts motion items and replaces old figures. The public draft-preview page learns to keep motion specs and mount the engine so the owner can review before Publish.

**Tech Stack:** Python 3 stdlib + pytest (plugin), plain ES5-style JS + CSS (engine), React 19 + Vite + Vitest/jsdom + DOMPurify (site `nerdit/future-vision`, admin `nerdit-admin`).

**Spec:** `nerdit-plugin-json-generator/docs/superpowers/specs/2026-12-09-lesson-motion-visuals-design.md`

Paths below are relative to the workspace root `d:\siddharth\nerdit-backup\nerdit-mainAndPlugin\nerdit-mainAndPlugin\`. Short names: **CG** = `nerdit-plugin-json-generator/skills/nerdit-chapter-generator`, **IL** = `nerdit-plugin-json-generator/skills/nerdit-lesson-illustrator`, **SITE** = `nerdit/future-vision`, **ADMIN** = `nerdit-admin`.

## Global Constraints

- Colours: tokens only — `var(--nb)`, `var(--orange)`, `var(--green)`, `var(--amber)`, `var(--tx)`, `var(--tx-m)`, `var(--bg-soft)`, `var(--white)`, `var(--bd)`, `var(--bd-soft)` (CORE.md §7b). No hex anywhere in lesson content, spec, engine inline styles or the new CSS. Stage colours cycle `--nb`, `--green`, `--orange`, `--amber`; tints via `color-mix(in srgb, var(--X) 12%, var(--white))`.
- Light backgrounds only.
- Phone first: at 360 px nothing scrolls sideways. Wide layout when the visual's own width is **≥ 600 px**; below that `bands` boxes go down inside each band. `journey` road always vertical.
- Text sizes at 360 px: labels **≥ 14 px**, notes **≥ 12 px**.
- Pace: one step every **1.2 s** (within 1–1.5 s); a whole visual **≤ 10 s**.
- `prefers-reduced-motion: reduce` → show the finished frame, no autoplay, Back/Next still work. **The finished frame must teach on its own.**
- Spec ≤ **4096 bytes** each (UTF-8 JSON text). Engine ≤ **40 KB** unminified, no libraries.
- Whole course JSON stays under `MAX_DOC_BYTES = 1_000_000` (`CG/scripts/assemble_course.py`; one Firestore document). The pilot course export is 741,006 bytes.
- In spec JSON, write `<` before a letter, `/` or `!` as `\u003c` (the admin sanitizer deletes a script whose text looks like a tag).
- Limits per lesson: at most **one `story`, only before the lesson's first numbered section**; at most **one `bands`**; `journey`/`data` only where the section is a process / a data change.
- Siblings: `journey`/`data` get intro + caption + reading steps + check question; `story`/`bands` get intro + caption only.
- Traceability: strict (exact in the lesson's text, code or output) for every number, code fragment, table cell/row, variable/column/file name; loose for captions, notes, badges, bubbles (caption one sentence ≤ 20 words, bubble ≤ 15 words, note ≤ 12 words, badge ≤ 18 characters) which may not contain a strict item that fails.
- Lesson screen text in English.
- Content only through the plugin; rule and checker land together.
- `nerdit` has unrelated uncommitted work on `main`: stage only the files a task names; never `git add -A` / `git add .`. Work on branch `feat/motion-visuals` in each of the three repos.
- Deploys, pushes and publishing need the owner's explicit OK.

## Review Focus

1. **A lesson change in the classroom mid-animation** (the lesson's `<script src>` re-runs on every lesson) — expect exactly one rendered visual per block, no timers left on detached nodes. Test: `mount_twice_renders_once` and `detached_visuals_stop` in Task 3.
2. **A malformed or unknown-version spec in a published lesson** — expect that visual's fallback list to stay visible and every other visual on the page to still render. Test: `bad_spec_keeps_fallback` in Task 3.
3. **A long code label on a 360 px phone** (e.g. `pd.read_csv("sales.csv")`) — expect wrapping inside the box, never sideways scroll. Test: `css_wraps_long_labels` in Task 3.
4. **Back/Next at the ends and while playing** — Back disabled on step 1, Next disabled on the last step, pressing either pauses autoplay. Test: `controls_bounds_and_pause` in Task 3.
5. **Course size creeping over one Firestore document** after 20 lessons of specs — expect `compare_courses.py` to fail above `MAX_DOC_BYTES`. Test: `test_over_doc_limit_fails` in Task 5.

---

## Spec format (fixed here; Tasks 1–6 all use it)

```json
{"v": 1, "style": "journey", "label": "<aria label, one sentence>", ...style fields}
```
- **bands**: `title` str; `stages` 2–4 × `{label, note, steps: 1–4 × {label, note, icon, picture?}}`.
- **journey**: `traveller {label, icon}`; `stations` 3–7 × `{label, note, icon, badge, picture?, test?, passes?, result?}`; optional `loop {from, to, items: [str]}` (station indexes, inclusive; ≤ 1 loop; no `test` inside a loop range). Decision rule: a station with `test` is a decision; when one has `passes: true` the token shows its `result` as badge and skips (dims) every later decision station, continuing at the next non-decision station if any.
- **data**: `columns` [str]; `rows` ≤ 8 × [cell] (cell = str | number | null); `steps` 2–6 × `{caption, ops: [Op]}`. Ops (closed list): `fill {row,col,value}`, `strike {row}` (strike then remove), `tag {rows,tag}`, `highlight {rows?,cols?}`, `set {row,col,value}`, `group {by, result:{columns,rows}}`, `add {row, tag?}`, `result {columns,rows}`, `join {with:{columns,rows}, on, how: inner|left|right|outer, result:{columns,rows}}`.
- **story**: `cast` [{id: analyst|owner|robot, name}]; `panels` 2–4 × `{who, says, props: [Prop]}`; Prop = `{icon}` | `{chip}` | `{stamp}` | `{picture}`.
- **picture** (closed): `split {parts:[{label,value},{label,value}]}`, `dots-line {}`, `squares {right,total}` (total ≤ 10), `chip {text}`, `mini-table {rows}` (≤ 3×3), `code {text}`.
- **icon**: a name in `CG/references/motion-icons.json`.

Lesson markup (written by the illustrator, checked by the gate):
```html
<p class="nerdit-visual-intro" data-nerdit-img="{id}">…</p>
<div class="nerdit-motion" data-style="{style}" data-nerdit-img="{id}">
  <script type="application/json" class="nerdit-motion-spec">{spec}</script>
  <ol class="nerdit-motion-fallback"><li>…</li></ol>
  <div class="nerdit-figure-caption">…</div>
</div>
<!-- journey/data only: <ol class="nerdit-visual-read" …> and <div class="nerdit-predict" …> as blocks_v2 writes them -->
<script src="/nerdit-motion.js"></script>   <!-- once per lesson, right after the first nerdit-motion block's siblings -->
```

---

### Task 1: Spec module, icon list and contract

**Files:**
- Create: `CG/scripts/motion.py`, `CG/references/motion-icons.json`, `CG/references/motion.md`
- Test: `CG/scripts/test_motion.py`

**Interfaces:**
- Produces:
  - `STYLES: tuple[str, ...] = ("bands", "journey", "data", "story")`, `DATA_OPS`, `PICTURES`, `CAST = ("analyst", "owner", "robot")`, `MAX_SPEC_BYTES = 4096`
  - `load_icons(path: Path = ICONS_FILE) -> list[str]`
  - `validate_spec(spec: dict) -> list[str]` — schema per style (field types, counts, closed lists, decision/loop rules); empty list = valid
  - `fallback_items(spec: dict) -> list[str]` — bands: `"{stage}: {step}"` per step; journey: `"{label}: {note}"` per station; data: each step's caption; story: `"{name}: {says}"` per panel
  - `read_motions(html: str) -> list[Motion]` with `@dataclass Motion: id: str; style: str; spec: dict | None; raw: str; fallback: list[str]; start: int; end: int; error: str | None`
  - `strict_items(spec: dict) -> list[str]` — every number, code fragment, cell value, name in the spec
  - `loose_texts(spec: dict) -> list[tuple[str, str]]` — `(kind, text)` with kind in `caption|note|badge|says`

- [ ] **Step 1: Branch.** `git -C nerdit-plugin-json-generator switch -c feat/motion-visuals`
- [ ] **Step 2: Write failing tests** in `test_motion.py`:
  - `test_valid_spec_each_style` — one minimal valid spec per style (bands 2 stages; journey 3 stations; data 2 steps; story 2 panels) → `validate_spec(...) == []`
  - `test_unknown_style_icon_op_picture_cast_refused` — each yields one error naming the bad value
  - `test_counts` — bands with 5 stages, journey with 8 stations, data with 9 rows, story with 5 panels each fail
  - `test_loop_with_decision_inside_refused`; `test_two_loops_refused`
  - `test_icons_file_has_picture_icons` — `set(pictures.ICONS) <= set(load_icons())` and `len(load_icons()) == len(set(load_icons()))`
  - `test_fallback_items` — journey `[{"label":"Your file","note":"sales_report.py",…}]` → `["Your file: sales_report.py", …]`
  - `test_read_motions_parses_and_flags_bad_json` — one good block, one with `{` broken → second has `error` set, `spec is None`
  - `test_strict_items` — data rows `[["Surat", 1200]]` → contains `"Surat"` and `"1200"`; a `code` picture `print(2050)` → contains `"print(2050)"`
- [ ] **Step 3: Run:** `cd CG/scripts && python -m pytest test_motion.py -q` → FAIL (`ModuleNotFoundError: motion`)
- [ ] **Step 4: Implement** `motion.py` (stdlib only, `read_motions` by regex over `<div class="nerdit-motion"` … matching `</div>` using the same element-end walk as `IL/scripts/lessonhtml.py::_element_end`). Write `motion-icons.json`: the 18 `pictures.ICONS` names plus `play`, `loop`, `decision`, `group`, `merge`, `split`, `screen`, `gear`, `search`, `list`, `key`, `calendar`. Write `motion.md`: the spec format above, markup, the three rules, traceability with the pass/fail examples from the design (§6.4), the style-choice table (design §2) and "a style is wrong for a section when": `story` not before §1; second `bands`; `data` whose rows are not in the lesson; `journey` with fewer than 3 stations.
- [ ] **Step 5: Run** the same command → PASS
- [ ] **Step 6: Commit** `git add` the four files; `git commit -m "feat(motion): spec module, icon list and contract"`

### Task 2: Gate checker `check_motion.py`

**Files:**
- Create: `CG/scripts/check_motion.py`; Test: `CG/scripts/test_check_motion.py`
- Modify: `CG/scripts/gate_lesson.py` (import beside `check_sims`; append `fails += [f"motion: {p}" for p in check_motion(html)]` next to the sim line)

**Interfaces:**
- Consumes: Task 1 (`read_motions`, `validate_spec`, `fallback_items`, `strict_items`, `loose_texts`, `MAX_SPEC_BYTES`)
- Produces: `check_lesson(html: str) -> list[str]`; `LOADER = '<script src="/nerdit-motion.js"></script>'`; CLI `python check_motion.py --course <course.json> [--lesson <id> …]` (all lessons when no `--lesson`; prints `<lesson id>: <problem>` lines; exit 1 on any problem) — the full `gate_lesson.py` needs input/quiz/concepts files an admin export does not have

- [ ] **Step 1: Write failing tests:**
  - `test_clean_lesson_passes` — fixture lesson with §1 text containing `sales_report.py`, `2050`, a valid journey → `[]`
  - `test_story_after_first_section_fails`; `test_two_stories_fail`; `test_two_bands_fail`
  - `test_number_not_in_lesson_fails` — badge `"3 lines skipped"` when the lesson never says 3 → one error naming `3`
  - `test_number_in_lesson_passes` — badge `"2050"` with `print(1200 + 850)` / output `2050` in the lesson
  - `test_data_row_not_in_lesson_fails` — row `["Pune", 900]`
  - `test_long_bubble_fails` — `says` of 16 words
  - `test_hex_colour_fails` — `"#2563eb"` anywhere inside the block
  - `test_raw_tag_in_spec_fails` — spec text containing `<b>`
  - `test_fallback_mismatch_fails` — `<li>` text ≠ `fallback_items(spec)`
  - `test_loader_missing_or_twice_fails`; `test_spec_over_4096_bytes_fails`
  - `test_siblings` — journey without `nerdit-visual-read` fails; story with `nerdit-predict` fails
  - `test_cli_course_file` — a two-lesson course JSON, one bad lesson → exit 1 and one line starting with that lesson's id
- [ ] **Step 2: Run:** `cd CG/scripts && python -m pytest test_check_motion.py -q` → FAIL
- [ ] **Step 3: Implement** `check_lesson`. Lesson text for tracing = the lesson's visible text (reuse `lessonhtml.text`-style tag stripping) **with all `nerdit-motion` blocks and their siblings removed**, including code blocks and output panels. Number match is on digit runs (`1,200` ≡ `1200`).
- [ ] **Step 4: Run** → PASS; also the whole suite `python -m pytest -q` (existing tests, including `test_gate_lesson.py`, still pass)
- [ ] **Step 5: Commit** `feat(motion): gate checker for specs, rules and traceability`

### Task 3: Engine `nerdit-motion.js`, lesson CSS and sync

**Files:**
- Create: `CG/references/nerdit-motion.js` (canonical); copy to `SITE/public/nerdit-motion.js`
- Modify: `CG/references/css9-simple.css` (append section `/* §M Motion visuals (nerdit-motion.js) */`); copy byte-identical to `SITE/src/lesson-css/css9-simple.css` and `ADMIN/src/lesson-css/css9-simple.css`
- Modify: `nerdit/scripts/check-lesson-sync.mjs` (add `'nerdit-motion.js'` to `engines`); `CG/scripts/assemble_course.py` (`ENGINE_FILES` += `"nerdit-motion.js"`)
- Create: `nerdit-plugin-json-generator/docs/motion-demo.html` (loads `../skills/nerdit-chapter-generator/references/nerdit-motion.js` + the three lesson CSS files; one block per style, using Lesson 1 content)
- Test: `SITE/src/utils/motionEngine.test.ts` (Vitest/jsdom; evaluates `public/nerdit-motion.js` source into the test window); `CG/scripts/test_motion.py::test_engine_icons_match_list`

**Interfaces:**
- Consumes: spec format (top of plan); `motion-icons.json`
- Produces (global, on load): `window.nerditMotion = { version: "1", icons: string[], mount(root?: ParentNode): void }`. Loading the file runs `mount(document)`. Loading it again must not redefine state: if `window.nerditMotion` exists, call its `mount(document)` and return. Rendered DOM inside each block: `.nm-stage[role=img][aria-label]`, `.nm-controls` with buttons `[data-nm="play"|"back"|"next"|"replay"]` and `.nm-count` ("Step n of m"); block gets `data-motion-ready="1"`; fallback gets `hidden`; on any spec error the block gets `data-motion-error` and the fallback stays visible. Wide layout = class `nm-wide` on the block when its `clientWidth >= 600` (ResizeObserver when available).

- [ ] **Step 1: Branch** in `nerdit` and `nerdit-admin`: `git -C nerdit switch -c feat/motion-visuals`, same for `nerdit-admin`.
- [ ] **Step 2: Write failing tests** in `motionEngine.test.ts`:
  - `renders_each_style` — four blocks (one per style) → each has `.nm-stage`, fallback `hidden`, `data-motion-ready="1"`; journey has one `.nm-token`; data has `rows.length` `.nm-row`; story has `panels.length` `.nm-panel`
  - `mount_twice_renders_once` — call `mount(document)` twice → one `.nm-stage` per block
  - `detached_visuals_stop` — remove a block from the DOM, advance fake timers past 10 s, `mount(document)` again → no errors, no timer callbacks touch the removed node (spy on its `classList.add`)
  - `bad_spec_keeps_fallback` — block with broken JSON + valid block → broken keeps visible fallback and `data-motion-error`; valid one renders
  - `unknown_version_keeps_fallback` — `"v": 2` → same as broken
  - `controls_bounds_and_pause` — at step 1 `back` is `disabled`; press `next` to last → `next` `disabled`; while playing, pressing `next` pauses (play button label returns to "Play")
  - `reduced_motion_shows_final_frame` — `matchMedia('(prefers-reduced-motion: reduce)')` true → `.nm-count` reads `Step m of m`, no autoplay
  - `wide_class_by_width` — stub `clientWidth` 360 → no `nm-wide`; 700 → `nm-wide`
  - `no_hex_in_inline_styles` — every `[style]` inside rendered blocks matches no `/#[0-9a-f]{3,8}\b/i`
  - `journey_decision_skips_later_tests` — stations: test `>= 80` passes false, test `>= 60` passes true result `"B"`, test `>= 40` → after the last step the third station has class `nm-skipped` and the token badge reads `B`
  - `css_wraps_long_labels` — `SITE/src/lesson-css/css9-simple.css` contains a rule for `.nm-box` with `overflow-wrap:anywhere` and no `#` colour inside the `§M` section
  - Python: `test_engine_icons_match_list` — names in the engine's `ICONS = {` object literal (regex on `references/nerdit-motion.js`) == `load_icons()`
- [ ] **Step 3: Run:** `cd nerdit/future-vision && npx vitest run src/utils/motionEngine.test.ts` → FAIL (file missing)
- [ ] **Step 4: Implement the engine** as one IIFE: parse/validate-lite (version, style, required arrays) → renderer per style (`renderBands`, `renderJourney`, `renderData`, `renderStory`) each returning `{ steps: Array<() => void>, reset: () => void }` → shared player (1.2 s per step, IntersectionObserver threshold 0.4 starts autoplay once, Back = `reset()` then apply steps `0..n-2` without transitions, Replay = reset + play). A module-level registry `[{block, timer, observer}]` is pruned on every `mount` (`!block.isConnected` → clear timer, disconnect observer). Journey token moves with CSS `offset-path` built from the station positions (fallback: absolute `top/left` steps where `offset-path` is unsupported). Story cast and icons are inline SVG strings using `currentColor` + tokens, drawn after the mockups in `.superpowers/brainstorm/736-1796797026/content/flowchart-alternatives.html`. All motion via classes defined in the `§M` CSS.
- [ ] **Step 5: Run** the Vitest file → PASS; `cd CG/scripts && python -m pytest test_motion.py -q` → PASS; `node nerdit/scripts/check-lesson-sync.mjs` → "synchronized … 6 engines"; `python CG/scripts/check_css_bundle.py CG/references SITE/src/lesson-css ADMIN/src/lesson-css` → exit 0; `wc -c CG/references/nerdit-motion.js` ≤ 40960
- [ ] **Step 6: Visual check:** open `docs/motion-demo.html` in Chrome at 360 px and 1024 px widths (claude-in-chrome `resize_window`), screenshot each style's finished frame; no horizontal scrollbar at 360 px; labels readable.
- [ ] **Step 7: Commit** per repo, naming files explicitly: plugin (`nerdit-motion.js`, `css9-simple.css`, `assemble_course.py`, `test_motion.py`, `docs/motion-demo.html`) → `feat(motion): nerdit-motion engine and lesson CSS`; nerdit (`future-vision/public/nerdit-motion.js`, `future-vision/src/lesson-css/css9-simple.css`, `future-vision/src/utils/motionEngine.test.ts`, `scripts/check-lesson-sync.mjs`) → same message; nerdit-admin (`src/lesson-css/css9-simple.css`) → `chore(lesson-css): sync motion styles`

### Task 4: Draft preview mounts motion visuals; admin keeps the block

**Files:**
- Create: `SITE/src/utils/motionVisuals.ts`; Test: `SITE/src/utils/motionVisuals.test.ts`
- Modify: `SITE/src/pages/DraftPreview.tsx` (replace the inline `DOMPurify.sanitize(...)` with `sanitizeDraftLesson`; add a ref on the lesson body div and `useEffect(() => { mountMotionVisuals(ref.current) }, [sanitized])`)
- Create: `ADMIN/src/utils/sanitizeLessonHtml.test.ts`

**Interfaces:**
- Consumes: Task 3 engine global `window.nerditMotion.mount`
- Produces:
  - `sanitizeDraftLesson(html: string): string` — today's config (`ADD_TAGS: ['iframe']`, same `ADD_ATTR`) plus `script`, with an `uponSanitizeElement` hook that removes every `<script>` except `type="application/json"` with class `nerdit-motion-spec`; hook added and removed inside `try/finally`
  - `ensureMotionEngine(doc: Document = document): Promise<void>` — resolves at once if `window.nerditMotion` exists; else appends one `<script src="/nerdit-motion.js" data-nerdit-motion-engine>` (reused if present) and resolves on `load`
  - `mountMotionVisuals(root: HTMLElement | null): Promise<void>` — no-op without `.nerdit-motion` inside; else `await ensureMotionEngine()` then `window.nerditMotion.mount(root)`

- [ ] **Step 1: Write failing tests** (`motionVisuals.test.ts`): `keeps_motion_spec_script`, `drops_other_scripts` (inline script, `src="/nerdit-sim.js"`, JSON script without the class), `keeps_iframe_like_before`, `engine_script_appended_once` (two `ensureMotionEngine` calls → one script element), `mount_noop_without_blocks`. Admin (`sanitizeLessonHtml.test.ts`): `motion_block_survives_unchanged` — a full motion block + `<script src="/nerdit-motion.js"></script>` → output still contains the spec text byte-identical and the loader.
- [ ] **Step 2: Run:** `cd nerdit/future-vision && npx vitest run src/utils/motionVisuals.test.ts` and `cd nerdit-admin && npx vitest run src/utils/sanitizeLessonHtml.test.ts` → FAIL
- [ ] **Step 3: Implement** the three functions and the DraftPreview change. Admin needs no code change unless its test fails; if it fails, the fix goes in `sanitizeLessonHtml.ts` hook (allow the motion loader like the other `/nerdit-*.js` engines).
- [ ] **Step 4: Run** both → PASS; `cd nerdit/future-vision && npx vitest run` and `npm run build` (runs lesson-sync) → green; `cd nerdit-admin && npm run build` → green (memory rule: build `nerdit/shared` first if its dist is stale: `cd nerdit/shared && npm run build`)
- [ ] **Step 5: Commit** nerdit (`motionVisuals.ts`, its test, `DraftPreview.tsx`) → `feat(preview): draft preview shows motion visuals`; admin (test, and `sanitizeLessonHtml.ts` only if changed) → `test(sanitizer): motion block survives`

### Task 5: Illustrator plans, inserts and replaces; course comparison

**Files:**
- Modify: `IL/scripts/manifest.py` (`KINDS` += `"motion"`; `_validate_v2` / `add_slots_v2` accept `kind: "motion"` with `style`, `spec`, `replaces?`; motion items skip `MAX_ANIMATED`, `requestFile`, prompts and drawing; run `motion.validate_spec`; story/bands do not need `explanation`/`checkQuestion`)
- Modify: `IL/scripts/insert_images.py` (`blocks_v2` motion branch per the markup at the top; insert `LOADER` once per lesson after the first motion block's siblings; before inserting, remove the old figure named by `replaces`)
- Modify: `IL/scripts/lessonhtml.py` (add `remove_figure(content: str, section: int, heading: str, aria_prefix: str) -> str`)
- Create: `IL/scripts/compare_courses.py`; Tests: `IL/scripts/test_motion_items.py`, `IL/scripts/test_compare_courses.py`
- Modify: `IL/SKILL.md` (plan step: when to plan `kind: "motion"`, link `CG/references/motion.md`; apply step: run `compare_courses.py` for an existing course), `IL/references/style.md` (style-choice table + "motion replaces template 18 for processes; the two-per-course cap does not apply to motion"), `CG/references/figures.md` §18 (one-line pointer to motion.md)

**Interfaces:**
- Consumes: Task 1 (`validate_spec`, `fallback_items`); Task 2 `LOADER`
- Produces:
  - `remove_figure(...)` — removes the single `<div class="nerdit-figure">…</div>` inside that section whose `<svg aria-label>` starts with `aria_prefix`; raises `AnchorNotFound` when 0 or ≥ 2 match
  - `compare_courses.py --before <export.json> --after <out.json> --allow <lessonId> [--allow …]` — exit 0 when: same lesson ids in the same order, every non-allowed lesson's `content`, `title`, `duration`, `questions` byte-identical, allowed lessons' `questions` identical, course-level fields identical, and `len(json.dumps(after, ensure_ascii=False).encode()) < 1_000_000`; else exit 1 listing each difference

- [ ] **Step 1: Write failing tests:**
  - `test_motion_item_validates_spec` (bad spec → error from `validate_spec`), `test_motion_not_counted_as_animated` (3 motion items + 2 animated diagrams accepted)
  - `test_insert_journey_with_siblings_and_loader` — output has intro, block, read list, predict, exactly one loader; checker `check_motion.check_lesson` on the lesson → `[]`
  - `test_insert_story_before_first_section_without_predict`
  - `test_replaces_removes_old_figure` — fixture with Lesson 1's first figure (`aria-label="Your Python file goes into the Python interpreter…"`) → figure gone, motion block at its place
  - `test_replaces_missing_or_ambiguous_errors`
  - `test_reapply_is_idempotent` — insert twice from the same source course → identical output
  - `test_compare_only_allowed_lesson_changed_passes`; `test_compare_other_lesson_changed_fails`; `test_compare_questions_changed_fails`; `test_over_doc_limit_fails`
- [ ] **Step 2: Run:** `cd IL/scripts && python -m pytest test_motion_items.py test_compare_courses.py -q` → FAIL
- [ ] **Step 3: Implement** per Interfaces.
- [ ] **Step 4: Run** those tests → PASS; full suites `cd IL/scripts && python -m pytest -q` and `cd CG/scripts && python -m pytest -q` → PASS (record counts; with `set -o pipefail` if piping)
- [ ] **Step 5: Commit** → `feat(illustrator): motion items, figure replacement, course comparison`

### Task 6: Pilot — Lesson 1 of the Python course

**Files (work folder, not the plugin):** `incoming/python-data-analysts/` — `course-export.json` (input, untouched), `images/plan.json`, `images/manifest.json`, `course-export.with-images.json` (output)

**Interfaces:** Consumes Tasks 1–5 through the illustrator's documented commands only (no ad-hoc scripts).

- [ ] **Step 1: Plan** four motion items for lesson 1 (id from the export) in `images/plan.json`, following `IL/SKILL.md`:
  - `story` before §1: Meera (owner) and the analyst — why a saved script beats retyping (facts from §1 Example 3)
  - `bands` course map at the lesson opening: stages from the 20 lesson titles (e.g. Python basics L1–6 · Logic and reuse L7–12 · Files and NumPy L13–14 · pandas analysis L15–19 · Visualise L20), one icon per step
  - `journey` §1 replacing the figure with aria prefix `"Your Python file goes into the Python interpreter"`: stations `Your file (sales_report.py)` → `Python interpreter` → `Output on your screen`, badge ends `Python is working`
  - `journey` §5 replacing `"A four line script running in order"`: token = the interpreter reading line by line; stations = the 4 script lines (comment station badge `skipped`), output lines as badges
- [ ] **Step 2: Run** `python IL/scripts/manifest.py add --course incoming/python-data-analysts/course-export.json --plan incoming/python-data-analysts/images/plan.json --images-dir incoming/python-data-analysts/images` → no errors
- [ ] **Step 3: Run** `python IL/scripts/insert_images.py --course incoming/python-data-analysts/course-export.json --images-dir incoming/python-data-analysts/images` → writes `course-export.with-images.json`
- [ ] **Step 4: Check:** `python CG/scripts/check_motion.py --course incoming/python-data-analysts/course-export.with-images.json --lesson <lesson-1-id>` → exit 0, no output lines
- [ ] **Step 5: Compare:** `python IL/scripts/compare_courses.py --before …/course-export.json --after …/course-export.with-images.json --allow <lesson-1-id>` → exit 0
- [ ] **Step 6: Local look:** load lesson 1's new content into `docs/motion-demo.html` (or a copy in the scratchpad) and screenshot at 360 px and 1024 px; check each visual's finished frame teaches without motion
- [ ] **Step 7: Stop for the owner.** Report: the output path, screenshots, size before/after. Nothing is deployed, imported or published by this task.

### Task 7: Release (each step needs the owner's OK)

- [ ] **Step 1:** Bump plugin version `3.36.0` → `3.37.0` in `nerdit-plugin-json-generator/.claude-plugin/plugin.json` (and the changelog/README where versions are listed); commit `chore(release): 3.37.0 motion visuals`
- [ ] **Step 2: Ask the owner** to approve: merge the three `feat/motion-visuals` branches, push, deploy the site (hosting: engine + CSS + draft preview) and the admin (CSS sync). Run deploys only after a clear yes.
- [ ] **Step 3: Owner review:** owner imports `course-export.with-images.json` via Course Data Manager → Import JSON + Images → load existing course → prepare draft → **Open public preview** on a phone and a laptop. Publish is the owner's button.
- [ ] **Step 4: After the owner's OK on Lesson 1:** repeat Task 6 for lessons 2–20 in batches of five (candidates in design §7), each batch gated and compared, then one import.
