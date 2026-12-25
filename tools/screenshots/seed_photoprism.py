#!/usr/bin/env python3
"""After `photoprism index`: photo titles, one album per theme folder, a few favorites. PP_URL, PP_PASS from the environment."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "plugin.image.photoprism"))
from resources.lib import api as api_mod  # noqa: E402

a = api_mod.PhotoPrism(os.environ.get("PP_URL", "http://127.0.0.1:2342"), timeout=120)
a.login_password("admin", os.environ["PP_PASS"])
credits = json.load(open(sys.argv[1]))
photos, off = [], 0
while True:
    res = a.photos(count=500, offset=off, order="oldest")
    photos += res["items"]
    if res["rows"] < 500:
        break
    off += res["rows"]
by_path = {(p.get("FileName") or ""): p for p in photos}
albums = {}
for c in credits:
    p = next((v for k, v in by_path.items() if k.endswith(c["file"])), None)
    if p:
        albums.setdefault(c["album"], []).append(p["UID"])
        a._req("PUT", "/photos/%s" % p["UID"], body={"Title": c["name"], "TitleSrc": "manual"})
out = {}
for title, uids in albums.items():
    alb = a._req("POST", "/albums", body={"Title": title})
    a._req("POST", "/albums/%s/photos" % alb["UID"], body={"photos": uids})
    out[title] = alb["UID"]
    a._req("POST", "/photos/%s/like" % uids[0])
print(json.dumps(out))
json.dump(out, open(sys.argv[2], "w"))
