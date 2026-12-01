# Course pictures: icon row and range bars

Date: 2026-12-01. Owner decisions in this document are dated; everything marked "builder's call"
is open to the person who builds it.

## Intent

The owner saw the Article Studio pictures (server-drawn SVG, `nerdit/functions/src/articlePictures.ts`,
for example the "icons" picture in look C: four job roles, each an icon over a short label) and
wants course lessons to look as clean. Course lessons already have 18 visual types (figures.md
§1–18), but two article types have no course version:

- **Icon row**: 3–6 named things with no order (job roles, tools, file types), each an icon over
  a short label.
- **Range bars**: 2–6 low–high pairs on one shared scale (salary bands, run times, price bands).

Owner, 2026-12-01: **new courses only**; drawn in the **course's own colours** (CORE.md §7b
tokens); **not** a copy of article look C (no serif title, no article palette).

## Goals

1. Two new lesson visuals, `data-visual="icon-row"` and `data-visual="ranges"`.
2. The writer writes a small JSON spec in the lesson; a script draws the SVG. The writer never
   draws these pictures by hand. Same pattern as screen walkthroughs (figures.md §16,
   `render_screens.py`, `check_screens.py`).
3. The lesson gate fails a bad spec, a picture that shows words or numbers the lesson does not
   contain, a layout that does not fit a phone, or a drawing that is missing or out of date.
4. Every model that runs the plugin (Claude, Codex, Gemini) can write the spec: plain JSON, short
   keys, limits stated in figures.md.

## Non-goals

- No change to existing courses: no re-render, no illustrator sweep, no refresh-mode additions.
- No article look (serif title, look palettes A–D, 1600-wide layout).
- No other article types: bars are Chart.js (§9), steps are the sequence template (§1),
  compare is the comparison template (§3).
- No image generation; these are drawn, never prompted.

## Anti-goals (a failure even if it works)

- A picture that says something the lesson's text does not say.
- A hex colour in the drawing.
- Pictures as decoration: CORE.md §7 balance rules still apply (one main visual per concept
  section, not the same `data-visual` in every section, "no visual" when nothing fits).
- Icons used for meaning a label should carry; the icon only helps the eye, the label teaches.

## Constraints (from the existing rules)

- Tokens only (CORE.md §7b): `var(--nb)`, `var(--orange)`, `var(--green)`, `var(--amber)`,
  `var(--tx)`, `var(--tx-m)`, `var(--bg-soft)`, `var(--white)`, `var(--bd)`, `var(--bd-soft)`.
  Every shape has an explicit fill. `verify_course.py` already fails a hex inside a lesson SVG.
- Phone first (figures.md rule 9): `viewBox` 400 wide, wrapper `style="max-width:440px"`.
- `role="img"` and an `aria-label` that says what the picture teaches; a caption that carries the
  lesson for a reader who skips the picture (figures.md rules 3, 5, 6).
- Text stays text (rule 7); icons are stroked paths, labels are `<text>`.
- `render_screens.py` and `check_screens.py` are stdlib-only Python; the new scripts are too.
- Pilot first (owner, 2026-11-04): one pilot lesson and the owner's OK before any full course
  uses the new types.

## Approaches

1. **Spec in the lesson, script draws it (picked by the owner, 2026-12-01).** Consistent output in
   every course and on every model; the checks are mechanical. Costs one new script, one check and
   tests.
2. **Writer copies SVG templates (figures.md §19–20).** Cheaper to build, but icon paths and
   spacing drift from lesson to lesson, which is the opposite of the clean look the owner wants.
   Rejected.
3. **Reuse the Article Studio TypeScript drawer.** It is tied to the article looks and a
   1600-wide page, not to tokens and a phone column, and the course pipeline is Python. Rejected.

## Design

### The spec (written by the lesson writer)

One block per picture, placed right after the paragraph it pictures (as screens are):

```html
<script type="application/json" class="nerdit-picture">
{"id": "excel-roles", "type": "icons",
 "alt": "Four jobs that use advanced Excel every day",
 "caption": "Advanced Excel is the daily tool of these four roles.",
 "items": [{"icon": "table", "label": "MIS executive"},
           {"icon": "chart", "label": "Reporting analyst"},
           {"icon": "briefcase", "label": "Business analyst"},
           {"icon": "filter", "label": "Supply chain analyst"}]}
</script>
```

```html
<script type="application/json" class="nerdit-picture">
{"id": "query-times", "type": "ranges", "unit": "seconds",
 "alt": "An index cuts the lookup time from seconds to under one",
 "caption": "With the index, the same lookup takes under a second.",
 "items": [{"label": "No index", "low": 4, "high": 9},
           {"label": "With index", "low": 0.2, "high": 0.8, "spot": true}]}
</script>
```

Rules:

- `id`: a slug, unique in the lesson. `type`: `icons` or `ranges`. `alt` and `caption`: required,
  plain text (limits: builder's call, about 90 and 140 characters).
- `icons`: 3–6 items; `icon` from the closed list below; `label` fits two lines in its card.
- `ranges`: 2–6 items; `low` < `high`, both numbers; `unit` required and short; at most one
  `"spot": true` item (figures.md rule 15).
- **Sync rule** (as screens): every label, the unit and every number drawn must appear in the
  lesson's visible text outside the spec. Numbers match as written in the text (`0.8`, `4`).
- No title inside the drawing: the section heading and the caption already say it, and a third
  copy breaks R13 (show each idea once).

### The icon list (closed)

Start with the article's ten (`table, chart, bolt, check, book, code, briefcase, clock, target,
filter`), copied from `articlePictures.ts` `GLYPHS` (our own 24-unit stroke paths, no third-party
set). Add a small course set drawn the same way, for example `database, file, user, cloud,
terminal, globe, lock, mail` (exact additions: builder's call, about 8; every one drawn in the
same 24-unit, 1.8 stroke, round-cap style). The list lives in one Python module and is printed in
figures.md; the check fails any other name.

### The drawing (`scripts/render_pictures.py --dir <workdir> [--id <lesson id>]`)

Writes, straight after each spec block, and replaces an older drawing of the same id:

```html
<div class="nerdit-figure" data-visual="icon-row" data-picture="excel-roles" data-picture-v="1"
     style="max-width:440px">
  <svg viewBox="0 0 400 H" role="img" aria-label="…">…</svg>
  <div class="nerdit-figure-caption">…</div>
</div>
```

- Colours (my call, open to the builder within §7b): white card on the page, card edge or
  left rule `var(--bd)`, icon stroke `var(--nb)`, labels `var(--tx)`, range bars `var(--nb)`,
  the spot bar `var(--orange)` with class `nerdit-spot`, axis and ticks `var(--bd)`, numbers
  `var(--tx-m)`.
- Icon row layout: 3 items in one row; 4 as 2×2; 5–6 as two columns of three (exact grid:
  builder's call). Labels wrap to at most two lines by measured width, never cut.
- Ranges layout: one row per item, label above its bar, low and high values at the bar ends, one
  shared scale for all bars (from 0 unless every low is far from 0: builder's call), the unit
  under the scale.
- Deterministic: the same spec gives the same SVG, so the check can re-render and compare.
  `data-picture-v` is bumped when a drawing changes for the same spec.
- Exit 1, writing nothing, when any lesson in the folder has a problem (as `render_screens.py`).

### The check (`scripts/check_pictures.py`, run by `gate_lesson.py`)

Fails, with one line naming the lesson, picture id and problem:

- invalid JSON, unknown `type`, wrong counts, an icon not in the list, `low` ≥ `high`, two spots;
- a label, unit or number not found in the visible lesson text (sync rule);
- a label that needs more than two lines, or any text wider than its space;
- a spec with no drawing, a drawing with no spec, or a drawing that differs from a fresh render
  ("run render_pictures.py");
- **any picture spec when the gate runs without `--new-course`** (owner: new courses only).
  `gate_lesson.py` already takes `--new-course`.

### Where it plugs in

- `references/figures.md`: new §19 Icon row and §20 Range bars (spec, limits, icon list, "never
  hand-draw"), and "Choosing between them" lines: icon row vs sequence (order matters), unit
  tiles (parts add up to a total) and comparison (fixed criteria); ranges vs chart (single
  measured values).
- `references/CORE.md` §7 visual table: two rows: "Concept: meaning | 3–6 named things with no
  order | `icon-row` (figures.md §19) | writer spec; `render_pictures.py`" and "Concept: case |
  low–high numbers the text states | `ranges` (§20) | writer spec; `render_pictures.py`". Rule 14
  list of `data-visual` names gains both.
- `scripts/verify_course.py`: `VISUALS` gains `icon-row` and `ranges`.
- `scripts/rules_pack.py`: §19–20 go into every writer pack (they are generic, not preset-bound).
- `SKILL.md` Step 3b: after `render_screens.py`, run `render_pictures.py --dir <workdir>`.
- `agents/nerdit-lesson-writer.md`: one line pointing to §19–20 and "write the spec, never the
  SVG", as for screens.
- Story video and social posts: no change in this work (they read lesson figures as they are).

### Pilot

After the build: write one pilot lesson for the next new course that has a natural place for
an icon row or ranges (a careers or tools overview, or a before/after timing), render it, preview
it in the course preview (Previewing a course), and wait for the owner's OK before any full run
uses the new types.

### Tests

`test_render_pictures.py` (layouts, wrap, tokens only, deterministic output, replace on re-run),
`test_check_pictures.py` (each failure above, including the `--new-course` rule), a gate test that
a lesson with a valid picture passes, and the existing docs/figures tests updated for §19–20.

### Release

A minor plugin version after 3.31.0, merged and pushed with the owner's OK.

## Settled after the builder check (my calls, 2026-12-01)

These override anything above that says otherwise.

1. **Spot colour.** The spot item uses the existing `nerdit-spot` class only (css9-simple.css
   styles `svg .nerdit-spot`), the same spotlight every other figure uses. No inline orange, no
   CSS change. Orange stays "what the learner does".
2. **No tick numbers.** The ranges scale is a plain baseline with no numbers on it. The only
   numbers drawn are each bar's `low` and `high`, which the sync rule already requires in the
   text. So "every number drawn appears in the lesson" holds with no exemption.
3. **New-course signal.** Reuse `gate_lesson.py --new-course`: every course started now is made
   after 2026-10-23, so a new course already passes it. SKILL.md Step 2b says plainly: always
   pass `--new-course` for a new course.
4. **Refresh and reform runs.** `check_refresh.py` keeps picture specs and their drawings in a part
   of their own that no refresh mode may change (corrected while building: putting them in the
   "figures" scope would have allowed them in a figures refresh). The gate rule (no
   `--new-course`, no pictures) is the second guard.
5. **Downstream.** The spec block stays in the published lesson, exactly like `nerdit-screen`
   (the apps render lesson HTML as is; a JSON script is inert). Pictures have no
   `nerdit-visual-read` list. The builder confirms that `verify_course.py`, the illustrator and
   `storyplan.py` do not require that list or reject an unknown `data-visual`; any of them that
   does is fixed in this work.
6. **CSS.** Inline SVG attributes only. No new classes beyond `nerdit-figure`,
   `nerdit-figure-caption` and `nerdit-spot`, so no change to the canonical CSS or the app copies.
7. **Matching.** Use the same sync matcher as `check_screens.py` for labels and the unit. Numbers
   match as whole tokens (`4` does not match inside `2024`). No plural or stem matching: the
   writer uses the label words exactly as the text has them.
8. **figures.md form.** §19 and §20 use the `## N · name` heading form, like §16, so
   `rules_pack.split_figures` ships them as template files in every writer pack.

## Left to the builder

Exact sizes, fonts and text-width estimates (reuse `render_screens.text_width`); the exact icon
additions; grid for 5–6 icons; scale start and ticks for ranges; error wording; whether the
shared drawing helpers move into a small module used by both render scripts.
