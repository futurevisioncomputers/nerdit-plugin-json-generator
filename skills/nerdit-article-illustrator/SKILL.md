---
name: nerdit-article-illustrator
description: >
  Adds 2-3 teaching images to a NerdIT blog article (nerdit.in/blog): a figure reused from the
  related NerdIT course when one fits, otherwise a diagram drawn from the article's own content.
  Use when the owner wants images for an article ("add images to this article", "illustrate the
  blog post", "make the article image pack"). Two runs: `plan` picks the places and writes the
  SVGs and plan.json; `apply` checks everything and renders a pack (1600 px PNGs on a light page
  + placements.json) for the admin's Articles -> Edit -> "Import images". Never calls an image API.
---

# NerdIT Article Illustrator

**Any model** (Claude, OpenAI/Codex or another agent) can run this skill: it is these steps plus
Python scripts. Do the steps in order; `scripts/…` paths are relative to this skill's folder.

Scripts live in `scripts/`; run them with `python <script>` and absolute paths. Read every output:
a `PROBLEM` line or a non-zero exit means stop and fix it, never skip it. House style:
`references/style.md` (read it before planning) and **`references/daily-templates.md`** (mandatory
daily rotation of 5 visual variants, 5 cover layouts, 5 article structures, brand rule-book palettes,
and Akruti Sarees' 5 live catalogue reference links rule).

Inputs, in one work folder (for example `~/.nerdit-social/articles/<slug>/`):
- `article.json`: Articles -> Edit -> **Download JSON** in the admin.
- For each id in its `relatedCourseIds`, that course's JSON: admin course editor -> **Export output JSON**
  (or the chapter generator's `course-<chapter>_output.json`).

**Video and picture style (owner, 2026-12-26).** `brand-studio-plugin/skills/brand-playbook/video-craft.md` (section 2)
says what the owner's visuals share; `references/style.md` wins. When a long landscape video of ours explains the same
topic, name its YouTube link in the handover, so the owner can add one line "Watch the video" to the article: the article
page shows no player. If `brand-studio-plugin` is not next to this plugin, skip this and say so.

## Run 1 - plan

1. `python scripts/article_outline.py --article <work>/article.json`: the sections (§) and anchor lines (¶).
2. Pick 2 or 3 places where a picture teaches what the text says: a relationship, a sequence, a
   comparison, a before/after or a result. Not the intro, not a list of tips. Spread them out.
3. For each place, look for a course figure first:
   `python scripts/course_figures.py --course <course.json>` lists every figure (lesson:n, title,
   caption, labels). A figure fits only when its labels and caption say the same thing as the
   paragraph. Extract it: `--extract <lesson>:<n> --out <work>/<name>.svg`.
4. No fitting figure: draw a diagram as `<work>/<name>.svg`, following
   `../nerdit-chapter-generator/references/figures.md` (tokens only, `viewBox` at most 400 wide,
   `role="img"`, `aria-label`, no width/height). Every label and every number or name drawn must be
   in the article word for word.
5. Write `<work>/plan.json`:
   `{"items": [{"file": "<name>.png", "source": "diagram"|"course", "svg": "<name>.svg",
   "anchor": "<a ¶ line, copied exactly>", "labels": [...], "alt": "...", "caption": "...",
   "steps": 0, "courseId": "...", "courseSlug": "...", "courseTitle": "..."}]}`
   (`course*` only for course figures; `steps` = numbered markers ① ② ③ drawn, else 0).

## Run 2 - apply

1. `python scripts/build_pack.py --article <work>/article.json --plan <work>/plan.json --out <work>/pack`
2. Open every PNG in the pack and check it against its paragraph: right idea, labels readable, nothing
   drawn that the article does not say. Fix the SVG and re-run on any doubt.
3. Tell the owner: Articles -> Edit -> **Import images** -> pick `placements.json` and the PNGs together
   -> Preview -> Save. Course figures get a caption link to their course.
4. Cover & social/article design visuals (**Canva Templates Only — Categorize First, Then Apply Category Ratios & Rotated Style**): Follow `../nerdit-social-posts/references/canva-template-catalog.md` — categorize the visual first (Blog Article Cover `16:9` / Multi-Course Collage `4:5` / Course Spotlight / Newsflash), apply its trending image ratio & `55:45`–`60:40` visual-to-text split on an existing Canva template in **`Future Vision Computers`** (rotating `DAHcvugIfdw`, `DAHcvjEb53c`, `DAHcvlmiBfs`, `DAHcvoURcbM`, `DAHcvtkAuPQ`), update the article title banner, tag, official **NerdIT logo** (`MAHcv-kLkA4`), and topic image object via `edit-design` → `export-design` with clean geometric sans-serif labels, then upload in "Cover image". **Never generate new article design templates from AI tools or `create-design`.** (In-body conceptual SVG figures matching exact article labels continue using `course_figures.py` / `figures.md`.)

Tests: `cd skills/nerdit-article-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Lessons Learned (Continuously Updated)
- **`data` motion op schema:** pass `{"op": "highlight", "rows": [0]}` — omitting `"op"` fails with `unknown op None`.
- **Valid `nerdit-motion` icons:** `'star'` is invalid (`unknown icon 'star'`); use `'check'`, `'target'`, `'bolt'`, `'play'`, `'group'`, `'briefcase'`, `'book'`, `'file'`, `'screen'`, `'filter'`, `'code'`, `'terminal'`, or `'table'`.
- **Mobile-first contrast:** render Brand Studio article visuals at `680 px` CSS (`1360 px` PNG) with stacked cards (`1fr`), bold readable sizes, and `opacity >= 0.9` (no grayscale/ghost fading).
- **Theme sync between preview and images:** read `brand.creative.primaryColor` / `accentColor` dynamically in `ArticlePreviewModal.tsx` — hardcoded Tailwind teal makes non-NERDIT brands look mismatched.
- **CSS braces in Python:** inside non-f-string CSS blocks in `article_motion.py`, use single `{` / `}` (escaped `{{` / `}}` silently breaks layout selectors like `timeline-spine` and `split-poster`).
- **Two reusable NERDIT course-visual patterns:** `contrast` (`✕` Mistake vs `✓` Better) and `decision-grid` (`✓` / `—` rule matrix with outcome) work across Future Vision, NERDIT, and retail guides.
