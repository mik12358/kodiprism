#!/usr/bin/env python3
"""Phase 0 of the Immich add-on: ask a REAL Immich server what it offers (run by .github/workflows/live-immich.yml).

    IMMICH_URL=http://127.0.0.1:2283 python3 tests/live_immich.py <work dir> [<photos dir from fetch_photos.py>]

Creates the admin, uploads generated pictures of known size, a video and (optionally) the CC0 demo photos, then
checks every feature KodiPrism has. Prints one line per finding ("== area | result"); writes <work dir>/state.json
(server, throw-away key, asset ids) for tools/immich_kodi_probe.py. Needs: requests pillow piexif pillow-heif, ffmpeg.
"""
import datetime as dt
import io
import json
import os
import subprocess
import sys
import time
import traceback

import piexif
import pillow_heif
import requests
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from make_4k_photos import photo  # noqa: E402

pillow_heif.register_heif_opener()
URL = os.environ.get("IMMICH_URL", "http://127.0.0.1:2283").rstrip("/")
API = URL + "/api"
ADMIN = {"email": "admin@example.com", "password": "ci-test-password-1", "name": "CI"}
# the smallest set of permissions the add-on should need
READ = ["user.read", "server.about", "asset.read", "asset.view", "asset.download", "album.read", "memory.read",
        "person.read", "folder.read", "tag.read"]
S = requests.Session()


def say(area, *what):
    print("==", area, "|", *what, flush=True)


def call(method, path, headers=None, **kw):
    return requests.request(method, API + path, headers=headers or S.headers, timeout=120, **kw)


def ok(method, path, **kw):
    r = call(method, path, **kw)
    if r.status_code >= 400:
        raise RuntimeError("%s %s -> %s %s" % (method, path, r.status_code, r.text[:300]))
    return r.json() if r.content and "json" in r.headers.get("content-type", "") else r


def section(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001 - a probe reports and goes on
        say(fn.__name__, "FAILED", repr(e)[:500])
        traceback.print_exc()


def exif(date, gps=None):
    d = {"Exif": {piexif.ExifIFD.DateTimeOriginal: date.strftime("%Y:%m:%d %H:%M:%S").encode()}}
    if gps:
        def dms(v):
            v = abs(v)
            return ((int(v), 1), (int(v * 60 % 60), 1), (int(v * 3600 % 60 * 100), 100))
        d["GPS"] = {piexif.GPSIFD.GPSLatitudeRef: b"N", piexif.GPSIFD.GPSLatitude: dms(gps[0]),
                    piexif.GPSIFD.GPSLongitudeRef: b"E", piexif.GPSIFD.GPSLongitude: dms(gps[1])}
    return piexif.dump(d)


def make(out):
    now = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    files = {}

    def save(name, img, date, gps=None, **kw):
        p = os.path.join(out, name)
        img.save(p, exif=exif(date, gps), **kw)
        files[name] = (p, date)
    big = photo(6000, 4000, 1)
    save("big_3x2.jpg", big, now - dt.timedelta(days=40), quality=92, gps=(44.139, 12.243))
    save("wide_16x9.jpg", photo(6000, 3375, 2), now - dt.timedelta(days=70), quality=92, gps=(45.464, 9.190))
    save("exact_4k.jpg", photo(3840, 2160, 3), now - dt.timedelta(days=100), quality=92)
    save("portrait.jpg", photo(3000, 4500, 4), now - dt.timedelta(days=101), quality=92)
    for y in (1, 2):  # same day in past years: memories
        try:
            d = now.replace(year=now.year - y)
        except ValueError:
            d = now.replace(year=now.year - y, day=28)
        save("memory_%d.jpg" % y, photo(1600, 1000, 10 + y), d, quality=90)
    save("phone.heic", big, now - dt.timedelta(days=41), quality=80)
    p = os.path.join(out, "clip.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25",
                    "-f", "lavfi", "-i", "sine=frequency=440", "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", p], check=True)
    files["clip.mp4"] = (p, now - dt.timedelta(days=5))
    return files


def upload(path, date):
    iso = date.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with open(path, "rb") as fh:
        data = {"fileCreatedAt": iso, "fileModifiedAt": iso,
                "deviceAssetId": os.path.basename(path), "deviceId": "ci"}  # the last two: required up to v2
        r = call("POST", "/assets", data=data, files={"assetData": (os.path.basename(path), fh)})
    if r.status_code >= 400:
        for k in ("deviceAssetId", "deviceId"):
            data.pop(k)
        with open(path, "rb") as fh:
            r = call("POST", "/assets", data=data, files={"assetData": (os.path.basename(path), fh)})
    if r.status_code >= 400:
        raise RuntimeError("upload %s: %s %s" % (path, r.status_code, r.text[:300]))
    return r.json()["id"]


def wait_jobs(limit=600):
    t0, quiet = time.time(), 0
    while time.time() - t0 < limit:
        q = ok("GET", "/jobs")
        busy = {k: v["jobCounts"] for k, v in q.items() if isinstance(v, dict) and "jobCounts" in v
                and v["jobCounts"]["active"] + v["jobCounts"]["waiting"] + v["jobCounts"].get("delayed", 0)}
        quiet = quiet + 1 if not busy else 0
        if quiet >= 4:
            return
        time.sleep(2)
    say("jobs", "still busy after %ds: %s" % (limit, busy))


def picture(aid, size, headers=None, follow=True, params=None):
    path = "/assets/%s/original" % aid if size == "original" else "/assets/%s/thumbnail" % aid
    q = dict(params or {})
    if size != "original":
        q["size"] = size
    t = time.time()
    r = requests.get(API + path, params=q, headers=headers or S.headers, allow_redirects=follow, timeout=120)
    ms = int((time.time() - t) * 1000)
    if r.status_code != 200:
        return "HTTP %d %s %s" % (r.status_code, r.headers.get("location", ""), r.text[:120].replace("\n", " "))
    try:
        im = Image.open(io.BytesIO(r.content))
        dim = "%dx%d %s" % (im.size[0], im.size[1], im.format)
    except Exception:  # noqa: BLE001
        dim = "not decodable by Pillow"
    return "%s %s %d KB %d ms%s cache-control=%s" % (
        dim, r.headers.get("content-type"), len(r.content) // 1024, ms,
        " (redirected to %s)" % r.url.split("/api")[1].split("?")[0].replace(aid, "ID") if r.history else "",
        r.headers.get("cache-control"))


def main(work, photos=None):
    os.makedirs(work, exist_ok=True)
    for _ in range(100):
        try:
            if call("GET", "/server/ping").status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(3)
    say("version", json.dumps(ok("GET", "/server/version")))
    ok("POST", "/auth/admin-sign-up", json=ADMIN)
    login = ok("POST", "/auth/login", json={k: ADMIN[k] for k in ("email", "password")})
    S.headers["Authorization"] = "Bearer " + login["accessToken"]
    say("login with email+password", "works, fields", sorted(login))

    files = make(work)
    ids = {n: upload(p, d) for n, (p, d) in files.items()}
    albums = {}
    if photos:
        for c in json.load(open(os.path.join(photos, "credits.json"))):
            n = len(albums.get(c["album"], []))
            d = dt.datetime(2024 + len(albums) % 3, 1 + (len(albums) * 2) % 12, 1 + n, 10)
            albums.setdefault(c["album"], []).append(upload(os.path.join(photos, c["file"]), d))
    albums["Test"] = [ids["big_3x2.jpg"], ids["portrait.jpg"], ids["clip.mp4"]]
    aids = {t: ok("POST", "/albums", json={"albumName": t, "assetIds": a})["id"] for t, a in albums.items()}
    aids["Empty"] = ok("POST", "/albums", json={"albumName": "Empty"})["id"]
    ok("PUT", "/assets", json={"ids": [ids["big_3x2.jpg"], ids["exact_4k.jpg"]], "isFavorite": True})
    wait_jobs()
    key = ok("POST", "/api-keys", json={"name": "read only", "permissions": READ})
    ro = {"x-api-key": key["secret"]}
    json.dump({"url": URL, "key": key["secret"], "ids": ids, "albums": aids}, open(os.path.join(work, "state.json"), "w"))
    big = ids["big_3x2.jpg"]

    def permissions():
        me = ok("GET", "/users/me")["id"]
        tests = [("GET", "/users/me", None), ("GET", "/server/about", None), ("GET", "/albums", None),
                 ("GET", "/albums/" + aids["Test"], None), ("GET", "/timeline/buckets", None),
                 ("GET", "/memories", None), ("GET", "/people", None), ("GET", "/tags", None),
                 ("GET", "/view/folder/unique-paths", None), ("GET", "/search/cities", None),
                 ("POST", "/search/metadata", {"size": 1}), ("POST", "/search/random", {"size": 1}),
                 ("POST", "/search/smart", {"query": "lake", "size": 1}), ("GET", "/server/features", None),
                 ("GET", "/server/config", None), ("GET", "/config", None), ("GET", "/admin/config", None),
                 ("PUT", "/users/me", {"name": "x"}), ("DELETE", "/assets", {"ids": [big]})]
        for m, p, b in tests:
            r = call(m, p, headers=ro, json=b)
            say("read-only key", m, p.replace(aids["Test"], "ID"), r.status_code,
                r.text[:160].replace("\n", " ") if r.status_code >= 400 else "")
        say("wrong key", call("GET", "/users/me", headers={"x-api-key": "nope"}).status_code,
            call("GET", "/users/me", headers={"x-api-key": "nope"}).text[:200])
        r = requests.get(API + "/users/me", params={"apiKey": key["secret"]}, timeout=30)
        say("key in the URL (?apiKey=)", r.status_code)
        assert me

    def pictures():
        say("features", json.dumps(ok("GET", "/server/features")))
        for n in ("big_3x2.jpg", "exact_4k.jpg", "portrait.jpg", "phone.heic", "clip.mp4"):
            for size in ("thumbnail", "preview", "fullsize", "original"):
                if n == "clip.mp4" and size in ("fullsize", "original"):
                    continue
                say("picture default " + n, size, "->", picture(ids[n], size, ro))
        say("fullsize without following redirects", picture(big, "fullsize", ro, follow=False))
        weak = ok("POST", "/api-keys", json={"name": "no download", "permissions": ["asset.read", "asset.view"]})
        say("fullsize without asset.download", picture(big, "fullsize", {"x-api-key": weak["secret"]}))

    def albums_():
        lst = ok("GET", "/albums", headers=ro)
        for a in lst:
            say("album", {k: a.get(k) for k in ("albumName", "assetCount", "startDate", "endDate", "order",
                                                "updatedAt")}, "cover:", bool(a.get("albumThumbnailAssetId")))
        for order in ("asc", "desc"):
            r = ok("POST", "/search/metadata", headers=ro, json={"albumIds": [aids["Test"]], "size": 50, "order": order})
            say("album content via search", order, [i["originalFileName"] for i in r["assets"]["items"]],
                "nextPage", r["assets"]["nextPage"], {k: v for k, v in r["assets"].items() if k in ("count", "total")})
        r = ok("GET", "/timeline/buckets", headers=ro, params={"albumId": aids["Test"]})
        say("album buckets", r)

    def paging():
        seen, page = [], 1
        while page:
            r = ok("POST", "/search/metadata", headers=ro, json={"size": 5, "page": int(page), "order": "desc"})
            seen += [i["id"] for i in r["assets"]["items"]]
            page = r["assets"]["nextPage"]
        say("paging", "%d assets in pages of 5, %d distinct; uploaded %d" % (
            len(seen), len(set(seen)), len(ids) + sum(len(v) for k, v in albums.items() if k != "Test")))
        it = ok("POST", "/search/metadata", headers=ro, json={"size": 1, "withExif": True})["assets"]["items"][0]
        say("asset fields", {k: it.get(k) for k in ("originalFileName", "type", "localDateTime", "fileCreatedAt",
                                                    "width", "height", "duration", "visibility", "originalMimeType")})
        say("exif fields", it.get("exifInfo"))
        say("max page size", {n: call("POST", "/search/metadata", headers=ro, json={"size": n}).status_code
                              for n in (250, 1000, 1001)})

    def lists():
        def names(body):
            return [i["originalFileName"] for i in ok("POST", "/search/metadata", headers=ro, json=body)["assets"]["items"]]
        say("favorites", names({"isFavorite": True, "size": 50}))
        say("videos", names({"type": "VIDEO", "size": 50}))
        for by in ({"field": "createdAt", "direction": "desc"}, {"createdAt": "desc"}):  # recently added
            r = call("POST", "/search/metadata", headers=ro, json={"size": 3, "orderBy": by})
            say("orderBy %s" % by, r.status_code, [i["originalFileName"] for i in r.json()["assets"]["items"]]
                if r.status_code == 200 else r.text[:300])
        say("date range (taken)", names({"takenAfter": "2024-01-01T00:00:00.000Z",
                                        "takenBefore": "2024-02-01T00:00:00.000Z", "size": 50}))
        a, b = (ok("POST", "/search/random", headers=ro, json={"size": 5, "type": "IMAGE"}) for _ in range(2))
        say("random", len(a), len(b), "differ" if [x["id"] for x in a] != [x["id"] for x in b] else "same order")

    def calendar():
        b = ok("GET", "/timeline/buckets", headers=ro)
        say("months", b[:20])
        for by in ("createdAt", "takenAt"):
            r = call("GET", "/timeline/buckets", headers=ro, params={"orderBy": by})
            say("months orderBy " + by, r.status_code, r.text[:200])
        r = ok("GET", "/timeline/bucket", headers=ro, params={"timeBucket": b[0]["timeBucket"]})
        say("month content", {k: v[:2] for k, v in r.items() if isinstance(v, list)})

    def memories():
        r = call("POST", "/jobs", json={"name": "memory-create"})
        say("memory job", r.status_code, r.text[:200])
        time.sleep(3)
        wait_jobs()
        for q in ({}, {"for": dt.date.today().isoformat()}):
            r = call("GET", "/memories", headers=ro, params=q)
            say("memories", q, r.status_code, [(m["type"], m["data"], m.get("showAt"), len(m["assets"]))
                                               for m in r.json()] if r.status_code == 200 else r.text[:200])

    def folders():
        p = ok("GET", "/view/folder/unique-paths", headers=ro)
        say("folders", len(p), p[:3])
        r = ok("GET", "/view/folder", headers=ro, params={"path": p[0]})
        say("folder content", len(r), r[0]["originalPath"])

    def places():
        r = ok("GET", "/search/cities", headers=ro)
        say("cities", [(i["exifInfo"].get("city"), i["exifInfo"].get("country")) for i in r])
        if r:
            c = r[0]["exifInfo"]["city"]
            s = ok("POST", "/search/metadata", headers=ro, json={"city": c, "size": 10})
            say("photos of a city", c, [i["originalFileName"] for i in s["assets"]["items"]])

    def people():
        p = ok("POST", "/people", json={"name": "Test Person"})
        r = call("POST", "/faces", json={"assetId": big, "personId": p["id"], "imageWidth": 6000, "imageHeight": 4000,
                                         "x": 1000, "y": 1000, "width": 800, "height": 800})
        say("manual face", r.status_code, r.text[:200])
        time.sleep(4)
        wait_jobs()
        r = ok("GET", "/people", headers=ro)
        say("people", [(x["name"], bool(x["thumbnailPath"])) for x in r["people"]], {k: v for k, v in r.items() if k != "people"})
        s = ok("POST", "/search/metadata", headers=ro, json={"personIds": [p["id"]], "size": 10})
        say("photos of a person", [i["originalFileName"] for i in s["assets"]["items"]])
        t = requests.get(API + "/people/%s/thumbnail" % p["id"], headers=ro, timeout=60)
        say("person thumbnail", t.status_code, t.headers.get("content-type"), len(t.content))

    def search():
        for b in ({"originalFileName": "portrait"}, {"description": "x"}):
            r = call("POST", "/search/metadata", headers=ro, json=dict(b, size=5))
            say("text search", b, r.status_code, r.json()["assets"]["count"] if r.status_code == 200 else r.text[:200])
        r = call("POST", "/search/smart", headers=ro, json={"query": "mountain lake", "size": 5})
        say("smart search without machine learning", r.status_code, r.text[:200])

    def video():
        v = ids["clip.mp4"]
        for p in ("/assets/%s/video/playback" % v, "/assets/%s/original" % v):
            r = requests.get(API + p, headers=dict(ro, Range="bytes=0-99"), timeout=60)
            say("video", p.replace(v, "ID"), r.status_code, r.headers.get("content-type"),
                r.headers.get("content-range"), "accept-ranges", r.headers.get("accept-ranges"))

    def config():
        path = "/admin/config" if call("GET", "/admin/config").status_code == 200 else "/system-config"
        cfg = ok("GET", path)
        say("image settings (default)", path, json.dumps(cfg["image"]))
        cfg["image"]["fullsize"]["enabled"] = True
        cfg["image"]["preview"]["size"] = 2160  # the short side: 16:9 becomes 3840x2160
        r = call("PUT", path, json=cfg)
        say("set fullsize on, preview %s" % cfg["image"]["preview"]["size"], r.status_code,
            r.text[:300] if r.status_code >= 400 else "")
        say("before regeneration", picture(big, "preview", ro))
        r = call("PUT", "/jobs/thumbnailGeneration", json={"command": "start", "force": True})
        say("regenerate", r.status_code, r.text[:200] if r.status_code >= 400 else "")
        time.sleep(3)
        wait_jobs()
        for n in ("big_3x2.jpg", "wide_16x9.jpg", "portrait.jpg", "phone.heic"):
            for size in ("preview", "fullsize"):
                say("picture tuned " + n, size, "->", picture(ids[n], size, ro))

    for fn in (permissions, pictures, albums_, paging, lists, calendar, memories, folders, places, people, search,
               video, config):
        section(fn)


if __name__ == "__main__":
    main(*sys.argv[1:])
