# Richer motion graphics for lessons: options

**Status:** proposal, 2026-12-09. The owner has not chosen an option yet.
**Next step:** the owner names an example of "richer" that they liked (the RAG animation from the
ChatGPT conversation, a YouTube channel or an app). That example decides between A, B and C.
**Builds on:** `2026-12-09-lesson-motion-visuals-design.md` (motion visuals v1, shipped in plugin 3.37.x).

## Why

The owner asked whether the lesson animations are "a different type of motion graphics or a simple
type". The v1 visuals are simple, step-by-step animated diagrams. The owner wants to know how a
richer build would work before the next new course.

## What exists today (v1)

- Four styles, drawn in the learner's browser from a short JSON spec stored in the lesson:
  - `story`: comic panels with up to 3 characters, bubbles, icons and a stamp.
  - `bands`: a course or lesson map in stages. Stages stack down on a phone and go across at 600 px or wider.
  - `journey`: a token travels through stations, with decisions (if/elif/else) and one loop.
  - `data`: a table changes (fill, set, strike, tag, highlight, group, add, result, join).
- Each visual has Play, Back, Next and Replay controls. It autoplays when it scrolls into view and
  shows the final frame under reduced motion.
- Live in Python for Data Analysts – Core Skills, lessons 1–6.
- Files in this plugin:
  - `skills/nerdit-chapter-generator/references/nerdit-motion.js`: the engine.
  - `skills/nerdit-chapter-generator/references/motion.md`: the rules and the spec.
  - `skills/nerdit-chapter-generator/references/motion-icons.json`: the 30 icons.
  - `skills/nerdit-chapter-generator/references/css9-simple.css` §M: the styles.
  - `docs/motion-demo.html`: one sample block per style.

## Constraints any option must meet

- The course JSON stays under 1 MiB, or the admin import refuses it.
- The admin's sanitizer keeps only same-origin scripts. A script whose text looks like a tag is deleted.
- Admin image upload converts PNG, JPEG and SVG to WebP at most 1200 px wide. Files must be under
  2 MB. WebP, GIF and AVIF keep their format.
- MP4 files never go in the course bundle. Staff upload them to YouTube and paste the links.
- Light backgrounds, CORE.md §7b colour tokens, English screen text. Phone first.
- Every number, code fragment and table value shown must come from the lesson (checked today by
  `check_motion.py` for v1).

## Option A: upgrade the in-page engine

**How it works.** It stays as today: the plugin writes a JSON spec, and the browser draws the
animation with SVG and CSS. New capabilities would include:

- smooth movement along curved paths;
- several "packets" flowing through a pipeline (the RAG-style flow);
- camera zoom and pan across a large diagram;
- bars that grow and lines that draw;
- number counters;
- shapes that change into other shapes;
- character poses.

**Good:**
- It stays light, sharp and interactive on phones.
- It works for every lesson automatically.
- The checker still proves every value comes from the lesson.

**Limit:** it still looks like a clean animated diagram, not a cartoon or a film.

**Size:** about the size of the v1 build: new styles in the engine, spec validation, checker rules,
tests, a one-lesson pilot, then a plugin release and a site and admin deploy.

## Option B: Lottie animations

**How it works.** A designer makes each animation in After Effects or LottieFiles and exports a
JSON animation file. The site plays it with the Lottie player, served from the site's own origin.

**Good:** the most fluid, professional look, including character animation.

**Limit:**
- A person must design every animation, because AI cannot reliably make good ones per lesson. This
  does not scale to 20 lessons per course.
- Text and numbers inside the animation cannot be checked against the lesson.
- Each file adds roughly 50–500 KB as an uploaded asset.

## Option C: rendered video clips

**How it works.** A script renders 10–30 second motion-graphics clips per section, and the lesson
embeds the clip (YouTube link). The `nerdit-story-video` skill already renders animated vector
graphics with Hinglish narration. Each course already has one video whose start and end times fill
the lesson slots. So this extends an existing pipeline.

**Good:** it looks like a real explainer video, with camera moves, voice and music.

**Limit:**
- It uses more mobile data.
- Learners cannot step through it.
- Its text cannot be searched or read by screen readers.
- Every change needs a re-render.
- Narration uses the monthly voice allowance.

## Recommendation

**A plus a little C.**
- Upgrade the engine (A), so every section gets richer animations that can still be checked. The
  owner's RAG-style "data flowing through a process" example fits A.
- Use the existing story video (C) for one rich clip per lesson, where a film-like moment helps most.

Choose B only if the owner wants character animation and accepts hand design per animation.

## Open questions for the owner

1. Which example felt "richer"? (This decides A, B or C.)
2. For C: is one clip per lesson enough, or does every section need one?
3. Should the next new course wait for the richer build, or start with v1 and upgrade later?
