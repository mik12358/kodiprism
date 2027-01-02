#!/usr/bin/env python3
"""The everyday path in a REAL Kodi, looking at the screen; exits with 1 when something is wrong (kodi.yml).

    python3 tools/kodi_picture_probe.py <folder Kodi can write screenshots to> <Kodi data folder> <screen|slideshow>

- a list of photos opens as thumbnails, also the first time;
- one photo opened from it (JPEG XL, then a JPEG) is really on the screen, at full brightness, before and after a slideshow;
- a slideshow shows each picture for the time set in Kodi, and Kodi's settings are put back;
- opening the same list again writes nothing in the add-on's folder.
"""
import glob
import os
import sys
import time

from PIL import Image, ImageStat

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import builtin, rpc, settle, url  # noqa: E402
from slideshow_timing import get, put, watch  # noqa: E402

OUT, DATA = sys.argv[1], os.path.join(sys.argv[2], "userdata", "addon_data", "plugin.image.photoprism")
WRONG = []
SOURCE = (148, 88, 187)  # tools/ci/big_photos.py as Kodi shows them


def check(ok, what, *details):
    print("== %s | %s | %s" % ("ok   " if ok else "WRONG", what, " ".join(str(d) for d in details)), flush=True)
    if not ok:
        WRONG.append(what)
        print("::error title=real Kodi::%s %s" % (what, details), flush=True)


def label(*names):
    i = rpc("XBMC.GetInfoLabels", {"labels": list(names)})
    return [i[n] for n in names]


def true(what):
    return rpc("XBMC.GetInfoBooleans", {"booleans": [what]})[what]


def screen():
    """Mean colour of the middle of the screen."""
    path = os.path.join(OUT, "s%d.png" % int(time.time() * 1000))
    builtin("TakeScreenshot(%s,sync)" % path)
    for _ in range(40):
        time.sleep(0.5)
        try:
            im = Image.open(path).convert("RGB")
            break
        except (OSError, SyntaxError):
            continue
    else:
        return None
    w, h = im.size
    mid = im.crop((w * 3 // 8, h * 3 // 8, w * 5 // 8, h * 5 // 8))
    os.remove(path)
    return [round(x) for x in ImageStat.Stat(mid).mean]


def near(seen, right, by=8):
    return seen is not None and all(abs(a - b) <= by for a, b in zip(seen, right))


def files():
    return {p: (os.stat(p).st_mtime_ns, os.stat(p).st_atime_ns if "/img/" not in p else 0) for p in glob.glob(DATA + "/**", recursive=True)
            if os.path.isfile(p) and not p.endswith("debug.log")}


def open_list():
    builtin('ActivateWindow(Pictures,"%s",return)' % url(action="photos", q="type:image", title="All"))
    settle(3)


def photos(case):
    open_list()
    check(true("Control.IsVisible(500)"), "photos open as thumbnails, " + case, label("Container.Viewmode"))
    for _ in range(12):
        if "/api/v1/" in label("ListItem.FileNameAndPath")[0]:
            break
        rpc("Input.Right" if true("Control.IsVisible(500)") else "Input.Down")
        time.sleep(0.4)
    name = label("ListItem.Label")[0]
    rpc("Input.Select")
    time.sleep(7)
    seen = screen()
    check(near(seen, SOURCE), "one photo on the screen, " + case, name, seen, label("System.ScreenMode", "System.FPS"))
    rpc("Input.Right")
    time.sleep(4)
    seen = screen()
    check(near(seen, SOURCE), "the next photo, " + case, seen)
    rpc("Input.Back")
    time.sleep(2)
    builtin("ActivateWindow(Home)")
    time.sleep(1)


def slideshow(stay):
    put("slideshow.staytime", stay)
    put("slideshow.displayeffects", True)
    builtin("RunPlugin(%s)" % url(action="slideshow", order="newest"))
    times = sorted(watch(8 * stay + 10)[3:])  # the first ones load and measure
    fps, right = label("System.FPS")[0], stay + min(0.2 * stay, 3)
    period = times[len(times) // 2] if times else 0
    check(abs(period - right) <= 0.2 * right, "a picture of the slideshow lasts %.1f s" % right, period, times, fps, "fps")
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(5)
    now = (get("slideshow.displayeffects"), get("slideshow.staytime"))
    check(now == (True, stay), "Kodi's settings are put back", now)


def main():
    for _ in range(60):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001 - still starting
            time.sleep(1)
    for a in ("script.module.certifi", "script.module.chardet", "script.module.idna", "script.module.urllib3",
              "script.module.requests", "script.kpshot", "plugin.image.photoprism"):
        try:
            rpc("Addons.SetAddonEnabled", {"addonid": a, "enabled": True})
        except Exception as e:  # noqa: BLE001
            print("enable", a, e)
    time.sleep(6)
    if sys.argv[3] == "slideshow":
        slideshow(1)
        slideshow(5)
        return result()
    photos("first time")
    open_list()
    before = files()
    builtin("ActivateWindow(Home)")
    time.sleep(1)
    open_list()
    after = files()
    check(before and before == after, "opening the list again writes nothing", [p[len(DATA):] for p in after if after[p] != before.get(p)])
    builtin("ActivateWindow(Home)")
    builtin("RunPlugin(%s)" % url(action="slideshow", order="newest"))
    time.sleep(15)
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(3)
    photos("after a slideshow")
    return result()


def result():
    print("== result:", "WRONG: " + "; ".join(WRONG) if WRONG else "all right", flush=True)
    return 1 if WRONG else 0


if __name__ == "__main__":
    sys.exit(main())
