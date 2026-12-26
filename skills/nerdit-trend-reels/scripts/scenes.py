"""Trend Reel scenes (phase 4, owner 2026-11-30): up to 2 Veo scenes of 3 s cover Dev's picture between the hook and
the course ask, while his voice keeps playing. The news card and captions stay on top.

<run>/scenes.json: {"scenes": [{"prompt", "ratio": "9:16", "seconds": 3, "at": <Reel second it starts>}]}
<run>/scenes/scene<n>.mp4: the Flow downloads (never in clips/: compose and the transcript read every clip there).
A scene costs 9 Flow credits (3 s at 3 credits a second, Omni 1.2 Flash 720p, seen 2026-11-30); `runs.py credits
<N> --scenes 2` allows them only from credits the planned Reels do not need.

CLI: scenes.py check <run>       prompt rules + placement; records checks.json["scenes"]; exit 1 on errors
     scenes.py take <run> <n>    newest MP4 from Downloads (last hour) -> <run>/scenes/scene<n>.mp4
     scenes.py drop <run>        remove scenes.json, scenes/ and the scenes verdict: the Reel is Dev only
"""
import json
import shutil
import sys
import time
from pathlib import Path

from runs import AMBIGUITY_SECONDS, record_check, sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from scene_check import scene_errors  # noqa: E402

SCENE_SECONDS = 3
SCENE_COST = 9
MAX_SCENES = 2
HOOK_END = 3.0          # Dev says the hook on camera
WORDS_PER_SECOND, LEAD_IN = 2.4, 1.0     # Dev's pace in Flow (pilot 2026-11-26)


def _end_seconds() -> float:
    from compose import END_SECONDS      # compose imports this module, so the import waits until it is needed
    return END_SECONDS


def plan_errors(plan: list[dict], total: float) -> list[str]:
    errors = [f"at most {MAX_SCENES} scenes, not {len(plan)}"] if len(plan) > MAX_SCENES else []
    ask = total - _end_seconds()
    last_end = None
    for i, s in enumerate(plan, 1):
        at, seconds = float(s.get("at", -1)), float(s.get("seconds") or 0)
        errors += scene_errors(s.get("prompt", ""), f"scene {i}", s.get("ratio", ""), seconds)
        if at < HOOK_END:
            errors.append(f"scene {i} starts at {at:.1f} s; Dev keeps the hook on camera until {HOOK_END:.1f} s")
        if at + seconds > ask:
            errors.append(f"scene {i} ends at {at + seconds:.1f} s; the course ask starts at {ask:.1f} s (Dev on camera)")
        if last_end is not None and at < last_end:
            errors.append(f"scene {i} starts before scene {i - 1} ends ({last_end:.1f} s)")
        last_end = at + seconds
    return errors


def _read(run: Path) -> list[dict]:
    return json.loads((Path(run) / "scenes.json").read_text(encoding="utf-8")).get("scenes") or []


def total_seconds(run: Path) -> float:
    """Dev's clips' length once they exist, else the length his line needs."""
    from compose import duration
    clips = sorted((Path(run) / "clips").glob("*.mp4"))
    if clips:
        return sum(duration(c) for c in clips)
    line = json.loads((Path(run) / "script.json").read_text(encoding="utf-8"))["line"]
    return LEAD_IN + len(line.split()) / WORDS_PER_SECOND


def check(run: Path) -> list[str]:
    run = Path(run)
    errors = plan_errors(_read(run), total_seconds(run))
    record_check(run, "scenes", errors, [run / "scenes.json", *sorted((run / "clips").glob("*.mp4"))])
    return errors


def inputs(run: Path) -> list[tuple[Path, float, float]]:
    """(file, at, seconds) for compose; [] without scenes.json; stops when a scene file is missing."""
    run = Path(run)
    if not (run / "scenes.json").exists():
        return []
    out = []
    for i, s in enumerate(_read(run), 1):
        path = run / "scenes" / f"scene{i}.mp4"
        if not path.exists():
            raise SystemExit(f"scenes/scene{i}.mp4 is missing; run scenes.py take <run> {i} after its download")
        out.append((path, float(s["at"]), float(s["seconds"])))
    return out


def take(run: Path, n: int, downloads: Path | None = None, max_age_minutes: int = 60) -> Path:
    """The newest MP4 saved in Downloads in the last hour, when it is a new 9:16 take of at least 3 s."""
    from compose import FF
    import subprocess
    import re
    run = Path(run)
    folder = Path(downloads) if downloads else Path.home() / "Downloads"
    fresh = [p for p in folder.glob("*.mp4") if p.stat().st_mtime >= time.time() - max_age_minutes * 60]
    if not fresh:
        raise SystemExit(f"no MP4 saved in {folder} in the last {max_age_minutes} minutes")
    known = {sha256(c) for c in (run / "clips").glob("*.mp4")} | {sha256(c) for c in (run / "scenes").glob("*.mp4")}
    fresh.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    newest = fresh[0]
    digest = sha256(newest)
    if digest in {sha256(c) for c in (run / "clips").glob("*.mp4")}:
        raise SystemExit("the newest download is Dev's take; wait for the scene's download")
    if digest in {sha256(c) for c in (run / "scenes").glob("*.mp4")}:
        raise SystemExit("the newest download is a scene already taken; wait for the new one")
    candidates = [p for p in fresh if sha256(p) not in known]
    if len(candidates) > 1 and candidates[0].stat().st_mtime - candidates[1].stat().st_mtime < AMBIGUITY_SECONDS:
        raise SystemExit(
            f"{candidates[0].name} and {candidates[1].name} landed within {AMBIGUITY_SECONDS} s of each other in "
            f"{folder}; another download is running there too. Copy the right file to scenes/scene{n}.mp4 by hand.")
    err = subprocess.run([FF, "-hide_banner", "-i", str(newest)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stderr
    size = re.search(r"Video: .*?(\d{2,5})x(\d{2,5})", err)
    dur = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    w, h = (int(size[1]), int(size[2])) if size else (0, 0)
    seconds = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else 0.0
    if not h or abs(w / h - 9 / 16) > 0.03:
        raise SystemExit(f"{newest.name} is {w}x{h}; make the scene at 9:16")
    if seconds < SCENE_SECONDS - 0.2:
        raise SystemExit(f"{newest.name} runs {seconds:.1f} s; a scene needs {SCENE_SECONDS} s")
    out = run / "scenes" / f"scene{int(n)}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(newest, out)
    return out


def drop(run: Path) -> None:
    """Back to a Dev-only Reel (a scene that stays wrong after its one new take); pinned, so the scheduled run can."""
    run = Path(run)
    (run / "scenes.json").unlink(missing_ok=True)
    shutil.rmtree(run / "scenes", ignore_errors=True)
    checks_path = run / "checks.json"
    if checks_path.exists():
        checks = json.loads(checks_path.read_text(encoding="utf-8"))
        checks.pop("scenes", None)
        checks_path.write_text(json.dumps(checks, indent=1), encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "drop":
        drop(Path(argv[1]))
        print("scenes dropped; the Reel is Dev only")
        return 0
    if len(argv) == 2 and argv[0] == "check":
        errors = check(Path(argv[1]))
        print("\n".join(errors) if errors else "scenes ok")
        return 1 if errors else 0
    if len(argv) == 3 and argv[0] == "take":
        print(take(Path(argv[1]), int(argv[2])))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
