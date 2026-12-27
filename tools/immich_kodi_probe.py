#!/usr/bin/env python3
"""Can Kodi itself load Immich pictures and videos? (URL|x-api-key=... : Kodi sends what follows '|' as headers)

    python3 tools/immich_kodi_probe.py <state.json from tests/live_immich.py> <items.json read by plugin.image.immichprobe>

Kodi must be running (JSON-RPC on :8080). Every request goes through a small logging proxy on :2284 which notes the
path, whether the key arrived and what came back; Kodi's info labels tell what it decoded.
"""
import base64
import http.server
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

LOG = []
STATE = {}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


class Proxy(http.server.BaseHTTPRequestHandler):
    def _go(self):
        h = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
        req = urllib.request.Request(STATE["url"] + self.path, headers=h, method=self.command)
        try:
            r = OPENER.open(req, timeout=60)
        except urllib.error.HTTPError as e:
            r = e
        body = r.read()
        LOG.append("%s %s key=%s range=%s -> %s %s %d KB" % (
            self.command, self.path.split("/api/assets/")[-1][30:], "yes" if self.headers.get("x-api-key") else "NO",
            self.headers.get("Range"), r.status, r.headers.get("content-type"), len(body) // 1024))
        self.send_response(r.status)
        for k, v in r.headers.items():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.send_header("Content-Length", r.headers.get("content-length") if self.command == "HEAD" and
                         r.headers.get("content-length") else str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except OSError:
                pass

    do_GET = do_HEAD = _go

    def log_message(self, *a):
        pass


def rpc(method, params=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request("http://127.0.0.1:8080/jsonrpc", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read())
    return res.get("result", res.get("error"))


def report(what):
    lab = rpc("XBMC.GetInfoLabels", {"labels": ["System.CurrentWindow", "Slideshow.Resolution", "Player.Time",
                                                "VideoPlayer.VideoResolution"]})
    print("== kodi |", what, "|", json.dumps(lab), flush=True)
    while LOG:
        print("      ", LOG.pop(0), flush=True)


def main(state):
    STATE.update(json.load(open(state)))
    for _ in range(90):
        try:
            rpc("JSONRPC.Ping")
            break
        except Exception:  # noqa: BLE001
            time.sleep(2)
    time.sleep(8)
    print("== kodi | version |", rpc("Application.GetProperties", {"properties": ["version"]}))
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 2284), Proxy).serve_forever, daemon=True).start()

    def u(name, tail):
        return "http://127.0.0.1:2284/api/assets/%s/%s|x-api-key=%s" % (STATE["ids"][name], tail, STATE["key"])
    # an interface texture (what list thumbnails use)
    print(rpc("GUI.ShowNotification", {"title": "t", "message": "m", "image": u("portrait.jpg", "thumbnail?size=thumbnail"),
                                       "displaytime": 5000}))
    time.sleep(5)
    report("texture: webp thumbnail")
    for name, tail in (("big_3x2.jpg", "thumbnail?size=preview"), ("big_3x2.jpg", "thumbnail?size=fullsize"),
                       ("exact_4k.jpg", "original"), ("phone.heic", "thumbnail?size=fullsize"),
                       ("phone.heic", "thumbnail?size=preview")):
        print(rpc("Player.Open", {"item": {"file": u(name, tail)}}))
        time.sleep(8)
        report("picture %s %s" % (name, tail))
        rpc("Input.ExecuteAction", {"action": "stop"})
        time.sleep(2)
        LOG.clear()
    # the real thing: Kodi's own slideshow over a plug-in listing, as KodiPrism does it
    items = [["exact_4k", u("exact_4k.jpg", "original"), u("exact_4k.jpg", "thumbnail?size=thumbnail")],
             ["heic", u("phone.heic", "thumbnail?size=fullsize"), u("phone.heic", "thumbnail?size=thumbnail")]]
    json.dump(items, open(sys.argv[2], "w"))
    for a in ("plugin.image.immichprobe", "script.kpshot"):
        print(a, rpc("Addons.SetAddonEnabled", {"addonid": a, "enabled": True}))
    time.sleep(3)

    def builtin(cmd):
        print(cmd, rpc("Addons.ExecuteAddon", {"addonid": "script.kpshot", "params": [cmd], "wait": True}))
    LOG.clear()
    builtin('ActivateWindow(Pictures,"plugin://plugin.image.immichprobe/",return)')
    time.sleep(6)
    report("plug-in listing with thumbnails")
    builtin("SlideShow(plugin://plugin.image.immichprobe/)")
    for n in range(2):
        time.sleep(4)
        print(rpc("XBMC.GetInfoLabels", {"labels": ["Slideshow.Filename", "Slideshow.SlideIndex", "Slideshow.Resolution"]}),
              rpc("XBMC.GetInfoBooleans", {"booleans": ["Slideshow.IsActive", "Window.IsActive(slideshow)"]}))
        subprocess.run(["import", "-window", "root", "-resize", "480x", "-quality", "60", "/tmp/s%d.jpg" % n], check=False)
        print("B64 s%d %s" % (n, base64.b64encode(open("/tmp/s%d.jpg" % n, "rb").read()).decode()))
        rpc("Input.ExecuteAction", {"action": "nextpicture"})
    report("slideshow")
    rpc("Input.ExecuteAction", {"action": "stop"})
    time.sleep(3)
    LOG.clear()
    for tail in ("video/playback", "original"):
        print(rpc("Player.Open", {"item": {"file": u("clip.mp4", tail)}}))
        time.sleep(5)
        report("video " + tail)
        rpc("Input.ExecuteAction", {"action": "stop"})
        time.sleep(4)
        LOG.clear()


if __name__ == "__main__":
    main(sys.argv[1])
