# Runs each argument as a Kodi built-in command: JSON-RPC has no ExecuteBuiltin, Addons.ExecuteAddon does.
import sys

import xbmc

for cmd in sys.argv[1:]:
    xbmc.log("kpshot: %s" % cmd, xbmc.LOGINFO)
    xbmc.executebuiltin(cmd)
