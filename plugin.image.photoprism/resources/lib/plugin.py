# -*- coding: utf-8 -*-
"""Kodi plugin routing and UI for PhotoPrism."""
import hashlib
import json
import os
import re
import threading
import time

from typing import List, Optional, Tuple
from urllib.parse import urlencode, urlparse, parse_qsl

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from resources.lib import catalog, display, pattern, slideshow_fx
from resources.lib.api import PhotoPrism, ApiError, AuthError, ForbiddenError, normalize_base_url
from resources.lib.cache import DiskCache, resolve_dir
from resources.lib.logger import AddonLog

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
NAME = ADDON.getAddonInfo("name")
ICON = ADDON.getAddonInfo("icon")
FANART = ADDON.getAddonInfo("fanart")
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))


SLIDESHOW_ORDERS = ("newest", "oldest", "random")
ORDERS = SLIDESHOW_ORDERS + ("name", "added")
LISTING_MAX_AGE = 600  # seconds: photo/album listings are re-read after 10 min even if the cache lifetime is longer
# Actions that build no directory. When picked from a list (a real handle) the list is closed as "failed",
# which makes Kodi stay where it is (no spinner, no error); via RunPlugin the handle is -1 and nothing is done.
ACTION_ONLY = ("slideshow", "clear_cache")
SUPPORT_URL = "https://buymeacoffee.com/mich12358"
SUPPORT_PICTURE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "media", "support.png"))
# What a slideshow or the random list shows. type:image alone would leave out Live Photos (iPhone) and RAW files.
PHOTO_TYPES = "type:image|raw|live|animated|vector"
MEDIA_FILTER = re.compile(r"(?:^|\s)(?:type|photo|video|image|raw|live|animated|vector|media|document|audio):", re.I)
THUMBNAIL_VIEW = 500  # "Wall" in Estuary, the thumbnail view of most skins
KODI_FILES = ("jpg", "png", "gif", "bmp")  # originals Kodi can decode; for anything else ask PhotoPrism for a JPEG
SESSION_CHECK = 120  # seconds: with a cached listing, older sessions are checked before their tokens go into URLs
PROBE_BYTES = 131072  # enough for the header of a PhotoPrism preview (metadata stripped)


# ids in resources/language/*/strings.po (English is the source text; Italian is translated)
STR = {"albums": 30100, "folders": 30101, "moments": 30102, "calendar": 30103, "all_photos": 30104, "videos": 30105,
       "favorites": 30106, "search_albums": 30107, "search_photos": 30108, "slideshow_all": 30109, "clear_cache": 30045,
       "recent": 30111, "random_photos": 30112, "on_this_day": 30113, "next": 30114, "slideshow": 30115,
       "slideshow_here": 30116, "shuffle": 30117, "kb_albums": 30118, "kb_photos": 30119, "no_albums_found": 30120,
       "no_albums": 30121, "no_items": 30122, "reading_dates": 30123, "slideshow_order": 30124, "random": 30125,
       "cache_cleared": 30126, "log_cleared": 30127, "cache_unwritable": 30128, "unexpected": 30129,
       "first_run": 30130, "open_settings": 30131, "later": 30132, "newest": 30066, "oldest": 30067,
       "pattern_title": 30140, "pattern_1": 30141, "pattern_2": 30142, "pattern_3": 30143, "pattern_4": 30144,
       "pattern_5": 30145, "pattern_6": 30146, "pattern_failed": 30148,
       "pattern_now": 30151, "pattern_dci": 30152, "pattern_moire": 30153,
       "open_again": 30155, "photo_late": 30156}


def L(key):
    return ADDON.getLocalizedString(STR[key])


def notify(msg, error=True):
    xbmcgui.Dialog().notification(NAME, msg,
                                  xbmcgui.NOTIFICATION_ERROR if error else xbmcgui.NOTIFICATION_INFO,
                                  8000 if error else 5000)


def s(key):
    return ADDON.getSetting(key)


def s_int(key, default):
    try:
        return int(ADDON.getSetting(key))
    except (TypeError, ValueError):
        return default


def s_bool(key):
    return ADDON.getSetting(key).lower() == "true"


class Plugin(object):
    def __init__(self, argv, quiet=False):
        self.base = argv[0]
        self.here = argv[0] + (argv[2] if len(argv) > 2 else "")
        self.handle = int(argv[1])
        self.params = dict(parse_qsl(argv[2].lstrip("?"))) if len(argv) > 2 else {}
        self.page_size = s_int("page_size", 60)
        self.thumb_size = s("thumb_size") or "tile_500"
        self.full_size = s("full_size") or "auto"
        self._screen: Optional[dict] = None
        self._probe: Optional[Tuple[str, str, int, int]] = None
        self.log = AddonLog(ADDON_ID, PROFILE, s_bool("debug_log"))
        self.log.add_secret(s("password"), s("token"))
        self.user_agent = "KodiPrism/%s" % (ADDON.getAddonInfo("version") or "dev")
        self.sort = {0: "newest", 1: "oldest", 2: "name"}.get(s_int("sort_order", 0), "newest")
        try:
            os.makedirs(PROFILE, exist_ok=True)
        except OSError:
            pass  # full or read-only disk: browsing still works
        user_dir = xbmcvfs.translatePath(s("cache_path")) if s("cache_path") else ""
        root, fell_back = resolve_dir(user_dir, PROFILE)
        if fell_back:
            self.log.warning("Cache path %r not usable, falling back to %s" % (user_dir, root))
            if not quiet:
                notify(L("cache_unwritable"))
        self.cache = DiskCache(root, s_int("cache_max_mb", 500), s_int("cache_ttl_hours", 24),
                               s_bool("cache_enabled") if s("cache_enabled") else True)
        self.api: Optional[PhotoPrism] = None
        self._prefetch: List[Tuple[str, str]] = []
        self._thumbnails = False

    # ---------- helpers ----------
    def url(self, **kw):
        return self.base + "?" + urlencode(kw)

    def _auth_fingerprint(self):
        # Must be stable across processes: the builtin hash() of str is salted per
        # interpreter start, which would invalidate session.json on every Kodi restart.
        secret = hashlib.sha256((s("password") + "\0" + s("token")).encode("utf-8")).hexdigest()
        return "|".join([s("server_url"), s("auth_mode"), s("username"), secret])

    def connect(self):
        if self.api:
            return self.api
        raw = s("server_url").strip()
        if not raw:
            raise AuthError("Set the PhotoPrism URL in settings")
        server = normalize_base_url(raw)
        if server != raw.rstrip("/"):
            self.log.info("Server address %r normalised to %r" % (raw, server))
        self.log.debug("Connecting to %s (login method: %s)" % (
            server, "app password" if s("auth_mode") == "1" else "username/password"))
        api = PhotoPrism(server, timeout=s_int("timeout", 15),
                         verify=s_bool("verify_ssl") if s("verify_ssl") else True,
                         log=self.log, user_agent=self.user_agent)
        state_file = self._session_file()
        fp = self._auth_fingerprint()
        api.account = hashlib.sha256(fp.encode("utf-8")).hexdigest()[:12]
        try:
            with open(state_file) as fh:
                st = json.load(fh)
            if isinstance(st, dict) and st.get("fp") == fp:
                api.restore(st)
                self._register_secrets(api)
                self.log.debug("Reusing saved session")
                self.api = api
                return api
        except (OSError, ValueError):
            pass
        if s("auth_mode") == "1":
            tok = s("token").strip()
            if not tok:
                raise AuthError("Enter an app password / access token in settings")
            api.login_token(tok)
        else:
            if not s("username"):
                raise AuthError("Enter username and password in settings")
            api.login_password(s("username"), s("password"))
        self._save_session(api)
        self._register_secrets(api)
        self.api = api
        return api

    def keep_session(self):
        """Use the session, so that PhotoPrism goes on accepting the picture addresses made with it (see viewer.py).
        True if it gave other tokens: addresses in a list that is open are then no longer valid."""
        api = self.connect()
        before = (api.preview_token, api.download_token)
        try:
            api.refresh_config()
        except AuthError:
            self.invalidate_session()
            api = self.connect()
        if (api.preview_token, api.download_token) == before:
            return False
        self._save_session(api)
        self._register_secrets(api)
        return True

    @staticmethod
    def _session_file():
        return os.path.join(PROFILE, "session.json")

    def _save_session(self, api):
        state_file = self._session_file()
        st = api.state()
        st["fp"] = self._auth_fingerprint()
        try:
            # Create with 0600 from the start (no window where the file is world-readable), and replace the old file in
            # one step: Kodi runs several of us at once, and half a file would mean one more login.
            tmp = "%s.%d-%d" % (state_file, os.getpid(), threading.get_ident())
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as fh:
                json.dump(st, fh)
            os.replace(tmp, state_file)
        except OSError:
            pass

    def _check_session(self):
        """Before session tokens go into picture/video URLs without any API call (cached listing, playback): make sure
        the server still knows them. After a restart PhotoPrism answers 403 to pictures until the session is used once.
        Raises AuthError when the session has expired (dispatch then logs in again)."""
        api = self.connect()
        try:
            if abs(time.time() - os.stat(self._session_file()).st_mtime) < SESSION_CHECK:
                return
        except OSError:
            pass
        try:
            api.refresh_config()
        except AuthError:
            raise
        except ApiError as e:
            self.log.debug("Session check failed: %s" % e)
            return
        self._save_session(api)
        self._register_secrets(api)

    def kodi_url(self, url):
        """A server URL as Kodi must open it: Kodi has its own certificate check, unaware of our setting."""
        if url.startswith("https://") and self.api is not None and not self.api.verify:
            return url + "|verifypeer=false"
        return url

    def _register_secrets(self, api):
        """Make sure session/preview/download tokens can never be written to a log."""
        self.log.add_secret(api.token, api.session_id, api.download_token)
        if api.preview_token != "public":  # "public" is a generic word, not a secret
            self.log.add_secret(api.preview_token)

    def invalidate_session(self):
        try:
            os.remove(self._session_file())
        except OSError:
            pass
        self.api = None

    def cached_call(self, key, fn, max_age=LISTING_MAX_AGE):
        data = self.cache.get_json(key, max_age)
        if data is not None:
            self._check_session()
            return data
        data = fn()
        try:  # the session has just worked (no need to note it again every few seconds)
            if abs(time.time() - os.stat(self._session_file()).st_mtime) > SESSION_CHECK / 2:
                os.utime(self._session_file(), None)
        except OSError:
            pass
        self.cache.set_json(key, data)
        return data

    def thumb(self, key, remote):
        """Local cached path if present; otherwise remote URL (and queue for prefetch)."""
        p = self.cache.image_path(key)
        if p:
            return p
        self._prefetch.append((key, remote))
        return self.kodi_url(remote)

    def run_prefetch(self):
        api = self.api
        if api is None or not (self._prefetch and self.cache.enabled and
                               (s_bool("prefetch") if s("prefetch") else True)):
            return
        jobs = list(self._prefetch)
        lock = threading.Lock()
        stop = threading.Event()

        def worker():
            while True:
                # a photo was opened meanwhile: leave the server to it (rendering a 4K picture takes all of a small one)
                while xbmc.getCondVisibility("Window.IsActive(slideshow)") and not stop.is_set():
                    time.sleep(0.3)
                with lock:
                    if not jobs or stop.is_set() or api.rejected:
                        return
                    key, url = jobs.pop()
                data = api.fetch_bytes(url)
                if data:
                    self.cache.put_image(key, data)

        threads = [threading.Thread(target=worker) for _ in range(max(1, s_int("prefetch_threads", 4)))]
        for t in threads:
            t.daemon = True
            t.start()
        monitor, end = xbmc.Monitor(), time.time() + 240
        while any(t.is_alive() for t in threads):
            if monitor.abortRequested() or time.time() > end:  # do not hold up Kodi's shutdown
                stop.set()
                return
            for t in threads:
                t.join(0.1)
        if api.rejected:
            self.log.info("PhotoPrism refused the picture token: logging in again next time")
            self.invalidate_session()
        self.cache.evict()

    def run_probe(self):
        """After a slideshow list is handed to Kodi: read the header of its first picture (one small Range request)
        and remember what really arrives, so Support info and the log can say it."""
        if not self._probe or self.api is None:
            return
        h, url, ow, oh = self._probe
        self._probe = None
        size = self.picture_size()
        res = self.api.fetch_sample(url, head=PROBE_BYTES)
        info = display.image_info(res["data"]) or {}
        ew, eh = display.expected_dims(size, ow, oh) if size != "original" else (ow, oh)
        gw, gh = self.screen()["gui"]
        self._stat("last_picture", size=size, got="%dx%d" % (info.get("width", 0), info.get("height", 0)),
                   expected="%dx%d" % (ew, eh), interface="%dx%d" % (gw, gh), format=info.get("format", "none"),
                   icc=info.get("icc") or "none", http=res["status"], kb=res["bytes"] // 1024, ms=res["ms"])
        w, hh = info.get("width", 0), info.get("height", 0)
        if info.get("format") == "svg":
            self.log.warning("Slideshow picture %s: PhotoPrism sent a placeholder for %s (size not available); "
                             "see Settings > Troubleshooting > Check picture quality" % (h, size))
        elif w and ew and (w + 2 < ew or hh + 2 < eh):
            self.log.warning("Slideshow picture %s: asked %s, expected %dx%d, received %dx%d (reduced by PhotoPrism); "
                             "see Settings > Troubleshooting > Check picture quality" % (h, size, ew, eh, w, hh))
        else:
            self.log.info("Slideshow picture %s: %s -> %dx%d %s" % (h, size, w, hh, info.get("format", "?")))

    def add_dir(self, label, url, thumb=None, folder=True):
        li = xbmcgui.ListItem(label)
        li.setArt({"icon": thumb or ICON, "thumb": thumb or ICON, "fanart": FANART})
        xbmcplugin.addDirectoryItem(self.handle, url, li, folder)

    # ---------- routes ----------
    def _first_run_prompt(self):
        """Once, when the server address was never set: offer to open the settings. True = handled."""
        marker = os.path.join(PROFILE, "first_run_done")
        if os.path.exists(marker) or s("server_url").strip() not in ("", "http://localhost:2342"):
            return False
        try:
            os.makedirs(PROFILE, exist_ok=True)
            open(marker, "w").close()
        except OSError:
            pass
        if xbmcgui.Dialog().yesno(NAME, L("first_run"), nolabel=L("later"), yeslabel=L("open_settings")):
            ADDON.openSettings()
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)
            return True
        return False

    def root(self):
        if self._first_run_prompt():
            return
        for heading in ("kb_albums", "kb_photos"):  # back in the main menu: the next search is a new one
            xbmcgui.Window(10000).clearProperty("kodiprism.%s" % heading)
        self.add_dir(L("albums"), self.url(action="albums", type="album"))
        self.add_dir(L("folders"), self.url(action="albums", type="folder"))
        self.add_dir(L("moments"), self.url(action="albums", type="moment"))
        self.add_dir(L("calendar"), self.url(action="albums", type="month"))
        self.add_dir(L("all_photos"), self.url(action="photos"))
        self.add_dir(L("recent"), self.url(action="photos", order="added", fresh="1", title=L("recent")))
        self.add_dir(L("on_this_day"), self.url(action="on_this_day"))
        self.add_dir(L("random_photos"), self.url(action="photos", q=PHOTO_TYPES, order="random", title=L("random_photos")))
        self.add_dir(L("videos"), self.url(action="photos", q="type:video"))
        self.add_dir(L("favorites"), self.url(action="photos", q="favorite:true"))
        self.add_dir(L("search_albums"), self.url(action="search_albums"))
        self.add_dir(L("search_photos"), self.url(action="search"))
        self.add_dir(L("slideshow_all"), self.url(action="slideshow"))
        self.add_dir(L("clear_cache"), self.url(action="clear_cache"))
        xbmcplugin.endOfDirectory(self.handle)

    def on_this_day(self):
        """The date is worked out when the list is opened: a Kodi favourite of it keeps working tomorrow."""
        today = time.localtime()
        self.params = {"action": "photos", "q": "month:%d day:%d" % (today.tm_mon, today.tm_mday), "title": L("on_this_day")}
        self.photos()

    @staticmethod
    def _read_stats():
        try:
            with open(os.path.join(PROFILE, "stats.json"), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _hide_server(self, text):
        """Log lines for Support info without the server's name and the user's (secrets are masked already)."""
        raw = s("server_url").strip()
        try:
            host = urlparse(raw if "://" in raw else "http://" + raw).hostname
        except ValueError:
            host = None
        for value, label in ((host, "<host hidden>"), (s("username").strip(), "<user>")):
            if value:
                text = re.sub(r"(?<![\w.-])%s(?![\w-])" % re.escape(value), label, text, flags=re.I)
        return text

    def _stat(self, name, **values):
        """Remember the latest measurement of an operation (shown by Support info)."""
        path = os.path.join(PROFILE, "stats.json")
        data = self._read_stats()
        values["at"] = time.strftime("%Y-%m-%d %H:%M")
        data[name] = values
        try:
            os.makedirs(PROFILE, exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
        except OSError:
            pass

    def support_info(self):
        """One block of text to paste into a bug report: versions, settings, timings, recent log. No secrets."""
        parts = urlparse(s("server_url").strip() if "://" in s("server_url") else "http://" + s("server_url").strip())
        files, size = self.cache.usage()
        alive = xbmcgui.Window(10000).getProperty(slideshow_fx.SERVICE_PROP) == "1"
        stats = self._read_stats()
        flag = lambda key, default=True: "on" if (s_bool(key) if s(key) else default) else "off"
        lines = [
            "KodiPrism support info (safe to share: no passwords, tokens or server name)",
            "Add-on: %s %s (%s)" % (NAME, ADDON.getAddonInfo("version"), ADDON_ID),
            "Kodi: %s | OS: %s | Skin: %s | Language: %s" % (
                xbmc.getInfoLabel("System.BuildVersion"), xbmc.getInfoLabel("System.OSVersionInfo"),
                xbmc.getSkinDir(), xbmc.getLanguage(xbmc.ENGLISH_NAME)),
            "Server: %s://<host hidden>:%s | login: %s | verify TLS: %s | timeout: %ss" % (
                parts.scheme or "?", parts.port or "default", "app password" if s("auth_mode") == "1" else "username/password",
                flag("verify_ssl"), s_int("timeout", 15)),
            "Browsing: sort=%s | page=%d | slideshow limit=%d | thumbs=%s | full size=%s | hide empty albums=%s | pan/zoom option=%s" % (
                self.sort, self.page_size, s_int("slideshow_limit", 2000), self.thumb_size, self.full_size,
                flag("hide_empty_albums"), flag("disable_pan_zoom")),
            "Cache: %s | %d files, %.1f MB used | max %d MB, lifetime %d h | prefetch %s" % (
                "on" if self.cache.enabled else "off", files, size / 1048576.0, s_int("cache_max_mb", 500),
                s_int("cache_ttl_hours", 24), flag("prefetch")),
            "Background service: %s | pan/zoom restore pending: %s" % (
                "running" if alive else "NOT running", "yes" if os.path.exists(os.path.join(PROFILE, slideshow_fx.STATE_NAME)) else "no"),
            "Display: %s" % self._display_line(),
            "Debug logging: %s" % ("on" if self.log.debug_enabled else "off"), "",
            "Latest measurements:"]
        if not stats:
            lines.append("  (none yet: open Albums or start a slideshow first)")
        for name, v in sorted(stats.items()):
            lines.append("  %s: %s" % (name, ", ".join("%s=%s" % (k, v[k]) for k in sorted(v))))
        lines += ["", "Last log lines:", (self._hide_server(self.log.tail(15).rstrip()) or "(log is empty)")]
        xbmcgui.Dialog().textviewer("KodiPrism - support info", "\n".join(lines))

    def _display_line(self):
        sc = self.screen()
        last = self._read_stats().get("last_picture") or {}
        return "output %s | interface %dx%d (GUI limit %s) | full size %s -> %s | last picture %s" % (
            sc["mode"] or "unknown", sc["gui"][0], sc["gui"][1], sc["limit"], self.full_size, self.picture_size(),
            ("%s of %s (expected %s)" % (last.get("got"), last.get("size"), last.get("expected"))) if last else "not measured")

    def check_display(self):
        """Settings > Troubleshooting > Check picture quality: every link from PhotoPrism to the TV, measured."""
        sc = self.screen()
        gw, gh = sc["gui"]
        lines = ["KodiPrism - picture quality check (what reaches the TV, link by link)", "", "KODI"]
        lines.append("  Output mode: %s" % (sc["mode"] or "unknown (System.ScreenMode empty)"))
        lines.append("  Interface drawn at: %dx%d%s" % (gw, gh, "" if sc["known"] or sc["rendered"] else " (assumed: Kodi did not report it)"))
        if sc["rendered"] and sc["rendered"] != sc["expected"]:
            lines.append("  Interface the current settings give: %dx%d (takes effect after a restart of Kodi)" % sc["expected"])
        lines.append("  Set GUI resolution limit: %s" % (
            display.LIMIT_NAMES.get(sc["limit"], sc["limit"]) if sc["limit"] is not None else "not available on this system"))
        fx_on = slideshow_fx.get_value(xbmc.executeJSONRPC)
        guard = s_bool("disable_pan_zoom") if s("disable_pan_zoom") else True
        alive = xbmcgui.Window(10000).getProperty(slideshow_fx.SERVICE_PROP) == "1"
        effects = bool(fx_on) and not (guard and alive)
        lines.append("  Pan and zoom: %s%s" % ({True: "on", False: "off", None: "unknown"}[fx_on],
                                                " (switched off by KodiPrism during its slideshows)" if fx_on and guard and alive else ""))
        api = self.connect()
        try:
            cfg = api.refresh_config()
        except ForbiddenError:
            cfg = {}
        size = self.picture_size()
        lines += ["", "KODIPRISM", "  Slideshow / full image size: %s%s" % (
            self.full_size, " -> %s (smallest PhotoPrism size covering %dx%d)" % (size, gw, gh) if self.full_size == "auto" else "")]
        lines += ["", "PHOTOPRISM", "  Version: %s" % (cfg.get("version") or "?"),
                  "  thumbLimit (largest size delivered): %s" % (api.thumb_limit or "not reported")]
        if size in display.ALL_FIT:
            served = display.served_size(size, api.thumb_limit)
            lines.append("  %s requests are answered with: %s" % (size, served if served != size else size + " (as asked)"))
        opts = api.config_options()
        if opts:
            keys = ("ThumbLibrary", "ThumbColor", "ThumbSize", "ThumbSizeUncached", "ThumbUncached", "JpegQuality")
            lines.append("  Options: " + ", ".join("%s=%s" % (k, opts.get(k)) for k in keys if k in opts))
        else:
            lines.append("  Options: not readable with this account (admin only) - fine, the measurement below decides")
        samples, rows = self._measure(api, size)
        lines += ["", "MEASURED (newest photos, downloaded now)"] + (rows or ["  no photos found"])
        survey, secs = self._colour_survey(api)
        n = sum(survey.values())
        lines += ["", "COLOUR PROFILES (random sample of %d photos, read from their previews in %.1f s)" % (n, secs)]
        lines += ["  %-34s %4d  (%d%%)" % (name or "none (shown as sRGB)", c, round(100.0 * c / n))
                  for name, c in sorted(survey.items(), key=lambda x: -x[1])] or ["  no photos found"]
        facts = {"screen": sc["screen"] if sc["known"] else (0, 0), "hz": sc["hz"], "gui": (gw, gh), "limit": sc["limit"],
                 "expected": sc["expected"],
                 "effects": effects, "setting": self.full_size, "requested": size, "thumb_limit": api.thumb_limit,
                 "samples": samples, "survey": survey}
        lines += ["", "VERDICT"]
        for level, text in display.advice(facts):
            lines.append("  [%s] %s" % (level.upper(), text))
            self.log.info("check_display: [%s] %s" % (level, text))
        lines += ["", "Field test: put a 3840x2160 one-pixel grid in an album and start a slideshow of it; every line must be",
                  "sharp and evenly spaced. Kodi's own timing: enable debug logging in Kodi and look for",
                  "'Time for loading N images' in kodi.log after the slideshow."]
        xbmcgui.Dialog().textviewer("KodiPrism - picture quality", "\n".join(lines))

    def pattern_path(self):
        """The sharpness test picture in the profile folder, created on first use (about 50 KB)."""
        path = os.path.join(PROFILE, pattern.file_name())
        if not os.path.exists(path):
            os.makedirs(PROFILE, exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(pattern.build())
            os.replace(tmp, path)
            for old in os.listdir(PROFILE):  # pictures of older versions
                if old.startswith("sharpness_") and old != pattern.file_name():
                    try:
                        os.remove(os.path.join(PROFILE, old))
                    except OSError:
                        pass
        return path

    def support(self):
        """Settings > About > Support KodiPrism: a picture with a QR code of the Buy me a coffee page (a TV cannot
        open links, a phone can scan the code)."""
        self.log.info("Support picture shown (%s)" % SUPPORT_URL)
        xbmc.executebuiltin("ShowPicture(%s)" % SUPPORT_PICTURE)

    def show_pattern(self):
        """Troubleshooting > Show sharpness test picture: instructions, then Kodi shows the 3840x2160 picture 1:1."""
        try:
            path = self.pattern_path()
        except OSError as e:
            self.log.error("Cannot write the test picture: %s" % e)
            notify(L("pattern_failed"))
            return
        sc = self.screen()
        self.log.info("Sharpness test picture: %s, interface %dx%d (output %s)" % (
            path, sc["gui"][0], sc["gui"][1], sc["mode"] or "unknown"))
        now = L("pattern_now") % (sc["gui"][0], sc["gui"][1], sc["mode"] or "?")
        if sc["screen"][0] > 3840:
            now += " " + L("pattern_dci")
        xbmcgui.Dialog().textviewer(L("pattern_title"), "\n\n".join(
            [now] + [L(k) for k in ("pattern_1", "pattern_2", "pattern_3", "pattern_moire", "pattern_4", "pattern_5",
                                    "pattern_6")]))
        xbmc.executebuiltin("ShowPicture(%s)" % path)

    def _colour_survey(self, api, count=200):
        """Colour profile of a random sample of photos: the first 64 KB of each fit_720 preview (always pre-generated)."""
        t0 = time.time()
        photos = [p for p in api.photos(count=count, q="type:image", order="random")["items"] if p.get("Hash")][:count]
        jobs = list(photos)
        survey: dict = {}
        lock = threading.Lock()

        def worker():
            while True:
                with lock:
                    if not jobs:
                        return
                    p = jobs.pop()
                res = api.fetch_sample(api.thumb_url(p["Hash"], "fit_720"), head=65536)
                info = display.image_info(res["data"])
                if info and info.get("format") in ("jpeg", "png"):
                    with lock:
                        survey[info.get("icc")] = survey.get(info.get("icc"), 0) + 1

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for t in threads:
            t.daemon = True
            t.start()
        for t in threads:
            t.join(60)
        return survey, time.time() - t0

    def _measure(self, api, size, count=3):
        """Download the newest pictures at fit_1920 and at `size`; returns (samples for `size`, report lines)."""
        photos = [p for p in api.photos(count=count, q="type:image", order="newest")["items"] if p.get("Hash")][:count]
        sizes = ["fit_1920"] + ([size] if size != "fit_1920" else [])
        samples: list = []
        rows: list = []
        totals: dict = {}
        for p in photos:
            ow, oh = int(p.get("Width") or 0), int(p.get("Height") or 0)
            rows.append("  %s (original %dx%d)" % (api.title(p), ow, oh))
            for name in sizes:
                url = api.download_url(p["Hash"]) if name == "original" else api.thumb_url(p["Hash"], name)
                res = api.fetch_sample(url)
                info = display.image_info(res["data"]) or {"format": "none", "width": 0, "height": 0, "icc": None}
                ew, eh = (ow, oh) if name == "original" else display.expected_dims(name, ow, oh)
                w, h = info.get("width", 0), info.get("height", 0)
                note = ""
                if info["format"] == "svg":
                    note = "  <- placeholder icon, not a picture"
                elif w and ew and (w + 2 < ew or h + 2 < eh):
                    note = "  <- expected %dx%d" % (ew, eh)
                rows.append("    %-9s %dx%d %s, %d KB, %d ms, profile: %s, texture %.1f MB%s" % (
                    name, w, h, info["format"].upper(), res["bytes"] // 1024, res["ms"],
                    info.get("icc") or "none (sRGB)", display.texture_mb(w, h), note))
                t = totals.setdefault(name, [0, 0, 0])
                t[0] += 1; t[1] += res["ms"]; t[2] += res["bytes"]
                if name == size:
                    samples.append({"w": w, "h": h, "exp_w": ew, "exp_h": eh, "format": info["format"], "icc": info.get("icc")})
        for name in sizes:
            if name in totals and totals[name][0]:
                n, ms, b = totals[name]
                rows.append("  average %s: %d ms, %d KB per picture" % (name, ms // n, b // n // 1024))
        self._stat("picture_check", size=size, pictures=len(photos),
                   **{"%s_ms" % k: v[1] // max(v[0], 1) for k, v in totals.items()})
        return samples, rows

    def _progress_bg(self):
        """Lazy background progress dialog: only shown when there is real work to do."""
        state: dict = {"dlg": None}

        def update(done, total):
            dlg = state["dlg"]
            if dlg is None:
                dlg = state["dlg"] = xbmcgui.DialogProgressBG()
                dlg.create(NAME, L("reading_dates"))
            dlg.update(int(100.0 * done / max(total, 1)), message="%d / %d" % (done, total))

        def close():
            if state["dlg"] is not None:
                state["dlg"].close()
        return update, close

    def _add_album(self, api, a, date=""):
        uid = a.get("UID")
        title = a.get("Title") or uid
        n = a.get("PhotoCount")
        label = "%s (%s)" % (title, n) if n is not None else title
        cover = a.get("Thumb")
        if cover:
            # Same endpoint (and cache entry) as photo thumbnails, which is known to work.
            art = self.thumb("t|%s|%s" % (cover, self.thumb_size), api.thumb_url(cover, self.thumb_size))
        else:  # no cover photo recorded: fall back to the album-specific endpoint
            art = self.thumb("album|%s|%s" % (uid, self.thumb_size), api.album_cover_url(uid, self.thumb_size))
        li = xbmcgui.ListItem(label)
        if date:
            li.setLabel2(catalog.day(date))
        li.setArt({"thumb": art, "icon": art, "fanart": FANART})
        li.addContextMenuItems([(L("slideshow"), "RunPlugin(%s)" % self.url(action="slideshow", album=uid))])
        xbmcplugin.addDirectoryItem(self.handle, self.url(action="photos", album=uid, title=title), li, True)

    def albums(self):
        api = self.connect()
        atype = self.params.get("type", "album")
        offset = int(self.params.get("offset", 0))
        xbmcplugin.setContent(self.handle, "images")
        if atype == "album":
            return self._album_catalogue(api, offset)
        # Folders / moments / calendar months have their own dates: let the server sort and page.
        key = "albums|%s|%s|%s|%s|%d|%d" % (api.base, api.account, atype, self.sort, offset, self.page_size)
        res = self.cached_call(key, lambda: api.albums(self.page_size, offset, atype, order=self.sort))
        items, rows = res["items"], res["rows"]
        more = rows >= self.page_size
        for a in items[:self.page_size]:
            self._add_album(api, a)
        if more:
            self.add_dir("[B]%s[/B]" % L("next"), self.url(action="albums", type=atype, offset=offset + rows))
        if not items:
            notify(L("no_items"), error=False)
        xbmcplugin.endOfDirectory(self.handle, cacheToDisc=False)

    def _album_catalogue(self, api, offset):
        """Albums: loaded completely, searched/sorted/paged locally (see catalog.py)."""
        q = self.params.get("q", "").strip()
        albums = catalog.load_all(api, "album")
        if s_bool("hide_empty_albums") if s("hide_empty_albums") else True:
            albums = [a for a in albums if a.get("PhotoCount") != 0]
        dates = {}
        if self.sort != "name":
            update, close = self._progress_bg()
            t0 = time.time()
            st: dict = {}
            try:
                dates = catalog.last_photo_dates(api, self.cache, albums, self.log, progress=update,
                                                 max_age=s_int("cache_ttl_hours", 24) * 3600, stats=st)
            finally:
                close()
            if st.get("fetched"):
                self._stat("album_dates", albums=len(albums), fetched=st.get("fetched", 0), seconds=round(time.time() - t0, 2))
        shown = [a for a in albums if catalog.matches(a, q)] if q else albums
        ordered = catalog.sort_albums(shown, dates, self.sort)
        page = ordered[offset:offset + self.page_size]
        if q:
            xbmcplugin.setPluginCategory(self.handle, q)
        elif offset == 0:
            self.add_dir(L("search_albums"), self.url(action="search_albums"))
        for a in page:
            self._add_album(api, a, dates.get(a["UID"], ""))
        if offset + self.page_size < len(ordered):
            nxt = {"action": "albums", "type": "album", "offset": offset + self.page_size}
            if q:
                nxt["q"] = q
            self.add_dir("[B]%s[/B]" % L("next"), self.url(**nxt))
        if not ordered:
            notify(L("no_albums_found") if q else L("no_albums"), error=False)
        xbmcplugin.endOfDirectory(self.handle, cacheToDisc=False)

    def search_albums(self):
        q = self._search_text("kb_albums")
        if q:
            self.params = {"action": "albums", "type": "album", "q": q}
            self.albums()

    def _search_text(self, heading):
        """What to search for, '' when cancelled (the directory is then closed). Kodi runs the search entry again when
        the user comes Back to the results: then the last text is used, instead of opening the keyboard again."""
        if self.params.get("q"):  # a second attempt after logging in again
            return self.params["q"]
        window, prop = xbmcgui.Window(10000), "kodiprism.%s" % heading
        if self._coming_back() and window.getProperty(prop):
            return window.getProperty(prop)
        kb = xbmc.Keyboard("", L(heading))
        kb.doModal()
        text = kb.getText().strip() if kb.isConfirmed() else ""
        if text:
            window.setProperty(prop, text)
        else:
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        return text

    def _coming_back(self):
        """While a folder is being opened, Container.FolderPath is still the one the user leaves. Search entries are only
        in the main menu and in the plain album list, so leaving photos or results means Back (or a refresh)."""
        path = xbmc.getInfoLabel("Container.FolderPath")
        if not path.startswith(self.base):
            return False
        left = dict(parse_qsl(urlparse(path).query))
        return bool(left.get("q")) or left.get("action") in ("photos", "search", "search_albums")

    def _photo_query(self, offset, q, album, count, order=None):
        api = self.connect()
        order = order or self.sort
        if order == "random" or "1" in (self.params.get("fresh"), self.params.get("slideshow")):
            # a new draw, an always-current list, or thousands of entries read once: never written to the cache
            return api.photos(count, offset, q=q, album=album, order=order)
        key = "photos|%s|%s|%s|%s|%s|%d|%d" % (api.base, api.account, q, album, order, offset, count)
        return self.cached_call(key, lambda: api.photos(count, offset, q=q, album=album, order=order))

    def photos(self):
        api = self.connect()
        q = self.params.get("q", "")
        album = self.params.get("album", "")
        offset = int(self.params.get("offset", 0))
        flat = self.params.get("slideshow") == "1"
        order = self.params.get("order")
        if order not in ORDERS:
            order = self.sort
        if flat:  # slideshow: flat list of up to `slideshow_limit` images, no navigation items
            t_list = time.time()
            limit = s_int("slideshow_limit", 2000)
            items: list = []
            if order == "random":  # successive random draws would overlap: ask for everything at once
                res = self._photo_query(0, q, album, limit, order)
                items, pos = res["items"], res["rows"]
            else:
                pos, begin, start = 0, self.params.get("begin"), None if self.params.get("begin") else 0
                # "Slideshow from here" on a photo beyond the limit: read on until it is found, then start with it
                while (start is None and pos < 100000) or len(items) < (start or 0) + limit:
                    n = 500 if begin else min(500, limit - len(items))
                    res = self._photo_query(pos, q, album, n, order)
                    if start is None:
                        at = next((i for i, p in enumerate(res["items"]) if p.get("Hash") == begin), None)
                        if at is not None:
                            start = len(items) + at if len(items) + at >= limit else 0
                    items += res["items"]
                    pos += res["rows"]
                    if res["rows"] < n or not res["items"]:
                        break
                items = items[start or 0:]
            items = api.unique(items)[:limit]
            rows, more = pos, False
            first = next((p for p in items if p.get("Hash") and p.get("Type") not in ("video", "live", "animated")), None)
            if first:
                self._probe = (first["Hash"], self._picture_url(first["Hash"], api.file_type(first)), int(first.get("Width") or 0),
                               int(first.get("Height") or 0))
            self._stat("slideshow_list", images=len(items), order=order, seconds=round(time.time() - t_list, 2))
        else:
            res = self._photo_query(offset, q, album, self.page_size, order)
            items, rows = res["items"], res["rows"]
            more = rows >= self.page_size and bool(items) and order != "random"  # random draws cannot be paged
            if items and offset and items[0].get("UID") and items[0]["UID"] == self.params.get("after"):
                items = items[1:]  # other files of the photo that closed the previous page
        last_uid = (items[-1].get("UID") or "") if items else ""
        xbmcplugin.setContent(self.handle, "images")
        if self.params.get("title"):
            xbmcplugin.setPluginCategory(self.handle, self.params["title"])
        if offset == 0 and items and not flat:
            self.add_dir("[I]> %s[/I]" % L("slideshow"), self.url(action="slideshow", q=q, album=album))
        for p in items:
            h = p.get("Hash")
            if not h:
                continue
            title = api.title(p)
            art = api.thumb_url(h, self.thumb_size)
            # a slideshow never shows the thumbnails: no download, no look at thousands of cache files
            art = self.kodi_url(art) if flat else self.thumb("t|%s|%s" % (h, self.thumb_size), art)
            is_video = p.get("Type") == "video" or (not flat and p.get("Type") in ("live", "animated"))
            li = xbmcgui.ListItem(title)
            li.setArt({"thumb": art, "icon": art, "fanart": FANART})
            if is_video:
                tag = li.getVideoInfoTag()
                tag.setTitle(title)
                tag.setPlot(p.get("Description") or "")
                tag.setDuration(int((p.get("Duration") or 0) / 1e9))
                tag.setMediaType("video")
                li.setProperty("IsPlayable", "true")
                li.setMimeType("video/mp4")
                li.setContentLookup(False)
                plugin_url = self.url(action="play", hash=api.video_hash(p))
                xbmcplugin.addDirectoryItem(self.handle, plugin_url, li, False)
            else:
                url = self.image_url(h, api.file_type(p))
                taken = api.taken(p)
                if taken:
                    li.setLabel2(catalog.day(taken))
                    try:
                        li.getPictureInfoTag().setDateTimeTaken(taken.replace("Z", ""))
                    except (AttributeError, RuntimeError):
                        pass
                if p.get("Width") and p.get("Height"):
                    try:
                        li.getPictureInfoTag().setResolution(int(p["Width"]), int(p["Height"]))
                    except (AttributeError, RuntimeError, ValueError):
                        pass
                li.addContextMenuItems([(L("slideshow_here"), "RunPlugin(%s)" % self.url(
                    action="slideshow", q=q, album=album, begin=h, ft=api.file_type(p)))])
                li.setMimeType("image/jpeg")
                xbmcplugin.addDirectoryItem(self.handle, url, li, False)
        if more:
            nxt = dict(self.params, action="photos", offset=offset + rows, after=last_uid)
            self.add_dir("[B]%s[/B]" % L("next"), self.url(**nxt))
        if order == "random" and items and not flat:
            again = dict(self.params, action="photos", order="random", r=int(time.time()))
            again.pop("offset", None)
            self.add_dir("[B]%s[/B]" % L("shuffle"), self.url(**again))
        if not items:
            notify(L("no_items"), error=False)
        self._thumbnails = bool(items) and not flat and s_bool("photo_thumbnails")
        # "Shuffle again" replaces the list, otherwise Back would walk through every earlier draw
        xbmcplugin.endOfDirectory(self.handle, updateListing="r" in self.params, cacheToDisc=False)

    def _show_thumbnails(self):
        """Switch the list of photos just sent to the skin's thumbnail view (Kodi opens lists of pictures as text)."""
        if not display.skin_has_view(xbmcvfs, THUMBNAIL_VIEW):
            return
        tries = 0
        for _ in range(30):  # Kodi shows the list a moment after endOfDirectory()
            if not xbmc.getCondVisibility("Window.IsActive(pictures)"):
                return  # e.g. read for a widget of the home screen
            if (xbmc.getInfoLabel("Container.FolderPath") == self.here and xbmc.getCondVisibility("Container.Content(images)")
                    and not xbmc.getCondVisibility("Container.IsUpdating")):
                # asked too early Kodi does not know the view yet and picks another one: look, and ask again
                if xbmc.getCondVisibility("Control.IsVisible(%d)" % THUMBNAIL_VIEW) or tries == 5:
                    return
                tries += 1
                xbmc.executebuiltin("Container.SetViewMode(%d)" % THUMBNAIL_VIEW)
                xbmc.sleep(150)
            xbmc.sleep(100)

    def _picture_url(self, h, file_type=""):
        api = self.connect()
        size = self.picture_size()
        if size == "original" and file_type and file_type not in KODI_FILES:
            size = display.pick_fit(self.screen()["gui"][0], self.screen()["gui"][1], api.thumbs)
        return api.download_url(h) if size == "original" else api.thumb_url(h, size)

    def image_url(self, h, file_type=""):
        return self.kodi_url(self._picture_url(h, file_type))

    def screen(self):
        """What Kodi draws at: output mode, refresh rate, GUI limit and the resulting interface size."""
        if self._screen is None:
            mode = xbmc.getInfoLabel("System.ScreenMode")
            mw, mh, hz = display.parse_mode(mode)
            try:
                sw, sh = int(xbmc.getInfoLabel("System.ScreenWidth")), int(xbmc.getInfoLabel("System.ScreenHeight"))
            except ValueError:
                sw, sh = mw, mh
            limit = slideshow_fx.get_setting(xbmc.executeJSONRPC, "videoscreen.limitguisize")
            limit = limit if isinstance(limit, int) and not isinstance(limit, bool) else None
            expected = display.gui_size(sw, sh, hz, limit or 0)
            # xbmcgui.getScreenWidth/Height = CGraphicContext::GetWidth/Height = the size Kodi really renders its
            # interface at (fixed at start-up: a changed GUI limit only applies after a restart)
            try:
                rendered = (int(xbmcgui.getScreenWidth()), int(xbmcgui.getScreenHeight()))
            except (AttributeError, TypeError, ValueError, RuntimeError):
                rendered = (0, 0)
            self._screen = {"mode": mode, "screen": (sw, sh), "hz": hz, "limit": limit, "expected": expected,
                            "rendered": rendered if rendered[0] > 0 and rendered[1] > 0 else None,
                            "gui": rendered if rendered[0] > 0 and rendered[1] > 0 else expected,
                            "known": sw > 0 and sh > 0}
        return self._screen

    def picture_size(self):
        """The PhotoPrism size to ask for: the setting, or for 'auto' the smallest fit size covering Kodi's interface."""
        if self.full_size != "auto":
            return self.full_size
        gw, gh = self.screen()["gui"]
        return display.pick_fit(gw, gh, self.api.thumbs if self.api else None)

    def search(self):
        q = self._search_text("kb_photos")
        if q:
            self.params = {"q": q, "title": q}
            self.photos()

    def play(self):
        api = self.connect()
        self._check_session()  # the list may have been open for hours
        url = self.kodi_url(api.video_url(self.params["hash"], s("video_format") or "avc"))
        li = xbmcgui.ListItem(path=url)
        li.setMimeType("video/mp4")
        li.setContentLookup(False)
        xbmcplugin.setResolvedUrl(self.handle, True, li)

    def slideshow(self):
        """Ask for the order, then start Kodi's picture slideshow over a flat plugin listing."""
        begin = self.params.get("begin")
        if begin:  # its address must be the same as in the list: same token, so a session that is still good
            self.connect()
            self._check_session()
        order = self.params.get("order")
        if order not in SLIDESHOW_ORDERS:
            choice = xbmcgui.Dialog().select(L("slideshow_order"), [L("newest"), L("oldest"), L("random")])
            if choice < 0:  # cancelled
                return
            order = SLIDESHOW_ORDERS[choice]
        q = self.params.get("q", "")
        if not MEDIA_FILTER.search(q):
            q = (q + " " + PHOTO_TYPES).strip()
        extra = {"begin": begin} if begin and order != "random" else {}
        url = self.url(action="photos", q=q, album=self.params.get("album", ""), slideshow="1", order=order, **extra)
        # An explicit [not]random flag keeps Kodi's global "Randomise" setting from overriding the choice.
        args = [url, "random" if order == "random" else "notrandom"]
        if extra:  # "slideshow from here": start at that picture
            args.append('beginslide="%s"' % self.image_url(begin, self.params.get("ft", "")))
        self._prepare_effects()
        sc = self.screen()
        self.log.info("Slideshow pictures: interface %dx%d (output %s, GUI limit %s), full size %s -> %s" % (
            sc["gui"][0], sc["gui"][1], sc["mode"] or "unknown", sc["limit"], self.full_size, self.picture_size()))
        self.log.info("Starting slideshow: order=%s album=%s q=%s begin=%s" % (
            order, self.params.get("album", ""), q, begin or "-"))
        xbmc.executebuiltin("SlideShow(%s)" % ",".join(args))

    def _prepare_effects(self):
        """Pan/zoom off and a true display time for this slideshow (the service restores Kodi's settings afterwards)."""
        if xbmcgui.Window(10000).getProperty(slideshow_fx.SERVICE_PROP) != "1":
            self.log.warning("The KodiPrism background service is not running (restart Kodi after installing): "
                             "pan/zoom and display time left to Kodi")
            return
        sc = self.screen()
        try:
            slideshow_fx.Guard(xbmc.executeJSONRPC, PROFILE, self.log).prepare(
                s_bool("disable_pan_zoom") if s("disable_pan_zoom") else True, sc["hz"],
                # the GUI limit setting exists only on GBM (LibreELEC)
                slideshow_fx.PACE_GBM if sc["limit"] is not None else slideshow_fx.PACE_OTHER,
                redraw=xbmcgui.Window(10000).getProperty(slideshow_fx.REDRAW_PROP) == "1")
        except OSError as e:  # e.g. disk full: the slideshow matters more
            self.log.warning("Slideshow settings left unchanged, cannot save their values: %s" % e)

    def slideshow_settings(self):
        alive = xbmcgui.Window(10000).getProperty(slideshow_fx.SERVICE_PROP) == "1"
        xbmcgui.Dialog().textviewer("KodiPrism - slideshow settings",
                                    slideshow_fx.describe(xbmc.executeJSONRPC, PROFILE, alive))

    def clear_cache(self):
        n = self.cache.clear()
        notify(L("cache_cleared") % n, error=False)

    def test_connection(self):
        """Step-by-step connection check shown in a text viewer. Uses the *saved* settings."""
        lines = []

        def step(ok, text):
            lines.append("[%s] %s" % ("OK  " if ok else "FAIL", text))
            self.log.info("test_connection: %s" % lines[-1])

        raw = s("server_url").strip()
        lines.append("Server address entered: %s" % (raw or "(empty)"))
        passed = False
        try:
            base = normalize_base_url(raw)
            step(True, "Address used: %s%s" % (base, "" if base == raw else "  (corrected automatically)"))
            api = PhotoPrism(base, timeout=s_int("timeout", 15),
                             verify=s_bool("verify_ssl") if s("verify_ssl") else True,
                             log=self.log, user_agent=self.user_agent)
            try:
                ms, body = api.ping()
                step(True, "Server reachable in %d ms (status: %s)" % (ms, body.strip() or "empty reply"))
            except AuthError:
                step(True, "Server reachable (its status page asks for a login)")
            if s("auth_mode") == "1":
                if not s("token").strip():
                    raise AuthError("No app password / access token entered in settings")
                cfg = api.login_token(s("token").strip())
                who = "App password / access token accepted"
            else:
                if not s("username"):
                    raise AuthError("No username entered in settings")
                cfg = api.login_password(s("username"), s("password")).get("config") or {}
                who = "Logged in as '%s'" % s("username")
            self._register_secrets(api)
            step(True, who)
            if cfg.get("version"):
                step(True, "PhotoPrism version: %s" % cfg.get("version"))
            api.albums(count=1)
            api.photos(count=1)
            step(True, "Library readable (albums and photos queries answered)")
            passed = True
        except ApiError as e:
            step(False, str(e))
        lines.append("")
        if passed:
            lines.append("All checks passed. If browsing still fails, enable debug logging in")
            lines.append("Troubleshooting, retry, then open 'View add-on log'.")
        else:
            lines.append("Fix the first [FAIL] line above and run the test again.")
            lines.append("More detail: Settings > Troubleshooting > View add-on log.")
        lines.append("")
        lines.append("This test uses the saved settings: press OK in the settings dialog first.")
        xbmcgui.Dialog().textviewer("KodiPrism - connection test", "\n".join(lines))

    def show_log(self):
        header = ["Add-on log: %s" % self.log.path,
                  "Kodi log:   %s   (search for [%s])" % (xbmcvfs.translatePath("special://logpath/kodi.log"), ADDON_ID),
                  "Debug logging: %s" % ("ON" if self.log.debug_enabled
                                         else "OFF - turn it on in Troubleshooting to record every request"),
                  "Newest entries are at the bottom.", "-" * 40]
        xbmcgui.Dialog().textviewer("KodiPrism - add-on log",
                                    "\n".join(header) + "\n" + (self.log.tail(150) or "(the log is empty)\n"))

    def clear_log(self):
        self.log.clear()
        notify(L("log_cleared"), error=False)

    def dispatch(self):
        self._prefetch = []
        action = self.params.get("action")
        routes = {None: self.root, "albums": self.albums, "photos": self.photos, "on_this_day": self.on_this_day,
                  "search": self.search, "search_albums": self.search_albums, "play": self.play,
                  "slideshow": self.slideshow, "slideshow_settings": self.slideshow_settings, "support_info": self.support_info,
                  "check_display": self.check_display, "show_pattern": self.show_pattern,
                  "support": self.support,
                  "clear_cache": self.clear_cache, "test_connection": self.test_connection,
                  "show_log": self.show_log, "clear_log": self.clear_log}
        fn = routes.get(action)
        if fn is None:
            self.log.warning("Unknown action %s" % action)
            self._close_action()
            return
        self.log.debug("action=%s params=%s" % (action, self.params))
        try:
            try:
                fn()
            except AuthError:
                if self.api is None:
                    raise
                self.invalidate_session()  # stale token: retry once with fresh login
                self._prefetch = []
                fn()
        except AuthError as e:
            self.log.warning("Action %s: %s" % (action, e))
            notify(str(e))
            self._fail(action)
        except ApiError as e:
            self.log.error("Action %s failed: %s" % (action, e))
            notify(str(e))
            self._fail(action)
        except Exception:
            self.log.exception("Unexpected error in action %r" % action)
            notify(L("unexpected"))
            self._fail(action)
        else:
            if action in ACTION_ONLY:
                self._close_action()
            if self._thumbnails:
                self._show_thumbnails()
            if self.api:
                self.run_prefetch()
                self.run_probe()

    def _close_action(self):
        if self.handle >= 0:
            xbmcplugin.endOfDirectory(self.handle, succeeded=False, cacheToDisc=False)

    def _fail(self, action):
        if action in (None, "albums", "photos", "on_this_day", "search", "search_albums"):  # every action that builds a directory
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        elif action in ACTION_ONLY:
            self._close_action()
        elif action == "play":
            xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())


def run(argv):
    Plugin(argv).dispatch()
