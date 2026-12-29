#!/usr/bin/env python3
"""Slideshow cases in a REAL Kodi (run by live-bugs.yml after kodi_bugs_probe.py; Kodi on :8080, pictures through tls_proxy):

- "Slideshow from here" on a photo beyond the slideshow limit (100 in the settings used);
- pictures that arrive slowly must not change the display time asked to Kodi;
- pan and zoom must still be off after a video of the slideshow, or the screensaver.

    python3 tools/kodi_slides_probe.py <hash of a photo beyond the limit>
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import builtin, rpc, url  # noqa: E402
from slideshow_timing import get, put  # noqa: E402


def slide():
    i = rpc("XBMC.GetInfoLabels", {"labels": ["Slideshow.Path", "Slideshow.SlideIndex", "Player.Time", "System.FPS"]})
    b = rpc("XBMC.GetInfoBooleans", {"booleans": ["Window.IsActive(slideshow)", "Window.IsActive(fullscreenvideo)",
                                                  "Window.IsActive(screensaver)", "System.ScreenSaverActive"]})
    return i["Slideshow.Path"][-90:], i["Slideshow.SlideIndex"], i["System.FPS"], [k for k, v in b.items() if v]


def stop():
    for _ in range(4):
        rpc("Input.ExecuteAction", {"action": "stop"})
        time.sleep(1.5)
        if not any("slideshow" in x or "video" in x for x in slide()[3]):
            break
    time.sleep(4)


def main(begin):
    put("slideshow.displayeffects", True)
    put("slideshow.staytime", 3)
    for h in (begin,):
        builtin("RunPlugin(%s)" % url(action="slideshow", order="newest", begin=h, ft="jpg"))
        time.sleep(12)
        s = slide()
        print("== from here, beyond the limit | right picture first: %s |" % (h in s[0] or s[1].startswith(("1/", "2/", "3/", "4/"))), h, s, flush=True)
        stop()
    for delay in ("0", "6"):
        open("/tmp/delay", "w").write(delay)
        builtin("RunPlugin(%s)" % url(action="slideshow", order="newest", q="type:image", begin=begin))
        time.sleep(5)
        asked = [get("slideshow.staytime")]
        n = len(open("/tmp/tls.log").readlines())
        low, end = [], time.time() + 45
        times, last, t0 = [], None, time.time()
        while time.time() < end:
            i = rpc("XBMC.GetInfoLabels", {"labels": ["Slideshow.SlideIndex", "System.FPS"]})
            low.append(float(i["System.FPS"] or 0))
            if i["Slideshow.SlideIndex"] != last:
                times.append(round(time.time() - t0, 1)); last, t0 = i["Slideshow.SlideIndex"], time.time()
            time.sleep(0.1)
        reqs = [x.split()[0] for x in open("/tmp/tls.log").readlines()[n:] if " fit_" in x and "KodiPrism" not in x]
        asked.append(get("slideshow.staytime"))
        print("== pictures delayed by %s s | staytime asked %s | every %s | fps lowest %s median %s | requests for %d pictures: GET %d HEAD %d" % (
            delay, asked, times, min(low), sorted(low)[len(low) // 2], len(times), reqs.count("GET"), reqs.count("HEAD")), flush=True)
        stop()
    os.remove("/tmp/delay")
    builtin("RunPlugin(%s)" % url(action="slideshow", order="newest", q="type:image|video"))
    seen = []
    for _ in range(50):
        now = (get("slideshow.displayeffects"), tuple(x.split("(")[-1].strip(")") for x in slide()[3]))
        if not seen or seen[-1] != now:
            seen.append(now)
        time.sleep(1)
    print("== slideshow with videos | (pan and zoom, windows):", seen, flush=True)
    stop()
    print("== after | settings back:", get("slideshow.displayeffects"), get("slideshow.staytime"), flush=True)
    put("screensaver.mode", "screensaver.xbmc.builtin.black")
    builtin("RunPlugin(%s)" % url(action="slideshow", order="newest", q="type:image"))
    time.sleep(10)
    rpc("Input.ExecuteAction", {"action": "pause"})
    time.sleep(2)
    out = [("paused", get("slideshow.displayeffects"), slide()[3])]
    builtin("ActivateScreensaver")
    time.sleep(6)
    out.append(("screensaver", get("slideshow.displayeffects"), slide()[3]))
    rpc("Input.ExecuteAction", {"action": "noop"})
    time.sleep(5)
    out.append(("woken", get("slideshow.displayeffects"), slide()[3]))
    print("== screensaver over a paused slideshow |", out, flush=True)
    stop()
    print("== after | settings back:", get("slideshow.displayeffects"), get("slideshow.staytime"), slide()[3], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
