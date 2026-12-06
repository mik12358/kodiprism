#!/usr/bin/env python3
"""Pictures of known size, sharpness and colour for the 4K probe against a real PhotoPrism (tests/live_4k.py).

    python3 tools/make_4k_photos.py <originals dir> [icc profile for the wide-gamut photo]

  big_3x2.jpg     6000x4000 camera-like photo (gradients + noise, so JPEG sizes are realistic), no profile
  wide_16x9.jpg   6000x3375: its fit_3840 is exactly 3840x2160
  grid_png_3840.png 3840x2160 one-pixel grid (alternating black/white columns, a white line every 8th row)
  grid_jpg_3840.jpg the same grid as JPEG quality 98, 4:4:4
  grid_1920.png   1920x1080 one-pixel grid
  wide_gamut.jpg  3000x2000 flat patch (180, 60, 40) with the given ICC profile (e.g. Adobe RGB) embedded
Requires: pip install pillow piexif
"""
import os
import random
import sys

import piexif
from PIL import Image

PATCH = (180, 60, 40)


def exif(date):
    return piexif.dump({"Exif": {piexif.ExifIFD.DateTimeOriginal: date.encode()}})


def photo(w, h, seed):
    rnd = random.Random(seed)
    small = Image.new("RGB", (w // 50, h // 50))
    px = small.load()
    for y in range(small.size[1]):
        for x in range(small.size[0]):
            px[x, y] = (int(255 * x / small.size[0]), int(255 * y / small.size[1]), rnd.randint(40, 200))
    img = small.resize((w, h), Image.BICUBIC)
    noise = Image.effect_noise((w, h), 24).convert("RGB")
    return Image.blend(img, noise, 0.15)


def grid(w, h):
    img = Image.new("L", (w, h), 0)
    px = img.load()
    for y in range(h):
        row_white = y % 8 == 0
        for x in range(w):
            px[x, y] = 255 if (row_white or x % 2 == 0) else 0
    return img.convert("RGB")


def main(out, icc_path=None):
    os.makedirs(out, exist_ok=True)
    photo(6000, 4000, 1).save(os.path.join(out, "big_3x2.jpg"), quality=92, exif=exif("2026:01:01 10:00:00"))
    photo(6000, 3375, 2).save(os.path.join(out, "wide_16x9.jpg"), quality=92, exif=exif("2026:01:02 10:00:00"))
    g = grid(3840, 2160)
    g.save(os.path.join(out, "grid_png_3840.png"))
    g.save(os.path.join(out, "grid_jpg_3840.jpg"), quality=98, subsampling=0, exif=exif("2026:01:03 10:00:00"))
    grid(1920, 1080).save(os.path.join(out, "grid_1920.png"))
    kw = {"quality": 95, "exif": exif("2026:01:04 10:00:00")}
    if icc_path:
        kw["icc_profile"] = open(icc_path, "rb").read()
    Image.new("RGB", (3000, 2000), PATCH).save(os.path.join(out, "wide_gamut.jpg"), **kw)
    print("written to", out, "profile:", icc_path or "none")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
