#!/usr/bin/env python3
"""Render the "Support KodiPrism" picture (resources/media/support.png, 1920x1080): QR code + link.

Requires: pip install segno pillow   and the DejaVu Sans fonts (Debian/Ubuntu: fonts-dejavu-core).
Shown in Kodi by Settings > Troubleshooting > Support KodiPrism; a TV cannot open links, a phone can scan the code.
"""
import io
import os

import segno
from PIL import Image, ImageDraw, ImageFont

URL = "https://buymeacoffee.com/mich12358"
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "plugin.image.photoprism", "resources", "media", "support.png")
FONTS = "/usr/share/fonts/truetype/dejavu/"
BG, FG, ACCENT, MUTED = (20, 22, 27), (245, 245, 245), (255, 221, 0), (170, 175, 185)


def font(size, bold=False):
    return ImageFont.truetype(FONTS + ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)


def render():
    img = Image.new("RGB", (1920, 1080), BG)
    buf = io.BytesIO()
    segno.make(URL, error="m").save(buf, kind="png", scale=1, border=4)
    qr = Image.open(buf).convert("RGB")
    scale = 680 // qr.size[0]
    qr = qr.resize((qr.size[0] * scale, qr.size[1] * scale), Image.NEAREST)
    img.paste(qr, (180, (1080 - qr.size[1]) // 2))
    d = ImageDraw.Draw(img)
    x = 180 + qr.size[0] + 120
    d.text((x, 300), "Enjoying KodiPrism?", font=font(64, True), fill=FG)
    d.text((x, 400), "Buy me a coffee", font=font(84, True), fill=ACCENT)
    d.text((x, 540), URL.replace("https://", ""), font=font(46), fill=FG)
    d.text((x, 640), "Scan the code with your phone.", font=font(40), fill=MUTED)
    d.text((x, 700), "Thank you for supporting the project!", font=font(40), fill=MUTED)
    return img


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    render().save(OUT, optimize=True)
    print("written", os.path.relpath(OUT, ROOT))
