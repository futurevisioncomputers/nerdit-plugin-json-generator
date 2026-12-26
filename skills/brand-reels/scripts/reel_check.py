"""Check a reel brief against the shared and brand rule books before anything is filmed or edited.

Usage: python reel_check.py <reel-brief.json>
Prints every problem and exits 1 if there is one. Fix the brief, never the checker.
"""
import sys

from brandrules import (DATA, LINK, PRICE, banned_in, brand, english_only_issue, inside, load, overlaps, say,
                        voice_rule, words)

INTRO_WORDS = ("logo", "intro", "title card", "hello friends", "fade from black")


def check(brief: dict) -> list:
    errs = []
    key = brief.get("brand", "")
    try:
        b = brand(key)
    except KeyError as e:
        return [str(e)]

    shots = brief.get("shots") or []
    if not shots:
        return ["no shots: list every shot with start, end, what and text"]

    # Timing: shots run back to back from 0, none held too long.
    t = 0.0
    for i, s in enumerate(shots, 1):
        if abs(s["start"] - t) > 0.01:
            errs.append(f"shot {i} starts at {s['start']} s but the one before ends at {t} s")
        length = s["end"] - s["start"]
        if length <= 0:
            errs.append(f"shot {i} has no length")
        elif length > DATA["max_shot_seconds"]:
            errs.append(f"shot {i} is held {length:g} s; change the shot or the text every 2 to 3 s (max {DATA['max_shot_seconds']} s)")
        t = s["end"]
    total = t
    lo, hi = DATA["reel_seconds"]
    if brief.get("format") == "quiz" and total > DATA["quiz_max_seconds"]:
        errs.append(f"quiz reel runs {total:g} s; keep quizzes under {DATA['quiz_max_seconds']} s")
    elif not lo <= total <= hi:
        errs.append(f"reel runs {total:g} s; keep it {lo} to {hi} s")

    # Hook: on screen from the first frame, short, in the hook zone, no intro.
    hook = brief.get("hook") or {}
    htext = hook.get("text", "")
    if not htext:
        errs.append("no hook text")
    elif words(htext) > DATA["hook_max_words"]:
        errs.append(f"hook has {words(htext)} words; use {DATA['hook_max_words']} or fewer")
    if hook.get("at", 0) > 0:
        errs.append("hook text must be on screen from 0 s")
    hz = DATA["hook_zone"]
    if hook.get("box") and not hz["y0"] <= hook["box"][1] <= hz["y1"]:
        errs.append(f"hook box {hook['box']} must start inside the hook zone, {hz['y0']} to {hz['y1']} px from the top")
    first = shots[0].get("what", "").lower()
    if any(w in first for w in INTRO_WORDS):
        errs.append("first shot is an intro; open on the result or the problem, never a logo or greeting")

    # Text placement.
    safe = DATA["reel_text_safe"]
    for i, s in enumerate(shots, 1):
        for item in s.get("text", []):
            box = item.get("box")
            if not box:
                continue
            if not inside(box, safe):
                errs.append(f"shot {i} text {item.get('words','')!r} at {box} leaves the text-safe area {safe}")
            elif overlaps(box, DATA["bottom_right_clear"]):
                errs.append(f"shot {i} text {item.get('words','')!r} runs into the bottom-right buttons")

    # The ask: exactly one, in the last 3 seconds.
    asks = brief.get("ask")
    if isinstance(asks, list):
        if len(asks) != 1:
            errs.append(f"{len(asks)} asks; use exactly one")
        asks = asks[0] if asks else None
    if not asks:
        errs.append("no ask; end with one ask (comment, save or share)")
    else:
        if asks.get("start", 0) < total - 3:
            errs.append(f"ask starts at {asks.get('start')} s; put it in the last 3 s (from {total - 3:g} s)")
        atext = asks.get("text", "")
        if "like" in atext.lower().split():
            errs.append("ask is for likes; ask for a comment, save or share")
        if "comment" in atext.lower() and any(w.isupper() and len(w) > 2 for w in atext.split()) and not brief.get("file_ready"):
            errs.append("keyword ask promises a file; set file_ready only once the file exists and the auto-reply is on")

    # Words anywhere in the reel or caption.
    texts = [htext, (asks or {}).get("text", ""), brief.get("caption", "")]
    for s in shots:
        texts += [it.get("words", "") for it in s.get("text", [])]
        texts.append(s.get("voice", ""))
    joined = "\n".join(texts)
    for phrase in banned_in(joined, key):
        errs.append(f"banned for {b['name']}: {phrase!r}")
    if b.get("needs_price_from_owner") and PRICE.search(joined) and not brief.get("price_confirmed"):
        errs.append("a price appears; use \"Price? Comment below\" until the owner confirms prices")
    if b.get("address_on_last_frame_only"):
        for i, s in enumerate(shots[:-1], 1):
            if any(b["address_line"].lower() in it.get("words", "").lower() for it in s.get("text", [])):
                errs.append(f"shot {i} shows the address line; it goes on the last frame only")
    if b.get("end_card"):
        last = " ".join(it.get("words", "") for it in shots[-1].get("text", []))
        if b["end_card"].lower() not in last.lower():
            errs.append(f"last frame should say {b['end_card']!r}")

    # Voice and screen language (owner, 26 Dec 2026): English on screen and in the caption, and a clear
    # Indian-accent English voice (the brand's Google Chirp 3 HD voice). Hinglish is for course lessons only.
    if brief.get("voice_name") != b["voice"]:
        errs.append(f"voice_name must be {b['voice']!r} (Google Chirp 3 HD, normal speed), not {brief.get('voice_name')!r};"
                    " never Google Flow / Veo speech")
    screen = [("title", brief.get("title", "")), ("hook", htext), ("ask", (asks or {}).get("text", "")),
              ("caption", brief.get("caption", ""))]
    for i, s in enumerate(shots, 1):
        screen += [(f"shot {i} text", it.get("words", "")) for it in s.get("text", [])]
        if (s.get("voice") or "").strip():
            errs += voice_rule.reel_say_problems(f"shot {i} voice", s["voice"])
    for where, text in screen:
        found = voice_rule.screen_problems(where, text)
        issue = None if found else english_only_issue(text)
        errs += found or ([f"{where} {issue}"] if issue else [])

    # Caption and hashtags.
    cap = brief.get("caption", "")
    if not cap:
        errs.append("no caption")
    else:
        if LINK.search(cap):
            errs.append("caption has a web link; write \"link in bio\"")
        if "?" not in cap:
            errs.append("caption has no question; end with one")
    tags = brief.get("hashtags", [])
    lo, hi = DATA["hashtags"]
    if not lo <= len(tags) <= hi:
        errs.append(f"{len(tags)} hashtags; use {lo} or {hi}")
    if any(not str(t).startswith("#") for t in tags):
        errs.append("every hashtag starts with #")

    if brief.get("own_footage") is not True:
        errs.append("own_footage must be true: our footage, faces, products and voice only")
    ai = brief.get("ai_presenter")
    if ai:
        allowed = b.get("ai_presenters", [])
        if ai not in allowed:
            errs.append(f"AI presenter {ai!r} is not allowed for {b['name']}"
                        + (f" (allowed: {', '.join(allowed)})" if allowed else "; use real people"))
        elif brief.get("ai_label") is not True:
            errs.append("an AI presenter is on screen: set ai_label true and turn on Instagram's AI label when posting"
                        " (unlabeled realistic AI content is not recommended to new viewers)")
    return errs


def main(argv) -> int:
    if len(argv) != 2:
        say(__doc__.strip())
        return 2
    errs = check(load(argv[1]))
    for e in errs:
        say(f"FIX: {e}")
    if not errs:
        say("OK: reel brief passes the rule books")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
