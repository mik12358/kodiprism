#!/usr/bin/env python3
"""How long does Kodi really show each slideshow picture? (Kodi running, JSON-RPC on :8080)

    python3 tools/slideshow_timing.py <pictures folder> <shortest time to watch> <case>...
    case: plain:<effects 0|1>:<stay seconds>   Kodi's own slideshow over the folder
          addon:<effects 0|1>:<stay seconds>   KodiPrism's slideshow of all photos
          still:<effects 0|1>:<stay seconds>   the same with the fallback method (no pixel kept moving)

Prints the seconds between picture changes. Kodi counts in frames, so a wrong frame pace gives wrong seconds.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import builtin, rpc, url  # noqa: E402


def get(setting):
    return rpc("Settings.GetSettingValue", {"setting": setting})["value"]


def put(setting, value):
    rpc("Settings.SetSettingValue", {"setting": setting, "value": value})


def watch(seconds):
    end, last, t0, out = time.time() + seconds, None, None, []
    while time.time() < end:
        now = rpc("XBMC.GetInfoLabels", {"labels": ["Slideshow.SlideIndex"]})["Slideshow.SlideIndex"]
        if now != last:
            t = time.time()
            if last and t0:
                out.append(round(t - t0, 1))
            last, t0 = now, t if last is not None or now else None
        time.sleep(0.05)
    return out


def main(folder, seconds, *cases):
    for _ in range(90):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001
            time.sleep(2)
    for a in ("script.module.certifi", "script.module.chardet", "script.module.idna", "script.module.urllib3",
              "script.module.requests", "script.kpshot", "plugin.image.photoprism"):
        try:
            rpc("Addons.SetAddonEnabled", {"addonid": a, "enabled": True})
        except Exception as e:  # noqa: BLE001
            print("enable", a, e)
    time.sleep(6)
    print("==", rpc("XBMC.GetInfoLabels", {"labels": ["System.ScreenMode", "System.BuildVersion", "System.RenderRenderer"]}))
    for case in cases:
        kind, fx, stay = case.split(":")
        put("slideshow.displayeffects", fx == "1")
        put("slideshow.staytime", int(stay))
        builtin("ClearProperty(kodiprism.redraw,home)" if kind == "still" else "SetProperty(kodiprism.redraw,1,home)")
        time.sleep(1)
        builtin("SlideShow(%s,notrandom)" % folder if kind == "plain"
                else "RunPlugin(%s)" % url(action="slideshow", order="oldest"))
        time.sleep(3)
        during = (get("slideshow.displayeffects"), get("slideshow.staytime"))
        times = watch(max(int(seconds), 5.5 * int(stay)))
        late = (get("slideshow.displayeffects"), get("slideshow.staytime"))
        rpc("Input.ExecuteAction", {"action": "stop"})
        time.sleep(5)
        mid = sorted(times[1:])[len(times[1:]) // 2] if len(times) > 1 else 0
        print("== %s | every %.1f s, right is %.1f | %s | effects/stay during %s, later %s, after %s" % (
            case, mid, int(stay) + min(0.2 * int(stay), 3), times[:14], during, late, (get("slideshow.displayeffects"), get("slideshow.staytime"))), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
