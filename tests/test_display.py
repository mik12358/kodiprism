"""Picture size and colour (1.4.0): header reader, Kodi interface size, auto size, PhotoPrism limits, the check screen."""
import json, os, struct

import pytest
from hypothesis import given, settings, strategies as st

from support import (LOG, HITS, PICS, SCREEN, KODI_SETTINGS, PROFILE, WIN, SETTINGS, SVG, disp, make_jpeg, make_png,
                     icc_profile, check, run, fresh, read_log)

info = disp.image_info


# ---------- header reader ----------

def test_jpeg_header():
    i = info(make_jpeg(3840, 2160))
    check((i["format"], i["width"], i["height"], i["progressive"], i["icc"], i["chroma"]) ==
          ("jpeg", 3840, 2160, True, None, "4:2:0"), "progressive JPEG: size, no profile, 4:2:0 %s" % i)
    i = info(make_jpeg(4096, 2731, icc="Display P3", progressive=False, pad=30000))
    check((i["width"], i["height"], i["progressive"], i["icc"]) == (4096, 2731, False, "Display P3"),
          "baseline JPEG after a 30 KB segment, ICC profile split over two APP2 chunks: %s" % i)
    check(info(make_jpeg(1, 65535))["height"] == 65535, "largest JPEG height")
    check(info(b"\xff\xd8\xff\xe0\x00\x10JFIF")["width"] == 0, "truncated JPEG: size unknown (0), no exception")


def test_png_svg_heic_and_others():
    i = info(make_png(3840, 2160, icc="Adobe RGB (1998)"))
    check((i["format"], i["width"], i["height"], i["icc"]) == ("png", 3840, 2160, "Adobe RGB (1998)"), "PNG with iCCP: %s" % i)
    check(info(make_png(10, 20))["icc"] is None, "PNG without profile")
    check(info(SVG)["format"] == "svg" and info(b'<?xml version="1.0"?>\n<svg/>')["format"] == "svg", "SVG placeholder recognised")
    check(info(b"\0\0\0\x18ftypheic\0\0\0\0mif1heic")["format"] == "heic", "HEIC recognised")
    check(info(b"\0\0\0\x1cftypavif")["format"] == "avif", "AVIF recognised")
    check(info(b"GIF89a\x10\x00\x20\x00")[ "width"] == 16, "GIF size")
    check(info(b"<html>error</html>")["format"] == "unknown" and info(b"") is None, "anything else: unknown / None")


def test_icc_names():
    check(disp._icc_description(icc_profile("sRGB IEC61966-2.1")) == "sRGB IEC61966-2.1", "ICC v2 desc tag")
    mluc_name = "Display P3".encode("utf-16-be")
    mluc = b"mluc" + b"\0" * 4 + struct.pack(">II", 1, 12) + b"enUS" + struct.pack(">II", len(mluc_name), 28) + mluc_name
    prof = struct.pack(">I", 144 + len(mluc)) + b"\0" * 124 + struct.pack(">I", 1) + struct.pack(">4sII", b"desc", 144, len(mluc)) + mluc
    check(disp._icc_description(prof) == "Display P3", "ICC v4 mluc desc tag")
    check(disp._icc_description(b"junk") == "", "unreadable profile -> ''")
    check(disp.is_srgb("sRGB IEC61966-2.1") and disp.is_srgb("s RGB") and not disp.is_srgb("Display P3") and not disp.is_srgb(None),
          "is_srgb")


def test_real_encoders():
    """Files written by a real encoder (Pillow), not only by the test helper."""
    Image = pytest.importorskip("PIL.Image")
    import io
    for fmt, kw in (("JPEG", {"quality": 85}), ("JPEG", {"progressive": True, "subsampling": 0}), ("PNG", {})):
        buf = io.BytesIO(); Image.new("RGB", (3840, 2160), (40, 90, 160)).save(buf, fmt, **kw)
        i = info(buf.getvalue()[:65536])
        check((i["width"], i["height"]) == (3840, 2160), "Pillow %s %s: size read from the first 64 KB: %s" % (fmt, kw, i))
    buf = io.BytesIO(); Image.new("RGB", (64, 48)).save(buf, "JPEG", icc_profile=icc_profile("Display P3"))
    check(info(buf.getvalue())["icc"] == "Display P3", "Pillow JPEG with embedded profile")


@settings(max_examples=300, deadline=None)
@given(st.integers(1, 65535), st.integers(1, 65535), st.booleans(), st.integers(0, 40000))
def test_jpeg_size_property(w, h, prog, pad):
    i = info(make_jpeg(w, h, progressive=prog, pad=pad))
    assert (i["width"], i["height"]) == (w, h)


@settings(max_examples=300, deadline=None)
@given(st.binary(max_size=300), st.integers(0, 200))
def test_never_raises(junk, cut):
    for data in (junk, b"\xff\xd8\xff" + junk, b"\x89PNG\r\n\x1a\n" + junk, make_jpeg(100, 50, icc="x")[:cut] + junk):
        i = info(data)
        assert i is None or (i["width"] >= 0 and i["height"] >= 0)


# ---------- Kodi interface size, PhotoPrism sizes ----------

def test_gui_size_matches_kodi_21():
    g = disp.gui_size
    cases = [((3840, 2160, 60, 0), (3840, 2160)), ((3840, 2160, 60, 1), (1280, 720)), ((3840, 2160, 60, 2), (1280, 720)),
             ((3840, 2160, 30, 2), (1920, 1080)), ((3840, 2160, 60, 3), (1920, 1080)), ((3840, 2160, 60, 4), (1920, 1080)),
             ((3840, 2160, 30, 4), (3840, 2160)), ((3840, 2160, 24, 3), (1920, 1080)), ((1920, 1080, 60, 3), (1920, 1080)),
             ((1920, 1080, 60, 1), (1920, 1080)), ((0, 0, 60, 0), (1920, 1080)), ((3840, 2160, 60, None), (3840, 2160)),
             ((3840, 2160, 60, "x"), (3840, 2160))]
    wrong = [(a, want, g(*a)) for a, want in cases if g(*a) != want]
    check(not wrong, "gui_size follows DRMUtils::GetResolutionInfo (limit applies only above 1920x1080) %s" % wrong)
    check(disp.parse_mode("3840x2160 @ 59.940060 Hz - Full screen") == (3840, 2160, 59.94006) and
          disp.parse_mode("") == (0, 0, 0.0) and disp.parse_mode("1920x1080 - Windowed") == (1920, 1080, 0.0), "parse_mode")


def test_pick_and_serve():
    p = disp.pick_fit
    check([p(1280, 720), p(1920, 1080), p(1920, 1200), p(2560, 1440), p(3840, 2160), p(7680, 4320), p(9999, 9999)] ==
          ["fit_1280", "fit_1920", "fit_1920", "fit_2560", "fit_4096", "fit_7680", "fit_7680"],
          "auto: smallest public fit size covering the interface, else the largest")
    only = [{"size": "fit_1920", "w": 1920, "h": 1200}, {"size": "tile_500", "w": 500, "h": 500}, {"size": "fit_2560", "w": 2560, "h": 1600}]
    check(p(3840, 2160, only) == "fit_2560" and p(1920, 1080, [{"bad": 1}]) == "fit_1920", "server list used; junk ignored")
    s = disp.served_size
    check([s("fit_4096", 1920), s("fit_3840", 1920), s("fit_3840", 2560), s("fit_4096", 4096), s("fit_4096", 0),
           s("fit_7680", 5000), s("original", 720), s("fit_1920", 720)] ==
          ["fit_1920", "fit_1920", "fit_2560", "fit_4096", "fit_4096", "fit_4096", "original", "fit_720"],
          "served_size mirrors PhotoPrism's reduction to the largest public size within thumbLimit")
    e = disp.expected_dims
    check([e("fit_4096", 6000, 4000), e("fit_3840", 6000, 3375), e("fit_1920", 4000, 3000), e("fit_4096", 3840, 2160),
           e("fit_1920", 3000, 4000), e("x", 1, 1)] ==
          [(4096, 2731), (3840, 2160), (1600, 1200), (3840, 2160), (900, 1200), (0, 0)], "expected thumbnail sizes (never upscaled)")
    check(disp.texture_mb(3840, 2160) == 31.6 and disp.texture_mb(1920, 1080) == 7.9, "texture memory RGBA")


# ---------- the add-on ----------

def k4(limit=0, hz="60.000000", restarted=True):
    SCREEN.update({"System.ScreenMode": "3840x2160 @ %s Hz - Full screen" % hz, "System.ScreenWidth": "3840",
                   "System.ScreenHeight": "2160"})
    KODI_SETTINGS["videoscreen.limitguisize"] = limit
    if restarted:   # Kodi renders what the settings give
        SCREEN["_gui"] = disp.gui_size(3840, 2160, float(hz), limit)


def image_urls():
    return [i[1] for i in LOG["items"] if "/t/" in i[1] and "/fit_" in i[1]]


def test_auto_size_follows_the_interface():
    fresh(full_size="auto"); run("?action=photos")
    check(image_urls() and all(u.endswith("/fit_1920") for u in image_urls()), "auto on a 1080p interface -> fit_1920 (as before)")
    k4(); fresh(full_size="auto"); run("?action=photos")
    check(all(u.endswith("/fit_4096") for u in image_urls()), "auto on a 4K interface -> fit_4096")
    k4(limit=3); fresh(full_size="auto"); run("?action=photos")
    check(all(u.endswith("/fit_1920") for u in image_urls()), "4K output but GUI limited to 1080 -> fit_1920")
    k4(); fresh(full_size="fit_2560"); run("?action=photos")
    check(all(u.endswith("/fit_2560") for u in image_urls()), "a fixed size is kept")
    k4(); SETTINGS.pop("full_size"); fresh(); run("?action=photos")
    check(all(u.endswith("/fit_4096") for u in image_urls()), "no value stored -> the default is auto")
    SCREEN.update({"System.ScreenMode": "", "System.ScreenWidth": "", "System.ScreenHeight": ""}); KODI_SETTINGS.pop("videoscreen.limitguisize"); SCREEN.pop("_gui", None)
    fresh(full_size="auto"); run("?action=photos")
    check(all(u.endswith("/fit_1920") for u in image_urls()), "Kodi reports nothing, setting unreadable -> 1080p assumed")


def test_slideshow_measures_its_first_picture():
    k4(); fresh(full_size="auto", debug_log="true"); PICS["orig"]["h0"] = (6000, 4000)
    run("?action=photos&slideshow=1&order=newest&q=type%3Aimage")
    rng = [r for size, r in HITS["fit"] if r]
    check(rng == ["bytes=0-131071"], "one small Range request for the first picture: %s" % HITS["fit"])
    st = json.load(open(os.path.join(PROFILE, "stats.json")))["last_picture"]
    check(st["size"] == "fit_4096" and st["got"] == "1800x1200" and st["expected"] == "4096x2731" and st["http"] == 206,
          "stats: asked fit_4096, PhotoPrism (thumbLimit 1920) sent fit_1920 = 1800x1200: %s" % st)
    check("reduced by PhotoPrism" in read_log(), "warning in the add-on log")
    PICS["limit"] = 7680; fresh(full_size="auto"); PICS["orig"]["h0"] = (6000, 4000)
    run("?action=photos&slideshow=1&order=newest&q=type%3Aimage")
    st = json.load(open(os.path.join(PROFILE, "stats.json")))["last_picture"]
    check(st["got"] == "4096x2731" and "reduced" not in read_log(), "server allows it: the full size arrives, no warning %s" % st)
    run("?action=support_info")
    check("last picture 4096x2731 of fit_4096" in LOG["text"][-1][1] and "interface 3840x2160" in LOG["text"][-1][1],
          "Support info shows the interface and the last measured picture")


def test_no_probe_for_normal_lists_or_videos_only():
    fresh(); run("?action=photos")
    check(not [r for s, r in HITS["fit"] if r], "browsing a list does not download anything big")


def verdict(text):
    return text.split("VERDICT", 1)[1]


def test_check_display_default_photoprism():
    k4(); fresh(full_size="auto"); PICS["orig"].update(h0=(6000, 4000), h2=(6000, 4000), h3=(4000, 6000))
    WIN["kodiprism.service"] = "1"
    run("?action=check_display")
    t = LOG["text"][-1][1]
    check("Interface drawn at: 3840x2160" in t and "fit_4096 (smallest PhotoPrism size covering 3840x2160)" in t and
          "fit_4096 requests are answered with: fit_1920" in t, "report: interface, chosen size, predicted reduction")
    check("fit_4096  1800x1200 JPEG" in t and "<- expected 4096x2731" in t, "measured pictures, with the expected size")
    v = verdict(t)
    check("PHOTOPRISM_THUMB_SIZE=4096" in v and "PHOTOPRISM_THUMB_UNCACHED=true" in v and "[WARN]" in v and "[OK]" not in v,
          "fixes for PhotoPrism are spelled out")
    check("Options: not readable" in t and "prev" not in t.replace("preview", "") and "dl" not in t.split(), "no options, no tokens")


def test_check_display_good_chain():
    k4(); fresh(full_size="auto"); PICS.update(limit=7680, uncached=True); PICS["orig"].update(h0=(6000, 4000))
    PICS["options"] = {"ThumbLibrary": "vips", "ThumbColor": "auto", "ThumbSize": 1920, "ThumbUncached": True,
                       "ThumbSizeUncached": 7680, "AdminPassword": "secret"}
    WIN["kodiprism.service"] = "1"
    run("?action=check_display")
    t = LOG["text"][-1][1]
    check("ThumbUncached=True" in t and "secret" not in t, "server options shown (only the picture ones)")
    check("[OK] Pictures arrive at up to 4096x" in verdict(t) and "[WARN]" not in verdict(t), "all good -> OK: %s" % verdict(t))


def test_check_display_problems():
    k4(limit=3); fresh(full_size="fit_3840"); PICS["limit"] = 4096; PICS["orig"].update(h0=(6000, 4000))
    KODI_SETTINGS["slideshow.displayeffects"] = True
    SETTINGS["disable_pan_zoom"] = "false"
    run("?action=check_display")
    v = verdict(LOG["text"][-1][1])
    for want in ("Set GUI resolution limit -> Unlimited", "placeholder icon", "PHOTOPRISM_THUMB_UNCACHED=true",
                 "never pre-generates fit_3840", "Pan and zoom is on"):
        check(want in v, "problem reported: %s" % want)
    k4(); fresh(full_size="auto"); PICS.update(limit=7680); PICS["icc"]["h0"] = "Display P3"; run("?action=check_display")
    check("'Display P3'" in verdict(LOG["text"][-1][1]) and "profile: Display P3" in LOG["text"][-1][1], "colour profile reported")
    fresh(full_size="fit_1920"); run("?action=check_display")
    check("fit_1920 is smaller than the 3840x2160 interface" in verdict(LOG["text"][-1][1]), "fixed size below a 4K interface")
    SCREEN.update({"System.ScreenMode": "1920x1080 @ 60.000000 Hz", "System.ScreenWidth": "1920", "System.ScreenHeight": "1080"})
    SCREEN.pop("_gui", None)
    fresh(full_size="original"); run("?action=check_display")
    v = verdict(LOG["text"][-1][1])
    check("Kodi outputs 1920x1080" in v and "Settings > System > Display > Resolution -> 3840x2160p" in v and
          "no colour conversion" in v, "1080p output and original files explained")


def test_advice_is_pure():
    a = lambda **f: [lvl for lvl, _ in disp.advice(dict({"screen": (3840, 2160), "gui": (3840, 2160), "requested": "fit_4096",
                                                          "thumb_limit": 7680, "samples": []}, **f))]
    check(a() == ["ok"], "nothing wrong -> one OK line")
    check(a(samples=[{"w": 1, "h": 1, "exp_w": 1, "exp_h": 1, "format": "heic", "icc": None}]) == ["error"], "HEIC -> error")
    check(a(samples=[{"w": 4096, "h": 2730, "exp_w": 4096, "exp_h": 2731, "format": "jpeg", "icc": "sRGB IEC61966-2.1"}]) == ["ok"],
          "one pixel of rounding and an sRGB profile are fine")
    check(a(screen=(0, 0), gui=(1920, 1080), requested="fit_1920") == ["ok"], "screen unknown: no output-mode advice")
    small = [{"w": 1800, "h": 1200, "exp_w": 4096, "exp_h": 2731, "format": "jpeg", "icc": None}]
    adv = disp.advice({"screen": (3840, 2160), "gui": (3840, 2160), "requested": "fit_4096", "thumb_limit": 0, "samples": small})
    check([lvl for lvl, _ in adv] == ["warn"] and "arrived as 1800x1200 instead of 4096x2731" in adv[0][1] and
          "PHOTOPRISM_THUMB_SIZE=4096" in adv[0][1], "limit not reported, picture measured smaller -> warning with the fix")


def test_colour_survey():
    """The check samples the library's colour profiles from the fit_720 previews (64 KB each)."""
    fresh(full_size="auto"); PICS["icc"].update(h0="Adobe RGB (1998)", h2="sRGB IEC61966-2.1", h3="Display P3")
    run("?action=check_display")
    t = LOG["text"][-1][1]
    check("COLOUR PROFILES (random sample of 4 photos" in t and "Adobe RGB (1998)" in t and "none (shown as sRGB)" in t,
          "survey listed: %s" % t.split("COLOUR PROFILES")[1][:300])
    v = verdict(t)
    check("2 of 4 sampled photos (50%) carry another profile:" in v and "'Adobe RGB (1998)' x1" in v and
          "'Display P3' x1" in v and "sRGB IEC61966" not in v, "verdict counts only non-sRGB profiles")
    check([r for s, r in HITS["fit"] if s == "fit_720"] == ["bytes=0-65535"] * 4, "one 64 KB Range request per sampled photo")
    PICS["icc"].clear(); fresh(full_size="auto"); run("?action=check_display")
    check("Colour:" not in verdict(LOG["text"][-1][1]), "no profiles -> no colour warning")


def test_advice_colour_from_survey():
    adv = disp.advice({"screen": (3840, 2160), "gui": (3840, 2160), "requested": "fit_4096", "thumb_limit": 7680,
                       "samples": [], "survey": {None: 39, "sRGB IEC61966-2.1": 217, "Adobe RGB (1998)": 25,
                                                 "Display P3": 2, "Gray Gamma 1.8": 1}})
    col = [t for lvl, t in adv if t.startswith("Colour")]
    check(len(col) == 1 and "28 of 284 sampled photos (10%)" in col[0] and col[0].index("Adobe") < col[0].index("Display"),
          "share and profiles, most frequent first: %s" % col)


def test_dci_output_and_restart_hints():
    """1.5.2: a 4096x2160 output is flagged; a GUI limit changed without restarting Kodi is detected."""
    SCREEN.update({"System.ScreenMode": "4096x2160 @ 60.000000 Hz", "System.ScreenWidth": "4096", "System.ScreenHeight": "2160"})
    SCREEN["_gui"] = (4096, 2160); KODI_SETTINGS["videoscreen.limitguisize"] = 0
    fresh(full_size="auto"); PICS.update(limit=7680); run("?action=check_display")
    v = verdict(LOG["text"][-1][1])
    check("cinema (DCI) format" in v and "Resolution -> 3840x2160p" in v, "4096x2160 output -> warning: %s" % v[:300])
    # setting says Unlimited, but Kodi still renders 1280x720 (it was 720 at start-up)
    k4(limit=0, restarted=False); SCREEN["_gui"] = (1280, 720)
    fresh(full_size="auto"); run("?action=check_display")
    t = LOG["text"][-1][1]; v = verdict(t)
    check("Interface drawn at: 1280x720" in t and "current settings give: 3840x2160" in t, "report shows both sizes")
    check("Fix: restart Kodi" in v and "Set GUI resolution limit -> Unlimited" not in v, "restart, not a setting change: %s" % v[:400])
    fresh(full_size="auto"); run("?action=photos")
    check(all(u.endswith("/fit_1280") for u in image_urls()), "auto follows what Kodi really renders (fit_1280 at 720p)")


def test_pattern_instructions_say_what_kodi_draws():
    SCREEN.update({"System.ScreenMode": "4096x2160 @ 60.000000 Hz", "System.ScreenWidth": "4096", "System.ScreenHeight": "2160"})
    SCREEN["_gui"] = (4096, 2160)
    fresh(); run("?action=show_pattern")
    text = LOG["text"][-1][1]
    check(text.startswith("Right now Kodi draws its interface at 4096x2160") and "wider than a 16:9 TV panel" in text
          and "Moire in the bottom row" in text, "instructions: current size, DCI warning, moire hint")
    k4(); fresh(); run("?action=show_pattern")
    check("wider than a 16:9" not in LOG["text"][-1][1] and "3840x2160 (output 3840x2160" in LOG["text"][-1][1], "no DCI note at 3840")
