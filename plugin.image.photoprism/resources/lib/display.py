# -*- coding: utf-8 -*-
"""Picture size and colour facts: no Kodi, no network, so every function here is pure and unit-tested.

- image_info(): format, width, height and colour profile read from the first bytes of a JPEG/PNG (or what else
  the server sent: an SVG placeholder, HEIC, ...).
- gui_size(): the size Kodi really draws its interface (and the slideshow) at, from the output mode and the
  GBM setting videoscreen.limitguisize (same rules as Kodi 21 xbmc/windowing/gbm/drm/DRMUtils.cpp).
- pick_fit(): the smallest PhotoPrism "fit" size that covers that interface.
- served_size(): which size PhotoPrism will actually answer with for a request, given its thumbLimit.
"""
import re
import struct

# PhotoPrism's public "fit" sizes (internal/thumb/sizes.go; the ones listed in /api/v1/config "thumbs").
# fit_3840 (3840x2400) exists but is not public: PhotoPrism never pre-generates it.
PUBLIC_FIT = (("fit_720", 720, 720), ("fit_1280", 1280, 1024), ("fit_1920", 1920, 1200), ("fit_2560", 2560, 1600),
              ("fit_4096", 4096, 4096), ("fit_5120", 5120, 5120), ("fit_7680", 7680, 4320))
ALL_FIT = dict((n, (w, h)) for n, w, h in PUBLIC_FIT + (("fit_3840", 3840, 2400),))
DEFAULT_GUI = (1920, 1080)

# Kodi 21, GBM (LibreELEC): videoscreen.limitguisize, applied only when the mode is larger than 1920x1080
LIMIT_NAMES = {0: "Unlimited", 1: "720", 2: "1080 / 720 (>30Hz)", 3: "1080", 4: "Unlimited / 1080 (>30Hz)"}


def gui_size(screen_w, screen_h, refresh=60.0, limit=0):
    """(width, height) of Kodi's interface for an output mode, as Kodi 21's DRMUtils::GetResolutionInfo works it out.

    The slideshow is drawn into this interface surface, which the display hardware then scales to the output mode,
    so a picture can never reach the TV sharper than this.
    """
    w, h = int(screen_w or 0), int(screen_h or 0)
    if w <= 0 or h <= 0:
        return DEFAULT_GUI
    try:
        limit = int(limit or 0)
    except (TypeError, ValueError):
        limit = 0
    fast = float(refresh or 0) > 30
    if limit > 0 and w > 1920 and h > 1080:
        if limit == 1:
            return 1280, 720
        if limit == 2:
            return (1280, 720) if fast else (1920, 1080)
        if limit == 3:
            return 1920, 1080
        if limit == 4:
            return (1920, 1080) if fast else (w, h)
    return w, h


def parse_mode(label):
    """'3840x2160 @ 59.940060 Hz' (System.ScreenMode / ScreenResolution) -> (3840, 2160, 59.94); missing parts are 0."""
    m = re.search(r"(\d+)\s*x\s*(\d+)", label or "")
    r = re.search(r"@\s*([\d.]+)\s*Hz", label or "")
    w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    try:
        hz = float(r.group(1)) if r else 0.0
    except ValueError:
        hz = 0.0
    return w, h, hz


def fit_sizes(thumbs=None):
    """[(name, w, h)] of the fit sizes a server offers (from /api/v1/config 'thumbs'), smallest first."""
    out = []
    for t in thumbs or []:
        try:
            name, w, h = str(t.get("size", "")), int(t.get("w", 0)), int(t.get("h", 0))
        except (AttributeError, TypeError, ValueError):
            continue
        if name.startswith("fit_") and w > 0 and h > 0:
            out.append((name, w, h))
    return sorted(out or PUBLIC_FIT, key=lambda s: (s[1] * s[2], s[1]))


def pick_fit(gui_w, gui_h, thumbs=None):
    """Smallest offered fit size whose box covers the interface (so a full-screen picture is never upscaled).

    Falls back to the largest offered size when none is big enough.
    """
    sizes = fit_sizes(thumbs)
    gw, gh = max(int(gui_w or 0), 1), max(int(gui_h or 0), 1)
    for name, w, h in sizes:
        if w >= gw and h >= gh:
            return name
    return sizes[-1][0]


def served_size(name, thumb_limit=0):
    """Size PhotoPrism answers a request for `name` with, for a server whose /config reports `thumb_limit`.

    PhotoPrism (internal/api/thumbnails.go) replaces a size larger than its limit by the largest public size within
    the limit. thumb_limit 0 = unknown: assume the request is honoured.
    """
    if name not in ALL_FIT:
        return name
    try:
        limit = int(thumb_limit or 0)
    except (TypeError, ValueError):
        limit = 0
    w, h = ALL_FIT[name]
    if limit <= 0 or (w <= limit and h <= limit):
        return name
    best = "fit_720"
    for n, bw, bh in PUBLIC_FIT:  # ascending: keep the largest one that fits the limit
        if bw <= limit and bh <= limit:
            best = n
    return best


def expected_dims(name, orig_w, orig_h):
    """Pixel size of the `name` thumbnail of an original orig_w x orig_h (PhotoPrism fits without upscaling)."""
    if name not in ALL_FIT or not orig_w or not orig_h:
        return 0, 0
    bw, bh = ALL_FIT[name]
    scale = min(1.0, float(bw) / orig_w, float(bh) / orig_h)
    return max(1, int(round(orig_w * scale))), max(1, int(round(orig_h * scale)))  # 6000x4000 -> 4096x2731, as measured


def texture_mb(w, h):
    """Memory of one decoded picture as a Kodi texture (RGBA, 4 bytes per pixel), in MB."""
    return round(int(w) * int(h) * 4 / 1048576.0, 1)


# ---------------- image headers ----------------

def _icc_description(profile):
    """Human-readable name of an ICC profile ('sRGB IEC61966-2.1', 'Display P3', ...) or '' when unreadable."""
    try:
        count = struct.unpack(">I", profile[128:132])[0]
        for i in range(min(count, 100)):
            sig, off, size = struct.unpack(">4sII", profile[132 + 12 * i:144 + 12 * i])
            if sig != b"desc":
                continue
            data = profile[off:off + size]
            if data[:4] == b"desc":  # ICC v2: ASCII
                n = struct.unpack(">I", data[8:12])[0]
                return data[12:12 + n].split(b"\0")[0].decode("latin-1").strip()
            if data[:4] == b"mluc":  # ICC v4: first UTF-16BE record
                rlen, roff = struct.unpack(">II", data[20:28])
                return data[roff:roff + rlen].decode("utf-16-be", "replace").strip("\0 ")
    except (struct.error, ValueError, IndexError):
        pass
    return ""


def is_srgb(name):
    """libjxl (JPEG XL files converted by PhotoPrism) calls sRGB 'RGB_D65_SRG_Rel_SRG': primaries, then transfer curve."""
    return bool(name) and ("srgb" in name.lower().replace(" ", "") or bool(re.match(r"RGB_D65_SRG_\w{3}_SRG$", name)))


def _jpeg(data):
    info: dict = {"format": "jpeg", "width": 0, "height": 0, "icc": None, "progressive": False}
    icc = {}
    i, n = 2, len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            break
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker in (0x01,) or 0xD0 <= marker <= 0xD7:  # standalone markers
            i += 2
            continue
        if marker in (0xD9, 0xDA):  # end of image / start of scan: no frame header before it -> give up
            break
        seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
        if seg_len < 2:
            break
        seg = data[i + 4:i + 2 + seg_len]
        if marker == 0xE2 and seg[:12] == b"ICC_PROFILE\0" and len(seg) >= 14:
            icc[seg[12]] = seg[14:]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):  # SOFn
            if len(seg) >= 5:
                info["height"], info["width"] = struct.unpack(">HH", seg[1:5])
                info["progressive"] = marker in (0xC2, 0xC6, 0xCA, 0xCE)
                comps = seg[5] if len(seg) > 5 else 0
                info["components"] = comps
                if comps == 3 and len(seg) >= 15:
                    sampling = [seg[6 + 3 * c + 1] for c in range(3)]
                    info["chroma"] = {(0x22, 0x11, 0x11): "4:2:0", (0x21, 0x11, 0x11): "4:2:2",
                                      (0x11, 0x11, 0x11): "4:4:4"}.get(tuple(sampling), "other")
            break  # everything needed (ICC segments come before the frame header)
        i += 2 + seg_len
    if icc:
        profile = b"".join(icc[k] for k in sorted(icc))
        info["icc"] = _icc_description(profile) or "unnamed profile"
    return info


def _png(data):
    info: dict = {"format": "png", "width": 0, "height": 0, "icc": None}
    i = 8
    while i + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[i:i + 8])
        body = data[i + 8:i + 8 + length]
        if kind == b"IHDR" and len(body) >= 8:
            info["width"], info["height"] = struct.unpack(">II", body[:8])
        elif kind == b"iCCP":
            info["icc"] = body.split(b"\0")[0].decode("latin-1") or "unnamed profile"
        elif kind == b"sRGB":
            info["icc"] = "sRGB"
        elif kind in (b"IDAT", b"IEND"):
            break
        i += 12 + length
    return info


def image_info(data):
    """What the bytes of a picture are: {'format', 'width', 'height', 'icc', ...}; None for empty input.

    Reads only headers, so the first ~64 KB of a file are enough for PhotoPrism thumbnails (metadata stripped).
    'icc' is the embedded colour profile's name, or None when there is none (the picture is then shown as sRGB).
    width/height 0 means the header was not complete or not understood.
    """
    if not data:
        return None
    data = bytes(data)
    if data[:3] == b"\xff\xd8\xff":
        return _jpeg(data)
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return _png(data)
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1", b"avif"):
        return {"format": "avif" if data[8:12] == b"avif" else "heic", "width": 0, "height": 0, "icc": None}
    head = data[:512].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return {"format": "svg", "width": 0, "height": 0, "icc": None}
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        gw, gh = struct.unpack("<HH", data[6:10])
        return {"format": "gif", "width": gw, "height": gh, "icc": None}
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return {"format": "webp", "width": 0, "height": 0, "icc": None}
    return {"format": "unknown", "width": 0, "height": 0, "icc": None}


# ---------------- advice ----------------

KODI_RESOLUTION = "Kodi: Settings > System > Display > Resolution -> 3840x2160p"
KODI_GUI_LIMIT = ("Kodi: Settings > System > Display > Set GUI resolution limit -> Unlimited "
                  "(Expert settings level; restart Kodi)")
ADDON_AUTO = "KodiPrism: Settings > Browsing > Slideshow / full image size -> auto"
PP_PRECACHE = ("PhotoPrism: PHOTOPRISM_THUMB_SIZE=4096, restart, then run 'photoprism thumbs' once "
               "(generates the missing fit_4096 previews)")
PP_UNCACHED = ("PhotoPrism: PHOTOPRISM_THUMB_UNCACHED=true with PHOTOPRISM_THUMB_SIZE_UNCACHED >= 4096 "
               "(default 7680): sizes are rendered on first request, then kept")
PP_FIT3840 = ("PhotoPrism never pre-generates fit_3840: with it set PHOTOPRISM_THUMB_UNCACHED=true, "
              "or choose auto / fit_4096 in KodiPrism")


def advice(f):
    """List of (level, text) for one picture-quality check. Pure: `f` holds the facts.

    Keys of f: screen (w, h), hz, gui (w, h) as rendered, expected (w, h) from the current settings (optional),
    limit (int or None), effects (bool or None: pan/zoom will be
    active during KodiPrism slideshows), setting (full_size value), requested (size name or 'original'),
    thumb_limit (int, 0 = unknown), samples [{"w", "h", "exp_w", "exp_h", "format", "icc"}] for the requested size,
    survey {profile name or None: count} of a random sample of the library (optional).
    levels: 'ok', 'info', 'warn', 'error'.
    """
    out = []
    sw, sh = f.get("screen") or (0, 0)
    gw, gh = f.get("gui") or DEFAULT_GUI
    req = f.get("requested") or ""
    if sw > 3840 or (sw and sh and sw * 9 != sh * 16 and sw >= 3840):
        out.append(("warn", "Kodi outputs %dx%d, a cinema (DCI) format. 16:9 TV panels are 3840x2160, so the TV "
                            "rescales or crops it and one-pixel detail turns grey. Fix: %s." % (sw, sh, KODI_RESOLUTION)))
    exp = f.get("expected")
    if exp and tuple(exp) != (gw, gh):
        out.append(("warn", "Kodi draws its interface at %dx%d, but its current settings give %dx%d: the GUI resolution "
                            "limit only changes when Kodi starts. Fix: restart Kodi." % (gw, gh, exp[0], exp[1])))
    if sw and sw < 3840:
        out.append(("info", "Kodi outputs %dx%d. If the TV is 4K: %s (at 60 Hz a Gemini Lake box sends 8-bit colour; "
                            "at 30 Hz the interface moves less smoothly)." % (sw, sh, KODI_RESOLUTION)))
    if sw and (gw, gh) != (sw, sh) and not (exp and tuple(exp) == (sw, sh)):
        out.append(("warn", "Kodi draws its interface (and every slideshow picture) at %dx%d and the TV receives it "
                            "scaled up to %dx%d. Fix: %s." % (gw, gh, sw, sh, KODI_GUI_LIMIT)))
    if req in ALL_FIT:
        bw, bh = ALL_FIT[req]
        if bw < gw or bh < gh:
            out.append(("warn", "%s is smaller than the %dx%d interface, so full-screen pictures are enlarged. "
                                "Fix: %s." % (req, gw, gh, ADDON_AUTO)))
        served = served_size(req, f.get("thumb_limit") or 0)
        if served != req:
            out.append(("warn", "PhotoPrism delivers at most %s px (thumbLimit), so %s requests get %s. Fix: %s; or %s."
                                % (f.get("thumb_limit"), req, served, PP_PRECACHE, PP_UNCACHED)))
        if req == "fit_3840":
            out.append(("info", PP_FIT3840 + "."))
    elif req == "original":
        out.append(("info", "Original files are shown exactly as stored: no colour conversion, no size limit, and "
                            "HEIC/RAW/AVIF files cannot be decoded by Kodi 21."))
    samples = f.get("samples") or []
    small = [s for s in samples if s.get("w") and s.get("exp_w") and
             (s["w"] + 2 < s["exp_w"] or s["h"] + 2 < s["exp_h"])]
    if any(s.get("format") == "svg" for s in samples):
        out.append(("error", "PhotoPrism answered with a placeholder icon instead of a picture: this size does not "
                             "exist for these photos. Fix: %s." % (PP_UNCACHED if req == "fit_3840" else PP_PRECACHE + "; or " + PP_UNCACHED)))
    elif small:
        s = small[0]
        limited = any("(thumbLimit)" in o[1] for o in out)
        out.append(("warn", "Measured: %s arrived as %dx%d instead of %dx%d (reduced by PhotoPrism). Fix: %s."
                            % (req, s["w"], s["h"], s["exp_w"], s["exp_h"],
                               "see the thumbLimit line above" if limited else PP_PRECACHE + "; or " + PP_UNCACHED)))
    bad = sorted(set(s.get("format") for s in samples) & {"heic", "avif", "webp", "unknown"})
    if bad:
        out.append(("error", "Received %s data, which Kodi 21 cannot show as a picture. Fix: %s (PhotoPrism then "
                             "sends JPEG)." % ("/".join(bad), ADDON_AUTO)))
    survey = f.get("survey") or {}          # {profile name or None: count} over a random sample of the library
    counts: dict = {}
    for name, n in survey.items():
        if name and not is_srgb(name):
            counts[name] = counts.get(name, 0) + n
    for smp in samples:
        if smp.get("icc") and not is_srgb(smp["icc"]) and smp["icc"] not in counts:
            counts[smp["icc"]] = 0
    if counts:
        total = sum(survey.values())
        share = (" %d of %d sampled photos (%d%%) carry another profile:" % (
            sum(counts.values()), total, round(100.0 * sum(counts.values()) / total))) if total and sum(counts.values()) else ""
        names = ", ".join("'%s'%s" % (n, " x%d" % c if c else "") for n, c in sorted(counts.items(), key=lambda x: -x[1]))
        out.append(("warn", "Colour: Kodi ignores colour profiles and shows every picture as sRGB.%s %s. These look "
                            "wrong in Kodi (wide-gamut ones duller, grey ones with a different tone). PhotoPrism keeps the "
                            "original profile in its previews and PHOTOPRISM_THUMB_COLOR=srgb does not change that "
                            "(measured on 261029). Fix: export or scan such photos as sRGB." % (share, names)))
    if f.get("effects"):
        out.append(("info", "Pan and zoom is on: pictures are enlarged and moved, so they are never shown pixel for "
                            "pixel. KodiPrism: Settings > Browsing > Disable pan and zoom during slideshows."))
    if not [o for o in out if o[0] in ("warn", "error")]:
        got = [s for s in samples if s.get("w")]
        if got:
            out.append(("ok", "Pictures arrive at up to %dx%d for a %dx%d interface: no enlargement on the way to "
                              "the TV." % (max(s["w"] for s in got), max(s["h"] for s in got), gw, gh)))
        else:
            out.append(("ok", "Settings are consistent with a %dx%d interface (no picture measured)." % (gw, gh)))
    return out


def skin_has_view(vfs, view):
    """Does the current skin offer this view id for pictures? (`<views>` of its MyPics.xml)"""
    for folder in vfs.listdir("special://skin/")[0]:
        path = "special://skin/%s/MyPics.xml" % folder
        if vfs.exists(path):
            fh = vfs.File(path)
            try:
                found = re.search(r"<views>([\d\s,]+)</views>", fh.read())
            finally:
                fh.close()
            return found is not None and str(view) in re.split(r"[\s,]+", found.group(1))
    return False
