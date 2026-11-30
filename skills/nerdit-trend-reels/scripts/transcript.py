"""What Dev actually said, with word times, and the check against the script line.

The spike showed Flow's presenter adding words ("85,000 in cream") and reordering a line, so every clip is
transcribed (faster-whisper small, cached on this PC) and compared word by word before anything is composed.

CLI: transcript.py <run>   writes transcript.json, records checks.json["transcript"]; exit 1 on errors
"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

from numwords import MULT, SCALES, TENS, UNITS, plain, words_to_digits
from runs import record_check

FIX = {"PWC": "PwC", "nerdid": "nerdit", "Nerdid": "nerdit"}
CURRENCY = {"$": "dollars", "€": "euros", "£": "pounds", "₹": "rupees"}
STOP = set("a an the of its to in on and so is are for it that this be".split())
NUMBER_WORDS = set(UNITS) | set(TENS) | set(SCALES)
# How Whisper writes words Dev says as several (2026-11-27 take 1: "LinkinBio LinkinBio").
JOINED = {"linkinbio": ["link", "in", "bio"]}
SIMILAR = 0.8       # a name Whisper spells a little differently ("NASCOMM" for Nasscom, 0.86) still counts as said
RATE = 16_000


def merge_tokens(raw: list[tuple[str, float, float]]) -> list[dict]:
    out = []
    for word, start, end in raw:
        w = word.strip()
        w = FIX.get(w, w)
        if out and w[:1] in ",." and len(w) > 1:   # "85" ",000" -> "85,000"; "nerdit" ".in" -> "nerdit.in"
            out[-1]["w"] += w
            out[-1]["e"] = end
        elif w:
            out.append({"w": w, "s": start, "e": end})
    return out


def _content(words: list[str]) -> list[str]:
    """Content words with numbers in one form. Whisper writes "72%", "85K", "$1 billion" for what Dev says in
    words ("seventy-two percent", "eighty-five thousand", "one billion dollars"), so both sides normalise alike."""
    raw = []
    for w in words:
        t = w.lower().replace("’", "'").replace("'", "")
        t = re.sub(r"(?<=\d),(?=\d)", "", t).strip(".,!?;:\"()")
        if t in JOINED:
            raw += JOINED[t]
        elif "-" in t and not all(part in NUMBER_WORDS for part in t.split("-") if part):
            raw += [part for part in t.split("-") if part]      # "entry-level" is "entry level"; "seventy-two" stays
        elif t:
            raw.append(t)
    tokens, i = [], 0
    while i < len(raw):
        t, after = raw[i], []
        currency = CURRENCY.get(t[:1])
        if currency:
            t = t[1:]
        if t == "%":   # Whisper sometimes writes "42 %" as two words
            t = "percent"
        elif t.endswith("%"):
            t, after = t[:-1], ["percent"]
        m = re.fullmatch(r"(\d+(?:\.\d+)?)(k|m|mn|b|bn)", t)
        if m:
            t = plain(float(m.group(1)) * MULT[m.group(2)])
        tokens.append(t)
        if currency:
            if i + 1 < len(raw) and raw[i + 1] in SCALES:   # "$1 billion" -> 1 billion dollars
                i += 1
                tokens.append(raw[i])
            after.append(currency)
        tokens += after
        i += 1
    return [t for t in words_to_digits(tokens) if t and t not in STOP]


def _close(a: str, b: str) -> bool:
    """The same word spelled a little differently: letters only, 5+ long, similar enough. Numbers must be exact."""
    return (a.isalpha() and b.isalpha() and min(len(a), len(b)) >= 5
            and difflib.SequenceMatcher(None, a, b).ratio() >= SIMILAR)


def respell(words: list[dict], line: str) -> list[dict]:
    """Heard words that the check accepts as close spellings of a script word ("NASCOMM" for Nasscom) take the
    script's spelling, so the captions drawn from them are spelled right (30 Nov: "NASCOMM says AI" on screen)."""
    script = {}
    for w in line.split():
        bare = w.strip(".,!?;:\"()")
        if bare.isalpha():
            script.setdefault(bare.lower(), bare)
    out = []
    for w in words:
        word = w["w"]
        core = word.strip(".,!?;:\"()")
        key = core.lower()
        if core.isalpha() and key not in script:
            twin = next((s for k, s in script.items() if _close(key, k)), None)
            if twin:
                word = word.replace(core, twin)
        out.append({**w, "w": word})
    return out


def match_errors(heard: list[str], line: str) -> list[str]:
    said = _content(heard)
    if not said:
        return ["no speech heard"]
    want = _content(line.split())
    missing, extra = [], []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=want, b=said, autojunk=False).get_opcodes():
        gone, added = (want[a1:a2] if op in ("delete", "replace") else []), (said[b1:b2] if op in ("insert", "replace") else [])
        for w in list(gone):
            twin = next((s for s in added if _close(w, s)), None)
            if twin:
                gone.remove(w)
                added.remove(twin)
        missing += gone
        extra += added
    errors = []
    if missing:
        errors.append(f"missing: {' '.join(missing)}")
    if extra:
        errors.append(f"extra: {' '.join(extra)}")
    return errors


def _pcm(clip: Path):
    import imageio_ffmpeg
    import numpy as np
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(clip), "-f", "f32le", "-ac", "1",
                          "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def transcribe(clip: Path, model: str = "small") -> list[dict]:
    from faster_whisper import WhisperModel
    # the installed av is too new for faster-whisper's own decoder, so ffmpeg decodes to 16 kHz float PCM
    segments, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(
        _pcm(clip), language="en", word_timestamps=True)
    return merge_tokens([(w.word, w.start, w.end) for s in segments for w in s.words])


def transcribe_run(run: Path) -> list[dict]:
    words, offset = [], 0.0
    for clip in sorted((run / "clips").glob("*.mp4")):
        for w in transcribe(clip):
            words.append({"w": w["w"], "s": round(w["s"] + offset, 3), "e": round(w["e"] + offset, 3)})
        offset += len(_pcm(clip)) / RATE
    return words


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    run = Path(argv[0])
    line = json.loads((run / "script.json").read_text(encoding="utf-8"))["line"]
    words = respell(transcribe_run(run), line)
    (run / "transcript.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    errors = match_errors([w["w"] for w in words], line)
    record_check(run, "transcript", errors, [*sorted((run / "clips").glob("*.mp4")), run / "script.json"])
    print("heard: " + " ".join(w["w"] for w in words).encode("ascii", "replace").decode())
    for e in errors or ["transcript ok"]:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
