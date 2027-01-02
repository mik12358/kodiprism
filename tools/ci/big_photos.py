#!/usr/bin/env python3
"""Pictures as big as a camera's, two JPEG and two JPEG XL, the newest of the library (needs cjxl, pillow, piexif)."""
import os
import subprocess
import sys

import piexif
from PIL import Image

out = sys.argv[1]
for i in range(24):
    ex = piexif.dump({"Exif": {piexif.ExifIFD.DateTimeOriginal: b"2025:01:%02d 10:00:00" % (i + 1)}, "0th": {}})
    noise = Image.effect_noise((1500, 1000), 60).resize((6000, 4000))
    path = os.path.join(out, "big_%d.jpg" % i)
    Image.merge("RGB", [noise.point(lambda v, k=k: min(255, v * k // 128)) for k in (150, 90, 200)]).save(path, quality=92, exif=ex)
    if i == 23:
        subprocess.run(["cjxl", "-e", "3", "-d", "1", "--lossless_jpeg=0", path, path[:-3] + "jxl"], check=True, capture_output=True)
        os.remove(path)
