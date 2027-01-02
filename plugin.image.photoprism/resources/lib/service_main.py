# -*- coding: utf-8 -*-
"""Body of the KodiPrism background service (service.py is only a thin entry point)."""
import os
from typing import Any

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import slideshow_fx, viewer
from resources.lib.logger import AddonLog

SLIDESHOW_WINDOW = 12007
PIXEL = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "media", "pixel.png"))


class Redraw(object):
    """One almost transparent pixel in the corner of the slideshow, fading for ever. Kodi redraws only that pixel, but
    has to wait for the screen at every frame, and so counts the display time right (see slideshow_fx)."""
    ANIMATION = [("conditional", "effect=fade start=100 end=60 time=2000 pulse=true condition=true")]

    def __init__(self, log):
        self.log = log
        self.window: Any = None
        self.pixel: Any = None

    def on(self):
        self.off()
        try:
            window = xbmcgui.Window(SLIDESHOW_WINDOW)
            pixel = xbmcgui.ControlImage(0, 0, 1, 1, PIXEL)
            window.addControl(pixel)
            pixel.setAnimations(self.ANIMATION)
        except Exception as e:  # noqa: BLE001 - whatever Kodi raises, the slideshow goes on with the other method
            self.log.warning("Cannot add a control to the slideshow (%s): correcting the display time instead" % e)
            xbmcgui.Window(10000).clearProperty(slideshow_fx.REDRAW_PROP)
            return False
        self.window, self.pixel = window, pixel
        return True

    def off(self):
        if self.pixel is not None:
            try:
                self.window.removeControl(self.pixel)
            except Exception as e:  # noqa: BLE001 - e.g. the window has gone
                self.log.debug("Slideshow pixel not removed: %s" % e)
        self.window = self.pixel = None


def make_plugin():
    """The add-on itself, with the settings as they are now (an Addon object keeps those of its creation)."""
    from resources.lib import plugin  # here: loading it takes time and memory, and many sessions never need it
    plugin.ADDON = xbmcaddon.Addon()
    return plugin.Plugin([viewer.BASE, "-1", ""], quiet=True)


def tell(key):
    from resources.lib import plugin
    plugin.notify(plugin.L(key), error=False)


def run():
    addon = xbmcaddon.Addon()
    profile = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    log = AddonLog(addon.getAddonInfo("id"), profile, addon.getSetting("debug_log") == "true")
    guard = slideshow_fx.Guard(xbmc.executeJSONRPC, profile, log, redraw=Redraw(log))
    home = xbmcgui.Window(10000)
    home.setProperty(slideshow_fx.SERVICE_PROP, "1")
    home.setProperty(slideshow_fx.REDRAW_PROP, "1")
    try:
        slideshow_fx.service_loop(guard, xbmc.Monitor(),
                                  lambda: xbmc.getCondVisibility("Window.IsActive(slideshow)"),
                                  lambda: (xbmc.getInfoLabel("Slideshow.SlideIndex"),
                                           xbmc.getCondVisibility("Slideshow.IsPaused"),
                                           xbmc.getInfoLabel("System.FPS")),
                                  lambda: xbmc.getCondVisibility("Window.IsActive(fullscreenvideo) | "
                                                                 "Window.IsActive(screensaver) | System.ScreenSaverActive"),
                                  lambda: "/api/v1/" in xbmc.getInfoLabel("Slideshow.Path"),
                                  lambda: xbmc.getCondVisibility("Window.IsActive(pictures)"),
                                  viewer.Viewer(log, make_plugin, xbmc.getInfoLabel, tell,
                                                lambda: xbmc.executebuiltin("Container.Refresh")))
    finally:
        home.clearProperty(slideshow_fx.SERVICE_PROP)
        home.clearProperty(slideshow_fx.REDRAW_PROP)
