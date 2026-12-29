"""Visit everything KodiPrism offers, with a fake Kodi on a REAL PhotoPrism (live-bugs.yml), and report oddities.

    PP_URL=.. PP_PASS=.. python3 tests/live_crawl.py

For several settings: every folder, "Next page", context menu and slideshow list reachable from the main menu must open
without an error, list no picture twice, and every thumbnail and picture must really be a picture.
"""
import os
import sys
import time

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
import requests

import kodi_mocks as k
from resources.lib import plugin

BASE = "plugin://plugin.image.photoprism/"


def open_url(url):
    for v in k.LOG.values():
        v.clear()
    plugin.run([BASE, "1", url[len(BASE):]])
    return {n: list(v) for n, v in k.LOG.items()}


def crawl(name, **settings):
    k.SETTINGS.update(settings)
    todo, seen, bad, checked, stats = [BASE], set(), [], {}, {"folders": 0, "pictures": 0, "videos": 0, "slideshows": 0}
    t0 = time.time()
    while todo and time.time() - t0 < 200:
        url = todo.pop(0)
        if url in seen or "action=clear_cache" in url or "&r=" in url:
            continue
        seen.add(url)
        got = open_url(url)
        if [n for n in got["notes"] if "Nothing" not in n and "No " not in n and "cache" not in n.lower()]:
            bad.append((url, got["notes"]))
        flat = "slideshow=1" in url
        stats["slideshows" if flat else "folders"] += 1
        pics = [i[1] for i in got["items"] if "/api/v1/" in i[1]]
        if len(pics) != len(set(pics)):
            bad.append((url, "%d pictures, %d different" % (len(pics), len(set(pics)))))
        if got["items"] and got["end"] != [True]:
            bad.append((url, got["end"]))
        for b in got["builtin"]:
            if b.startswith("SlideShow("):
                todo.append(b[len("SlideShow("):].split(",")[0])
        for label, u, thumb, folder, _, ctx in got["items"]:
            todo += [c[1][len("RunPlugin("):-1] for c in ctx][:1]
            if folder:
                todo.append(u)
            elif "action=play" in u:
                stats["videos"] += 1
                r = open_url(u)["resolved"]
                if not r or not r[0][0] or requests.get(r[0][1], headers={"Range": "bytes=0-11"}, timeout=60).content[4:8] != b"ftyp":
                    bad.append((u, "not a video"))
            for p in ([thumb] if thumb and not flat else []) + ([] if folder or "action=" in u else [u]):
                if p in checked:
                    continue
                stats["pictures"] += 1
                data = requests.get(p, timeout=60).content if p.startswith("http") else open(p, "rb").read() if os.path.exists(p) else b""
                checked[p] = data[:2] in (b"\xff\xd8", b"\x89P")
                if not checked[p] and p != "":
                    bad.append((label, p, data[:40]))
    errors = [m for lv, m in k.LOG["klog"] if lv >= 2]
    print("== crawl %s | %s in %.0f s | problems: %d" % (name, stats, time.time() - t0, len(bad)), flush=True)
    for b in bad[:12] + errors[:3]:
        print("==    ", b)


if __name__ == "__main__":
    k.SELECT["value"] = 0
    common = dict(server_url=os.environ["PP_URL"], username="admin", password=os.environ["PP_PASS"], timeout="30",
                  slideshow_limit="100", hide_empty_albums="true")
    crawl("small pages", **dict(common, page_size="3", sort_order="0", full_size="auto", cache_enabled="true"))
    crawl("oldest, original, no cache", **dict(common, page_size="7", sort_order="1", full_size="original", cache_enabled="false"))
    crawl("by name", **dict(common, page_size="60", sort_order="2", full_size="fit_1920", cache_enabled="true", thumb_size="fit_720"))
