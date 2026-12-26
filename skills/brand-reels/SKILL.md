---
name: brand-reels
description: >
  Plans and checks reels, shorts and cover pages for the owner's three brands (Future Vision Computer Institute,
  NERDIT and Shaurya Creation) against their rule books: picks the format, writes a shot-by-shot reel brief, checks
  hook, pacing, safe zones, the ask, banned words, caption and hashtags, then checks the cover or YouTube thumbnail and
  draws safe-zone guides over the exported frames to look at. Reels first: a carousel idea becomes a cheat-sheet reel.
  Never posts, schedules or sends anything; the owner approves every reel and cover. Use when the owner says "make a
  reel", "reel idea for <brand>", "cover for this reel", "thumbnail for this video" or "check this reel".
---

# Brand reels and covers

The rule books live as the owner's Claude Docs: one shared book ("All brands: creative rule book for reels and
covers") and one per brand. This skill carries the short versions the checkers follow:

- `references/shared.md`: rules for every brand (first 3 seconds, pacing, safe zones, covers, interactive, trends,
  ask, hashtags).
- `references/futurevision.md`, `references/nerdit.md`, `references/shaurya-creation.md`: look, voice, the week in
  reels, covers and words for each brand.
- `references/formats.md`: beat sheets for quiz, this-or-that, cheat-sheet and other formats.
- `references/brands.json`: the numbers and word lists the scripts read. If a Doc changes, change this file to match.

Full copies of the rule books are in `brand-studio-plugin/skills/brand-playbook/rule-book.md` and
`brand-studio-plugin/brands/<brand>/rule-book.md`. The weekly series, with beats and topics, live in
`brand-studio-plugin/brands/<brand>/series.json`. Brand Studio design jobs use that same file. When this skill and
`series.json` differ, `series.json` wins and `test_docs.py` fails.

`<scripts>` is this skill's `scripts/` folder; run each as `python <scripts>/<name>.py`. Each prints `FIX:` lines and
exits 1 when something is wrong. Fix the brief or the design, never the checker.

**Any model** (Claude, OpenAI/Codex, Gemini/Antigravity or another agent) can run this skill: it is these steps plus
the scripts, which decide every check.

## Never

- Post, schedule, publish or send anything, or press Approve anywhere. The owner approves and posts.
- Use footage, audio, text or people from another account, or AI-made people or garments for Shaurya Creation.
- Promise a file in a keyword-comment ask before the file exists and the auto-reply is on.

## Steps

1. **Pick the brand and the day's series** from `series.json`. Read `references/shared.md`, the brand's file and `references/formats.md`.
   If the idea is a carousel or a static post, turn it into a cheat-sheet reel.
   Then read `brand-studio-plugin/skills/brand-playbook/video-craft.md` and `trends.md` (same folder), and pick a style from
   `brand-studio-plugin/brands/<brand>/video-styles.json` whose `bestFor` fits: start from its `brief` and apply its
   `changeNextTime`. A weekly series keeps its approved template and takes only the metaphor and the order of beats.
   A numbered series is posted in order, with "3 of 20" in the title. The rule books win over a style and a trend.
2. **Write the reel brief** as JSON, shaped like `examples/reel-brief.example.json`: hook (text, start, box), every
   shot (start, end, what we see, voice, on-screen text with its box in 1080 x 1920 pixels), one ask, caption,
   hashtags, `own_footage`, `file_ready`, `price_confirmed`, `voice_name` (the brand's Chirp 3 HD voice from
   `brands.json`), and for an AI presenter (NERDIT's Dev only) `ai_presenter` and `ai_label`.
   **Voice and screen language (owner, 26 Dec 2026, hard rule):** every word on screen and in the caption is English,
   and each shot's `voice` is plain spoken English, read in a clear Indian accent by Google Chirp 3 HD
   (`en-IN-Chirp3-HD-Achird`; Shaurya Creation `en-IN-Chirp3-HD-Aoede`), never by Google Flow. Hinglish is for course
   lessons only. See `references/shared.md`. `reel_check.py` fails a brief that breaks it. One 1080p file per reel.
3. **Check it:** `python <scripts>/reel_check.py brief.json`. Fix every `FIX:` line and run it again until it prints OK.
4. **Film and edit** from the brief (Canva brand template for the series, the owner's editor, or code animation for a one-off video). Export the reel
   and the key frames as PNG.
5. **Write the cover brief**, shaped like `examples/cover-brief.example.json` (`kind` is `reel` for the 1080 x 1920
   cover or `youtube` for a 1280 x 720 thumbnail), and run `python <scripts>/cover_check.py cover.json`.
6. **Look at every exported frame and the cover:** `python <scripts>/overlay.py frame.png --kind reel` (or `cover`,
   `story`, `youtube`). Open each `_guides.png` and check no word, face or product sits in a grey area. Checks on
   the brief are not enough; look at what was rendered.
7. **Hand it to the owner** with the brief, the cover and the caption, marked as waiting for their approval.

Tests: `cd skills/brand-reels/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

Ideas adapted from two MIT-licensed skill collections; see `THIRD_PARTY.md`.
