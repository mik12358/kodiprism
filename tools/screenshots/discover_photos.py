#!/usr/bin/env python3
"""Find candidate photos for the screenshot library: CC0 photos uploaded from Unsplash to Wikimedia Commons.

    python3 discover_photos.py <out dir>

Writes one contact sheet per keyword (<kw>.jpg, numbered tiles) and candidates.json (keyword -> [titles]), so a
person can pick the pictures that go into photos.json. Needs Pillow.
"""
import io
import json
import os
import sys
import urllib.parse

from PIL import Image, ImageDraw

from fetch_photos import API, free, get

KEYWORDS = ("mountain", "lake", "beach", "forest", "waterfall", "sunset", "city", "desert", "snow", "flowers",
            "coast", "road")


def main(out):
    os.makedirs(out, exist_ok=True)
    result = {}
    for kw in KEYWORDS:
        params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6", "gsrlimit": "40",
                  "gsrsearch": 'intitle:Unsplash "%s" haswbstatement:P275=Q6938433 filetype:bitmap' % kw,
                  "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "320"}
        pages = sorted((json.loads(get(API + "?" + urllib.parse.urlencode(params))).get("query") or {})
                       .get("pages", {}).values(), key=lambda p: p.get("index", 0))
        titles, tiles = [], []
        for p in pages:
            info = (p.get("imageinfo") or [{}])[0]
            if (info.get("mime") != "image/jpeg" or not free(info.get("extmetadata") or {})
                    or info.get("width", 0) < info.get("height", 1) * 1.2 or info.get("width", 0) < 2500):
                continue
            titles.append(p["title"])
            tiles.append(Image.open(io.BytesIO(get(info["thumburl"]))).convert("RGB").resize((320, 200)))
            if len(titles) == 20:
                break
        result[kw] = titles
        sheet = Image.new("RGB", (320 * 5, 200 * 4), "black")
        d = ImageDraw.Draw(sheet)
        for i, t in enumerate(tiles):
            x, y = (i % 5) * 320, (i // 5) * 200
            sheet.paste(t, (x, y))
            d.rectangle((x, y, x + 34, y + 24), fill="black")
            d.text((x + 6, y + 5), str(i), fill="yellow")
        sheet.save(os.path.join(out, "cand-%s.jpg" % kw), quality=80)
        print(kw, len(titles))
    json.dump(result, open(os.path.join(out, "candidates.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
