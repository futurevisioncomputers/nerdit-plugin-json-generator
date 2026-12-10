# One medium per place: how the plugin picks video, animation, chart or picture

Status: **proposal, 2026-12-10.** The owner picks an approach (section 6) and answers the four
questions in section 9. Then comes the design doc and the build plan. Nothing is built before that.

## 1. What the owner asked

Lessons can now carry several kinds of media: narrated videos, animated visuals, charts
(still and growing) and still pictures. Putting all of them in one lesson or chapter looks messy.
The content must stay clean and easy to explain. The plugin should decide by itself, for each place
in a lesson, which one medium to show: a video, an animated graphic, a chart, or a picture.

## 2. How it works today, and why it gets messy

Three tools choose media on their own. None of them checks what the others chose.

| Tool | What it adds | How it chooses | Knows about the others? |
| --- | --- | --- | --- |
| Lesson writer (CORE.md section 7, the Visual Map) | figures, value tables, Chart.js charts, icon rows, range bars, app screens, scene specs, course map | Visual Map table; one main visual per concept section | only its own still visuals |
| Lesson illustrator | illustrations, process pictures, diagrams, motion visuals (story, bands, journey, data) | `references/style.md`; refuses a diagram and a process picture in one section; a motion visual replaces an old figure | partly: its own kinds and the figures already there |
| Story video and Veo prompts | one clip for each section that needs one, in a slot at the end of the section | "a clip only where it helps", other sections go in `skipTopics` | no: it never sees the motion visuals |
| Code runners (Python plot runner) | charts the learner's code draws | the code itself | not counted anywhere |

What goes wrong:

- **One place can collect several media.** A section can get a journey animation, a video clip that
  explains the same journey, and a still figure.
- **No limit per lesson for video or animation.** The only lesson limit is 0–3 illustrations.
- **"Never teach the same facts twice" (figures.md R13) is only checked between still figures,**
  not across media.

A real example: Python for Data Analysts, Lesson 1 (published), has 4 animations. Two of them, the
story and the course map, sit back to back before section 1.

## 3. The idea: one Media Plan per course

Every **place** in a lesson gets **at most one medium**. A place is the opening, each numbered
section, or the closing. The medium comes from a closed list of five:

| Medium | What the learner sees | Made by |
| --- | --- | --- |
| `none` | text, code, tables and run output only | writer |
| `picture` | a still diagram, illustration, app screen or icon row | writer or illustrator |
| `chart` | a chart of real numbers, growing (bars grow, numbers count up) or still | writer spec, drawn by the motion engine |
| `animation` | a motion visual: story, journey or pipeline, data table, course map | illustrator |
| `video` | one narrated clip (story video or Veo) | story video |

Tables, code, run output, Try It and the cheat sheet are the lesson itself, not media, so they
are always allowed.

The plan is made **once, before any media is made**, and saved as `media-plan.json` in the course
work folder. Every tool reads it and fills only its own places. A checker refuses anything extra.

## 4. How the plugin detects the right medium

The detector reads each section. For a new course it uses the writer's concept manifest; for an
existing course it reads the lesson HTML. It matches what the section mainly does:

| The section mainly… | Signals the detector reads | Medium |
| --- | --- | --- |
| compares real numbers (3–12 values of one measure) | a table with a number column; "compare", "highest", "total", "trend" | `chart` |
| changes a table (fills blanks, drops, groups, joins rows) | before/after tables; `fillna`, `dropna`, `groupby`, `merge` and the like in the code | `animation` (data) |
| moves one thing through 3 or more steps, or splits, merges, loops or decides | ordered steps, "first … then …", pipeline words, an arrow list | `animation` (journey or pipeline) |
| names 3–6 parts or types with no order | a short list of named things; "parts of", "types of" | `picture` |
| uses a real-world scene or an analogy | "like a …", "imagine …" | `picture` (illustration) |
| walks through a click path in an app | numbered screen steps | `picture` (screen) |
| explains a hidden mechanism, a "why", a mistake and its result, several ideas working together, or something physical | long reasoning, a warning box, no single table or flow | `video` |
| gives a short definition or one command | a short section with one code block | `none` |

**The ladder.** When more than one row fits, take the simplest medium that fully teaches:
`none` → `picture` → `chart` → `animation` → `video`. Go up a step only when the lower one cannot
teach the idea. Use an animation only when order or change matters. Use a video only when the idea
needs a voice, real-world footage, or a longer chain of reasoning than steps on screen can show.
This is the same idea as today's caption-first test and the story video's "a clip only where it
helps", applied across all media at once.

## 5. Keeping lessons clean: limits per lesson

These are proposed defaults. The owner sets the final numbers (question 1).

- **One medium per place.** Never two.
- **Video: at most 1 per lesson**, in the hardest place. This matches the owner's choice of
  2026-12-09: one story-video clip per lesson. The course still uploads one `story.mp4` with
  start and end times per slot.
- **Animation: at most 2 per lesson**, the story opener included.
- **Chart: at most 2. Picture: at most 3** (today's 0–3 illustration rule).
- **No two moving media back to back** (animation or video in neighbouring places).
- **One idea is never taught in two media** (R13, now across media).

What the plan would say for Python DA Lesson 1. This is only an example: the lesson is published
and stays as it is unless the owner says otherwise (question 4).

| Place | Today | Media plan |
| --- | --- | --- |
| Opening | story + course map (2 animations back to back) | `animation`: story. The course map moves to the course overview, once per course. |
| 1 Python and its interpreter | journey animation | `animation`: journey |
| 2 Showing results with print() | nothing | `none` |
| 3 Comments | nothing | `none` |
| 4 Indentation is part of the syntax | nothing | `picture`: wrong and right indentation side by side |
| 5 A script runs from top to bottom | journey animation | `video`: the script running line by line until an error stops it |

The result: from 4 animations to 2, plus 1 picture and 1 video, with each place having one clear job.

## 6. Three ways to build it

**A. Rules inside each tool, with no plan file.** Each tool's checker refuses a second medium in a
place that already has one.
- Cheapest: about 1 day.
- But whichever tool runs first wins.
- Nobody sees the whole lesson at once.
- The video tool still cannot know about an animation that gets made later.

**B. One Media Plan, decided once (recommended).**
- `plan_media.py` proposes a medium for every place from the signals and the writer's hint, then
  applies the limits.
- It writes `media-plan.json` and a one-page `MEDIA-PLAN.md`. The owner OKs that page at the pilot,
  the same stop as today.
- The illustrator, story video and Veo prompts read the plan. `check_media.py` checks the final JSON.
- Build: about 3–4 days.
- New courses use no extra model tokens: the writer already writes a `visual` per section and
  now also writes a `medium`.
- Existing courses need one small model pass, only for the places where the rules are unsure.

**C. Hide extras at display time.** The site and admin show only the first medium in each place.
- Least code.
- But it still makes media nobody sees (wasted voice, images and tokens).
- The choice is made blindly at display time.
- The JSON stays messy.

**Recommendation: B.** It is the only way that gives the owner one view of the whole course before
anything is made, and the only way that stops the waste at the source.

## 7. What changes in each part (for B)

- **Lesson writer:** the concept manifest gets `medium` for each section (closed list) and a
  one-line reason. CORE.md section 7 (the Visual Map) gains two rows, animation and video, plus the
  ladder.
- **New `plan_media.py`** (chapter generator scripts): reads the manifests or the lesson HTML,
  detects, applies the limits, and writes `media-plan.json` and `MEDIA-PLAN.md`. The owner can
  change any place with a one-line edit.
- **Lesson illustrator:** `manifest.py add` refuses a slot whose place is not planned for
  `picture`, `chart` or `animation`.
- **Story video:** `scaffold` makes clips only for places planned as `video`. Every other section
  goes in `skipTopics` with the reason "media plan: animation" (or whichever medium is planned).
- **Veo prompts:** the same.
- **New `check_media.py`:** checks the final JSON for at most one medium per place, the lesson
  limits, and no back-to-back moving media. It runs in the lesson gate and in Step 4c.
- **Growing charts and flowing pipelines** (the 2026-12-10 mockups) become the engines for
  `chart` and `animation`.
- **Site and admin:** nothing new is needed; they already show every medium. An admin badge
  showing each lesson's media can come later.

## 8. The owner's flow

1. Lessons are written, then `plan_media.py` writes `MEDIA-PLAN.md` (one table per lesson).
2. The owner OKs it with the pilot lesson, and can change any place in one line.
3. Each tool makes only what is planned. The check passes, then the course is imported.

## 9. Questions for the owner

1. **Limits per lesson:** video 1, animation 2, chart 2, picture 3. Are these right?
2. **Strictly one medium per place,** even when a video would explain the same thing as an
   animation? (Recommended: yes.)
3. **Approve the media plan once per course at the pilot** (recommended), or let it run fully
   automatically?
4. **Python DA lessons 1–6 (published):** leave them as they are, or re-balance them with the plan?
   (Lesson 1 has 4 animations today.)
