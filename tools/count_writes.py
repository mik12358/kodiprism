#!/usr/bin/env python3
"""What is written to disk while browsing with KodiPrism in a REAL Kodi? (Kodi on :8080, needs inotifywait)

    python3 tools/count_writes.py <Kodi data folder>

Watches the folder while the same screens are opened three times, then during a slideshow.
"""
import collections
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"))
from drive_kodi import PLUGIN, builtin, rpc, settle, url  # noqa: E402


def main(data):
    log = tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False)
    w = subprocess.Popen(["inotifywait", "-m", "-r", "-q", "-e", "close_write,delete,moved_to,attrib", "--format", "%e|%w%f",
                          "--exclude", "kodi[.]log|/script[.]|__pycache__", data], stdout=log)
    time.sleep(4)
    pos = 0

    def report(what):
        nonlocal pos
        time.sleep(4)
        with open(log.name) as fh:
            fh.seek(pos)
            lines = fh.read().splitlines()
            pos = fh.tell()
        addon, kodi = collections.Counter(), collections.Counter()
        for line in lines:
            ev, _, path = line.partition("|")
            ev = ev.split(",")[0]
            if "addon_data/plugin.image.photoprism" in path:
                rel = path.split("addon_data/plugin.image.photoprism/")[-1]
                part = "/".join(rel.split("/")[:2]) + "/*" if rel.count("/") >= 2 else rel.split(".tmp")[0].split("_test_")[0]
                addon["%s %s" % (ev, part)] += 1
            else:
                kodi[path.replace(data, "").strip("/").split("/")[0 if "Thumb" not in path else 1]] += 1
        print("== writes, %s | KodiPrism: %d %s | Kodi: %s" % (what, sum(addon.values()), json.dumps(addon), json.dumps(kodi)), flush=True)

    albums = url(action="albums", type="album")
    for n in range(1, 4):
        builtin('ActivateWindow(Pictures,"%s",return)' % PLUGIN); settle(1)
        builtin("Container.Update(%s)" % albums); settle(2)
        builtin("Container.Update(%s)" % url(action="photos", title="All")); settle(2)
        report("menu + albums + all photos, time %d" % n)
        builtin("ActivateWindow(Home)")
        time.sleep(1)
    builtin("RunPlugin(%s)" % url(action="slideshow", order="oldest"))
    time.sleep(45)
    rpc("Input.ExecuteAction", {"action": "stop"})
    report("slideshow of 45 s")
    w.terminate()


if __name__ == "__main__":
    main(sys.argv[1])
