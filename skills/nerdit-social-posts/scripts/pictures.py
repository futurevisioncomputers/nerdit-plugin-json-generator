"""Course pictures for the carousel cover, the closing page, the video thumbnail (owner, 2026-11-28) and the
Story and LinkedIn picture cards (2026-11-30).

One picture set per course, made in the Gemini app on the owner's subscription: a "card" picture (framed, the page
keeps the course look) and a "blend" picture (high-key, light edges, fades into the page). The intro uses one style
and the thumbnail the other; which one the intro gets flips course by course. Gemini puts a small sparkle in the
bottom-right corner, so every picture is asked for at 3:4 and cut to 4:5 from the top (Instagram's carousel shape);
the cut strip holds the sparkle. Google's invisible SynthID mark stays in the picture.

Files: <workdir>/images/pictures/{pictures.json, prompts.md, card.png, blend.png};
       ~/.nerdit-social/picture-history.json (which style the last course's intro used).

CLI: pictures.py prompts <workdir> --look "soft lilac and white"   writes prompts.md (paste each into a new Gemini chat)
     pictures.py take <workdir> card|blend                         newest Gemini download -> 4:5 -> <style>.png
"""
import json
import os
import sys
import time
from pathlib import Path

from PIL import Image

DOWNLOADS = Path.home() / "Downloads"
STYLES = ("card", "blend")
PICTURE_PAGES = ("hook", "cta")      # the intro pages that take the picture (brand-studio: cover and closing)
RULES = "No people, no text, no letters, no numbers, no logos."
PROMPTS = {
    "card": ('Create an image. Photorealistic vertical 3:4 photo for a course called "{title}": a bright, airy study '
             "desk by a window with things that suit the course (a laptop with a soft abstract chart, an open notebook "
             "with hand-drawn curves and arrows), {look} tones, morning daylight, shallow depth of field. " + RULES),
    "blend": ('Create an image. Photorealistic vertical 3:4, high-key and very bright, for a course called "{title}": a '
              "white study desk against a plain white wall, a laptop with a soft abstract {look} gradient on screen, an "
              "open notebook with hand-drawn curves; a close-up: the laptop and notebook large, filling most of the "
              "frame, centred; the outer edges of the picture plain soft white on every side. Soft daylight. " + RULES),
}


def folder(workdir: Path) -> Path:
    return Path(workdir) / "images" / "pictures"


def _home() -> Path:
    return Path(os.environ.get("NERDIT_SOCIAL_HOME") or Path.home() / ".nerdit-social")


def _title(workdir: Path) -> str:
    course = next(Path(workdir).glob("course-*_output.json"), None)
    if not course:
        raise SystemExit(f"no course-*_output.json in {workdir}")
    data = json.loads(course.read_text(encoding="utf-8"))
    return (data.get("course", data).get("title") or course.name[7:-12]).strip()


def _read(workdir: Path) -> dict | None:
    path = folder(workdir) / "pictures.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _write(workdir: Path, data: dict) -> None:
    folder(workdir).mkdir(parents=True, exist_ok=True)
    (folder(workdir) / "pictures.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def write_prompts(workdir: Path, look: str) -> dict:
    """prompts.md for both styles; a new course takes the intro style the last course did not."""
    data = _read(workdir)
    if not data:
        history = _home() / "picture-history.json"
        last = json.loads(history.read_text(encoding="utf-8")).get("last_intro_style") if history.exists() else "blend"
        style = "blend" if last == "card" else "card"
        history.parent.mkdir(parents=True, exist_ok=True)
        history.write_text(json.dumps({"last_intro_style": style}), encoding="utf-8")
        data = {"intro_style": style, "taken": {}}
    title = _title(workdir)
    data["prompts_at"] = time.time()
    _write(workdir, data)
    lines = [f"# Course pictures: {title}", "",
             "Paste each prompt into a new Gemini chat, then press 'Download full-sized image' and run "
             "`pictures.py take <workdir> <style>` straight after each download.", ""]
    for style in STYLES:
        lines += [f"## {style}", "", PROMPTS[style].format(title=title, look=look), ""]
    (folder(workdir) / "prompts.md").write_text("\n".join(lines), encoding="utf-8")
    return data


def take(workdir: Path, style: str) -> Path:
    """The newest Gemini download made after the prompts (and not taken before), cut to 4:5, saved as <style>.png."""
    if style not in STYLES:
        raise SystemExit(f"style is card or blend, not {style!r}")
    data = _read(workdir)
    if not data:
        raise SystemExit("run pictures.py prompts <workdir> first")
    taken = set((data.get("taken") or {}).values())
    fresh = [p for p in DOWNLOADS.glob("Gemini_Generated_Image_*")
             if p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.stat().st_mtime > data["prompts_at"] and p.name not in taken]
    if not fresh:
        raise SystemExit(f"no Gemini picture downloaded after the prompts in {DOWNLOADS}")
    src = max(fresh, key=lambda p: p.stat().st_mtime)
    image = Image.open(src).convert("RGB")
    w, h = image.size
    if w >= h:
        raise SystemExit(f"{src.name} is landscape ({w}x{h}); ask Gemini for vertical 3:4")
    image = image.crop((0, 0, w, min(h, round(w * 5 / 4))))     # from the top: the sparkle sits in the cut strip
    out = folder(workdir) / f"{style}.png"
    image.save(out)
    if style == "blend":
        from brand_studio.api import photo_from_file
        _, why = photo_from_file(out, "left", kind="scene", style="blend")
        if why:
            out.unlink()
            raise SystemExit(f"{why}; make the blended picture again with plain white edges")
    data.setdefault("taken", {})[style] = src.name
    _write(workdir, data)
    return out


def _photo(workdir: Path, style: str) -> dict | None:
    path = folder(workdir) / f"{style}.png"
    if not path.exists():
        return None
    from brand_studio.api import photo_from_file
    photo, why = photo_from_file(path, "left", kind="scene", style=style)
    if why:
        raise SystemExit(why)
    return photo


def intro_photos(workdir: Path, page_list: list[tuple[str, dict]]) -> dict[int, dict] | None:
    """The course picture for the intro's cover and closing pages (render_set_to `photos`), or None."""
    data = _read(workdir)
    photo = _photo(workdir, data["intro_style"]) if data else None
    if not photo:
        return None
    return {i: photo for i, (page_type, _) in enumerate(page_list) if page_type in PICTURE_PAGES}


def thumbnail_photo(workdir: Path) -> dict | None:
    """The course picture in the other style, for the video thumbnail, or None."""
    data = _read(workdir)
    if not data:
        return None
    return _photo(workdir, "blend" if data["intro_style"] == "card" else "card")


def card_picture(workdir: Path, day: int) -> Path | None:
    """The course picture for a Story or LinkedIn picture card: the styles the course has, taking turns by day."""
    have = [folder(workdir) / f"{style}.png" for style in STYLES if (folder(workdir) / f"{style}.png").exists()]
    return have[day % len(have)] if have else None


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "prompts" and "--look" in argv:
        data = write_prompts(Path(argv[1]), argv[argv.index("--look") + 1])
        print(f"wrote {folder(Path(argv[1])) / 'prompts.md'}; this course's intro uses the {data['intro_style']} picture")
        return 0
    if len(argv) == 3 and argv[0] == "take":
        print(f"saved {take(Path(argv[1]), argv[2])}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
