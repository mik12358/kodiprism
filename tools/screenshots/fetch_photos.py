#!/usr/bin/env python3
"""Download a small demo library of freely usable photos (CC0 or public domain) from Wikimedia Commons.

    python3 fetch_photos.py <out dir>

Only Featured pictures whose licence is CC0 or public domain are taken, a few per theme; each theme becomes a
PhotoPrism album (seed_photoprism.py). Writes <out>/<theme>/<n>.jpg and <out>/credits.json (title, author, licence,
source page) so README/site can credit them.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "KodiPrism-screenshots/1.0 (https://github.com/mik12358/kodiprism)"}
# album title -> Wikidata item the picture must depict (structured data P180), which keeps the themes on topic
THEMES = [("Mountains", "Q8502"), ("Lakes", "Q23397"), ("Beaches", "Q40080"), ("Waterfalls", "Q34038"),
          ("Birds", "Q5113"), ("Flowers", "Q506")]
PER_THEME = 6
# best first; the last pass (no category) only accepts big pictures
CATEGORIES = ("incategory:Featured_pictures_on_Wikimedia_Commons", "incategory:Quality_images", "")
FREE = "haswbstatement:P275=Q6938433|P6216=Q19652"  # licence CC0, or copyright status public domain


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print("retry", attempt, url[:100], e)
            time.sleep(3 + 3 * attempt)
    raise SystemExit("cannot download " + url)


def free(meta):
    lic = (meta.get("LicenseShortName", {}).get("value") or "").lower()
    return lic.startswith("cc0") or "public domain" in lic or lic in ("pd", "no restrictions")


def plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def search(depicts, cat):
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6", "gsrlimit": "50",
              "gsrsearch": "haswbstatement:P180=%s %s %s filetype:bitmap" % (depicts, FREE, cat),
              "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "3840"}
    data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
    return sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))


def main(out):
    credits, seen = [], set()
    for album, query in THEMES:
        os.makedirs(os.path.join(out, album), exist_ok=True)
        taken = 0
        for cat in CATEGORIES:
            pages = search(query, cat)
            print(album, cat or "(any)", len(pages), "candidates")
            for p in pages:
                info = (p.get("imageinfo") or [{}])[0]
                meta = info.get("extmetadata") or {}
                if (taken >= PER_THEME or p["title"] in seen or info.get("mime") != "image/jpeg" or not free(meta)
                        or info.get("width", 0) < info.get("height", 1) * 1.2  # landscape pictures suit a TV
                        or (not cat and info.get("width", 0) < 3000)):
                    continue
                seen.add(p["title"])
                taken += 1
                name = "%02d.jpg" % taken
                with open(os.path.join(out, album, name), "wb") as fh:
                    fh.write(get(info.get("thumburl") or info["url"]))
                credits.append({"album": album, "file": "%s/%s" % (album, name),
                                "title": p["title"].replace("File:", ""),
                                "author": plain(meta.get("Artist", {}).get("value")),
                                "licence": meta.get("LicenseShortName", {}).get("value"),
                                "source": info.get("descriptionurl")})
                print(album, name, credits[-1]["licence"], credits[-1]["title"])
                time.sleep(0.5)
        if taken < 3:
            print("warning: only %d free pictures for %s" % (taken, album))
    with open(os.path.join(out, "credits.json"), "w") as fh:
        json.dump(credits, fh, indent=1, ensure_ascii=False)
    print(len(credits), "pictures")


if __name__ == "__main__":
    main(sys.argv[1])
