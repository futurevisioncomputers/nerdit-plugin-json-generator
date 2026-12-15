from PIL import Image

import overlay


def test_writes_guides_for_every_kind(tmp_path):
    for kind, size in (("reel", (540, 960)), ("cover", (1080, 1920)), ("story", (1080, 1920)), ("youtube", (1280, 720))):
        src = tmp_path / f"{kind}.png"
        Image.new("RGB", size, "white").save(src)
        assert overlay.main(["x", str(src), "--kind", kind]) == 0
        out = Image.open(tmp_path / f"{kind}_guides.png")
        assert out.size == size
        assert out.getpixel((size[0] // 2, 2))[:3] != (255, 255, 255) or kind == "youtube"


def test_reel_guides_scale_with_image():
    shaded, outlines = overlay.guides("reel", 540, 960)
    assert shaded[0] == (0, 0, 540, 135)
    assert outlines[0] == (32, 135, 508, 625)


def test_youtube_corner_shaded():
    shaded, _ = overlay.guides("youtube", 1280, 720)
    assert shaded == [(1080, 620, 1280, 720)]
