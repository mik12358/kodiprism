"""Suspected bugs checked on a REAL PhotoPrism (.github/workflows/live-bugs.yml).

    python3 tests/live_bugs.py make <originals>          # needs pillow piexif cjxl exiftool ffmpeg
    PP_URL=.. PP_PASS=.. python3 tests/live_bugs.py check <state file>      # first run
    PP_URL=.. PP_PASS=.. python3 tests/live_bugs.py restarted <state file>  # after `docker restart`
"""
import json
import os
import subprocess
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin.image.photoprism"))
from resources.lib import api as api_mod, display  # noqa: E402


def make(out):
    import piexif
    from PIL import Image
    os.makedirs(out, exist_ok=True)

    def jpg(name, date, size=(1600, 1000), offset=None, orient=None, colour=(90, 120, 160)):
        ex = {"Exif": {piexif.ExifIFD.DateTimeOriginal: date.encode()}, "0th": {}}
        if offset:
            ex["Exif"][36881] = offset.encode()
        if orient:
            ex["0th"][piexif.ImageIFD.Orientation] = orient
        p = os.path.join(out, name)
        Image.new("RGB", size, colour).save(p, quality=90, exif=piexif.dump(ex))
        return p
    for i in range(6):  # JPEG + JXL of the same name: one photo, two files
        p = jpg("stack_%d.jpg" % i, "2024:05:%02d 10:00:00" % (i + 1), colour=(40 * i, 100, 200))
        subprocess.run(["cjxl", p, p[:-4] + ".jxl"], check=True, capture_output=True)
    jpg("rotated.jpg", "2024:06:01 10:00:00", size=(3000, 2000), orient=6)
    jpg("midnight.jpg", "2024:07:10 00:30:00", offset="+02:00")
    p = jpg("IMG_0001.jpg", "2024:08:01 10:00:00")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=640x480:rate=30", "-t", "2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", p[:-4] + ".mov"], check=True)
    for n in (1, 2):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=640x480:rate=30", "-t", "15",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", os.path.join(out, "video_%d.mp4" % n)], check=True)
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-QuickTime:CreateDate=2024:08:01 10:00:00", p[:-4] + ".mov"])


def client():
    a = api_mod.PhotoPrism(os.environ["PP_URL"], timeout=60)
    return a


def shape(a, url):
    r = a.fetch_sample(url)
    i = display.image_info(r["data"]) or {}
    return "HTTP %s %s %sx%s" % (r["status"], i.get("format"), i.get("width"), i.get("height"))


def check(state):
    a = client()
    a.login_password("admin", os.environ["PP_PASS"])
    json.dump(a.state(), open(state, "w"))
    full = a.photos(count=100, order="oldest")
    print("== all | rows", full["rows"], "photos", [(p["FileName"], p["Type"], len(p["Files"])) for p in full["items"]])
    for q in ("type:image", "photo:true", "type:image|raw|live|animated"):
        print("== filter", q, "|", len(a.photos(count=100, q=q)["items"]))
    for order in ("oldest", "newest"):
        pos, seen = 0, []
        while True:
            r = a.photos(count=3, offset=pos, order=order)
            seen.append([(p["FileName"], p["Hash"][:6]) for p in r["items"]])
            pos += r["rows"]
            if r["rows"] < 3:
                break
        flat = [x[0] for page in seen for x in page]
        print("== pages of 3 rows,", order, "|", seen, "| entries", len(flat))
    r = a.photos(count=100, order="random")
    print("== random | rows", r["rows"], "photos", len(r["items"]), "distinct", len({p["UID"] for p in r["items"]}))
    for p in r["items"]:
        if p["Type"] == "live":
            print("== live in random order |", p["FileName"], shape(a, a.thumb_url(p["Hash"], "fit_1280")),
                  "original:", shape(a, a.download_url(p["Hash"])))
    for p in full["items"]:
        if p["FileName"].startswith(("rotated", "midnight")):
            print("== ", p["FileName"], "|", p["Width"], p["Height"], "fit_1280", shape(a, a.thumb_url(p["Hash"], "fit_1280")),
                  "TakenAt", p.get("TakenAt"), "TakenAtLocal", p.get("TakenAtLocal"), "TimeZone", p.get("TimeZone"))
    for p in full["items"]:
        if p["Type"] in ("video", "live"):  # a page border can leave a video with only its JPEG file
            for name, hh in (("own hash", a.video_hash(p)), ("JPEG hash", p["Hash"])):
                r = requests.get(a.video_url(hh), headers={"Range": "bytes=0-15"}, timeout=60)
                print("== video by", name, p["Type"], "|", r.status_code, r.headers.get("content-type"), r.content[4:8])
    print("== slideshow list |", [(p["FileName"], a.file_type(p)) for p in a.unique(a.photos(
        count=100, q="type:image|raw|live|animated|vector", order="random")["items"])])
    h = full["items"][0]["Hash"]
    print("== wrong preview token |", requests.get("%s/api/v1/t/%s/nope/fit_720" % (a.base, h), timeout=30).status_code)
    print("== unknown picture |", shape(a, a.thumb_url("0" * 40, "tile_500")))
    r = requests.get(a.base + "/api/v1/photos", params={"count": 1}, headers=a._headers(), timeout=30)
    print("== response headers |", {k: "..." if "token" in k.lower() else v for k, v in r.headers.items()})


def restarted(state):
    a = client()
    a.restore(json.load(open(state)))
    old = a.preview_token
    hashes = os.environ.get("PP_HASH") or ""
    print("== after restart, image before any API call |", shape(a, a.thumb_url(hashes, "fit_720")))
    print("== after restart, session still valid |", len(a.photos(count=5)["items"]))
    print("== after restart, image after an API call |", shape(a, a.thumb_url(hashes, "fit_720")))
    a.refresh_config()
    print("== preview token unchanged |", a.preview_token == old, shape(a, a.thumb_url(hashes, "fit_720")))


if __name__ == "__main__":
    {"make": make, "check": check, "restarted": restarted}[sys.argv[1]](sys.argv[2])
