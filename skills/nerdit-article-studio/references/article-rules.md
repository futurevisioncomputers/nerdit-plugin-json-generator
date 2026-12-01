# Article rules (Claude writer)

`scripts/article_check.py` enforces every rule here. Codex gets this file in its prompt; Sonnet reads it before
writing or fixing a draft.

## Who and what

- Readers: Indian students and early-career professionals. Plain, friendly, practical English.
- The article is the brief's kind (`topic.kind`) built on the brief's course:
  - **how-to guide**: one practical task from the course, step by step;
  - **beginner explainer**: what the course's main idea is and why it matters, for someone new;
  - **course spotlight**: what the course teaches, lesson by lesson, and who it is for;
  - **salary and skills guide**: pay by role, the skills that raise it, how to get there;
  - **career roadmap**: stages, skills per stage, first job.
  The three course kinds need no outside numbers: teach from the course and leave numbers out unless a research
  quote holds them.
- Teach from the course's lessons and outcomes. Never invent course features, student results, placement numbers
  or salaries.
- NerdIT courses are free; verified certificates are optional and paid.

## Shape

- `title`: 30-95 characters and contains the brief's `keyword` (any letter case).
- `description`: a 110-160 character search snippet.
- `markdown`: 900-3,000 words of prose (code blocks are not counted). No `# ` H1 (the page title is the H1); at
  least 5 `## ` headings. Short paragraphs, bullet lists where useful, a "Next steps" section.
- The `keyword` appears in the first 100 words.
- At least 3 links to `nerdit.in`, and one of them is the course page exactly as `course.url` in the brief.
- `tags`: 3-6 short tags.
- No stock AI words, no em dash, no en dash except inside a number range like `3–6`
  (the social-craft checker `slop_errors`).

## Numbers

- Every salary, money (₹, Rs, INR, lakh, crore, LPA), percentage, year and count of people, jobs or companies must
  be copied from a research quote (`research.json`) or from the course's own text in the brief (its description,
  outcomes, lessons, duration). The number must appear in that quote with the same unit: "₹4–9 lakh" needs a quote holding "₹4 lakh ... ₹9 lakh" or "4 to 9 lakh".
- Any money or percentage figure needs a `## Sources` section at the end with 2 or more outside links (the research
  URLs).
- When no quote holds a number, leave the number out. Never round, convert or combine numbers.

## Pictures

Add 2 or 3 pictures that teach what a paragraph says. Each picture is data, not an image; the NerdIT server draws it
in the slot's look:
- type: bars | ranges | steps | compare | icons
- bars: `{"type":"bars","title","unit"?,"items":[{"label","value"}]}`
- ranges: `{"type":"ranges","title","unit"?,"items":[{"label","low","high"}]}`
- steps: `{"type":"steps","title","steps":["..."]}`
- compare: `{"type":"compare","title","left":{"name","points":[...]},"right":{"name","points":[...]}}`
- icons: `{"type":"icons","title","items":[{"icon","label"}]}` with icon one of table, chart, bolt, check, book, code,
  briefcase, clock, target, filter

By kind: a **salary and skills guide** needs at least one `bars` or `ranges` chart of its sourced pay figures (the
numbers as the text says them, with their unit, such as "4.5 LPA"); a **career roadmap** needs a `steps` picture
of its stages. Other kinds: any 2 or 3 types that fit.

Every picture also has `anchor` (one whole paragraph line of the markdown, copied exactly: the picture goes after
it), `alt` (one sentence) and `caption` (one short line).

All labels, titles and numbers in a picture must be copied word for word from the markdown, and a unit must follow
its number in the text ("9 lakh"). 2 to 8 items each. Lengths: picture title at most 40 characters, labels at most
48, compare names at most 22 and points at most 28, icon labels at most two lines of 16 characters, unit at most 12.
