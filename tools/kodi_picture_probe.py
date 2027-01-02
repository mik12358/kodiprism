#!/usr/bin/env python3
"""Open ONE picture from an album in a REAL Kodi and look at the screen: is it there? (Kodi on :8080)

    python3 tools/kodi_picture_probe.py <folder Kodi can write screenshots to> <folder with a picture>

Also tells which view Kodi uses for an album, and how the same picture looks before and after a KodiPrism slideshow.
"""
import base64
import glob
import os
import sys
import time

from PIL import Image, ImageStat

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import PLUGIN, builtin, rpc, settle, url  # noqa: E402

LABELS = ["System.CurrentWindow", "Container.Viewmode", "Container.NumItems", "Slideshow.SlideIndex", "Slideshow.Path",
          "ListItem.Label", "ListItem.Thumb", "System.ScreenMode"]
OUT = sys.argv[1]


def look(what):
    path = os.path.join(OUT, "s%d.png" % int(time.time() * 1000))
    builtin("TakeScreenshot(%s,sync)" % path)
    time.sleep(3)
    found = sorted(glob.glob(os.path.join(OUT, "s*.png")))
    screen = "no screenshot"
    if found:
        im = Image.open(found[-1]).convert("RGB")
        w, h = im.size
        mid = im.crop((w // 2 - w // 8, h // 2 - h // 8, w // 2 + w // 8, h // 2 + h // 8))
        screen = "%dx%d centre %s" % (w, h, [round(x) for x in ImageStat.Stat(mid).mean])
        if what == "list, first":
            im.resize((480, 270)).save("/tmp/wall.jpg", quality=60)
            print("WALL", base64.b64encode(open("/tmp/wall.jpg", "rb").read()).decode(), flush=True)
        os.remove(found[-1])
    i = rpc("XBMC.GetInfoLabels", {"labels": LABELS})
    print("== %s | %s | %s" % (what, screen, {k: v[-70:] for k, v in i.items() if v}), flush=True)


def first_photo():
    """Focus the first real photo of the list (after the folders) and open it."""
    for _ in range(12):
        b = rpc("XBMC.GetInfoBooleans", {"booleans": ["ListItem.IsFolder"]})
        label = rpc("XBMC.GetInfoLabels", {"labels": ["ListItem.Label", "ListItem.FileNameAndPath"]})
        if not b["ListItem.IsFolder"] and "/api/v1/" in label["ListItem.FileNameAndPath"]:
            break
        wall = rpc("XBMC.GetInfoBooleans", {"booleans": ["Control.IsVisible(500)"]})["Control.IsVisible(500)"]
        rpc("Input.Right" if wall else "Input.Down")
        time.sleep(0.5)
    look("photo focused in the list")
    rpc("Input.Select")


def main():
    for _ in range(60):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001 - still starting
            time.sleep(2)
    for a in ("script.module.certifi", "script.module.chardet", "script.module.idna", "script.module.urllib3",
              "script.module.requests", "script.kpshot", "plugin.image.photoprism"):
        try:
            rpc("Addons.SetAddonEnabled", {"addonid": a, "enabled": True})
        except Exception as e:  # noqa: BLE001
            print("enable", a, e)
    time.sleep(8)
    for pic in sorted(glob.glob(sys.argv[2] + "/*.jpg"))[:1]:
        rpc("Player.Open", {"item": {"file": pic}})
        time.sleep(7)
        look("Kodi alone, a picture on disk")
        rpc("Input.Back")
        time.sleep(3)
    for case in ("first", "again", "after a slideshow"):
        if case == "after a slideshow":
            builtin("RunPlugin(%s)" % url(action="slideshow", order="oldest"))
            time.sleep(14)
            look("slideshow running")
            rpc("Input.ExecuteAction", {"action": "stop"})
            time.sleep(4)
        builtin('ActivateWindow(Pictures,"%s",return)' % url(action="photos", q="type:image", title="All"))
        settle(4)
        look("list, " + case)
        first_photo()
        for wait in (1, 5):
            time.sleep(wait)
            look("one picture, %s, +%d s" % (case, wait))
        rpc("Input.Right")
        time.sleep(5)
        look("next picture")
        rpc("Input.Back")
        time.sleep(2)
        builtin("ActivateWindow(Home)")
        time.sleep(1)
    print("== done", PLUGIN)


if __name__ == "__main__":
    main()
