"""Shared helpers for the brand-reels checkers: brand data, banned words and safe boxes."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE.parent / "references" / "brands.json").read_text(encoding="utf-8"))
PRICE = re.compile(r"(₹|\brs\.?\s*\d|\binr\b|\d+\s*/-)", re.IGNORECASE)
LINK = re.compile(r"(https?://|www\.)", re.IGNORECASE)
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
HINGLISH_WORDS = re.compile(
    r"(?<![a-z0-9])("
    r"karo|karein|karenge|karta|karti|karte|kya|kaise|kaunsa|kaunsi|kaunse|"
    r"kyun|kyunki|nahi|nhi|aapka|aapki|aapke|aapko|apna|apni|apne|"
    r"humara|hamara|humko|dekho|seekho|seekhein|banao|banaya|banayein|"
    r"likho|likhega|pucho|poochho|poochha|poochhte|poochte|batao|bataiye|"
    r"chahiye|milega|kahan|pehle|ruko|zyadatar|galti|galat|dhundo|lagenge|"
    r"bharo|chhodo|pehnein|peheno|pehente|tareeka|tarika|sawaal|bhejenge|"
    r"bhejo|samjho|samajh|kharidne|seedha|bharosa|haath|paas|pakka|aata|"
    r"bachate|dikhata|pehchana|bante|badla|ghante|mein|hain|dost|wali|wala|"
    r"waali|waala|sirf|saath|yaad|abhi|phir|lagte|rahi|raho|baad|sakte|hoga|hogi|honge|"
    r"ki|ka|ke|ya"
    r")(?![a-z0-9])",
    re.IGNORECASE,
)


def english_only_issue(text: str) -> str | None:
    """Owner rule: everything on screen, titles, covers, end cards and captions is English only."""
    s = str(text or "")
    if DEVANAGARI.search(s):
        return "uses non-English script (English only)"
    m = HINGLISH_WORDS.search(s)
    if m:
        return f"uses Hinglish word {m.group(0)!r} (English only on screen, titles, covers, end cards and captions)"
    return None


# The voice and screen-language rule (owner, 2026-12-26) lives with the explainer renderer; one copy for every skill.
sys.path.insert(0, str(HERE.parents[1] / "nerdit-trend-reels" / "scripts"))
import voice_rule  # noqa: E402


def say(line: str) -> None:
    """Print ASCII-safe, because the Windows console is cp1252."""
    print(line.encode("ascii", "replace").decode())


def brand(key: str) -> dict:
    key = DATA["aliases"].get(key, key)
    if key not in DATA["brands"]:
        raise KeyError(f"unknown brand {key!r}; use one of {sorted(DATA['brands'])}")
    return DATA["brands"][key]


def words(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def banned_in(text: str, brand_key: str) -> list:
    low = text.lower()
    found = []
    for phrase in DATA["all_brands_banned"] + brand(brand_key)["banned"]:
        if re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", low) and phrase not in found:
            found.append(phrase)
    return found


def inside(box, area) -> bool:
    x0, y0, x1, y1 = box
    return x0 >= area.get("x0", 0) and y0 >= area["y0"] and x1 <= area.get("x1", 10**6) and y1 <= area["y1"]


def overlaps(box, area) -> bool:
    x0, y0, x1, y1 = box
    return x1 > area["x0"] and y1 > area["y0"]


def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
