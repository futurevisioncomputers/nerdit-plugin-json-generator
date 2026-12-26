---
name: nerdit-social-craft
description: >
  Shared writing checks for NERDIT social posts: scores hooks from 0 to 100 against a pass mark of 50, finds
  AI-sounding words, dashes and invisible characters, and checks what the feed shows before "more". Used by
  nerdit-social-posts and nerdit-trend-reels (their checkers call these scripts), or on its own when the owner says
  "score these hooks", "humanize this caption", "does this sound like AI" or "check this LinkedIn post". Also checks
  Veo scene prompts (Reel openers, Trend Reel scenes). Never posts anything.
---

# NERDIT Social Craft

The rules come from two MIT-licensed skill packs (see `THIRD_PARTY.md`), adapted for NERDIT: every number in a hook
or caption still comes from the lesson (course posts) or a kept source (Trend Reels), and nothing is ever invented.

**Any model** (Claude, OpenAI/Codex, Gemini/Antigravity or another agent) can run this skill: it is these steps
plus Python scripts with no network and no API key. Run every command shown and read its output: a non-zero exit
means fix the words it names, never skip it.

`<scripts>` is this skill's `scripts/` folder; run each as `python <scripts>/<name>.py`. Each one prints what is
wrong and exits 1; fix the words, never the checker.

## Write a hook

Formats that people know this week are in `brand-studio-plugin/skills/brand-playbook/trends.md` (skip it when that folder
is not there, or when the date in its heading is too old). A trend format still needs a hook that passes the score below.

1. Read `references/hooks.json`: formulas with a template, an example, the on-screen version, what each is for,
   and its trap. Formulas 1, 6, 15 and 25 of the source pack are left out (they need a result NERDIT does not have).
2. Write **3 hooks from 3 different formulas**, one per line in a text file. On-screen hooks are English, 5 to 12
   words, with a number or a name (Python, Excel, a company in the story) near the front.
3. Run `scripts/hookscore.py <file>`. It ranks them. Use the top one; under 50, none of them is the hook yet:
   write new ones.

Other skills call `hook_errors(text, label)` and `best_hook(options)` from `scripts/hookscore.py` directly.

## Check the words

`scripts/humanize.py <file>` lists what makes a caption, slide line or script read machine-written: invisible
characters, em and en dashes, stock words and phrases from `references/slop.json` (with the plain word to use), and
stock sentence shapes ("It's not just X, it's Y"). `--fix` prints a cleaned copy (dashes and stock words replaced);
read it before using it, because a sentence shape still needs a rewrite by hand. Links and hashtags are skipped.
Everything on screen, titles, covers, end cards, and captions is English only (Hinglish is for voice narration only); never run it on story-video narration. Words in `nerdit_keep` (normal teaching
words such as "ecosystem") are never flagged. Other skills call `slop_errors(text, label)`.

`scripts/humanscore.py <file>` scores a longer English text (a LinkedIn post) on five checks: sentence-length
variety, concrete numbers and names, stock-word density, typed-by-machine characters, and voice (contractions,
"you" and "I"). Under 50 is FLAGGED: rewrite with a real number or name from the lesson, a short sentence next to a
long one, and plain words. Social-posts runs it on LinkedIn captions only (`human_errors(text, label)`).

## Check a Veo scene prompt

`scripts/scene_check.py <scenes.json>` (`{"scenes": [{"prompt", "ratio", "seconds"}]}`) checks every Google Flow
(Veo) scene prompt: course Reel openers and Trend Reel scenes. A scene is objects and places only: no people, no
quoted words (Veo would draw or say them), nothing that carries words (signs, posters, logos), no brands or real
names, no news-footage look (crowds, protests, disasters). Ratio 16:9 or 9:16, 3 to 8 s, and the prompt ends with
the rule sentence "No people, no text, no letters, no numbers, no logos." Other skills call
`scene_errors(prompt, label, ratio, seconds)`.

## Check the fold

`scripts/fold.py <instagram|linkedin> <file>` prints what the feed shows before "... more" (Instagram 125
characters; LinkedIn about 140 on a phone) and fails when the first sentence runs past it, or when nothing concrete
(a number, or a name like Python or Excel) shows before the cut. Links are skipped. Other skills call
`fold_errors(text, platform, label)`.

## Research: what works (monthly swipe, audit per pack)

Rank by **outlier multiple**, never raw views: a post's views over a fair yardstick, so a breakout counts as much on
a small account as on a big one.

- **Swipe file (monthly).** `scripts/swipe.py [--topics "a,b,c"] [--max 30]` finds this quarter's top YouTube Shorts
  for our topics (AI jobs, Excel, Python, data careers) with the YouTube Data API, ranks each by its views over the
  median of its channel's last 12 Shorts, names the hook formula of each title (`hookscore.classify`), and writes
  `~/.nerdit-social/swipe.md` with the channel on every row. Copy the shape, never the words. It needs the owner's
  API key in `~/.nerdit-social/youtube-api-key.txt` (Google Cloud console, key limited to YouTube Data API v3; it
  goes in a header, never a URL). About 500 of the free 10,000 daily units a run. This PC only.
- **Own-post audit (each pack).** Save the nerdit MCP tool `social_post_stats` (days 60) as JSON, then
  `scripts/audit.py <stats.json> <folder with the course work dirs>`. It matches each post to its pack hook
  (packId + itemId), ranks by views over the median of our posts of the same format, then shares per 100 views,
  and writes `~/.nerdit-social/audit.md`: top 5, bottom 5 and each formula's mean outlier.

Before writing a pack's hooks (nerdit-social-posts step 2) or a Trend Reel's three hooks, read both files when they
exist and lean toward the formulas at the top. They guide the choice; the hook still has to pass `hookscore.py`.

