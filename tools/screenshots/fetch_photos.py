#!/usr/bin/env python3
"""Download the demo library for the screenshots: the CC0 photos listed in photos.json, from Wikimedia Commons.

    python3 fetch_photos.py <out dir>

photos.json maps album title -> [{file: Commons file title, title: the photo's title in PhotoPrism}] (picked from discover_photos.py's contact sheets: CC0 photos
uploaded from Unsplash, landscapes, no recognisable people). The licence is checked again on every run; a file
that is not CC0 or public domain any more is skipped. Writes <out>/<album>/<n>.jpg (3840 px wide) and
<out>/credits.json (title, author, licence, source page) so README/site can credit them.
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
HERE = os.path.dirname(os.path.abspath(__file__))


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


def info(titles):
    params = {"action": "query", "format": "json", "titles": "|".join(titles), "prop": "imageinfo",
              "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "3840"}
    pages = json.loads(get(API + "?" + urllib.parse.urlencode(params)))["query"]["pages"].values()
    return {p["title"]: (p.get("imageinfo") or [{}])[0] for p in pages}


def main(out):
    credits = []
    for album, items in json.load(open(os.path.join(HERE, "photos.json"))).items():
        os.makedirs(os.path.join(out, album), exist_ok=True)
        found = info([i["file"] for i in items])
        for n, item in enumerate(items, 1):
            title = item["file"]
            ii = found.get(title) or {}
            meta = ii.get("extmetadata") or {}
            if not ii.get("url") or not free(meta):
                print("skipped (missing or not free):", title)
                continue
            name = "%02d.jpg" % n
            with open(os.path.join(out, album, name), "wb") as fh:
                fh.write(get(ii.get("thumburl") or ii["url"]))
            credits.append({"album": album, "file": "%s/%s" % (album, name), "name": item["title"],
                            "title": title.replace("File:", ""),
                            "author": plain(meta.get("Artist", {}).get("value")),
                            "licence": meta.get("LicenseShortName", {}).get("value"),
                            "source": ii.get("descriptionurl")})
            print(album, name, credits[-1]["licence"], credits[-1]["title"])
            time.sleep(0.3)
    with open(os.path.join(out, "credits.json"), "w") as fh:
        json.dump(credits, fh, indent=1, ensure_ascii=False)
    print(len(credits), "pictures")


if __name__ == "__main__":
    main(sys.argv[1])
