"""Sharpness test picture (1.5.0): exact pixels, what a 1080p interface does to it, the Troubleshooting action."""
import io, os

import pytest

from support import LOG, PROFILE, disp, check, run, fresh
from resources.lib import pattern

Image = pytest.importorskip("PIL.Image")


@pytest.fixture(scope="module")
def picture():
    return Image.open(io.BytesIO(pattern.build()))


def zone(img, n):
    x, y, w, h, kind, p = pattern.ZONES[n]
    return img.crop((x, y, x + w, y + h)), kind, p


def test_png_is_valid_and_exact(picture):
    check(picture.size == (3840, 2160) and picture.mode == "L", "3840x2160 8-bit grey PNG")
    data = pattern.build()
    check(disp.image_info(data)["width"] == 3840 and len(data) < 200 * 1024, "small file, readable by the header reader")
    px = picture.load()
    edges = [px[0, y] for y in range(0, 2160, 7)] + [px[3839, y] for y in range(0, 2160, 7)] + \
            [px[x, 0] for x in range(0, 3840, 7)] + [px[x, 2159] for x in range(0, 3840, 7)]
    check(set(edges) == {255} and px[1, 1] == 0 and px[3838, 2158] == 0, "white frame on the outermost pixels only")
    for n in range(6):
        z, kind, p = zone(picture, n)
        zp = z.load()
        if kind == "v":
            ok = all(zp[x, 5] == (255 if (x // p) % 2 == 0 else 0) for x in range(200))
        elif kind == "h":
            ok = all(zp[5, y] == (255 if (y // p) % 2 == 0 else 0) for y in range(200))
        else:
            ok = all(zp[x, y] == (255 if ((x // p) + (y // p)) % 2 == 0 else 0) for x in range(60) for y in range(60))
        check(ok, "zone %d: %s lines of %d px exactly" % (n, kind, p))


def contrast(img):
    """Standard deviation of grey levels: ~127 for black/white lines, ~0 for flat grey."""
    hist = img.histogram()
    n = sum(hist)
    mean = sum(i * c for i, c in enumerate(hist)) / n
    return (sum(c * (i - mean) ** 2 for i, c in enumerate(hist)) / n) ** 0.5


def test_what_each_interface_shows(picture):
    """1:1 on a 4K interface every zone has full contrast; halved (Kodi drawing a 3840 picture on a 1920x1080 interface,
    2x2 averaging as the GPU's linear filter does at exactly half size) the 1 PX row turns flat grey, 2 PX stays."""
    full = [contrast(zone(picture, n)[0]) for n in range(6)]
    check(all(c > 120 for c in full), "4K: all six zones have contrast %s" % [round(c) for c in full])
    half = picture.reduce(2)
    halved = []
    for n in range(6):
        x, y, w, h, kind, p = pattern.ZONES[n]
        halved.append(contrast(half.crop((x // 2 + 2, y // 2 + 2, (x + w) // 2 - 2, (y + h) // 2 - 2))))
    check(all(c < 2 for c in halved[:3]) and all(c > 120 for c in halved[3:]),
          "1080p: 1 PX zones flat grey, 2 PX zones still lines %s" % [round(c) for c in halved])


def test_show_pattern_action():
    fresh(); run("?action=show_pattern")
    path = os.path.join(PROFILE, pattern.file_name())
    check(os.path.exists(path) and LOG["builtin"] == ["ShowPicture(%s)" % path], "picture written, Kodi asked to show it")
    title, text = LOG["text"][-1]
    check("sharpness test picture" in title and "3840x2160" in text and "Set GUI resolution limit" in text,
          "instructions shown first")
    mtime = os.path.getmtime(path)
    old = os.path.join(PROFILE, "sharpness_3840x2160_v0.png"); open(old, "wb").write(b"x")
    os.utime(path, (mtime - 100, mtime - 100))
    run("?action=show_pattern")
    check(os.path.getmtime(path) == mtime - 100, "existing picture reused, not rebuilt")
    os.remove(path); run("?action=show_pattern")
    check(not os.path.exists(old) and os.path.exists(path), "a rebuilt picture removes those of older versions")
    os.remove(path)


def test_show_pattern_italian_and_failure(monkeypatch):
    from support import LANG
    LANG["code"] = "it_it"; fresh(); run("?action=show_pattern")
    check("Indietro" in LOG["text"][-1][1], "Italian instructions")

    def boom():
        raise OSError("disk full")
    monkeypatch.setattr(pattern, "build", boom)
    path = os.path.join(PROFILE, pattern.file_name())
    if os.path.exists(path):
        os.remove(path)
    run("?action=show_pattern")
    check(LOG["builtin"] == [] and LOG["notes"] and "immagine di prova" in LOG["notes"][-1].lower(),
          "picture cannot be written -> message, nothing shown")
