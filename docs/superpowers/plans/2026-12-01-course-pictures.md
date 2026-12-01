# Course Pictures (Icon Row and Range Bars) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lesson writers in new courses can put an icon row or range bars in a lesson as a JSON spec; a script draws it in course colours and the gate checks it.

**Architecture:** Mirror screen walkthroughs. `pictures.py` reads and validates `nerdit-picture` specs (schema, closed icon list, sync rule). `render_pictures.py` draws a phone-sized token-only SVG right after each spec. `check_pictures.py` re-renders and compares, and is run by `gate_lesson.py` and by Step 4c.

**Tech Stack:** Python 3.12+, stdlib only, pytest.

**Spec:** `docs/superpowers/specs/2026-12-01-course-pictures-design.md` (read the "Settled after the builder check" section: it overrides the parts above it).

All paths below are under `skills/nerdit-chapter-generator/` unless they start with `skills/` or `agents/`.
Run tests from `skills/nerdit-chapter-generator/scripts`: `python -m pytest <file> -q`.

## Global Constraints

- Tokens only, never hex: `var(--nb)`, `var(--orange)`, `var(--green)`, `var(--amber)`, `var(--tx)`, `var(--tx-m)`, `var(--bg-soft)`, `var(--white)`, `var(--bd)`, `var(--bd-soft)`. Every shape has an explicit fill.
- `viewBox` exactly 400 wide; no `width`/`height` on `<svg>`; `role="img"` and `aria-label` (= spec `alt`); wrapper `style="max-width:440px"`.
- Every drawn SVG passes `skills/nerdit-lesson-illustrator/scripts/svgcheck.check_svg(svg, [], 0)` with no errors.
- No title inside the drawing. No tick numbers on the ranges scale. The spot item uses class `nerdit-spot` and no inline colour of its own.
- Sync rule: every label, the unit and every drawn number appears in the lesson's visible text, matched like `screens.validate_spec` does (casefold, whole words: `(?<!\w)…(?!\w)`). Numbers are drawn and matched as `number_text(v)`.
- Pictures are for new courses only: any `nerdit-picture` spec fails the gate when it runs without `--new-course`.
- Stdlib only. Deterministic output: same spec, same bytes.

## Review Focus

1. A label word wider than its card (e.g. `"Supply-chain-analyst"` in a 6-item row) must fail with a clear line, never overflow the card. Test in Task 2.
2. Number spelling: spec `4.0` with text "4" must match; spec `400000` with text "4,00,000" must fail as "not in the lesson"; a negative number must fail. Tests in Task 1.
3. HTML-special and Unicode labels (`R&D`, `C#`, `₹ lakh`) are escaped in the SVG and still match the text. Tests in Tasks 1 and 2.
4. A lesson with a screen and two pictures: `render_screens.py` then `render_pictures.py` then `render_screens.py` again leaves both kinds of drawing exactly once. Test in Task 2.
5. A broken spec (invalid JSON, missing `caption`) in one lesson: `render_pictures.py --dir` writes no lesson at all and exits 1. Test in Task 2.

---

### Task 1: Spec reading and validation (`pictures.py`)

**Files:**
- Create: `scripts/pictures.py`
- Modify: `scripts/screens.py` (`_Visible.handle_starttag`: also skip elements carrying `data-picture`, so a drawing never vouches for its own spec)
- Test: `scripts/test_pictures.py`

**Interfaces:**
- Consumes: `screens._read(html, cls)`, `screens.lesson_text(html)`, `screens._norm`, `screens.SLUG`, `screens.read_specs`, `screens.read_scenes`.
- Produces:
  - `ICONS: dict[str, str]`: icon name -> inner SVG markup in a 24-unit box (stroke-only paths, no fill/stroke attributes of their own).
  - `TYPES = ("icons", "ranges")`, `VISUAL = {"icons": "icon-row", "ranges": "ranges"}`.
  - `read_pictures(html: str) -> list[dict]`: specs in page order, each with `"_offset"` (no `"_grid"`); invalid JSON gives `{"_error": ...}` as `screens._read` does.
  - `number_text(v: int | float) -> str`: `4 -> "4"`, `4.0 -> "4"`, `0.8 -> "0.8"`, `1500000 -> "1500000"`.
  - `drawn_strings(spec: dict) -> list[str]`: icon labels; or range labels, the unit and `number_text` of every low and high.
  - `validate_picture(spec: dict, text: str) -> list[str]`
  - `validate_pictures(html: str) -> list[str]`: every spec, plus duplicate ids across pictures, screens and scenes.

Exact limits: icons 3–6 items; ranges 2–6 items; `alt` ≤ 90 characters, `caption` ≤ 140, `unit` ≤ 16, range `label` ≤ 30; numbers are int or float (not bool), ≥ 0, `low < high`; at most one `"spot": true`.
Icon list: copy the ten `GLYPHS` from `.worktrees/article-studio-2/nerdit/functions/src/articlePictures.ts` (`table, chart, bolt, check, book, code, briefcase, clock, target, filter`) and draw eight more in the same 24-unit style: `database, file, user, cloud, terminal, globe, lock, mail`.

Exact messages (`<id>` is the spec id, or `?` when it is missing):
`"<id>: id must be a slug"`, `"<id>: type must be icons or ranges"`, `"<id>: needs alt"`, `"<id>: needs caption"`, `"<id>: alt is longer than 90 characters"`, `"<id>: caption is longer than 140 characters"`, `"<id>: icons need 3 to 6 items"`, `"<id>: ranges need 2 to 6 items"`, `"<id>: icon '<name>' is not in the icon list (figures.md §19)"`, `"<id>: ranges need a unit of at most 16 characters"`, `"<id>: low must be below high for '<label>'"`, `"<id>: numbers must be 0 or more"`, `"<id>: only one item may be the spot"`, `"<id>: '<string>' is not in the lesson"`, `"<id>: duplicate id; every screen, scene and picture needs its own"`.

- [ ] **Step 1: Write the failing tests** in `test_pictures.py`, with a helper `lesson(text, *blocks)` that wraps text in `<section><p>…</p></section>` and appends `<script type="application/json" class="nerdit-picture">…</script>` blocks:

```python
ROLES = {"id": "excel-roles", "type": "icons", "alt": "Four jobs that use Excel", "caption": "Four roles use it daily.",
         "items": [{"icon": "table", "label": "MIS executive"}, {"icon": "chart", "label": "Reporting analyst"},
                   {"icon": "briefcase", "label": "Business analyst"}, {"icon": "filter", "label": "Supply chain analyst"}]}
ROLES_TEXT = "MIS executive, Reporting analyst, Business analyst and Supply chain analyst all use Excel."
TIMES = {"id": "query-times", "type": "ranges", "unit": "seconds", "alt": "An index cuts lookup time",
         "caption": "With the index it takes under a second.",
         "items": [{"label": "No index", "low": 4, "high": 9}, {"label": "With index", "low": 0.2, "high": 0.8, "spot": True}]}
TIMES_TEXT = "No index: 4 to 9 seconds. With index: 0.2 to 0.8 seconds."

def test_valid_specs_pass(): assert validate_pictures(lesson(ROLES_TEXT + " " + TIMES_TEXT, ROLES, TIMES)) == []
def test_unknown_icon_fails(): ...  # icon "rocket" -> "excel-roles: icon 'rocket' is not in the icon list (figures.md §19)"
def test_two_items_is_too_few_for_icons(): ...  # -> "excel-roles: icons need 3 to 6 items"
def test_label_missing_from_text_fails(): ...  # drop "Business analyst" from text -> "excel-roles: 'Business analyst' is not in the lesson"
def test_label_match_ignores_case_but_not_plurals(): ...  # "business analyst" in text passes; text "Business analysts" only -> fails
def test_number_matches_whole_tokens_only(): ...  # text says "2024" not "4" -> "query-times: '4' is not in the lesson"
def test_float_with_zero_fraction_matches_integer_text(): ...  # low 4.0, text "4" -> passes; number_text(4.0) == "4"
def test_indian_grouping_does_not_match_plain_digits(): ...  # low 400000, text "4,00,000" -> "'400000' is not in the lesson"
def test_low_not_below_high_fails(): ...  # -> "query-times: low must be below high for 'No index'"
def test_negative_number_fails(): ...  # -> "query-times: numbers must be 0 or more"
def test_two_spots_fail(): ...  # -> "query-times: only one item may be the spot"
def test_invalid_json_is_reported(): ...  # message starts "a nerdit-picture block is not valid JSON"
def test_special_characters_match(): ...  # label "R&D" with text "R&amp;D team" -> passes
def test_duplicate_id_with_a_screen_fails(): ...  # picture id equal to a nerdit-screen id -> duplicate message
def test_drawing_does_not_vouch_for_its_spec(): ...  # label only inside <div data-picture="x">…</div> -> still "not in the lesson"
def test_icon_list_is_the_article_ten_plus_eight(): assert sorted(ICONS) == sorted([...18 names...])
```

- [ ] **Step 2: Run** `python -m pytest test_pictures.py -q`. Expected: FAIL (`ModuleNotFoundError: pictures`).
- [ ] **Step 3: Implement** `pictures.py` with the interfaces above, and add `"data-picture"` to the attribute tuple in `screens._Visible.handle_starttag`.
- [ ] **Step 4: Run** `python -m pytest test_pictures.py test_screens.py test_check_screens.py test_render_screens.py -q`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(chapter-generator): nerdit-picture specs — icon row and range bars validation`.

### Task 2: Drawing (`render_pictures.py`)

**Files:**
- Create: `scripts/render_pictures.py`
- Test: `scripts/test_render_pictures.py`

**Interfaces:**
- Consumes: Task 1 (`read_pictures`, `validate_pictures`, `ICONS`, `VISUAL`, `number_text`); `render_screens.text_width`, `render_screens.esc`, `render_screens.Canvas` (or a local equivalent).
- Produces:
  - `RENDER_VERSION = "1"`
  - `label_lines(label: str, width: float, size: int = 14) -> list[str]`: wraps at spaces by `text_width`; never cuts a word.
  - `layout_problems(spec: dict) -> list[str]`: `"<id>: label '<label>' needs more than two lines"`, `"<id>: a word in '<label>' is wider than its card"`.
  - `render_svg(spec: dict) -> str`
  - `figure_block(spec: dict, svg: str) -> str`, exactly: `<div class="nerdit-figure" data-visual="{VISUAL[type]}" data-picture="{id}" data-picture-v="1" style="max-width:440px">{svg}<div class="nerdit-figure-caption">{caption}</div></div>` (id and caption HTML-escaped).
  - `drawn_blocks(html: str) -> list[tuple[str, int, int, str | None]]`: (id, start, end, version) for each element with `data-picture` and class `nerdit-figure`, depth-counted like `render_screens.drawn_blocks`.
  - `strip_drawings(html: str) -> str`
  - `render_lesson(html: str) -> tuple[str, list[str]]`: unchanged html plus problems when anything fails.
  - `main(argv: list[str] | None = None) -> int`: `--dir`, `--id`; lesson files = `*.html` with a sibling `.quiz.json`; exit 2 for a missing lesson, 1 with `FAIL: N problem(s); no lesson was written`, 0 with `OK: N lesson(s) checked, M rewritten`.

Layout decisions: icon cards in one row of 3 for 3 items, 2×2 for 4, two columns of three rows for 5–6; card = white fill, `var(--bd)` left rule; icon stroke `var(--nb)`, stroke-width 1.8, round caps; label `var(--tx)` 14 units, up to two lines, centred under the icon. Ranges: one row per item, label above its bar, scale always from 0 to the largest `high`, bar `var(--nb)` (spot bar adds `class="nerdit-spot"`), low and high values in `var(--tx-m)` at the bar ends, the unit under a plain `var(--bd)` baseline, no tick numbers.

- [ ] **Step 1: Write the failing tests:**

```python
def test_icon_row_draws_one_figure_after_the_spec(): ...  # data-visual="icon-row", data-picture="excel-roles", right after </script>
def test_svg_passes_the_figure_contract(): ...  # check_svg(svg, [], 0) == [] for ROLES and TIMES
def test_tokens_only(): ...  # no "#" colour: svgcheck.HEX.search(svg) is None; every fill/stroke starts with "var(--" or is "none"
def test_layouts(): ...  # 3 items -> 3 distinct icon x positions in one y; 4 -> 2x2; 6 -> 2 columns, 3 rows
def test_label_wraps_to_two_lines_and_never_cuts(): ...  # "Supply chain analyst" -> 2 <text> lines; joined == label
def test_overlong_word_fails(): ...  # "Supply-chain-analyst-lead" in a 6-item row -> "excel-roles: a word in '…' is wider than its card"
def test_ranges_draw_only_spec_numbers(): ...  # every number in <text> is one of "4","9","0.2","0.8"; unit drawn once
def test_spot_bar_has_class_and_no_inline_orange(): ...  # 'class="nerdit-spot"' present; "var(--orange)" absent
def test_special_characters_are_escaped(): ...  # label "R&D" -> "R&amp;D" in svg
def test_rendering_is_deterministic_and_replaces_old_drawing(): ...  # render twice -> identical html, one block per id
def test_screens_and_pictures_keep_each_other(): ...  # render_screens -> render_pictures -> render_screens: one data-screen and two data-picture blocks
def test_cli_writes_nothing_when_one_lesson_is_broken(tmp_path): ...  # two lessons, one with invalid JSON -> exit 1, both files unchanged
```

- [ ] **Step 2: Run** `python -m pytest test_render_pictures.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `render_pictures.py` with the interfaces and layout decisions above.
- [ ] **Step 4: Run** `python -m pytest test_render_pictures.py test_pictures.py test_render_screens.py -q`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(chapter-generator): render_pictures.py draws icon rows and range bars`.

### Task 3: Gate check and wiring

**Files:**
- Create: `scripts/check_pictures.py`
- Modify: `scripts/gate_lesson.py` (after the `check_screens` call, around line 175), `scripts/verify_course.py:66` (`VISUALS`), `scripts/check_refresh.py:64` (`_visual_slot`)
- Test: `scripts/test_check_pictures.py`; add one test each to `test_gate_lesson.py`, `test_check_refresh.py` and the verify tests that cover `VISUALS`

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces: `check_lesson(html: str, new_course: bool = False) -> tuple[list[str], list[str]]`; CLI `check_pictures.py --course <course.json> [--new-course]` printing `<lesson id>: FAIL …` lines and `OK|FAIL: N picture failure(s) in M lesson(s)`, exit 1 on any failure.

Exact failure lines: everything from `validate_pictures` and `layout_problems`, plus `"<id>: pictures are for new courses only (owner 2026-12-01); pass --new-course for a new course"`, `"<id>: no drawn picture; run render_pictures.py"`, `"<id>: drawn by an older renderer; run render_pictures.py"`, `"<id>: the drawing is not right after its spec; run render_pictures.py"`, `"<id>: drawn picture is out of date; run render_pictures.py"`, `"<id>: a drawn picture has no spec; run render_pictures.py"`, `"<id>: the picture is drawn twice; run render_pictures.py"`. Compare drawings with whitespace between tags collapsed, as `check_screens.check_lesson` does.

Gate wiring: `p_fails, p_warns = check_pictures(html, new_course)`, prefixed `"picture: "`. `VISUALS` gains `"icon-row"` and `"ranges"`. `_visual_slot` treats `nerdit-picture` like `nerdit-screen`.

- [ ] **Step 1: Write the failing tests:** clean rendered lesson passes with `new_course=True`; the same lesson fails with the new-courses-only line when `new_course=False`; missing, stale, moved, orphaned and doubled drawings each give their line; gate test: a lesson with a valid rendered picture passes `gate_lesson` with `--new-course`; `verify_course` accepts `data-visual="icon-row"`; a refresh that adds a `nerdit-picture` block is reported in the figures scope.
- [ ] **Step 2: Run** `python -m pytest test_check_pictures.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `check_pictures.py` and the three wiring edits.
- [ ] **Step 4: Run** the whole chapter-generator suite, then the suites that read lesson figures:
  `python -m pytest -q` in `skills/nerdit-chapter-generator/scripts`, `skills/nerdit-lesson-illustrator/scripts`, `skills/nerdit-story-video/scripts`, `skills/nerdit-social-posts/scripts`. Expected: all pass. If the illustrator, `storyplan.py` or social `blocks.py` rejects a figure without `nerdit-visual-read`, fix it here with a test.
- [ ] **Step 5: Commit** `feat(chapter-generator): check_pictures in the gate; new courses only`.

### Task 4: Rules and docs the writer reads

**Files:**
- Modify: `references/figures.md` (intro sentence about specs; rule 14 list; new `## 19 · Icon row` and `## 20 · Range bars` in the `## N · name` form, before `## Choosing between them`; new choosing lines), `references/CORE.md` §7 visual table (two rows from the spec) and §7 "Balance", `SKILL.md` (Step 2b: "always pass `--new-course` for a new course"; Step 3b: run `render_pictures.py --dir <workdir>` after `render_screens.py`; Step 4c: run `check_pictures.py --course … --new-course` after `check_screens.py`), `agents/nerdit-lesson-writer.md` (one line: icon rows and range bars are specs per figures.md §19–20; never draw them)
- Test: `scripts/test_figures_templates.py`, `scripts/test_rules_pack.py`, `scripts/test_docs_refs.py`

§19 and §20 each hold: when to use it (from the spec's choosing lines), one example spec (the spec doc's examples), the limits from Task 1, "You write a spec, never the picture", the sync rule, and "new courses only". §19 prints the 18 icon names.

- [ ] **Step 1: Write the failing tests:** `test_rules_pack`: a built pack ships §19 and §20 as template files; `test_docs_refs` (or `test_pictures`): every name in `ICONS` appears in figures.md §19 and figures.md names no icon outside `ICONS`; SKILL.md mentions `render_pictures.py` and `check_pictures.py`; CORE.md §7 table has `icon-row` and `ranges`.
- [ ] **Step 2: Run** `python -m pytest test_rules_pack.py test_docs_refs.py test_figures_templates.py -q`. Expected: FAIL.
- [ ] **Step 3: Write** the doc changes.
- [ ] **Step 4: Run** the whole chapter-generator suite. Expected: all pass.
- [ ] **Step 5: Commit** `docs(chapter-generator): figures §19–20, CORE visual map, Step 3b/4c`.

---

## After the plan (owner steps, not tasks)

1. **Pilot:** one lesson of the next new course with a natural icon row or range bars: write, `render_pictures.py`, gate, course preview. Owner's OK before any full course uses them.
2. **Release:** bump `.claude-plugin/plugin.json` from 3.31.0 to 3.32.0, merge `course-pictures` into `main`, push and update the installed plugin, with the owner's push approval.
