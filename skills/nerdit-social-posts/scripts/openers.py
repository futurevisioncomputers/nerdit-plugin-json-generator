"""Course Reel openers (phase 3, owner 2026-11-30): a 4 s Veo scene from the course's world at the start of a Reel.

Made in Google Flow on the owner's subscription (about 16 credits each, Omni 1.2 Flash, 720p, 16:9, no character).
The opener fills the Reel's video box for the first 4 s and fades into the topic clip; the clip's narration plays
from second 0 and the hook is on screen from frame 1. The opener's own sound is never used. 2 to 3 openers per course
take turns across the pack's Reels. Objects and places only: no people, words, numbers, logos (social-craft
scene_check).

Files: <workdir>/images/openers/{openers.json, prompts.md, opener-1.mp4, ...}

CLI: openers.py prompts <workdir> --look "soft lilac and white" --world "graph paper with hand-drawn curves"
     openers.py take <workdir> <n>        newest Flow download (after the prompts) -> opener-<n>.mp4
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from scene_check import RULES, scene_errors  # noqa: E402

DOWNLOADS = Path.home() / "Downloads"
OPENER_SECONDS = 4
MIN_SECONDS = 3
RATIO = "16:9"          # the Reel's video box is 1000 x 562
PROMPTS = (
    "Cinematic 16:9 video, slow push-in on a bright, airy study desk by a window: {world}, a laptop with an "
    "abstract {look} glow on screen, a cup of tea with gentle steam, morning daylight, shallow depth of field, calm.",
    "Cinematic 16:9 video, a slow sideways camera glide across a white desk in a bright study room: {world}, a small "
    "green plant, sunlight moving softly across the surface, {look} tones, fresh and calm.",
    "Cinematic 16:9 video, top-down view of a light wooden desk, the camera slowly turning: {world}, an open laptop "
    "with an abstract {look} glow, morning light, clean and minimal.",
)


def folder(workdir: Path) -> Path:
    return Path(workdir) / "images" / "openers"


def _read(workdir: Path) -> dict | None:
    path = folder(workdir) / "openers.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _write(workdir: Path, data: dict) -> None:
    folder(workdir).mkdir(parents=True, exist_ok=True)
    (folder(workdir) / "openers.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def write_prompts(workdir: Path, look: str, world: str) -> dict:
    """prompts.md with 3 opener prompts; stops when one breaks the scene rules (fix `world`, never the rules)."""
    prompts = [p.format(world=world.strip(), look=look.strip()) + " " + RULES for p in PROMPTS]
    errors = [e for i, p in enumerate(prompts, 1) for e in scene_errors(p, f"opener {i}", RATIO, OPENER_SECONDS)]
    if errors:
        raise SystemExit("\n".join(errors))
    data = {**(_read(workdir) or {"taken": {}}), "prompts": prompts, "prompts_at": time.time()}
    _write(workdir, data)
    lines = ["# Course Reel openers", "",
             f"Flow: Video, no character, {RATIO}, Omni 1.2 Flash, 720p, length {OPENER_SECONDS} s, x1. Paste one "
             "prompt, Generate, download \"720p Original\", then run `openers.py take <workdir> <n>` straight away.", ""]
    for i, p in enumerate(prompts, 1):
        lines += [f"## opener {i}", "", p, ""]
    (folder(workdir) / "prompts.md").write_text("\n".join(lines), encoding="utf-8")
    return data


def take(workdir: Path, n: int) -> Path:
    """The newest MP4 downloaded after the prompts (and not taken before), checked, saved as opener-<n>.mp4."""
    from reel import probe
    data = _read(workdir)
    if not data:
        raise SystemExit("run openers.py prompts <workdir> first")
    fresh = [p for p in DOWNLOADS.glob("*.mp4") if p.stat().st_mtime > data["prompts_at"]]
    if not fresh:
        raise SystemExit(f"no Flow video downloaded after the prompts in {DOWNLOADS}")
    src = max(fresh, key=lambda p: p.stat().st_mtime)
    if src.name in (data.get("taken") or {}).values():
        raise SystemExit(f"{src.name} is already taken; download the new opener first")
    info = probe(src)
    w, h = info["size"]
    if not w or abs(w / h - 16 / 9) > 0.05:
        raise SystemExit(f"{src.name} is {w}x{h}; make the opener at 16:9")
    if info["seconds"] < MIN_SECONDS:
        raise SystemExit(f"{src.name} runs {info['seconds']:.1f} s; an opener needs at least {MIN_SECONDS} s")
    out = folder(workdir) / f"opener-{int(n)}.mp4"
    shutil.copyfile(src, out)
    data.setdefault("taken", {})[str(int(n))] = src.name
    _write(workdir, data)
    return out


def opener_for(workdir: Path, plan: dict, item: dict) -> Path | None:
    """The opener for a Reel: the course's openers take turns in the pack's Reel order; None without openers."""
    have = sorted(folder(workdir).glob("opener-*.mp4"), key=lambda p: int(p.stem.split("-")[1]))
    reels = [i["id"] for i in plan.get("items") or [] if i["format"] == "reel"]
    if not have or item["id"] not in reels:
        return None
    return have[reels.index(item["id"]) % len(have)]


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "prompts" and "--look" in argv and "--world" in argv:
        write_prompts(Path(argv[1]), argv[argv.index("--look") + 1], argv[argv.index("--world") + 1])
        print(f"wrote {folder(Path(argv[1])) / 'prompts.md'}")
        return 0
    if len(argv) == 3 and argv[0] == "take":
        print(f"saved {take(Path(argv[1]), int(argv[2]))}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
