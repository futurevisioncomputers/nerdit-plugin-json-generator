"""The owner's voice and screen-language rule for every new explainer Reel and lesson clip.

    Reel (9:16; owner, 2026-12-26): clear English in an Indian accent, Google Cloud Text-to-Speech Chirp 3 HD
           en-IN-Chirp3-HD-Achird (Shaurya Creation: en-IN-Chirp3-HD-Aoede). The voice reads `say` when the
           spec has one, else the English narration.
    Lesson clip (16:9; owner, 2026-12-21): Hinglish, hi-IN-Chirp3-HD-Achird, reading a `say` line written fully in
           Devanagari, English words spelled the way Indians say them (पाइथन, डेटा, वी-लुकअप), commas for pauses.
           Latin letters make the hi-IN voice switch accent mid-sentence.
    Both:  normal speed, never Google Flow / Veo speech, edge-tts only as a fallback that is reported as one.
    Screen: everything visible (hook, titles, captions, end card) is English only. No Hindi script and
           no Roman Hinglish on screen ("Save this for later", not "Save karo").

Stdlib only, so the checks run without the renderer's browser and audio packages.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator

LESSON_VOICE = "hi-IN-Chirp3-HD-Achird"
REEL_VOICE = "en-IN-Chirp3-HD-Achird"
SHAURYA_REEL_VOICE = "en-IN-Chirp3-HD-Aoede"
LESSON_EDGE_FALLBACK = "hi-IN-MadhurNeural"
REEL_EDGE_FALLBACK = "en-IN-PrabhatNeural"
GOOGLE_RATE = 1.0
TTS_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"

LATIN = re.compile(r"[A-Za-z]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
# Roman Hinglish that must never be on screen. Only words that are not also everyday English words.
HINGLISH = frozenset("""
karo karein kijiye kariye dekho dekhiye seekho seekhein sikho banao banaiye samjho samjhiye padho
likho bolo batao bataiye chalo suno jaano jano lagao bhejo
kya kyun kyon kaise kaisa kaisi kab kahan kaun kaunsa kaunsi kis kitna kitne kitni kam
hai hain hoga hogi honge tha thi nahi nahin mein aur bhi toh sirf abhi bahut
yeh ye woh wo isko usko inko unko iska uska apna apni apne aapka aapki aapke tumhara humara hamara
wala wali wale liye chahiye accha acha achha sahi galat pehle pehla pehli baar jaldi zaroor zarur
sawaal sawal jawab matlab yaar bhai dost dekh seekh kaam ghar pucho poocho poochha dhundo chhodo
pehno pehnein lagao lagaye lagayein lagenge banaun bante badla kharidne yaad galti aayega gayi
seedha pehchana pehchano hamesha kuch
""".split())

# Spec keys whose text is spoken, not shown, or not text at all.
NOT_SCREEN = {"say", "musicPath", "logo", "logoPath", "image", "photo", "src", "audioMode", "voice", "id", "kind",
              "aspect", "palette", "theme", "font", "color", "colour", "background"}


def is_hindi_voice(voice: str) -> bool:
    return voice.split("google:", 1)[-1].startswith("hi-IN")


def is_chirp(voice: str) -> bool:
    return "Chirp3-HD" in voice


def is_reel(aspect: str) -> bool:
    """A 9:16 clip is a Reel or a Short (English voice); a 16:9 clip is a lesson clip (Hinglish voice)."""
    return aspect == "9:16"


def default_voice(aspect: str) -> str:
    return REEL_VOICE if is_reel(aspect) else LESSON_VOICE


def edge_fallback(voice: str) -> str:
    return LESSON_EDGE_FALLBACK if is_hindi_voice(voice) else REEL_EDGE_FALLBACK


def hinglish_words(text: str) -> list[str]:
    return sorted({w for w in re.findall(r"[A-Za-z]+", text or "") if w.lower() in HINGLISH}, key=str.lower)


def screen_problems(where: str, text: str) -> list[str]:
    """Visible text: English only."""
    out = []
    if DEVANAGARI.search(text or ""):
        out.append(f"{where}: visible text must be English, not Hindi script: {text.strip()[:50]!r}")
    found = hinglish_words(text)
    if found:
        out.append(f"{where}: visible text must be English, not Hinglish ({', '.join(found)}): {text.strip()[:50]!r}")
    return out


def say_problems(where: str, say: str) -> list[str]:
    """Spoken line of a lesson clip: Hinglish in Devanagari only."""
    say = (say or "").strip()
    if not say:
        return [f"{where}: no spoken line (`say`); write the Hinglish voice line fully in Devanagari "
                "(English words as Indians say them: पाइथन, डेटा, कमेंट करो)"]
    if LATIN.search(say):
        bad = sorted(set(re.findall(r"[A-Za-z][A-Za-z0-9'-]*", say)))
        return [f"{where}: the spoken line must be all Devanagari; respell {', '.join(bad[:10])} (e.g. एक्सेल, ए-पी-आई)"]
    if not DEVANAGARI.search(say):
        return [f"{where}: the spoken line has no Hindi words; write the voice line in Devanagari Hinglish"]
    return []


def reel_say_problems(where: str, say: str) -> list[str]:
    """Spoken line of a Reel: plain English, for the Indian-accent English voice."""
    say = (say or "").strip()
    found = hinglish_words(say)
    if DEVANAGARI.search(say) or found:
        what = f"Hinglish ({', '.join(found)})" if found else "Hindi script"
        return [f"{where}: a Reel is spoken in English (Hinglish is for lessons only), not {what}: {say[:50]!r}"]
    return []


def _screen_strings(node, path: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(node, dict):
        for k, v in node.items():
            if k in NOT_SCREEN or str(k).lower().endswith(("path", "file", "url", "uri")):
                continue
            yield from _screen_strings(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _screen_strings(v, f"{path}[{i}]")
    elif isinstance(node, str) and node.strip():
        yield path, node


def check_spec(spec: dict, voice: str, reel: bool) -> list[str]:
    """Every problem with a new explainer spec under the rule. A Reel needs the English Chirp voice, and any `say`
    in English. A lesson clip needs a Hindi voice and a Devanagari `say` for the whole clip (no scenes) or for
    every scene. All other text is on screen, so it is English in both."""
    errors = []
    for where, text in _screen_strings(spec):
        errors += screen_problems(where, text)
    if str(spec.get("audioMode") or "voice").lower() == "music":
        return errors
    if reel and not (is_chirp(voice) and voice.split("google:", 1)[-1].startswith("en-IN")):
        errors.append(f"voice {voice!r}: new Reels (9:16) use the Indian-accent English voice, Google Chirp 3 HD "
                      f"{REEL_VOICE} (Shaurya Creation: {SHAURYA_REEL_VOICE}); pass --legacy-voice only to remake an "
                      "old clip")
        return errors
    if not reel and not is_hindi_voice(voice):
        errors.append(f"voice {voice!r}: new lesson clips (16:9) use the Hinglish voice, Google Chirp 3 HD "
                      f"{LESSON_VOICE}; pass --legacy-voice only to remake an old clip")
        return errors
    problems = reel_say_problems if reel else say_problems
    scenes = spec.get("scenes") or []
    if scenes:
        for i, sc in enumerate(scenes, 1):
            errors += problems(f"scenes[{i}]", sc.get("say", "") if isinstance(sc, dict) else "")
    else:
        errors += problems("say", spec.get("say", ""))
    return errors


def google_credentials() -> Iterator[tuple[str, tuple]]:
    """Ways to call Cloud Text-to-Speech, in order: an API key, then the owner's gcloud sign-in.
    Yields (name, ("key", key)) or (name, ("token", token, quota_project)). Never stores anything."""
    key = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
    if key:
        yield "GOOGLE_TTS_API_KEY", ("key", key)
    gcloud = shutil.which("gcloud") or shutil.which("gcloud.cmd")
    if not gcloud:
        return
    for args in (["auth", "application-default", "print-access-token"], ["auth", "print-access-token"]):
        try:
            tok = subprocess.run([gcloud, *args], capture_output=True, text=True, timeout=60).stdout.strip()
        except Exception:
            tok = ""
        if tok:
            try:
                proj = subprocess.run([gcloud, "config", "get-value", "project"], capture_output=True, text=True,
                                      timeout=60).stdout.strip() or None
            except Exception:
                proj = None
            yield "gcloud " + " ".join(args[:-1]), ("token", tok, proj)


def google_request(auth: tuple, voice: str, text: str, rate: float = GOOGLE_RATE, encoding: str = "MP3"):
    """(url, headers, body bytes) for one synthesize call."""
    url, headers = TTS_URL, {"Content-Type": "application/json; charset=utf-8"}
    if auth[0] == "key":
        url += "?key=" + auth[1]
    else:
        headers["Authorization"] = "Bearer " + auth[1]
        if len(auth) > 2 and auth[2]:
            headers["x-goog-user-project"] = auth[2]
    lang = "-".join(voice.split("-")[:2])
    audio = {"audioEncoding": encoding}
    if abs(rate - 1.0) > 0.001:
        audio["speakingRate"] = rate
    body = {"input": {"text": text}, "voice": {"languageCode": lang, "name": voice}, "audioConfig": audio}
    return url, headers, json.dumps(body).encode("utf-8")
