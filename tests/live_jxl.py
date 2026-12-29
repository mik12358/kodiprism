"""How do JPEG XL files (10-bit sRGB and others) come out of a REAL PhotoPrism? (.github/workflows/live-jxl.yml)

    python3 tests/live_jxl.py make <originals dir>      # needs cjxl, numpy, opencv
    PP_URL=... PP_PASS=... python3 tests/live_jxl.py check

Each picture: six flat colour patches on top, a horizontal grey ramp below (10-bit steps), 3840x2160.
"""
import io
import os
import subprocess
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin.image.photoprism"))
PATCHES = [(180, 60, 40), (40, 160, 70), (50, 80, 200), (128, 128, 128), (240, 200, 60), (20, 20, 20)]
W, H = 3840, 2160


def make(out):
    import cv2
    os.makedirs(out, exist_ok=True)
    img = np.zeros((H, W, 3), np.uint16)
    for i, p in enumerate(PATCHES):
        img[:H // 2, i * W // 6:(i + 1) * W // 6] = [round(v / 255 * 1023) for v in p]
    img[H // 2:] = np.linspace(0, 1023, W).round().astype(np.uint16)[None, :, None]
    v16 = (img.astype(np.uint32) * 65535 // 1023).astype(np.uint16)
    cv2.imwrite("/tmp/src16.png", v16[:, :, ::-1])
    Image.fromarray((img * 255.0 / 1023).round().astype(np.uint8)).save("/tmp/src8.jpg", quality=95, subsampling=0)
    for name, args in (("srgb10_lossy", ["/tmp/src16.png", "-d", "1", "--override_bitdepth=10",
                                         "-x", "color_space=RGB_D65_SRG_Rel_SRG"]),
                       ("srgb10_lossless", ["/tmp/src16.png", "-d", "0", "--override_bitdepth=10",
                                            "-x", "color_space=RGB_D65_SRG_Rel_SRG"]),
                       ("p3_10", ["/tmp/src16.png", "-d", "1", "--override_bitdepth=10",
                                  "-x", "color_space=RGB_D65_DCI_Rel_SRG"]),
                       ("from_jpeg", ["/tmp/src8.jpg", "--lossless_jpeg=1"])):
        dst = os.path.join(out, name + ".jxl")
        subprocess.run(["cjxl", args[0], dst] + args[1:], check=True, capture_output=True)
        print(subprocess.run(["jxlinfo", dst], capture_output=True, text=True).stdout.strip().replace("\n", " / "))


def report(name, size, data, ctype):
    im = Image.open(io.BytesIO(data))
    a = np.asarray(im.convert("RGB")).astype(int)
    h, w = a.shape[:2]
    got = [tuple(int(x) for x in np.median(a[h // 8:h * 3 // 8, i * w // 6 + w // 24:(i + 1) * w // 6 - w // 24],
                                           axis=(0, 1))) for i in range(6)]
    err = max(abs(g - p) for gg, pp in zip(got, PATCHES) for g, p in zip(gg, pp))
    ramp = a[h * 3 // 4, :, 1]
    print("==", name, size, "%dx%d" % im.size, im.format, ctype, "%d KB" % (len(data) // 1024),
          "icc=%s" % ("%d bytes" % len(im.info["icc_profile"]) if im.info.get("icc_profile") else "none"),
          "| max patch error", err, "|", got, "| grey levels in ramp", len(set(ramp.tolist())),
          "ramp ends", int(ramp[0]), int(ramp[-1]), flush=True)
    if im.info.get("icc_profile"):
        from PIL import ImageCms
        print("     profile:", ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(im.info["icc_profile"]))).strip())


def check():
    import requests
    from resources.lib import api as api_mod
    a = api_mod.PhotoPrism(os.environ["PP_URL"], timeout=120)
    a.login_password("admin", os.environ["PP_PASS"])
    for p in a.photos(count=50)["items"]:
        name = p.get("FileName") or p.get("Name") or p.get("Title")
        print("##", name, "type", p.get("Type"), "%sx%s" % (p.get("Width"), p.get("Height")),
              [(f.get("Name"), f.get("FileType"), f.get("Primary"), f.get("ColorProfile")) for f in p.get("Files", [])])
        for size, url in [(s, a.thumb_url(p["Hash"], s)) for s in ("fit_1920", "fit_3840", "fit_4096")] + [
                ("original", a.download_url(p["Hash"]))]:
            r = requests.get(url, headers=a._headers(), timeout=120)
            try:
                report(name, size, r.content, r.headers.get("content-type"))
            except Exception as e:  # noqa: BLE001
                print("==", name, size, r.status_code, r.headers.get("content-type"), len(r.content), repr(e)[:150])


if __name__ == "__main__":
    make(sys.argv[2]) if sys.argv[1] == "make" else check()
