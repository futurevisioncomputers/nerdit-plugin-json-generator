"""Check a cover or thumbnail brief: size, word count, where the words sit, one logo, no price or address.

Usage: python cover_check.py <cover-brief.json>
kind "reel" = Instagram/Facebook reel cover (1080 x 1920, read in the 3:4 profile grid);
kind "youtube" = long-video thumbnail (1280 x 720).
Prints every problem and exits 1 if there is one.
"""
import re
import sys

from brandrules import DATA, LINK, PRICE, banned_in, brand, english_only_issue, inside, load, overlaps, say, words

PHONE = re.compile(r"\d{10}|\+91")


def check(brief: dict) -> list:
    errs = []
    key = brief.get("brand", "")
    try:
        b = brand(key)
    except KeyError as e:
        return [str(e)]
    kind = brief.get("kind")
    size = (brief.get("width"), brief.get("height"))
    text = brief.get("words", "")
    n = words(text)

    if kind == "reel":
        if size != (DATA["frame"]["width"], DATA["frame"]["height"]):
            errs.append(f"reel cover is {size[0]} x {size[1]}; use 1080 x 1920")
        lo, hi = b["cover_words"]
        if not lo <= n <= hi:
            errs.append(f"{n} cover words; {b['name']} uses {lo} to {hi}")
        crop = dict(DATA["grid_crop"], x0=DATA["reel_text_safe"]["x0"], x1=DATA["reel_text_safe"]["x1"])
        area_name = "the 3:4 grid crop (y 240 to 1680, x 65 to 1015)"
    elif kind == "youtube":
        yt = DATA["youtube_thumb"]
        if size != (yt["width"], yt["height"]):
            errs.append(f"thumbnail is {size[0]} x {size[1]}; use 1280 x 720")
        if n > yt["max_words"] or n == 0:
            errs.append(f"{n} thumbnail words; use 1 to {yt['max_words']}")
        crop = {"x0": 0, "y0": 0, "x1": yt["width"], "y1": yt["height"]}
        area_name = "the frame"
    else:
        return [f"kind must be \"reel\" or \"youtube\", not {kind!r}"]

    boxes = brief.get("boxes", [])
    roles = [x.get("role") for x in boxes]
    if roles.count("logo") != 1:
        errs.append(f"{roles.count('logo')} logos; use exactly one, small")
    if "headline" not in roles:
        errs.append("no headline box")
    if not ({"face", "photo"} & set(roles)):
        errs.append("no face or photo from our own footage")
    for x in boxes:
        box, role = x.get("box"), x.get("role")
        if role == "photo" or not box:
            continue
        if not inside(box, crop):
            errs.append(f"{role} at {box} is outside {area_name}")
        if kind == "youtube" and role != "face" and overlaps(box, DATA["youtube_thumb"]["timestamp_corner"]):
            errs.append(f"{role} at {box} sits under the time stamp corner")

    every = " ".join([text] + [x.get("words", "") for x in boxes])
    issue = english_only_issue(every)
    if issue:
        errs.append(f"cover {issue}")
    for phrase in banned_in(every, key):
        errs.append(f"banned for {b['name']}: {phrase!r}")
    if PRICE.search(every):
        errs.append("no price on covers")
    if LINK.search(every) or PHONE.search(every) or b.get("address_line", "\0").lower() in every.lower():
        errs.append("no web address, phone number or address line on covers")
    if brief.get("own_footage") is not True:
        errs.append("own_footage must be true: no stock or AI-made people or garments")
    return errs


def main(argv) -> int:
    if len(argv) != 2:
        say(__doc__.strip())
        return 2
    errs = check(load(argv[1]))
    for e in errs:
        say(f"FIX: {e}")
    if not errs:
        say("OK: cover brief passes the rule books")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
