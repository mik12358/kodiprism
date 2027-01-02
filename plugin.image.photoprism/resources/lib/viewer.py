# -*- coding: utf-8 -*-
"""One photo opened from a list: keep its address valid, and say why when it does not appear.

Kodi opens the address in the list by itself, the add-on is not asked. PhotoPrism refuses it when it was restarted (or the
session ended) after the list was made, and Kodi then shows a black screen without a word. So, while one of our lists is
open, the background service uses the session once a minute, which is all PhotoPrism needs to accept the address again.
"""
import threading
import time

from resources.lib.api import AuthError

BASE = "plugin://plugin.image.photoprism/"
EVERY = 60      # seconds between two uses of the session while a list is open
PAUSE = 900     # after a refused login: PhotoPrism blocks who insists
PATIENCE = 4    # seconds of black before looking for the reason


def in_background(fn):
    t = threading.Thread(target=fn)
    t.daemon = True
    t.start()


class Viewer(object):
    def __init__(self, log, connect, label, tell, refresh_list, start=in_background, clock=time.time):
        """connect() -> plugin.Plugin; label(name) -> Kodi info label; tell(string key); refresh_list()."""
        self.log, self.connect, self.label, self.tell = log, connect, label, tell
        self.refresh_list, self.start, self.clock = refresh_list, start, clock
        self.last, self.every = None, EVERY
        self.picture = ""       # address of the photo focused in our list
        self.since = None       # black since
        self.busy = False

    def _run(self, fn, *args):
        if self.busy:
            return
        self.busy = True

        def job():
            try:
                fn(*args)
            except AuthError as e:
                self.every = PAUSE
                self.log.warning("Photo viewer: %s" % e)
            except Exception as e:  # noqa: BLE001 - never stop the service; the server may just be off
                self.log.debug("Photo viewer: %s: %s" % (e.__class__.__name__, e))
            finally:
                self.busy = False
        self.start(job)

    def browsing(self):
        """Kodi's picture window is open (no photo on the screen)."""
        self.since = None
        if not self.label("Container.FolderPath").startswith(BASE):
            self.picture = ""
            return
        item = self.label("ListItem.FileNameAndPath")
        self.picture = item if "/api/v1/" in item else ""
        if self.last is None or abs(self.clock() - self.last) >= self.every:
            self.last, self.every = self.clock(), EVERY
            self._run(self._use_session)

    def _use_session(self):
        if self.connect().keep_session() and self.label("Container.FolderPath").startswith(BASE):
            self.log.info("PhotoPrism gave new picture addresses: reading the open list again")
            self.refresh_list()

    def opened(self, shown):
        """A photo was opened; shown: it is on the screen."""
        if shown or not self.picture:
            self.picture, self.since = "", None
        elif self.since is None:
            self.since = self.clock()
        elif self.clock() - self.since >= PATIENCE:
            picture, self.picture = self.picture, ""
            self._run(self._explain, picture)

    def _explain(self, picture):
        plugin = self.connect()
        res = plugin.connect().fetch_sample(picture.split("|")[0], head=1024)
        self.log.warning("Photo still not on the screen after %d s: PhotoPrism answered %s in %d ms (%s bytes, %s)" % (
            PATIENCE, "HTTP %d" % res["status"] if res["status"] else "nothing", res["ms"], res["bytes"], res.get("type") or "-"))
        drawn = not (res.get("type") or "").startswith("image/svg")  # PhotoPrism's answer when it has no such picture
        if res["status"] in (401, 403):
            plugin.keep_session()
            self.tell("open_again")
        elif res["status"] not in (200, 206) or res["ms"] > 2000 or not drawn:
            self.tell("photo_late")
