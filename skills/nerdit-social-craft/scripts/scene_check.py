"""Rules for a Veo (Google Flow) scene prompt: course Reel openers and Trend Reel scenes (owner 2026-11-30).

Veo cannot draw words reliably and must never show real people, brands or a news-footage look (design 2026-11-28,
anti-goals). A scene is objects and places only, light and calm; the code draws every word on top.

CLI: scene_check.py <scenes.json>   {"scenes": [{"prompt", "ratio", "seconds"}, ...]}; exit 1 when any fails
"""
import json
import re
import sys
from pathlib import Path

from textio import say

RULES = "No people, no text, no letters, no numbers, no logos."
RATIOS = ("16:9", "9:16")
MIN_SECONDS, MAX_SECONDS = 3, 8
MIN_WORDS = 20
PEOPLE = ("person", "people", "man", "men", "woman", "women", "boy", "girl", "child", "children", "kid", "kids",
          "student", "students", "worker", "workers", "employee", "employees", "presenter", "anchor", "crowd",
          "face", "faces", "hand", "hands", "team", "ceo", "teacher", "audience", "dev")
NEWS = ("protest", "protesting", "riot", "disaster", "flood", "fire", "explosion", "war", "police", "ambulance",
        "accident", "news anchor", "newsroom", "breaking news", "layoff line", "queue of")
WORDS_ON_SCREEN = ("logo", "logos", "sign", "signboard", "poster", "banner", "newspaper", "headline", "caption",
                   "subtitle", "label", "labels", "title", "letters", "words", "text")
BRANDS = ("Google", "Microsoft", "OpenAI", "ChatGPT", "Gemini", "Apple", "Amazon", "Meta", "Nvidia", "NVIDIA", "Tesla",
          "Infosys", "TCS", "Wipro", "Accenture", "IBM", "Excel", "Python", "LinkedIn", "Instagram", "YouTube", "Nasscom")
QUOTED = re.compile(r"[\"“”]([^\"“”]{2,})[\"“”]|(?<![A-Za-z])'([^']{2,})'(?![A-Za-z])")


def _found(text: str, words: tuple[str, ...], case: bool = False) -> list[str]:
    flags = 0 if case else re.IGNORECASE
    # a hyphenated word is its own word: "hand-drawn" is not "hand", "man-made" is not "man"
    return [w for w in words if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", text, flags)]


def scene_errors(prompt: str, label: str, ratio: str, seconds: float) -> list[str]:
    errors = []
    if ratio not in RATIOS:
        errors.append(f"{label}: ratio must be 16:9 or 9:16, not {ratio}")
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        errors.append(f"{label}: {seconds:g} s is outside {MIN_SECONDS} to {MAX_SECONDS} s")
    if not prompt.rstrip().endswith(RULES):
        errors.append(f"{label}: the prompt must end with the rule sentence: {RULES}")
    scene = prompt.replace(RULES, " ")
    words = len(re.findall(r"[A-Za-z]+", scene))
    if words < MIN_WORDS:
        errors.append(f"{label}: the scene needs at least {MIN_WORDS} words before the rule sentence (has {words})")
    quoted = [a or b for a, b in QUOTED.findall(scene)]
    if quoted:
        errors.append(f"{label}: quoted words ({', '.join(repr(q) for q in quoted)}): Veo would draw or say them; "
                      "describe the scene without them")
    news = _found(scene, NEWS)
    people = [w for w in _found(scene, PEOPLE) if not any(w in n.split() for n in news)]
    if people:
        errors.append(f"{label}: no people in a scene: {', '.join(people)}")
    if news:
        errors.append(f"{label}: no news-footage look: {', '.join(news)}")
    brands = _found(scene, BRANDS, case=True)
    if brands:
        errors.append(f"{label}: no brands or real names: {', '.join(brands)}")
    on_screen = _found(scene, WORDS_ON_SCREEN)
    if on_screen:
        errors.append(f"{label}: nothing that carries words: {', '.join(on_screen)}")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        say(__doc__)
        return 2
    scenes = json.loads(Path(argv[0]).read_text(encoding="utf-8")).get("scenes") or []
    errors = [e for i, s in enumerate(scenes, 1)
              for e in scene_errors(s.get("prompt", ""), f"scene {i}", s.get("ratio", ""), float(s.get("seconds") or 0))]
    for e in errors or [f"{len(scenes)} scene prompts ok"]:
        say(e)
    return 1 if errors or not scenes else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
