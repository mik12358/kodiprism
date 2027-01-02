"""One photo opened from a list (resources/lib/viewer.py)."""
import pytest

import test_slideshow_time as T
from support import api_mod, fresh, plugin, run
from resources.lib import viewer

OURS = viewer.BASE + "?action=photos"
PHOTO = "http://pp/api/v1/t/h/tok/fit_4096|verifypeer=false"


class Api:
    def __init__(self, status=200, ms=50): self.r = {"status": status, "ms": ms, "bytes": 1, "data": b""}; self.urls = []
    def fetch_sample(self, url, head=0): self.urls.append(url); return self.r


class Plugin:
    def __init__(self, api=None, changed=False): self.api, self.changed, self.kept = api, changed, 0
    def connect(self): return self.api
    def keep_session(self): self.kept += 1; return self.changed


def make(p, folder=OURS, item=PHOTO):
    clock = T.Clock(); said, refreshed = [], []
    log = type("Log", (), {n: lambda self, m: None for n in ("debug", "info", "warning")})()
    v = viewer.Viewer(log, lambda: p, lambda k: folder if "Folder" in k else item, said.append, lambda: refreshed.append(1),
                      start=lambda f: f(), clock=clock)
    return v, clock, said, refreshed


def test_an_open_list_uses_the_session_once_a_minute():
    p = Plugin(); v, clock, _, refreshed = make(p)
    for _ in range(300):
        v.browsing(); clock.t += 0.3
    assert p.kept == 2 and not refreshed
    p = Plugin(changed=True); v, _, _, refreshed = make(p); v.browsing(); assert refreshed == [1]
    p = Plugin(); make(p, folder="plugin://other/")[0].browsing(); assert p.kept == 0


@pytest.mark.parametrize("status,ms,said,kept", [(403, 9, ["open_again"], 2), (0, 9000, ["photo_late"], 1),
                                                 (200, 5000, ["photo_late"], 1), (200, 50, [], 1)])
def test_a_photo_that_does_not_appear_is_explained_once(status, ms, said, kept):
    p = Plugin(Api(status, ms)); v, clock, told, _ = make(p); v.browsing()
    for _ in range(40):
        v.opened(False); clock.t += 0.3
    assert told == said and p.api.urls == [PHOTO.split("|")[0]] and p.kept == kept


def test_a_photo_that_appears_needs_nothing():
    p = Plugin(Api()); v, clock, told, _ = make(p); v.browsing(); v.opened(False); clock.t += 3; v.opened(True); clock.t += 30
    v.opened(False); clock.t += 30; v.opened(False)
    assert not told and not p.api.urls


def test_the_server_being_off_does_not_stop_the_service():
    v, clock, _, _ = make(None); v.browsing(); assert not v.busy


def test_keep_session(monkeypatch):
    fresh(); run("?action=photos"); p = plugin.Plugin(["x", "-1", ""], quiet=True)
    assert p.keep_session() is False
    p.api.preview_token = "old"; assert p.keep_session() is True
    calls, real = [], api_mod.PhotoPrism.refresh_config

    def refused(self):
        calls.append(1)
        if len(calls) == 1:
            raise api_mod.AuthError("gone")
        return real(self)
    monkeypatch.setattr(api_mod.PhotoPrism, "refresh_config", refused)
    p.keep_session(); assert calls and p.api is not None


def test_thumbnails_wait_while_a_photo_is_open(monkeypatch):
    fresh(); run("?action=clear_cache"); opened = [True] * 4; got = []
    monkeypatch.setattr(plugin.xbmc, "getCondVisibility", lambda c: bool(opened and opened.pop()) if "slideshow" in c else False)
    monkeypatch.setattr(plugin.time, "sleep", lambda s: None)
    monkeypatch.setattr(api_mod.PhotoPrism, "fetch_bytes", lambda self, u: got.append(list(opened)))
    run("?action=photos"); assert got and got[0] == []


def test_a_refused_login_is_not_repeated_every_minute():
    class Refused(Plugin):
        def keep_session(self): self.kept += 1; raise api_mod.AuthError("wrong password")
    p = Refused(); v, clock, _, _ = make(p)
    for _ in range(890):
        v.browsing(); clock.t += 1
    assert p.kept == 1


def test_a_placeholder_is_reported():
    p = Plugin(Api()); p.api.r["type"] = "image/svg+xml"; v, clock, told, _ = make(p); v.browsing()
    for _ in range(20):
        v.opened(False); clock.t += 1
    assert told == ["photo_late"]
