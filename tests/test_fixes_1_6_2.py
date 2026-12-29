"""Regression tests for the 1.6.2 bug hunt (each bug was reproduced first: docs/knowledge.md section 25)."""
import os
import threading
import time
from urllib.parse import parse_qs, urlencode, urlparse

import pytest

from support import (DEAD, GOOD, HITS, KBCFG, KODI_SETTINGS, LOG, MODE, MONITOR, PQ, PROFILE, SCREEN, SETTINGS, WIN, api_mod,
                     cache, disp, fresh, fx, kodi, notes, plugin, run)


def age_session(seconds=3600):
    p = os.path.join(PROFILE, "session.json")
    os.utime(p, (time.time() - seconds,) * 2)


def flat(**kw):
    """Labels and URLs of the slideshow list."""
    run("?" + urlencode(dict(action="photos", slideshow="1", **kw)))
    return [(i[0], i[1]) for i in LOG["items"]]


@pytest.mark.parametrize("name,ok", [("RGB_D65_SRG_Rel_SRG", True), ("RGB_D65_SRG_Per_SRG", True), ("sRGB IEC61966-2.1", True),
                                     ("RGB_D65_DCI_Rel_SRG", False), ("RGB_D65_SRG_Rel_PeQ", False), ("Display P3", False), ("", False)])
def test_jpeg_xl_srgb_profile_name(name, ok):
    assert disp.is_srgb(name) is ok


def test_slideshow_includes_live_photos_and_raw():
    fresh(); run("?action=slideshow&album=a1")
    q = parse_qs(urlparse(LOG["builtin"][0][len("SlideShow("):].split(",")[0]).query)["q"]
    assert q == ["type:image|raw|live|animated|vector"]
    for given in ("type:video", "type:raw", "favorite:true type:live", "photo:true"):   # an explicit choice is respected
        run("?action=slideshow&q=" + given.replace(" ", "%20"))
        assert parse_qs(urlparse(LOG["builtin"][0][len("SlideShow("):].split(",")[0]).query)["q"] == [given]
    run("?action=slideshow&q=filetype:jxl")   # not a media filter
    assert "raw" in LOG["builtin"][0]


def test_live_photo_is_a_still_in_slideshows_and_a_clip_in_lists(monkeypatch):
    fresh()
    live = [{"UID": "l1", "Hash": "lh", "Title": "Live", "Type": "live",
             "Files": [{"Hash": "lh", "FileType": "jpg", "Primary": True}, {"Hash": "mov", "FileType": "mov", "Video": True}]}]
    monkeypatch.setattr(api_mod.PhotoPrism, "photos", lambda self, *a, **k: {"items": live, "rows": 2})
    assert "/api/v1/t/lh/" in flat()[0][1]
    run("?action=photos"); assert "action=play&hash=mov" in LOG["items"][-1][1]


def test_photo_with_several_files_is_listed_once():
    """The server pages by files, so photos are cut in two at page borders."""
    fresh(page_size="3", slideshow_limit="100"); MODE["stacks"] = True
    names, qs = [], "?action=photos"
    for _ in range(10):
        run(qs)
        names += [i[0] for i in LOG["items"] if i[0].startswith("Stack")]
        nxt = [i[1] for i in LOG["items"] if "Next" in i[0]]
        if not nxt:
            break
        qs = nxt[0][nxt[0].index("?"):]
    assert names == ["Stack s%d" % i for i in range(5)]


def test_slideshow_has_no_duplicates(monkeypatch):
    """Same border problem inside the slideshow list, which is read in blocks."""
    halves = [{"UID": "u", "Hash": "jpg", "Files": [{"Hash": "jpg", "FileType": "jpg"}]},
              {"UID": "u", "Hash": "jxl", "Files": [{"Hash": "jxl", "FileType": "jxl"}]}, {"Hash": "no-uid"}, {"Hash": "no-uid"}]
    out = api_mod.PhotoPrism.unique(halves)
    assert [p["Hash"] for p in out] == ["jpg", "no-uid", "no-uid"] and len(out[0]["Files"]) == 2
    assert len(halves[0]["Files"]) == 1, "the input is not modified"


def test_slideshow_does_not_download_thumbnails():
    fresh(); MODE["many"] = True; HITS["thumb"] = 0
    assert len(flat()) == 1250
    assert HITS["thumb"] <= 1, "only the size probe of the first picture"


def test_original_size_falls_back_for_files_kodi_cannot_show(monkeypatch):
    fresh(full_size="original")
    items = [{"UID": "1", "Hash": "a", "Type": "live", "Files": [{"Hash": "a", "FileType": "mov"}]},
             {"UID": "2", "Hash": "b", "Type": "image", "Files": [{"Hash": "b", "FileType": "jpg"}]}]
    monkeypatch.setattr(api_mod.PhotoPrism, "photos", lambda self, *a, **k: {"items": items, "rows": 2})
    urls = [u for _, u in flat()]
    assert "/t/a/" in urls[0] and "/fit_" in urls[0] and "/dl/b?" in urls[1]


BASE = "plugin://plugin.image.photoprism/"


@pytest.mark.parametrize("action,text,found", [("search_albums", "roma", "Città di Roma (22)"), ("search", "label:cat", "Photo 0")])
def test_back_to_search_results_does_not_ask_again(action, text, found):
    """Kodi runs the search entry again on Back (verified in a real Kodi): show the results, not the keyboard."""
    fresh(); SCREEN["Container.FolderPath"] = BASE; KBCFG["text"] = text; run("?action=" + action)
    assert found in [i[0] for i in LOG["items"]] and ("category", text) in LOG["text"]
    KBCFG["text"] = "asked again"
    for left in ("?action=photos&album=b3&title=x", "?action=albums&type=album&q=%s&offset=60" % text, "?action=" + action):
        SCREEN["Container.FolderPath"] = BASE + left; run("?action=" + action)
        assert found in [i[0] for i in LOG["items"]], left
    for fresh_start in (BASE, BASE + "?action=albums&type=album", "", "library://video/"):   # a new search does ask
        SCREEN["Container.FolderPath"] = fresh_start; run("?action=" + action)
        assert ("category", "asked again") in LOG["text"], fresh_start


def test_search_asks_once_when_the_session_has_expired(monkeypatch):
    fresh(); run("?action=albums"); asked = []
    monkeypatch.setattr(plugin.xbmc, "Keyboard", lambda *a: asked.append(1) or type("K", (), {
        "doModal": lambda s: None, "isConfirmed": lambda s: True, "getText": lambda s: "roma"})())
    MODE["expire"] = True; run("?action=search_albums")
    assert asked == [1] and "Città di Roma (22)" in [i[0] for i in LOG["items"]]


def test_on_this_day_is_worked_out_when_opened(monkeypatch):
    fresh(); monkeypatch.setattr(plugin.time, "localtime", lambda *a: time.struct_time((2030, 2, 7, 0, 0, 0, 0, 0, 0)))
    run("?action=on_this_day")
    assert PQ()[-1]["q"] == "month:2 day:7" and ("category", "On this day") in LOG["text"]


def test_dates_are_local():
    assert api_mod.PhotoPrism.taken({"TakenAt": "2024-07-09T22:30:00Z", "TakenAtLocal": "2024-07-10T00:30:00Z"})[:10] == "2024-07-10"
    assert api_mod.PhotoPrism.taken({"TakenAt": "2024-07-09T22:30:00Z"})[:10] == "2024-07-09" and api_mod.PhotoPrism.taken({}) == ""


def test_self_signed_https_urls_for_kodi():
    p = plugin.Plugin(["plugin://x/", "1", ""])
    p.api = api_mod.PhotoPrism("https://nas:2342", verify=False)
    assert p.kodi_url("https://nas:2342/api/v1/t/h/tok/fit_1920").endswith("/fit_1920|verifypeer=false")
    p.api.verify = True
    assert "|" not in p.kodi_url("https://nas:2342/x")
    p.api = api_mod.PhotoPrism("http://nas:2342", verify=False)
    assert "|" not in p.kodi_url("http://nas:2342/x")


def test_play_and_cached_lists_check_an_old_session():
    """After a restart PhotoPrism refuses picture tokens until the session is used."""
    fresh(); run("?action=photos"); n = len(PQ())
    MODE["restarted"] = True; run("?action=photos")
    age_session(); run("?action=photos")
    assert len(PQ()) == n and MODE["restarted"] is False, "listing from the cache, session refreshed"
    age_session(); MODE["restarted"] = True; run("?action=play&hash=h1")
    assert MODE["restarted"] is False and LOG["resolved"][0][0] is True
    HITS["session"] = 0; age_session(); MODE["expire"] = True; run("?action=play&hash=h1")
    assert HITS["session"] == 1 and LOG["resolved"][-1][0] is True and len(LOG["resolved"]) == 1, "expired: logged in again"


def test_refused_picture_token_ends_the_session():
    fresh(); run("?action=albums&type=moment")
    MODE["restarted"] = True
    p = plugin.Plugin(["plugin://x/", "1", ""]); p.connect(); p._prefetch = [("k", GOOD + "/api/v1/t/zz/prev/tile_500")]
    p.run_prefetch()
    assert p.api is None and not os.path.exists(os.path.join(PROFILE, "session.json"))


def test_placeholder_icons_are_not_cached():
    fresh(); MODE["svg_thumbs"] = True; run("?action=photos")
    MODE["svg_thumbs"] = False; run("?action=photos")
    assert all(i[2].startswith("http") for i in LOG["items"] if i[0].startswith("Photo")), "asked again, not served from the cache"


def test_listing_cache_is_per_account():
    fresh(); run("?action=photos"); n = len(PQ())
    SETTINGS["password"] = "S3cretPassw0rd"; run("?action=photos")
    assert len(PQ()) == n + 1


def test_login_redirect_is_explained():
    fresh(); MODE["redirect_login"] = "https://photos.example"; run("?action=albums")
    assert "redirects to https://photos.example" in notes() and LOG["end"] == [False]


def test_support_info_hides_server_and_user_in_log_lines():
    fresh(server_url="http://127.0.0.1:%d" % DEAD, username="michele"); run("?action=albums")
    run("?action=support_info"); txt = LOG["text"][-1][1]
    assert "refused" in txt and "127.0.0.1" not in txt and "michele" not in txt


def test_damaged_state_files():
    fresh()
    for name in ("session.json", "stats.json"):
        for bad in ("null", "[]", "", "{"):
            open(os.path.join(PROFILE, name), "w").write(bad)
            run("?action=albums"); assert LOG["end"] == [True] and "Unexpected" not in notes(), (name, bad)


def test_network_folder_is_not_a_cache_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert cache.validate_dir("smb://nas/share/photoprism_cache") is False and os.listdir(tmp_path) == []


def test_files_from_the_future_and_files_being_written(tmp_path):
    c = cache.DiskCache(str(tmp_path)); c.set_json("k", [1]); p = c._path("meta", "k", ".json")
    os.utime(p, (time.time() + 86400,) * 2)
    assert c.get_json("k", 600) is None and os.path.exists(p) and c.get_json("k") == [1]
    tmp = p + ".tmp1"; open(tmp, "w").close(); c.evict(); assert os.path.exists(tmp)


def test_prefetch_stops_when_kodi_quits(monkeypatch):
    fresh(); p = plugin.Plugin(["plugin://x/", "1", ""]); p.connect()
    gate = threading.Event()
    monkeypatch.setattr(p.api, "fetch_bytes", lambda url: gate.wait(5) and None)
    p._prefetch = [(str(i), "u") for i in range(50)]; MONITOR["ticks"] = 0
    t0 = time.time(); p.run_prefetch(); gate.set()
    assert time.time() - t0 < 2


def test_pan_zoom_guard_survives_a_quick_second_slideshow():
    """The service must wait for the second slideshow's window instead of restoring at once."""
    kodi(); clock = [100.0]
    mk = lambda: fx.Guard(plugin.xbmc.executeJSONRPC, PROFILE, plugin.Plugin(["x", "1", ""]).log, clock=lambda: clock[0])
    service = mk(); mk().prepare(); service.tick(True)
    clock[0] += 5; mk().prepare(); service.tick(False)          # closed and started again between two looks
    assert KODI_SETTINGS["slideshow.displayeffects"] is False
    service.tick(True); service.tick(False)
    assert KODI_SETTINGS["slideshow.displayeffects"] is True


def test_slideshow_starts_even_if_the_guard_cannot_write(monkeypatch):
    fresh(); WIN["kodiprism.service"] = "1"
    def boom(self, st): raise OSError("disk full")
    monkeypatch.setattr(fx.Guard, "_write", boom); run("?action=slideshow&order=newest")
    assert any(b.startswith("SlideShow(") for b in LOG["builtin"])
