#!/usr/bin/env python3
"""Install an add-on's Python dependencies from the official Kodi repository into a Kodi home.

    python3 kodi_deps.py <addon.xml> <kodi home, e.g. ~/.kodi> [kodi version name, default omega]

Prints the ids it installed, one per line (they must then be enabled, e.g. with JSON-RPC Addons.SetAddonEnabled).
"""
import gzip
import io
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "kodiprism-ci"}), timeout=120) as r:
        return r.read()


def main(addon_xml, home, release="omega"):
    base = "https://mirrors.kodi.tv/addons/%s/" % release
    catalogue = {a.get("id"): a for a in ET.fromstring(gzip.decompress(get(base + "addons.xml.gz"))).findall("addon")}
    todo = [i.get("addon") for i in ET.parse(addon_xml).getroot().find("requires").findall("import")]
    done = []
    while todo:
        aid = todo.pop()
        if aid in done or aid.startswith("xbmc.") or aid not in catalogue:
            continue
        a = catalogue[aid]
        version = a.get("version")
        data = get("%s%s/%s-%s.zip" % (base, aid, aid, version))
        zipfile.ZipFile(io.BytesIO(data)).extractall(os.path.join(home, "addons"))
        done.append(aid)
        req = a.find("requires")
        if req is not None:
            todo += [i.get("addon") for i in req.findall("import")]
    print("\n".join(done))


if __name__ == "__main__":
    main(*sys.argv[1:])
