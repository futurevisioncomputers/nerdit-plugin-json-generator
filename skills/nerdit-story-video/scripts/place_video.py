"""Put one empty video slot per clip into the course JSON, for the admin to fill.

    python place_video.py --images-dir <images> --course <course.json> [--out <file>] [--media-plan <media-plan.json>]

Reads <images>/video/clips.json (written by build_video.py) and writes <course>.with-video.json
unless --out is given. Each slot is
    <div class="nerdit-video" data-nerdit-video="<key>" data-title="<title>" data-start="<s>" data-end="<e>"></div>
data-start/data-end are the clip's whole seconds inside story.mp4, so the admin can paste ONE link
(story.mp4 uploaded once) and every slot plays its own part. A slot placed before times existed gets
them on the next run. A topic clip (<lessonId>-t<N>-video) goes at the end of the lesson's section N, so the learner reads
the section, then watches it explained; the intro clip goes before the first lesson's first section
and the recap clip before the last lesson's cheat sheet (📌 section). A clip with no place to go
lands before the cheat sheet, else at the end of the lesson wrapper. On the
admin's Import JSON + Images page each slot gets a box for its YouTube link; an empty slot stays
hidden from learners. Running it again never adds a second slot for the same clip.

With --media-plan (the course media-plan.json) a clip gets a slot only where the plan gives its
place a video: the intro clip only when its lesson's opening is planned video, the recap clip only
when its lesson's closing is (it then goes inside the closing, under its heading), a topic clip only
on a section planned video. Every clip skipped this way is reported as "skipped <key>: media plan".
"""
import argparse, html, json, math, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-chapter-generator" / "scripts"))
import plan_media  # noqa: E402  (the course media plan: one medium per place)
import media  # noqa: E402  (the places of a lesson: opening, numbered sections, closing)

PLAN_PLACE = {"intro": "opening", "recap": "closing"}   # clip place -> media plan place

CHEATSHEET = re.compile(r'<(?:section|div)[^>]*class="[^"]*nerdit-cheatsheet|<h2[^>]*>\s*📌')
TOPIC_HEADING = re.compile(r"<h2[^>]*>\s*(\d+)\s*[—–-]")


def clip_times(clip: dict) -> str:
    """ data-start/data-end in whole seconds (start rounded down, end up), or "" when the clip has none."""
    if clip.get("start") is None or clip.get("end") is None:
        return ""
    return f' data-start="{math.floor(clip["start"])}" data-end="{math.ceil(clip["end"])}"'


def slot_html(key: str, title: str, times: str = "") -> str:
    return f'<div class="nerdit-video" data-nerdit-video="{key}" data-title="{html.escape(title, quote=True)}"{times}></div>'


def add_times(content: str, clip: dict) -> str:
    """Give an existing slot of this clip its times when it has none yet."""
    times = clip_times(clip)
    if not times:
        return content
    opening = re.compile(r'(<div class="nerdit-video" data-nerdit-video="' + re.escape(clip["key"]) + r'"(?: data-title="[^"]*")?)>')
    return opening.sub(lambda m: m.group(1) + times + ">", content, count=1)


def topic_end(content: str, topic: int) -> int | None:
    """Index of the </section> that closes the lesson's numbered section, or None."""
    for m in TOPIC_HEADING.finditer(content):
        if int(m.group(1)) == topic:
            end = content.find("</section>", m.end())
            return end if end != -1 else None
    return None


def first_section(content: str) -> int | None:
    m = TOPIC_HEADING.search(content)
    if not m:
        return None
    at = content.rfind("<section", 0, m.start())
    return at if at != -1 else m.start()


def place_clip(content: str, block: str, clip: dict) -> str:
    where = clip.get("place")
    at = None
    if where == "topic":
        at = topic_end(content, clip.get("topic"))
    elif where == "intro":
        at = first_section(content)
    if at is None:
        return place(content, block)
    return content[:at] + block + "\n" + content[at:]


def place(content: str, block: str) -> str:
    m = CHEATSHEET.search(content)
    if m:
        at = m.start()
        if m.group(0).startswith("<h2"):   # a heading: go back to the section that holds it
            section = content.rfind("<section", 0, at)
            at = section if section != -1 else at
        return content[:at] + block + "\n" + content[at:]
    end = content.rstrip()
    if end.endswith("</div>"):
        at = end.rfind("</div>")
        return end[:at] + block + "\n" + end[at:]
    return content + "\n" + block


def planned_video(media_plan: dict, clip: dict) -> bool:
    """Does the media plan give this clip's place a video?"""
    place = PLAN_PLACE.get(clip.get("place"), clip.get("topic"))
    return plan_media.planned(media_plan, clip["lessonId"]).get(place, "none") == "video"


def place_in_closing(content: str, block: str) -> str:
    """A recap the media plan gives the closing goes inside it, right under the closing heading, so the
    final media check finds it in the closing and not in the last section."""
    closing = media.places(content)[-1]
    if closing.start >= len(content.rstrip()):
        return place(content, block)
    end = content.find("</h2>", closing.start)
    at = end + len("</h2>") if end != -1 else closing.start
    return content[:at] + "\n" + block + content[at:]


def add_slots(course: dict, clips: list[dict], media_plan: dict | None = None) -> tuple[dict, list[str]]:
    """(course, notes): each added clip's key, and with a media plan "skipped <key>: media plan"
    for each clip whose place the plan does not give a video."""
    lessons = {l["id"]: l for l in course.get("lessons", [])}
    added = []
    for c in clips:
        lesson = lessons.get(c["lessonId"])
        if lesson is None:
            raise SystemExit(f"clip {c['key']}: lesson {c['lessonId']} is not in the course JSON")
        if media_plan is not None and not planned_video(media_plan, c):
            added.append(f"skipped {c['key']}: media plan")
            continue
        if f'data-nerdit-video="{c["key"]}"' in lesson.get("content", ""):
            lesson["content"] = add_times(lesson["content"], c)
            continue
        block = slot_html(c["key"], c["title"], clip_times(c))
        if media_plan is not None and c.get("place") == "recap":
            lesson["content"] = place_in_closing(lesson.get("content", ""), block)
        else:
            lesson["content"] = place_clip(lesson.get("content", ""), block, c)
        added.append(c["key"])
    return course, added


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images-dir", required=True, type=Path)
    ap.add_argument("--course", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--media-plan", type=Path, help="the course media-plan.json: slots only for planned video places")
    a = ap.parse_args(argv)
    clips = json.loads((a.images_dir / "video" / "clips.json").read_text(encoding="utf-8"))
    course = json.loads(a.course.read_text(encoding="utf-8-sig"))
    course, notes = add_slots(course, clips, plan_media.load_plan(a.media_plan) if a.media_plan else None)
    added = [n for n in notes if not n.startswith("skipped ")]
    out = a.out or a.course.with_name(a.course.stem + ".with-video.json")
    out.write_text(json.dumps(course, ensure_ascii=False, indent=2), encoding="utf-8")
    for n in notes:
        if n.startswith("skipped "):
            print(n)
    print(f"{len(added)} video slot(s) added: {', '.join(added) or 'none (already placed)'}\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
