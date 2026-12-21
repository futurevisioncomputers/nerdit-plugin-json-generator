# NerdIt_Plugin-JSON-Generator

Claude Code plugin that generates a full NERDIT LMS course JSON — course-level metadata, a
top-level assessment question bank, per-lesson HTML body, duration estimate, and per-lesson
quiz questions — from `course-[chaptername]_input.json` files.

## Architecture

For course-wise image uploads and synchronized teaching blocks in admin and the
learner site, follow the [course import contract](docs/course-import-contract.md).

Multi-agent, **file-based**. The `nerdit-chapter-generator` skill is the orchestrator; it never
writes lesson HTML or quiz questions itself, and it never holds either in its context. It
delegates to two subagents and assembles the final JSON with a bundled Python script:

| Agent | Job |
|---|---|
| [`nerdit-lesson-writer`](agents/nerdit-lesson-writer.md) | **Writes** one lesson's HTML fragment to `<workdir>/<id>.html` and its 6 MCQs to `<workdir>/<id>.quiz.json` — split 3 (lesson's own `questions`) + 3 (course `assessment.questions`), no ids; returns only the two paths. Run in parallel across lessons |
| [`nerdit-qa-validator`](agents/nerdit-qa-validator.md) | Read-only checklist pass over the script-assembled output file before delivery |

Questions are generated in the same agent turn that wrote the lesson, from the fragment it just
wrote — no second agent re-reads the HTML off disk to derive them.

The orchestrator then runs
[`skills/nerdit-chapter-generator/scripts/assemble_course.py`](skills/nerdit-chapter-generator/scripts/assemble_course.py),
which reads the `<id>.html` and `<id>.quiz.json` files and builds the full course object — course
defaults, `id`/timestamps, all question ids (one session/batch pair), per-lesson `content` +
computed `duration` + engine `assets`, the `assessment` bank, and `lessonIds` —
**deterministically, with zero model tokens for the HTML payload**. This keeps the biggest payload
(lesson HTML) out of the model's output and context entirely; only lesson content and quiz text
still require the LLM.

### Concept sequencing

Each lesson is written by its own isolated agent, which by itself cannot know what the other
lessons teach — so a lesson would happily demonstrate a `for` loop before the loops lesson, or
`LLMChain` seven lessons before chains. Four layers prevent that, cheapest first:

- **Pre-flight.** [`scripts/check_input.py`](skills/nerdit-chapter-generator/scripts/check_input.py)
  refuses inputs that cannot produce good lessons — most importantly a `description` that just
  repeats its `title`, which leaves the writer nothing to expand and leaves ownership detection
  guessing. Observed in the wild on two live courses.
- **Curriculum context.** The orchestrator passes every writer `PRIOR_TOPICS` (all earlier
  lessons) and `UPCOMING_TOPICS` (all later ones). The writer may use only what the learner has
  already met; a later lesson's construct may be named once in prose, never in code.
- **Declaration.** Each writer also emits `<id>.concepts.json` — the terms it `teaches` and the
  terms it `uses` without defining. That turns "which lesson owns `DataFrame`?" from a regex
  guess into a recorded fact, and it is the only way a *prose-level* forward reference gets
  caught: a lesson explaining embeddings three lessons early has no code to scan.
- **Blocking gate.** [`scripts/check_sequence.py`](skills/nerdit-chapter-generator/scripts/check_sequence.py)
  re-checks the assembled JSON deterministically (zero model tokens), scanning code blocks and
  declared `uses` against the manifests, the named APIs, and the language constructs later
  lessons own. Run with `--strict` it fails the build; the orchestrator then feeds the exact
  violation lines back to the offending lesson's writer and re-assembles until it passes.
  `--allow` carries the course's assumed prior knowledge so lesson 1 is not judged against an
  empty world. The QA agent covers conceptual leaks past all of it.

See [skills/nerdit-chapter-generator/SKILL.md](skills/nerdit-chapter-generator/SKILL.md) for
the full orchestration flow, and
[skills/nerdit-chapter-generator/references/](skills/nerdit-chapter-generator/references/)
for the NERDIT component catalogue (`CORE.md`, plus one fragment per runner in `runners/`) and
stylesheets (`css8.css` + `css9-simple.css`) the agents read as their source of truth. A lesson
writer reads `CORE.md` and exactly one runner fragment, so adding a new runner costs every other
lesson nothing.

## Install

Add the Future Vision marketplace, then install the plugin:

```
/plugin marketplace add futurevisioncomputers/fv-analysis-marketplace
/plugin install nerdit_content_creator
```

Or point Claude Code at a local clone of the marketplace:

```
/plugin marketplace add /path/to/fv-analysis-marketplace
/plugin install nerdit_content_creator
```

## Use

Upload a `course-[chaptername]_input.json` file (array of `{id, title, description}`
lesson objects) and ask Claude to generate the lesson. The skill triggers automatically on
mentions of NERDIT LMS chapter/lesson generation. Output:

- `course-[chaptername]_output.json` — a single course object: course-level metadata,
  `assessment.questions` (3 per lesson, `3 × lessons` total), `lessons` (each with its own
  `content`, `duration`, `questions`, and optional `assets`), and a `lessonIds` index
- per lesson in the workdir, the two intermediates the assembler consumes: `<id>.html` (embedded
  as that lesson's `content`) and `<id>.quiz.json` (its 6 questions)

## Generate a course within your usage limit

- **One fresh session per course, orchestrator on Sonnet** (`/clear`, then `/model sonnet`). The
  gates and checkers decide quality, not the orchestrating model; a long Opus session re-reads its
  whole history on every step.
- **Rule pack.** Writers read `rules_pack.py`'s one file for the course preset instead of CORE.md
  and figures.md in full, and only the figure templates they draw.
- **Writers gate themselves.** Each writer runs `gate_lesson.py --run-dir` (offline examples and
  practice answers in real Python) and fixes failures before it returns, so it is rarely resumed.
- **Writers in groups of 3–4.** A limit hit mid-course stops one group; the next session resumes
  from the files on disk.
- **Video in its own session**, after the course is approved: its plan writes every narration.
- **One medium per place.** Writers pick none, picture, chart, animation or video for each lesson
  place; `plan_media.py` builds `media-plan.json` + `MEDIA-PLAN.md` (Step 4d) and `check_media.py`
  checks it in the gate (`draft`) and after the images and video (`final`).

## Convert an old course to v9

To rebuild an existing `*_output.json` (an old v8 course) in the v9 style, run the converter,
then the normal generation in **reform** mode:

```
python skills/nerdit-chapter-generator/scripts/input_from_output.py \
  --in <old_output.json> --workdir <dir> [--chapter <slug>]
```

It writes `course-<chapter>_input.json` plus `<dir>/_src/<id>.html` (each old lesson's HTML). Then
generate as usual, passing each `nerdit-lesson-writer` its `SOURCE_PATH = <dir>/_src/<id>.html` — it
reshapes the old teaching into the v9 skeleton instead of writing from scratch. Lessons whose old
content was empty are generated fresh.

## License

MIT — see [LICENSE](LICENSE).

## Lesson images (nerdit-lesson-illustrator)

After a course is final, run the `nerdit-lesson-illustrator` skill on its output JSON (or on a
JSON exported from the admin for an existing course).

1. `plan` — writes `images/PROMPTS.md` (one ready-to-paste prompt per image, with the filename to
   save as) and `images/manifest.json`.
2. Generate the images in any tool and save them into `images/incoming/`.
3. `apply` — converts to WebP (≤ 1200 px, ~150 KB), checks each image against its lesson, inserts
   them and writes `course-<chapter>_output.with-images.json`.
4. Admin → Import JSON + Images: the with-images JSON and the `images/upload/` folder.

Tests: `cd skills/nerdit-lesson-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Article images (nerdit-article-illustrator)

2-3 teaching images for a nerdit.in/blog article: a figure from the related course when one fits,
else a diagram from the article's own content.

1. `plan` - outline the article, pick the places, extract course figures or draw diagrams, write `plan.json`.
2. `apply` - `build_pack.py` checks the plan and renders 1600 px PNGs + `placements.json`.
3. Admin -> Articles -> Edit -> Import images. Cover: `brand-studio article-cover`.

Tests: `cd skills/nerdit-article-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Article Studio writer (nerdit-article-studio)

"Make an article": the week's sourced salary and skills guide or career roadmap for the next free Claude slot in
the admin's Article Studio schedule.

1. `fetch_brief.py` - the slot, look, topic, course and facts list from the nerdit MCP tool `article_brief`.
2. Research - 3-8 sources saved as `research.json` (url + exact quote).
3. `codex_write.py` - Codex CLI drafts `article.json` (read-only sandbox, empty temp folder); `article_check.py`
   gates it; Sonnet fixes or rewrites it when Codex fails.
4. `make_pack.py` - the pack; Admin -> Articles -> Schedule -> Import article pack. The server draws the pictures
   and cover in the slot's look.

Tests: `cd skills/nerdit-article-studio/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Article posting (nerdit-article-poster)

"Post article X": posts a live nerdit.in/blog article to the free sites in the owner's Chrome, one by one,
stops for logins, asks once per article, keeps 6 sites per article per day (Quora/Reddit and Pinterest once a
day), saves every link on the Articles page, and resumes from `~/.nerdit-social/article-runs/`.
Per-site steps: `skills/nerdit-article-poster/references/sites/`.

Tests: `cd skills/nerdit-article-poster/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Social pack (nerdit-social-posts)

Turns a course folder (with the `nerdit-story-video` topic clips) into a pack of Reels, carousels,
Story/feed cards and platform captions for the next 10 days, made on your PC.

1. `plan` — writes `social-pack/<name>-<start>/pack-plan.json`; the agent writes hooks and captions.
2. `pilot` — the first Reel and carousel, for the owner's OK.
3. `build` — every item plus `pack.json`, checked.
4. Admin → Social posts → Import social pack: choose the pack folder. Nothing posts until approved.

Tests: `cd skills/nerdit-social-posts/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Brand reels and covers (brand-reels)

Plans and checks reels, shorts, covers and YouTube thumbnails for Future Vision Computer Institute, NERDIT and
Shaurya Creation against their rule books (the owner's Claude Docs; short versions in `references/`). Reels first:
a carousel idea becomes a cheat-sheet reel.

1. Write a reel brief (`examples/reel-brief.example.json`) and run `reel_check.py`: hook, pacing, safe zones, one
   ask, banned words, caption and hashtags.
2. Write a cover brief (`examples/cover-brief.example.json`) and run `cover_check.py`: size, words, 3:4 grid crop,
   one logo, no price or address.
3. Run `overlay.py` on every exported frame and cover and look at the guides.
4. The owner approves and posts. The skill never posts anything.

Tests: `cd skills/brand-reels/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Walkthrough videos (nerdit-walkthrough-video — default for new lessons)

Plans, validates, records, narrates, and renders beginner-friendly step-by-step software walkthrough videos for
NerdIT.in, following the mandatory 5-part sequence: Introduction → Requirements → Demonstration → Verification →
Conclusion. Uses context-first design routing (`terminal-flow`, `split-code-flow`, `animated-flowgraph`,
`web-walkthrough`, `comparison-matrix`, `software-screencast`), **latest 30 fps animated flowgraphs** (replacing old
static 2-box flowgraphs), and default Hinglish voiceover **`google/hi-IN-Chirp3-HD-Achird`** (Edge TTS fallback).

0. `from_lesson.py --html <lesson.html> --out <dir> [--media-plan <plan.json>] [--stills|--build]` — builds a walkthrough straight from any new lesson HTML or assembled `course_output.json`.
1. `walkthrough.py decide --text "<context>"` / `scaffold` — picks format from context and creates `walkthrough.json` + folders.
2. `walkthrough.py check` — validates sequence, exact actions, restrained visual cues (≤ 2 per step), short captions/instructions, pause limits, setup coverage, and UI verification (`--strict` enforces real media and verified UI).
3. `walkthrough.py export` — writes `voiceover.md`, `shot-list.md`, `captions.srt`, and `quality-report.md`.
4. `record_web.py` (browser tasks) captures real screenshots/video with smooth cursor movement; desktop apps use real recordings placed in `recordings/`.
5. `voice_walkthrough.py` — cached voiceover WAVs (Edge TTS default, optional Google Chirp 3 HD) and exact SRT timings.
6. `build_walkthrough.py --stills` to inspect frames first, then `build_walkthrough.py` to render the normalized H.264 MP4.

Tests: `cd skills/nerdit-walkthrough-video/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
