#!/usr/bin/env python3
"""Drive a running Kodi (JSON-RPC on :8080, X display $DISPLAY) through KodiPrism and take screenshots.

    python3 drive_kodi.py <out dir> <albums.json from seed_photoprism.py> <extra add-on ids to enable...>

Built-ins go through the helper add-on script.kpshot (JSON-RPC has no ExecuteBuiltin). Screenshots are taken
from the X root window with ImageMagick `import`. A step that fails is logged and skipped: the run goes on.
"""
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

RPC = "http://127.0.0.1:8080/jsonrpc"
PLUGIN = "plugin://plugin.image.photoprism/"


def rpc(method, params=None, timeout=30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.loads(r.read())
    if "error" in res:
        raise RuntimeError("%s: %s" % (method, res["error"]))
    return res.get("result")


def builtin(cmd):
    print("builtin:", cmd, flush=True)
    rpc("Addons.ExecuteAddon", {"addonid": "script.kpshot", "params": [cmd], "wait": True})


def url(**kw):
    return PLUGIN + "?" + urllib.parse.urlencode(kw)


def busy():
    b = rpc("XBMC.GetInfoBooleans", {"booleans": ["Window.IsActive(busydialog)",
                                                  "Window.IsActive(busydialognocancel)",
                                                  "Container.IsUpdating", "Window.IsActive(progressdialog)"]})
    return any(b.values())


def settle(extra=4.0, limit=90):
    t0 = time.time()
    quiet = 0
    while time.time() - t0 < limit:
        quiet = quiet + 1 if not busy() else 0
        if quiet >= 3:
            break
        time.sleep(0.7)
    time.sleep(extra)  # thumbnails load asynchronously after the listing is shown


def state():
    return rpc("XBMC.GetInfoLabels", {"labels": ["System.CurrentWindow", "Container.FolderPath", "Container.NumItems",
                                                 "Container.Viewmode", "System.CurrentControl"]})


def shot(out, name):
    path = os.path.join(out, name + ".png")
    subprocess.run(["import", "-window", "root", path], check=True)
    print("shot:", name, json.dumps(state()), flush=True)


def back(n=1):
    for _ in range(n):
        rpc("Input.Back")
        time.sleep(1.5)


def step(name, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001 - keep going, the log says what failed
        print("STEP FAILED %s: %r" % (name, e), flush=True)


def main(out, albums_json, *extra):
    os.makedirs(out, exist_ok=True)
    for _ in range(120):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001
            time.sleep(2)
    print("kodi:", rpc("Application.GetProperties", {"properties": ["version", "name"]}), flush=True)
    for aid in list(extra) + ["script.kpshot", "plugin.image.photoprism"]:
        try:
            rpc("Addons.SetAddonEnabled", {"addonid": aid, "enabled": True})
            print("enabled", aid)
        except Exception as e:  # noqa: BLE001
            print("enable failed", aid, e)
    time.sleep(5)
    albums = json.load(open(albums_json))
    first = albums.get("Mountains") or next(iter(albums.values()))
    shot(out, "00-home")

    def open_dir(target, name, view=None):
        builtin('ActivateWindow(Pictures,"%s",return)' % target)
        settle()
        for _ in range(8):  # Estuary's views: WideList, Wall, Shift, InfoWall, ...
            if not view or state()["Container.Viewmode"] == view:
                break
            builtin("Container.NextViewMode")
            settle(1)
        settle(3)
        shot(out, name)

    step("menu", lambda: open_dir(PLUGIN, "01-menu"))
    step("albums", lambda: open_dir(url(action="albums", type="album"), "02-albums", "Wall"))
    step("albums-list", lambda: open_dir(url(action="albums", type="album"), "02-albums-list", "WideList"))
    step("album", lambda: open_dir(url(action="photos", album=first, title="Mountains"), "03-album", "Wall"))
    step("album-infowall", lambda: open_dir(url(action="photos", album=first, title="Mountains"), "03-album-info",
                                            "InfoWall"))
    step("folders", lambda: open_dir(url(action="albums", type="folder"), "04-folders"))
    step("favorites", lambda: open_dir(url(action="photos", q="favorite:true"), "05-favorites", "Wall"))

    def slideshow():
        builtin("RunPlugin(%s)" % url(action="slideshow", album=first, order="oldest"))
        time.sleep(10)
        shot(out, "06-slideshow")
        time.sleep(6)
        shot(out, "06-slideshow-b")
        rpc("Input.ExecuteAction", {"action": "stop"})
        time.sleep(3)
    step("slideshow", slideshow)

    def context_menu():
        open_dir(url(action="albums", type="album"), "07-context-before", "Wall")
        for _ in range(2):  # past "Search albums..." to the second album
            rpc("Input.Right")
            time.sleep(0.8)
        rpc("Input.ContextMenu")
        time.sleep(3)
        shot(out, "07-context")
        back()
    step("context", context_menu)

    def settings():
        builtin("Addon.OpenSettings(plugin.image.photoprism)")
        time.sleep(4)
        shot(out, "08-settings")
        for n in range(1, 6):  # walk down the categories on the left
            rpc("Input.Down")
            time.sleep(1.5)
            shot(out, "08-settings-%d" % n)
        back()
    step("settings", settings)

    def action(name, act, wait):
        builtin("RunPlugin(%s)" % url(action=act))
        time.sleep(wait)
        settle(2, limit=120)
        shot(out, name)
        back()
    step("check", lambda: action("09-check-display", "check_display", 8))
    step("pattern", lambda: action("10-pattern", "show_pattern", 6))
    step("support", lambda: action("11-support", "support", 4))


if __name__ == "__main__":
    main(*sys.argv[1:])
