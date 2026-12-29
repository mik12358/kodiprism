#!/usr/bin/env python3
"""Two user-visible behaviours in a REAL Kodi (run by .github/workflows/live-bugs.yml, Kodi running on :8080):

1. search > open an album > Back: does Kodi show the results again, or the keyboard?
2. HTTPS with a self-signed certificate and "Verify TLS certificates" off: do pictures load?

    python3 tools/kodi_bugs_probe.py <log of tls_proxy requests> <add-on ids to enable...>
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import PLUGIN, builtin, rpc, settle, url  # noqa: E402


def where():
    b = rpc("XBMC.GetInfoBooleans", {"booleans": ["Window.IsActive(virtualkeyboard)", "Window.IsActive(pictures)",
                                                  "Window.IsActive(slideshow)", "Window.IsActive(okdialog)"]})
    i = rpc("XBMC.GetInfoLabels", {"labels": ["Container.FolderPath", "Container.NumItems", "Container.PluginCategory",
                                              "Slideshow.Resolution", "ListItem.Label"]})
    return {k: v for k, v in b.items() if v}, i


def extra_hash():
    return open("/tmp/video_hash").read().strip()


def main(log, *extra):
    for _ in range(120):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001
            time.sleep(2)
    for a in list(extra) + ["script.kpshot", "plugin.image.photoprism"]:
        try:
            rpc("Addons.SetAddonEnabled", {"addonid": a, "enabled": True})
        except Exception as e:  # noqa: BLE001
            print("enable", a, e)
    time.sleep(5)
    for action, text in (("search_albums", "a"), ("search", "photo:true")):
        builtin('ActivateWindow(Pictures,"%s",return)' % PLUGIN)
        settle(2)
        builtin("Container.Update(%s)" % url(action=action))
        time.sleep(4)
        print("==", action, "| keyboard:", where())
        rpc("Input.SendText", {"text": text, "done": True})
        settle(4)
        print("==", action, "| results:", where())
        if action == "search_albums":
            rpc("Input.Down"); time.sleep(1)
            rpc("Input.Select")
            settle(4)
            print("==", action, "| opened:", where())
            rpc("Input.Back")
            time.sleep(5)
            print("==", action, "| after Back:", where())
            if where()[0].get("Window.IsActive(virtualkeyboard)"):
                rpc("Input.Back"); time.sleep(3)
        rpc("Input.Back")
        time.sleep(4)
        print("==", action, "| Back again:", where())
        builtin("ActivateWindow(Home)")
        time.sleep(2)
    builtin('ActivateWindow(Pictures,"%s",return)' % PLUGIN)
    settle(2)
    builtin("Container.Update(%s)" % url(action="photos", order="random", title="Random"))
    settle(2)
    for _ in range(2):  # Shuffle again, twice
        rpc("Input.ExecuteAction", {"action": "lastpage"})
        time.sleep(1)
        rpc("Input.Select")
        settle(3)
        print("== shuffle again |", where()[1])
    rpc("Input.Back")
    time.sleep(4)
    print("== shuffle, Back once |", where()[1])
    builtin("ActivateWindow(Home)")
    time.sleep(2)
    builtin("RunPlugin(%s)" % url(action="slideshow", q="type:image", order="oldest"))
    time.sleep(12)
    print("== slideshow over self-signed HTTPS |", where())
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(3)
    rpc("Player.Open", {"item": {"file": url(action="play", hash=extra_hash())}})
    time.sleep(6)
    print("== video over self-signed HTTPS |", rpc("XBMC.GetInfoLabels", {"labels": ["Player.Time", "VideoPlayer.VideoResolution"]}))
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(3)
    builtin("RunPlugin(%s)" % url(action="slideshow", q="type:video", order="oldest"))
    for _ in range(3):
        time.sleep(7)
        print("== slideshow of videos |", where()[0], rpc("XBMC.GetInfoLabels", {"labels": [
            "Player.Time", "Player.Filename", "Slideshow.SlideIndex"]}))
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(2)
    lines = open(log).read().splitlines()
    print("== proxy | requests by Kodi itself:", [x for x in lines if "KodiPrism" not in x][-12:], "| by the add-on:",
          len([x for x in lines if "KodiPrism" in x]))


if __name__ == "__main__":
    main(*sys.argv[1:])
