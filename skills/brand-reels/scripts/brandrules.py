"""Shared helpers for the brand-reels checkers: brand data, banned words and safe boxes."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE.parent / "references" / "brands.json").read_text(encoding="utf-8"))
PRICE = re.compile(r"(₹|\brs\.?\s*\d|\binr\b|\d+\s*/-)", re.IGNORECASE)
LINK = re.compile(r"(https?://|www\.)", re.IGNORECASE)

# The voice and screen-language rule (owner, 2026-12-21) lives with the explainer renderer; one copy for every skill.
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
