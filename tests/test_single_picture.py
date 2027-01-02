"""Opening one photo (not a slideshow), and the thumbnail view of photo lists."""
import pytest

import test_slideshow_time as T
from support import SETTINGS, disp as display, fresh, fx, kodi, plugin, run


class Monitor:
    def __init__(self, steps): self.steps, self.waits = steps, []
    def abortRequested(self): return len(self.waits) >= self.steps
    def waitForAbort(self, t): self.waits.append(t); return False


def watch(actives, ours=True, near=True):
    pixel, seen, it = T.Pixel(), [], iter(actives)
    g = T.guard(T.Clock(), pixel); m = Monitor(len(actives))
    real = m.waitForAbort
    m.waitForAbort = lambda t: seen.append(pixel.shown) or real(t)
    fx.service_loop(g, m, lambda: next(it), is_ours=lambda: ours, is_near=lambda: near)
    return seen, pixel, m.waits


def test_a_photo_opened_alone_keeps_the_screen_busy_until_it_is_closed():
    kodi(); seen, pixel, waits = watch([False, True, True, False, True])
    assert seen == [False, True, True, False, True] and pixel.times == 2 and not pixel.shown
    assert waits == [0.3, 1, 1, 0.3, 1]


def test_pictures_of_others_are_left_alone():
    kodi(); seen, pixel, _ = watch([True, True], ours=False); assert pixel.times == 0
    assert watch([False, False], near=False)[2] == [1, 1]


class Vfs:
    def __init__(self, views): self.views = views
    def listdir(self, p): return ["media", "xml"], []
    def exists(self, p): return p.endswith("/xml/MyPics.xml")
    def File(self, p): return self
    def read(self): return "<window><views>%s</views></window>" % self.views
    def close(self): pass


def test_skin_has_view():
    assert display.skin_has_view(Vfs("50,52, 500"), 500) and not display.skin_has_view(Vfs("50,5001"), 500)
    assert not display.skin_has_view(type("V", (Vfs,), {"exists": lambda s, p: False})(""), 500)


@pytest.mark.parametrize("query,change,expected", [
    ("?action=photos&title=All", {}, 1),
    ("?action=photos&slideshow=1", {}, 0),
    ("?action=albums&type=album", {}, 0),
    ("?action=photos&title=All", {"setting": "false"}, 0),
    ("?action=photos&title=All", {"window": False}, 0),
    ("?action=photos&title=All", {"wall": True}, 0),
    ("?action=photos&title=All", {"late": 3}, 3),
    ("?action=photos&title=All", {"late": 99}, 5),
    ("?action=photos&title=All", {"views": "50"}, 0),
    ("?action=photos&title=All", {"path": "elsewhere"}, 0)])
def test_photo_lists_open_as_thumbnails(monkeypatch, query, change, expected):
    fresh(); SETTINGS["photo_thumbnails"] = change.get("setting", "true"); done = []
    vfs = Vfs(change.get("views", "50,500"))
    for n in ("listdir", "exists", "File"):
        monkeypatch.setattr(plugin.xbmcvfs, n, getattr(vfs, n), raising=False)
    monkeypatch.setattr(plugin.xbmc, "sleep", lambda ms: None, raising=False)
    monkeypatch.setattr(plugin.xbmc, "getCondVisibility",
                        lambda c: change.get("window", True) if "pictures" in c else "images" in c or
                        ("500" in c and bool(change.get("wall") or len(done) >= change.get("late", 1))))
    label = plugin.xbmc.getInfoLabel
    monkeypatch.setattr(plugin.xbmc, "getInfoLabel", lambda k: change.get("path", "plugin://plugin.image.photoprism/" + query) if k == "Container.FolderPath" else label(k))
    monkeypatch.setattr(plugin.xbmc, "executebuiltin", lambda c, *a: done.append(c))
    run(query); assert done.count("Container.SetViewMode(500)") == expected
