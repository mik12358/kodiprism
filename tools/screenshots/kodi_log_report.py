#!/usr/bin/env python3
"""Fail if kodi.log shows the add-on crashing: a Python traceback or an error line from KodiPrism.

    python3 kodi_log_report.py <kodi.log>

Prints the Kodi version line and every add-on error/traceback/deprecation found, as GitHub annotations.
"""
import re
import sys

ADDON = re.compile(r"plugin\.image\.photoprism|kodiprism|resources/lib/", re.I)


def main(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    for line in lines:
        if "Starting Kodi" in line or "Using Release" in line or "Python version" in line.replace("python", "Python"):
            print(line)
    bad, dep = [], []
    for i, line in enumerate(lines):
        if "Traceback" in line or "EXCEPTION" in line:
            block = "\n".join(lines[i:i + 25])
            if ADDON.search(block):
                bad.append(block)
        elif ADDON.search(line) and re.search(r"\b(ERROR|error:)", line):
            bad.append(line)
        elif ADDON.search(line) and "deprecat" in line.lower():
            dep.append(line)
    for d in dep:
        print("::warning title=deprecation::" + d)
    for b in bad:
        print("::error title=add-on error::" + b.replace("\n", "%0A"))
    print("%d add-on errors, %d deprecation warnings" % (len(bad), len(dep)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1])
