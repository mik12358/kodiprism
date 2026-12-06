"""4K probe against a REAL PhotoPrism (see .github/workflows/live4k.yml): what does each picture size really return?

    PP_URL=http://127.0.0.1:2342 PP_PASS=... PP_CONFIG=<label> python3 tests/live_4k.py report.json

For every test picture (tools/make_4k_photos.py) and every size fit_1920 / fit_2560 / fit_3840 / fit_4096 it
records HTTP status, content type, real pixel size (read by the add-on's own display.image_info), bytes, colour
profile, chroma subsampling, first and second request time, and whether display.served_size() predicted the
size correctly. For the one-pixel grids it measures how much of the grid survives (1.0 = every column intact);
for the wide-gamut patch the pixel values and profile that come back. Decode time and texture memory of fit_1920
vs fit_4096 are measured with Pillow on the runner (relative numbers only: not the N4100).
"""
import io
import json
import os
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin.image.photoprism"))
from resources.lib import api as api_mod, display  # noqa: E402

BASE = os.environ.get("PP_URL", "http://127.0.0.1:2342")
PASSWORD = os.environ.get("PP_PASS", "ci-test-password-1")
SIZES = ("fit_1920", "fit_2560", "fit_3840", "fit_4096")
NAMES = ("big_3x2.jpg", "wide_16x9.jpg", "grid_png_3840.png", "grid_jpg_3840.jpg", "grid_1920.png", "wide_gamut.jpg")
R = {"config": os.environ.get("PP_CONFIG", "?"), "pictures": {}, "problems": []}

a = api_mod.PhotoPrism(BASE, timeout=180)
login = a.login_password("admin", PASSWORD)
cfg = a.refresh_config()
R["version"] = cfg.get("version")
R["thumbLimit"] = cfg.get("thumbLimit")
R["thumbs"] = ["%s=%sx%s" % (t.get("size"), t.get("w"), t.get("h")) for t in cfg.get("thumbs") or []]
opts = a.config_options() or {}
R["options"] = {k: opts.get(k) for k in ("ThumbLibrary", "ThumbColor", "ThumbSize", "ThumbSizeUncached", "ThumbUncached",
                                          "JpegQuality", "JpegSize") if k in opts}


def find(name):
    for q in ("filename:%s" % name, "name:%s" % os.path.splitext(name)[0]):
        items = a.photos(count=5, q=q)["items"]
        for p in items:
            if (p.get("FileName") or p.get("OriginalName") or "").endswith(name):
                return p
    return None


def grid_score(img):
    """1.0 when every column alternates black/white as in the source; 0 for a grey blur."""
    g = img.convert("L")
    w, h = g.size
    px = g.load()
    rows = [y for y in range(1, h, max(1, h // 40)) if y % 8 != 0][:40]
    diff = 0.0
    n = 0
    for y in rows:
        for x in range(0, w - 1, 2):
            diff += abs(px[x, y] - px[x + 1, y])
            n += 1
    return round(diff / (255.0 * max(n, 1)), 3)


for name in NAMES:
    p = find(name)
    if not p:
        R["problems"].append("not indexed: %s" % name)
        continue
    entry = R["pictures"][name] = {"original": "%sx%s" % (p.get("Width"), p.get("Height")), "sizes": {}}
    for size in SIZES:
        url = a.thumb_url(p["Hash"], size)
        first = a.fetch_sample(url)
        second = a.fetch_sample(url)
        info = display.image_info(first["data"]) or {}
        exp_name = display.served_size(size, cfg.get("thumbLimit"))
        exp = display.expected_dims(exp_name, p.get("Width"), p.get("Height"))
        got = (info.get("width", 0), info.get("height", 0))
        row = {"status": first["status"], "type": first.get("type"), "format": info.get("format"), "got": "%dx%d" % got,
               "predicted": "%s %dx%d" % (exp_name, exp[0], exp[1]), "kb": first["bytes"] // 1024,
               "ms_first": first["ms"], "ms_second": second["ms"], "icc": info.get("icc"), "chroma": info.get("chroma"),
               "progressive": info.get("progressive")}
        row["prediction_ok"] = info.get("format") != "svg" and abs(got[0] - exp[0]) <= 2 and abs(got[1] - exp[1]) <= 2
        if info.get("format") in ("jpeg", "png") and first["data"]:
            img = Image.open(io.BytesIO(first["data"]))
            if name.startswith("grid"):
                row["grid_score"] = grid_score(img)
            if name == "wide_gamut.jpg":
                row["patch_rgb"] = img.convert("RGB").getpixel((img.size[0] // 2, img.size[1] // 2))
        entry["sizes"][size] = row
    # the original file itself, for comparison
    orig = a.fetch_sample(a.download_url(p["Hash"]), head=262144)
    oi = display.image_info(orig["data"]) or {}
    entry["original_file"] = {"format": oi.get("format"), "size": "%sx%s" % (oi.get("width"), oi.get("height")), "icc": oi.get("icc")}

# decode cost and memory on the runner (relative): fit_1920 vs fit_4096 of the big photo
p = find("big_3x2.jpg")
if p:
    dec = {}
    for size in ("fit_1920", "fit_4096"):
        data = a.fetch_sample(a.thumb_url(p["Hash"], size))["data"]
        if not data or (display.image_info(data) or {}).get("format") != "jpeg":
            continue
        t = time.time()
        for _ in range(5):
            im = Image.open(io.BytesIO(data)); im.load()
        dec[size] = {"decode_ms": round((time.time() - t) * 200, 1), "px": "%dx%d" % im.size,
                     "texture_mb": display.texture_mb(*im.size), "kb": len(data) // 1024}
    R["decode_runner"] = dec

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/live4k.json"
with open(out, "w") as fh:
    json.dump(R, fh, indent=1, sort_keys=True)
print(json.dumps(R, indent=1, sort_keys=True))
