#!/usr/bin/env python3
"""Render the website/social images from assets/fanart.svg with the KodiPrism title.

    python3 tools/render_site.py

Writes site/og.png (1200x630, Open Graph / Twitter card), site/icon.png (favicon, from the add-on icon) and
assets/social-preview.png (1280x640, to upload in GitHub > Settings > Social preview).
Requires: pip install cairosvg pillow
"""
import io
import os
import re
import shutil

import cairosvg
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def banner(width, height):
    svg = open(os.path.join(ROOT, "assets", "fanart.svg"), encoding="utf-8").read()
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = svg.replace(">PhotoPrism</text>", ">KodiPrism</text>")
    svg = svg.replace(">Your photos &amp; videos on Kodi</text>", ">PhotoPrism photos &amp; 4K slideshows on Kodi</text>")
    png = cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=1920, output_height=1080)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    # crop to the target aspect ratio around the left (text) side, then scale
    target = width / float(height)
    w = int(1080 * target)
    return img.crop((0, 0, w, 1080)).resize((width, height), Image.LANCZOS) if w <= 1920 else img.resize((width, height))


if __name__ == "__main__":
    banner(1200, 630).save(os.path.join(ROOT, "site", "og.png"))
    banner(1280, 640).save(os.path.join(ROOT, "assets", "social-preview.png"))
    shutil.copy(os.path.join(ROOT, "plugin.image.photoprism", "resources", "icon.png"), os.path.join(ROOT, "site", "icon.png"))
    print("site/og.png, site/icon.png, assets/social-preview.png written")
