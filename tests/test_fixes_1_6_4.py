"""Bugs found by the review for 1.6.4: each test failed before its fix."""
import json
import os

import pytest

import test_slideshow_time as T
from support import KODI_SETTINGS, LOG, MODE, PROFILE, SELECT, SETTINGS, api_mod, cache, fresh, fx, kodi, plugin, run

STAY, FX = fx.STAY_ID, fx.SETTING_ID


def test_pictures_that_arrive_slowly_are_not_taken_for_a_slow_box():
    kodi(); KODI_SETTINGS[STAY] = 3; clock = T.Clock()
    T.guard(clock).prepare(True, 60.0, 92.0, redraw=True); g = T.guard(clock, T.Pixel()); asked = set()
    for n in range(1, 40):
        end = clock.t + 5.0                    # PhotoPrism needs 5 s for every picture
        while clock.t < end:
            g.tick(True, "%d/99" % n, False, "59.98"); clock.t += 0.2
        asked.add(KODI_SETTINGS[STAY])
    assert asked == {3}
    g.tick(False)


def test_a_frame_rate_that_moves_a_little_is_not_followed():
    kodi(); clock = T.Clock(); T.guard(clock).prepare(True, 60.0, 92.0, redraw=True); g = T.guard(clock, T.Pixel()); seen = []
    for i in range(1200):
        g.tick(True, "%d/99" % (i // 6), False, "%.2f" % (40 if (i // 40) % 2 else 41.5)); clock.t += 1
        seen.append(KODI_SETTINGS[STAY])
    assert sum(1 for a, b in zip(seen, seen[1:]) if a != b) == 1
    g.tick(False)


class Monitor:
    def __init__(self, steps): self.steps = steps
    def abortRequested(self): return self.steps <= 0
    def waitForAbort(self, t): self.steps -= 1; return self.steps <= 0


@pytest.mark.parametrize("covered,effects", [(True, False), (False, True)])
def test_a_video_or_the_screensaver_does_not_end_the_slideshow(covered, effects):
    kodi(); clock = T.Clock(); T.guard(clock).prepare(True, 60.0, 92.0, redraw=True); pixel = T.Pixel(); g = T.guard(clock, pixel)
    g.restore = lambda real=g.restore: real() if g.seen_active or not first else True
    first, active, during = [1], iter([True, False, False, True]), []
    fx.service_loop(g, Monitor(5), lambda: next(active, True), lambda: during.append(KODI_SETTINGS[FX]) or ("1/9", False, "60"), lambda: covered)
    assert during[-1] is effects
    if covered:
        assert pixel.times == 2      # the slideshow window was closed: the pixel is added again
    del g.restore; g.restore()


def listing(**kw):
    fresh(**kw); return lambda q: (run(q), [i for i in LOG["items"]])[1]


def test_slideshow_from_a_photo_beyond_the_limit():
    show = listing(slideshow_limit="100"); MODE["many"] = True
    try:
        everything = [u for _, u, *_ in show("?action=photos&slideshow=1&order=newest")]
        assert len(everything) == 100 and not any("/t/mh150/" in u for u in everything)
        some = [u for _, u, *_ in show("?action=photos&slideshow=1&order=newest&begin=mh150")]
        assert "/t/mh150/" in some[0] and len(some) <= 100
        near = [u for _, u, *_ in show("?action=photos&slideshow=1&order=newest&begin=mh20")]
        assert near == everything
        gone = [u for _, u, *_ in show("?action=photos&slideshow=1&order=newest&begin=nothere")]
        assert gone == everything
    finally:
        MODE["many"] = False


def test_slideshow_from_here_starts_at_the_address_used_in_the_list():
    """With 'original', files Kodi cannot decode are asked as JPEG: also when they are the first picture."""
    fresh(full_size="original"); SELECT["value"] = 0; run("?action=slideshow&begin=h2&ft=heic")
    assert "/t/h2/prev/" in LOG["builtin"][0] and "begin%3Dh2" not in LOG["builtin"][0] and "begin=h2" in LOG["builtin"][0]
    fresh(full_size="original"); run("?action=slideshow&begin=h2&ft=jpg")
    assert 'beginslide="%s/api/v1/dl/h2' % SETTINGS["server_url"] in LOG["builtin"][0]


def test_a_strange_app_password_gets_a_clear_message():
    with pytest.raises(api_mod.AuthError):
        api_mod.PhotoPrism("http://127.0.0.1:9").login_token("pass\u20acword")


def test_a_disk_that_cannot_be_written_only_disables_the_cache(tmp_path):
    f = tmp_path / "f"; f.write_text("x"); c = cache.DiskCache(str(f / "sub"))
    c.set_json("k", 1); assert c.enabled is False and c.get_json("k") is None and c.evict() == 0


def test_session_file_is_replaced_in_one_step(monkeypatch):
    fresh(); run("?action=photos"); path = os.path.join(PROFILE, "session.json"); seen = []
    real = plugin.json.dump
    monkeypatch.setattr(plugin.json, "dump", lambda *a, **k: (seen.append(json.load(open(path))["fp"]), real(*a, **k)))
    p = plugin.Plugin(["x", "1", ""]); p._save_session(p.connect())
    assert seen and oct(os.stat(path).st_mode)[-3:] == "600" and [f for f in os.listdir(PROFILE) if f.startswith("session.json.")] == []


def test_empty_folder_list_says_so(monkeypatch):
    fresh(); monkeypatch.setattr(api_mod.PhotoPrism, "albums", lambda *a, **k: {"items": [], "rows": 0})
    run("?action=albums&type=moment"); assert LOG["notes"]


def test_errors_in_the_main_menu_close_the_folder(monkeypatch):
    fresh(); monkeypatch.setattr(plugin, "L", lambda key: 1 / 0)
    with pytest.raises(ZeroDivisionError):      # the message itself fails too here: at least nothing is left half open
        run("")
    monkeypatch.undo(); fresh(); monkeypatch.setattr(plugin.Plugin, "_first_run_prompt", lambda self: 1 / 0)
    run(""); assert LOG["end"] == [False] and LOG["notes"]


def test_slideshow_pictures_carry_no_info_tag(monkeypatch):
    """Kodi downloads a picture with an info tag twice, the second time with the screen standing still."""
    fresh(); used = []; real = plugin.xbmcgui.ListItem.getPictureInfoTag
    monkeypatch.setattr(plugin.xbmcgui.ListItem, "getPictureInfoTag", lambda s: used.append(1) or real(s))
    run("?action=photos&slideshow=1&order=newest"); assert LOG["items"] and not used
    fresh(); run("?action=photos"); assert used
