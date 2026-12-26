---
name: nerdit-social-posts
description: >
  Turns one NERDIT course folder into a ready-to-import social pack for the next days (default 10):
  Instagram/Facebook Reels cut from the course's own topic videos (the clip's Hinglish narration,
  English keyword captions timed to the voice, rotating themes), Instagram/LinkedIn carousels with a
  real quiz slide, Story and LinkedIn feed cards with a lesson diagram, and captions per platform
  checked against written rules. Everything is made on this PC; the admin's "Import social pack" page
  takes the folder. Use when the user wants posts for a course ("make a social pack", "posts for this
  course", "make Reels from the course videos", "plan social media for this course"). Never uploads
  or posts anything.
---

# NERDIT Social Posts

**Any model** (Claude, OpenAI/Codex or another agent) can run this skill: it is these steps plus
Python scripts. Do the steps in order; `scripts/…` paths are relative to this skill's folder. Run
every command shown and read its output: a non-zero exit means stop and fix what it prints, never
skip it. The scripts draw and cut everything; your job is the words: hooks, slide lines and captions,
written to the rules below. Never upload, post or schedule anything, and never put an API key in a
file or a message.

`<workdir>` is the course folder: it holds `course-<name>_output.json` and `images/video/` made by
`nerdit-story-video` (`plan.json`, `clips.json`, `audio/`, the `clip-*.mp4` topic videos). Python
needs `imageio-ffmpeg`, `playwright` (Chromium; an existing Playwright Chromium build is used) and
`Pillow`. If `images/video/` is missing, `plan` stops: ask the owner to download the original MP4
from YouTube Studio (their own upload) and re-run the story-video split, or to make the pack
without Reels.

**Style and trends (owner, 2026-12-26).** Before step 0 read `brand-studio-plugin/skills/brand-playbook/video-craft.md` and `trends.md` (same folder), and `brand-studio-plugin/brands/nerdit/video-styles.json`. Use them to choose the visual device, the motion and the Reel
format; the template, colour and caption rules below stay as they are. Portrait goes to Reels, Shorts and Stories;
landscape goes to YouTube and Facebook. Parts of one course go out in order. Put the course link on the second line where
links open (Facebook, YouTube, LinkedIn), and "link in bio" on Instagram. If `brand-studio-plugin` is not next to this plugin, skip this and say so.

## Steps

0. **Top-5 New Canva-Launched Templates Only — Per-Post Distinct Color Style, Native Styling & Crisp Fonts.** Always follow `references/canva-template-catalog.md` inside Canva's **`Future Vision Computers`** workspace (`https://www.canva.com/templates/` -> open 5 newest distinct templates -> `copy-design` → `edit-design` → `export-design`):
   - **Step 1 — Categorize & Pick Fresh Canva-Launched Templates (Never Reuse Previous Batch Files):** Classify the request (*Course Cover `16:9`*, *Feature/Bento `4:5` or `1:1`*, *Editorial/Tips Collage*, *Quiz*, *Tech Newsflash*, *Intent Reel `9:16`*), and pull from the **top 5 newly launched, visually distinct templates from Canva's template gallery** (currently `DAHdCGtDuag` White/Cobalt/Magenta, `DAHdCOJQxmM` Oatmeal Beige/Butter Yellow/Charcoal Editorial, `DAHdCBBso5Y` Hot Pink/Black/Neon Lime Geometric, `DAHdCJb5nBs` Emerald Green/White Swiss Functionalist Story, `DAHdCMUvDcc` Pastel Lavender/Electric Blue `2×2` Bento Grid — refresh directly from `canva.com/templates` via `browser`/owner for new batches). Never copy/re-skin the prior batch's created files.
   - **Step 2 — Mandatory Per-Post Color Style & Native Typography Preservation:** **Every social post MUST use a genuinely different color combination, font feel, and layout.** Never overwrite every template with `#0A2239` Deep Teal-Navy + `#2DD4BF` mint rectangles. Keep each template's own palette, shapes, tilted pills, dot grids, hairlines, and display-font contrast (condensed editorial serif, heavy neo-grotesque, Swiss functionalist, geometric UI sans) intact while defaulting to **`4:5` (`1080×1350`)** feed, **`9:16`** Story/Reel, **`1:1`** grid, or **`16:9`** Cover (`55:45`–`60:40` visual-to-text budget).
   - **Creativity Engine (`references/canva-template-catalog.md` Step 5–6):** Pick a non-repeating **4-Axis Creative Brief** (`Hook Angle × Visual Device × Color/Background Style × Depth/Motion Cue`), match swapped photos/cutouts to the template's light/bright/dark canvas, run the **`1.5s` Thumb-Stop Critique**, **ensure NO text sits as a plain simple unstyled line** (give every metric/tool/eyebrow line its own designed badge, divider bar, or card container sized `>= 22px` sublines / `>= 28–34px` card heads, with wide horizontal `2`-line headlines), stamp **strictly ONE** official brand logo (`assets/nerdit-logo.png` / `MAHcv-kLkA4` for NerdIT; `assets/fvc-logo.png` light or transparent `assets/fvc-logo-dark.png` without white box backing on dark themes for Future Vision), omit stacked top header/stage bars above embedded Reel cards, match all attraction/CTA surfaces to **that slide/template's native color palette**, **align center all text & badge pills inside each footer attraction box**, **always keep the branch/centre info (`3 SURAT CENTRES • VESU • CITYLIGHT • PAL` for Future Vision) and the prominent Hero Website CTA (`futurevisioncomputers.com` ONLY for Future Vision with ZERO `"FREE"` / `"₹0"` / `"LinkedIn Verified"` / redundant `"ENROL AT"` claims; `VISIT NERDIT.IN` for NerdIT) together at the bottom end of the banner (stacked vertically cleanly with zero awkward extra space below the footer)**, replace internal footers on embedded Reel showcase cards with Capstone/Topic icon tiles so CTAs appear once per frame, **animate content inside embedded Reel banners**, **pair future `9:16` Reels with live trending music (`https://instagram-trending.snaplytics.io/` daily Top 50 + `https://virlo.ai/data/trending-songs-on-instagram` 7-day breakout sounds + `https://www.socialpilot.co/blog/instagram-reels-trends` Business-safe rising hooks/formats, cut at peak RMS drop at `-14 LUFS` stereo AAC `48 kHz`, or `5–10%` under voice) and layer real coding/workspace stock scenes (`pexels.com` `7988086`, `574073`, `34804001` patterns)**, render icon-graphic `2×2` / chip topic modules instead of plain syllabus walls, and keep **all short/small text** crisp readable sans-serif. Never invent new templates via `create-design`, Gemini template prompts, or `brand-studio refresh`. *(Legacy local `brand-studio` rendering rules remain below only for compatibility with existing test scripts.)*
1. **Plan.** `python scripts/build_pack.py plan <workdir> --url COURSE_PAGE [--course-id ID] [--start YYYY-MM-DD] [--days 10]`
   `--url` is the live course page, `https://nerdit.in/course/<slug>/preview`. The admin import gives
   a course a new id and slug, so never build it from the JSON: ask the owner, or find the course's
   `<loc>` in `https://nerdit.in/sitemap.xml` by its title. `--course-id` is the live course's id when
   the owner gives it (the server also finds the course from the URL). Default start is tomorrow
   (IST); the dates are only a draft: the admin moves the whole pack so day 1 is the first free
   day after you upload it. Packs run one after another, never on the same day as another pack
   (owner's rules: a pack is made and uploaded on different days; courses do not share a day). It writes
   `<workdir>/social-pack/<name>-<start>/pack-plan.json` (`<packdir>`) and refuses to replace an
   existing one (`--force` replaces it).
   Per day: a Reel (19:00) on Instagram, Facebook, Pinterest and YouTube, and a Story (10:00) on
   Instagram, Facebook and Pinterest. The Story shows that day's Reel as video (`video`: the Reel's MP4,
   or its first 60 s with a fade when the Reel is longer); its picture card stays in `media`, because
   Pinterest pins it and the server posts it when a video Story fails. A day without a Reel keeps the
   picture Story. Tuesday and Friday a carousel (13:00) and Monday, Wednesday, Thursday a feed card
   (09:30) go to **LinkedIn only** (owner 2026-12-08: picture posts get almost no reach on Instagram,
   Facebook and Pinterest; those get Reels).
   One topic per day, in course order, never repeated; a later pack for the same course skips the
   topics earlier packs used, so it continues the course. Times are IST. Reels carry the clip's
   narration with a soft background pad that ducks under the voice; `--no-pad` (or `"pad": false`
   in `pack-plan.json`) leaves the narration alone.
2. **Write the words** in `pack-plan.json`. Change only `hook`, `coverWords`, `slides[].text`/`hook`, and
   `captions`. Leave ids, dates, times, formats and themes as they are. `platforms` may only change
   when the owner asks (reel: instagram, facebook, pinterest, youtube; story: instagram, facebook,
   pinterest; carousel and feed: any of instagram, facebook, linkedin, pinterest, but the plan sends them
   to LinkedIn only). Never remove a Story's `video`.
   - Reel `hook`: drawn above the video. English, one idea, at most 2 lines (about 28 characters a
     line). The plan fills it with the topic's key idea; sharpen it into a claim or a named mistake.
     First read `~/.nerdit-social/audit.md` and `swipe.md` when they exist (social-craft research) and lean
     toward the formulas at their top.
     Write 3 options from 3 formulas in `nerdit-social-craft/references/hooks.json`, score them with
     `nerdit-social-craft/scripts/hookscore.py`, and keep the best: the checker fails a Reel hook or
     a carousel cover under 50.
   - Reel `coverWords`: 2 or 3 words for the cover (owner rule book, 15 Dec 2026), such as "Git undo kaise". The last word is
     drawn in teal. The check stops the pack while it is empty. Reels are navy and teal with all text inside x 65-1015,
     y 270-1250; the last frame says VISIT NERDIT.IN; the cover has no website and no "free".
   - Carousel `slides`: `slides[0].hook` is the cover (at most 4 lines of about 18 characters, must
     make sense alone in the feed). `idea` slides: one idea each, at most 6 lines of about 22
     characters. Keep the `diagram`, `quiz`, `answer` and `cta` slides as made: they come from the
     lesson.
   - `captions`: one per platform the item goes to (rules below). Story captions stay empty, except
     `captions.pinterest`, which every item that goes to Pinterest needs (Stories included).
3. **Pilot.** `python scripts/build_pack.py pilot <packdir>` renders the first Reel and the first
   carousel into `<packdir>/pilot/` and checks them. **Stop here.** Show the owner the Reel, its
   cover and the slides, and wait for their OK. Apply what they ask and run the pilot again.
   Only then go on: write `<packdir>/pilot/OWNER_OK` holding the date and the owner's words. The
   project hook (`hooks/nerdit_hooks.py pre-shell`) refuses `build_pack.py build` without that file.
4. **Build.** `python scripts/build_pack.py build <packdir>` draws every item (about 40 s per Reel),
   writes `pack.json` and runs the checks. Numbers in hooks and slide lines are checked against the
   lesson before anything is drawn. Fix every `PROBLEM` line in `pack-plan.json` (build rewrites
   `pack.json` from it) and run build again.
5. **Hand over.** Tell the owner the folder to import: Admin → Social posts → Import social pack →
   choose `<packdir>`. Nothing is posted until they approve it there.

## Courses without a story video, and the course intro (brand-studio, owner 2026-11-20)

- **No video?** A workdir without `images/video/` still plans: topics come from the lessons' numbered sections
  (`<n> — Title`), and the pack has no Reels (stories, carousels and LinkedIn cards keep their days). Get the
  course JSON from the admin (Data manager, View all courses, Export JSON) and save it as
  `course-<name>_output.json` in the workdir.
- **Intro carousel (Canva Template Only).** Duplicate a multi-page carousel template in **`Future Vision Computers`** on Canva (`copy-design`) covering why learn, real questions, what you'll learn, real project, skills, and call to action, with the updated official **NerdIT logo** (`assets/nerdit-logo.png` / Canva `MAHcv-kLkA4`). Populate words from the course JSON only (no invented numbers, claims, or "free certificate"). *(Note: legacy `brand-studio` intro fields in `pack-plan.json` are kept below for script validation compatibility.)*
  Fill its `intro` words in `pack-plan.json` from the lessons only (shape and rules: brand-studio's SKILL.md):
  hook headline and subline, 3 question cards (text + keyword), project text, 4 skill cards, cta subline (drawn
  as a card; say what the course covers in plain words, e.g. "9 lessons: logistic regression, decision trees ...
  and a full project", not lesson jargon) and its `keyword` (a few words of it, e.g. "9 lessons", marked).
  Lesson titles and the project title come from the course JSON; numbers in headlines, the hook and the cta
  only from lesson counts, durations and titles. `pilot` and `build` stop on empty or untrue words. Write the
  intro's LinkedIn caption like any carousel's (the intro goes to LinkedIn only). Needs brand-studio installed
  (`python -m pip install -e <brand-studio-plugin>/engine`).

## Course pictures (Image objects inside Canva templates)

Keep real or Gemini-generated course photos strictly as **replaceable image objects** inserted inside a copied **Canva template** (`update_fill` / `insert_fill` alongside official NerdIT logo `assets/nerdit-logo.png` / Canva `MAHcv-kLkA4`), never as standalone AI-generated templates. Never invent a design layout outside Canva. For photo objects generated in `~/.nerdit-social/` / `<workdir>/images/pictures/`:

1. `python scripts/pictures.py prompts <workdir> --look "<the course look's colours, e.g. soft lilac and white>"`
   writes `prompts.md` with two prompts: **card** (a bright desk scene, framed on the page, the page keeps the course
   look) and **blend** (high-key, plain white edges, fades into the page). It also says which one this course's
   intro uses; the thumbnail gets the other, and the next course flips.
2. For each prompt: open gemini.google.com in the owner's Chrome (claude-in-chrome), paste it into a new chat,
   press **Download full-sized image**, then run `python scripts/pictures.py take <workdir> card` (or `blend`) right
   away. `take` cuts the picture to 4:5 from the top (the Gemini sparkle sits in the cut strip; the invisible SynthID
   mark stays) and refuses a landscape picture or a blended one whose edges are too dark: make that one again.
   Without Chrome, the owner pastes the prompts and downloads; `take` works the same.
3. `build` (and the story video's `--thumbnail-only`) then use the pictures. A course without them keeps the
   library students. The owner's own thumbnail photo (`"thumbnail": {"photo": ...}`) still wins.
4. Story and LinkedIn picture cards (owner 2026-11-30) use them too. Every LinkedIn picture card shows the course
   picture, card and blend taking turns. Story picture cards take turns between the course picture and the topic
   diagram, so half of them keep the teaching figure. Without a diagram, every Story card shows the picture. The
   turns count the pack's picture cards of each format, so `pilot` draws a card the same way `build` does.
   Cheat-sheet and Wrong-vs-right cards never change.

Never put text, numbers, people or logos in a picture prompt; the code draws every word.

## Course Reel openers (owner 2026-11-30)

A 4 s Veo scene from the course's world fills the Reel's video box for the first 4 s, then fades into the topic clip.
The clip's narration plays from second 0, the hook is on screen from frame 1, and the opener's own sound is never
used. 2 to 3 openers per course take turns across the pack's Reels. Each costs 12 Flow credits (4 s, Omni 1.2
Flash, 720p), so check the Trend Reels budget first (`runs.py credits`, nerdit-trend-reels).

1. `python scripts/openers.py prompts <workdir> --look "<the course look's colours>" --world "<objects from the
   course's world, e.g. graph paper with hand-drawn curves>"` writes `images/openers/prompts.md`. It stops when a
   prompt breaks the scene rules (social-craft `scene_check.py`: no people, words, numbers, logos, brands or
   news-footage look): change `--world`, never the rules.
2. In Flow (owner's Chrome, claude-in-chrome; any project, Flow Agent off): Video, no character, **16:9**, Omni 1.2
   Flash, 720p, length **4 s**, x1. "Generating will use 12 credits". Paste one prompt, Generate, open the clip,
   download "720p Original" (free, never 1080p), then `python scripts/openers.py take <workdir> <n>` straight away.
   `take` refuses a portrait or a too-short video.
3. `pilot` and `build` then use the openers. A course without them keeps its Reels as before.

## Teaching posts and looks

- For each topic the plan takes the lesson's own blocks, word for word: **Guess the output**
  (question + code, then the answer), **Wrong vs right** (mistake and fix), **Data → code → result**
  (the data table, the code, its output) as carousels, and the lesson's **Cheat sheet** as a Story
  card (once per course) or LinkedIn card. Do not edit their code, outputs, tables or lesson
  sentences: `pilot` and `build` check every drawn word against the lesson and stop on any change.
  You write only the cover hooks and the captions. A topic without a usable block keeps the
  key-idea carousel and the picture card.
- Every post of a course is drawn by brand-studio in the course's one look (the same as its intro
  and video thumbnail; owner 2026-11-20: the theme changes per course). `plan` reserves it and prints
  `course look: <name>`. Posts alternate two arrangements day by day, and carousel covers and closing
  slides carry a student photo picked by mood (thinking on the cover, confident on the close). The
  record is `~/.brand-studio/nerdit/history.json`; do not edit it. `~/.nerdit-social/style-history.json`
  is no longer used.
- Slide and card limits (characters a line, lines) are brand-studio's (`pages.guard`), checked when
  the plan picks a block and again before drawing; Devanagari on a page is refused.

## Caption rules (the checker enforces each)

- Instagram: at most 2200 characters and 5 hashtags (Instagram's cap since 19 Dec 2025). The first
  sentence is a claim or a named mistake, never a question. At least one call to action: comment (give a keyword, e.g.
  "Comment VENV"), save or share. Say "link in bio"; no URL (`http://`, `https://`, `www.`).
- Facebook: the course link with UTM (write `{link}`; build fills it in), at most 5 hashtags,
  community tone.
- LinkedIn: at most 3000 characters and 5 hashtags, the course link (`{link}`), professional and
  career-oriented, English only (no Devanagari).
- The fold (social-craft `fold.py`): the feed shows about 125 characters on Instagram and 140 on
  LinkedIn before "... more". The first sentence ends inside it, and a number or a name (Python,
  Excel, pandas) shows before the cut.
- No machine fingerprint (social-craft `humanize.py`) in captions, hooks and slide words: no em or
  en dashes, no invisible characters, no stock words or phrases ("unlock", "game-changer", "deep
  dive", "It's not just X, it's Y"). The error names the plain word to use.
- LinkedIn captions also pass the human score (social-craft `humanscore.py`, at least 50): a real
  number or name, sentences of different lengths, plain words.
- **Owner rule (hard rule for every new pack):** every caption, title, cover, end card and on-screen word is English,
  on every platform: no Hindi script and no Roman Hinglish ("Save this for later", not "Save karo"). `captions.py`
  refuses both. Packs made before the rule are not re-made.
- **Voice of these Reels:** they are cut from the course's topic videos, so they still carry the lesson's Hinglish
  narration (see `../nerdit-story-video/SKILL.md`). The owner wants Reels in clear Indian-accent English (26 Dec 2026):
  say this in the hand-over report of every pack, until the owner decides how these clips are re-voiced.
- Every number in a caption or slide appears in the lesson. No invented results, numbers or
  student claims; nothing that contradicts the lesson.
- Stories take no caption, except on Pinterest.
- Pinterest (every item, `captions.pinterest`): the title on the first line (1-100 characters, English,
  the search words first: the topic and the subject, e.g. "Python virtual environments for beginners"),
  a blank line, then the description (at most 800 characters, English, plain and searchable). No link
  (the pin carries the course link itself), at most 5 hashtags, every number from the lesson.
- UTM (made by build): `utm_source=<platform>&utm_medium=social&utm_campaign=pack-<item date>&utm_content=<item id>`.
- YouTube (every Reel, `captions.youtube`): the title on the first line (1-100 characters, English, no
  link), a blank line, then the description with `{link}`; at most 5000 characters and 15 hashtags; no
  `<` or `>`. Reels list `youtube` in `platforms`, so the admin gets these words (see YouTube Shorts below).

## YouTube Shorts (owner 2026-11-20: Studio kit now; 2026-11-23: automatic upload from the admin)

Every Reel also goes to https://www.youtube.com/@nerditSkillLearning as a Short. YouTube Stories no
longer exist (shut down June 2023) and community Posts have no API.

Reels list `youtube` in `platforms`, so `captions.youtube` (title line, blank line, description with
`{link}`) lands in `pack.json` and the admin uploads the Reel as a Short: with Approve & post now while
its YouTube access is "Before review", and at the Reel's time once it is "Reviewed". Uploads made
before YouTube's review may stay private, so until then the owner also uses the Studio kit below; after
the review the kit is optional.

1. Write `captions.youtube` for every Reel (rules above). `build` then writes `<packdir>/youtube/`:
   a copy of each Reel named after its title and `SHORTS.md` (day, date and time IST, title,
   description with the filled link, tags, and the settings to use once).
2. After the owner imports the pack, packs queue, so the admin shows the real Day 1. Run
   `python scripts/build_pack.py shorts <packdir> --start <Day 1>` to move every date in the kit.
3. Hand over `<packdir>/youtube/`: in YouTube Studio, upload up to 15 at once, paste each title and
   description, and schedule each at its date and time. `youtube/` is never uploaded by the admin.

## What the scripts do

- `source.py` reads the course; `dayplan.py` plans the days (its themes are only a fallback for
  packs planned before part 2b).
- `cues.py` rebuilds the story video's timeline from its plan and word timings, and stops if it no
  longer matches `clips.json` (rebuild the video first). Key ideas, terms and myth/fact lines appear
  when the narration reaches them.
- `reel.py` lays the frame, the clip (whole; only a clip over 90 s is cut, at a scene end) and the
  cues over each other with ffmpeg: 1080x1920, 30 fps, H.264 + AAC, the clip's own audio.
- `slides.py` builds carousels (cover, key ideas, the topic's diagram, a real quiz question that
  fits and its answer, closing slide) and Story/feed cards; `studio.py` turns them into brand-studio
  pages and renders them in the course's look; `draw.py` draws the Reel overlays (in the course's
  colours) with Chromium.
- `captions.py` and `packcheck.py` are the checkers.

Tests: `cd scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
