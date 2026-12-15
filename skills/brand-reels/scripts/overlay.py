"""Draw the safe-zone guides over an exported frame, cover or thumbnail so you can look before posting.

Usage: python overlay.py <image.png> [--kind reel|cover|story|youtube]
Writes <image>_guides.png beside it: grey = covered by Instagram or cut by the grid,
teal = where text belongs. Look at every exported frame this way before calling it done.
"""
import sys
from pathlib import Path

from brandrules import DATA, say


def guides(kind: str, w: int, h: int):
    """Return (shaded boxes, outline boxes) in the image's own pixels."""
    sx, sy = w / DATA["frame"]["width"], h / DATA["frame"]["height"]
    s = lambda b: (round(b[0] * sx), round(b[1] * sy), round(b[2] * sx), round(b[3] * sy))
    if kind == "youtube":
        yt = DATA["youtube_thumb"]
        c = yt["timestamp_corner"]
        k = w / yt["width"]
        return [(round(c["x0"] * k), round(c["y0"] * k), w, h)], []
    if kind == "cover":
        g = DATA["grid_crop"]
        return [s((0, 0, 1080, g["y0"])), s((0, g["y1"], 1080, 1920))], [s((65, g["y0"], 1015, g["y1"]))]
    if kind == "story":
        st = DATA["story_safe"]
        return [s((0, 0, 1080, st["y0"])), s((0, st["y1"], 1080, 1920))], []
    t, hz, br = DATA["reel_text_safe"], DATA["hook_zone"], DATA["bottom_right_clear"]
    shaded = [s((0, 0, 1080, t["y0"])), s((0, t["y1"], 1080, 1920)), s((br["x0"], br["y0"], 1080, t["y1"]))]
    return shaded, [s((t["x0"], t["y0"], t["x1"], t["y1"])), s((t["x0"], hz["y0"], t["x1"], hz["y1"]))]


def main(argv) -> int:
    from PIL import Image, ImageDraw

    if len(argv) < 2:
        say(__doc__.strip())
        return 2
    kind = argv[argv.index("--kind") + 1] if "--kind" in argv else "reel"
    src = Path(argv[1])
    img = Image.open(src).convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    shaded, outlines = guides(kind, *img.size)
    for b in shaded:
        d.rectangle(b, fill=(80, 80, 80, 120))
    for b in outlines:
        d.rectangle(b, outline=(20, 184, 166, 255), width=max(2, img.size[0] // 270))
    out = src.with_name(src.stem + "_guides.png")
    Image.alpha_composite(img, layer).save(out)
    say(f"Wrote {out.name}: check that no word or face sits in a grey area")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
