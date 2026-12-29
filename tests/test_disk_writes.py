"""KodiPrism writes to disk only what is new (the disk is often an SD card)."""
import os
import time

from support import PROFILE, SETTINGS, api_mod, cache, fresh, run


def snapshot():
    out = {}
    for root, _, files in os.walk(PROFILE):
        for f in files:
            if f != "debug.log":
                st = os.stat(os.path.join(root, f)); out[os.path.join(root, f)] = (st.st_mtime_ns, st.st_ino, st.st_size)
    return out


def test_opening_the_same_screens_again_writes_nothing():
    SETTINGS["cache_path"] = ""; fresh()
    pages = ["", "?action=albums&type=album", "?action=photos&title=All"]
    for q in pages:
        run(q)
    before = snapshot()
    for q in pages:
        run(q)
    assert snapshot() == before


def test_folder_check_writes_a_test_file_only_the_first_time(tmp_path, monkeypatch):
    path = str(tmp_path / "c"); cache.DiskCache(path)
    monkeypatch.setattr(cache, "open", lambda *a, **k: (_ for _ in ()).throw(AssertionError("written")), raising=False)
    assert cache.validate_dir(path)


def test_last_use_is_noted_once_an_hour(tmp_path):
    c = cache.DiskCache(str(tmp_path)); c.put_image("k", b"x"); p = c._path("img", "k", ".jpg"); now = time.time()
    os.utime(p, (now - 60, now - 60)); c.image_path("k"); assert os.stat(p).st_atime < now - 30
    os.utime(p, (now - 7200, now - 7200)); c.image_path("k"); assert os.stat(p).st_atime > now - 30


def test_a_slideshow_list_is_not_cached():
    SETTINGS["cache_path"] = ""; fresh(); run("?action=clear_cache"); before = snapshot()
    run("?action=photos&slideshow=1&order=oldest")
    assert [p for p in snapshot() if "meta" in p and p not in before] == []


def test_only_the_photo_fields_in_use_are_kept():
    slim = api_mod.PhotoPrism.slim({"UID": "u", "Hash": "h", "Details": {"Notes": "x" * 5000}, "Files": [{"Hash": "f", "Colors": "123"}]})
    assert slim == {"UID": "u", "Hash": "h", "Files": [{"Hash": "f"}]}


def test_photo_thumbnails_outlive_the_lists(tmp_path):
    """They are named after the photo's hash, so they cannot go out of date; album covers can."""
    c = cache.DiskCache(str(tmp_path), ttl_hours=24); old = time.time() - 3 * 86400
    for key in ("t|abc|tile_500", "album|uid|tile_500"):
        os.utime(c.put_image(key, b"x"), (old, old))
    c.evict()
    assert c.image_path("t|abc|tile_500") and not c.image_path("album|uid|tile_500")
    older = time.time() - 91 * 86400; p = c.put_image("t|abc|tile_500", b"x"); os.utime(p, (older, older))
    assert not c.image_path("t|abc|tile_500")
