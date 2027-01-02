# -*- coding: utf-8 -*-
"""Kodi settings KodiPrism changes while its slideshow runs, and puts back afterwards.

1. "Use pan and zoom effects" (`slideshow.displayeffects`) is switched off. Kodi has no per-slideshow switch.
2. The display time (`slideshow.staytime`) is made true. Kodi counts it in *frames* (seconds x refresh rate), but with
   a still picture there is nothing to redraw, so Kodi no longer waits for the screen: it just sleeps 10 ms per frame
   on LibreELEC (GBM), i.e. ~95 frames per second whatever the refresh rate (at 60 Hz 5 s last ~3 s, at 24 Hz ~1.3 s),
   and 40 ms elsewhere (5 s last ~12 s).
   * The service therefore keeps one invisible pixel animated over the slideshow (service_main.Redraw): Kodi then
     redraws that pixel, waits for the screen, and its own time is exact at every refresh rate.
   * If that is not possible, or the box cannot keep up with the screen, Kodi is asked for another number of seconds
     that gives the right time at the pace measured by the service (see Pace).

How:
  * before starting a slideshow the plugin calls Guard.prepare(): the previous values are written to
    <profile>/fx_restore.json, then the settings are changed;
  * the background service (service.py) calls Guard.tick() and, when the slideshow window has closed (or never
    opened), Guard.restore() puts the values back and deletes the file;
  * if Kodi stopped in between (crash, power cut) the service restores the values on its next start.

The plugin only touches the settings while the service is alive (Window(10000) property), because
nothing else would restore them. All Kodi access goes through the injected `execute` (JSON-RPC) so the
logic is unit-testable.
"""
import json
import os
import time

SETTING_ID = "slideshow.displayeffects"
STAY_ID = "slideshow.staytime"           # whole seconds, 1..100
PACE_NAME = "slideshow_pace.json"        # {refresh rate: measured frames per second with a still picture}
PACE_GBM, PACE_OTHER = 92.0, 24.0        # first guess: 10 ms (LibreELEC) or 40 ms of sleep per frame, plus overhead
SAME = 0.08                              # the service looks 5 times a second: smaller differences mean nothing
LEARN_FROM = 3                           # seconds: shorter times are measured too roughly to be remembered
PACE_MIN, PACE_MAX = 8.0, 130.0          # anything else is not a pace: the user skipped, a video, a slow download
STATE_NAME = "fx_restore.json"
SERVICE_PROP = "kodiprism.service"      # set on the Home window while service.py runs
REDRAW_PROP = "kodiprism.redraw"         # set while the service believes it can keep the screen busy
GRACE = 90                               # seconds to wait for the slideshow window to appear


def _call(execute, method, params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    try:
        out = json.loads(execute(json.dumps(request)))
    except (ValueError, TypeError):
        return None
    return out if isinstance(out, dict) else None


def get_setting(execute, setting):
    """Current value of any Kodi setting, or None if it cannot be read (unknown, hidden on this platform, error)."""
    out = _call(execute, "Settings.GetSettingValue", {"setting": setting})
    if not out or "error" in out:
        return None
    return (out.get("result") or {}).get("value")


def get_value(execute, setting=SETTING_ID):
    """Current boolean value of a Kodi setting, or None if it cannot be read."""
    value = get_setting(execute, setting)
    return value if isinstance(value, bool) else None


def set_value(execute, value, setting=SETTING_ID):
    out = _call(execute, "Settings.SetSettingValue", {"setting": setting, "value": value})
    return bool(out) and "error" not in out and out.get("result") is True


def fade(stay):
    """Seconds of cross-fade Kodi uses for a display time (CSlideShowPic: 20 %, at most 3 s; its pace is right)."""
    return min(0.2 * stay, 3.0)


def period(stay, hz, pace):
    """Seconds from one picture to the next when Kodi counts `stay` x `hz` frames and really does `pace` per second."""
    return stay * hz / pace + fade(stay)


def corrected_stay(stay, hz, pace):
    """The whole number of seconds to ask Kodi for, so that pictures change as often as they should with `stay`."""
    wanted = stay + fade(stay)
    return min(range(1, 101), key=lambda x: (abs(period(x, hz, pace) - wanted), abs(x - stay)))


class Pace(object):
    """Works out the real pace from the times at which the slideshow changes picture."""
    SKIP = 2      # after a change of the setting: the picture on screen and the one already loaded still use the old one
    ENOUGH = 3

    def __init__(self, stay, hz):
        self.stay, self.hz = stay, hz
        self.index, self.since, self.skip, self.found = None, None, self.SKIP, []

    def feed(self, now, index, paused):
        """Call often. Returns the pace once it is known well enough, else None."""
        if paused or not index:
            self.index = self.since = None
            return None
        if index == self.index:
            return None
        since, self.index, self.since = self.since, index, now
        if since is None:
            return None
        if self.skip:
            self.skip -= 1
            return None
        still = now - since - fade(self.stay)
        pace = self.stay * self.hz / still if still > 0 else 0
        if not PACE_MIN <= pace <= PACE_MAX:
            return None
        self.found = (self.found + [pace])[-7:]
        return sorted(self.found)[len(self.found) // 2] if len(self.found) >= self.ENOUGH else None


class Fps(object):
    """The frames per second Kodi says it draws (updated every second); only meaningful while the screen is kept busy.
    Unlike the time between pictures it does not depend on how fast the pictures arrive."""
    WAIT, READS, WINDOW = 2.0, 5, 15

    def __init__(self):
        self.next, self.found, self.bad = None, [], 0

    @property
    def useless(self):
        return self.bad >= self.READS and not self.found

    def feed(self, now, label):
        if self.next is None:
            self.next = now + self.WAIT  # the first picture is still being loaded
        if now < self.next:
            return None
        self.next = now + 0.9
        try:
            value = float(str(label).replace(",", "."))
        except ValueError:
            self.bad += 1
            return None
        self.found = (self.found + [value])[-self.WINDOW:]
        if len(self.found) < self.READS:
            return None
        pace = sorted(self.found)[len(self.found) // 2]
        return pace if PACE_MIN <= pace <= PACE_MAX else None


class Guard(object):
    def __init__(self, execute, profile_dir, log, clock=time.time, redraw=None):
        self.execute = execute
        self.profile = profile_dir
        self.path = os.path.join(profile_dir, STATE_NAME)
        self.log = log
        self.clock = clock
        self.seen_active = False
        self._ts = None  # which prepare() the service is watching
        self._pace = None
        self.ts = None            # of the KodiPrism slideshow seen by the last tick, None without one
        self._fps = None
        self._settled = False
        self._learned = None      # (key, pace) to remember when the slideshow ends
        self.redraw = redraw      # service only: .on() -> bool, .off()

    # ---- files ----
    @staticmethod
    def _load(path):
        try:
            with open(path, encoding="utf-8") as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            return None
        return st if isinstance(st, dict) else None

    def _read(self):
        """{"restore": {setting: value}, "ts": ..., "pace": {"stay": wanted, "asked": in Kodi, "hz": ...} or None}"""
        st = self._load(self.path)
        if st and not isinstance(st.get("restore"), dict):  # written by a version up to 1.6.2
            st = {"restore": {st.get("setting", SETTING_ID): st.get("value", True)}, "ts": st.get("ts", 0)}
        return st

    def _write(self, st, path=None):
        path = path or self.path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"  # never leave a half-written file: the user's settings would not be restored
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(st, fh)
        os.replace(tmp, path)

    def _remove(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    def pending(self):
        return self._read() is not None

    @staticmethod
    def _key(hz, redraw):
        return "%d%s" % (round(hz), "r" if redraw else "")

    def known_pace(self, hz, guess, redraw=False):
        """The pace measured by earlier slideshows at this refresh rate, else the guess."""
        value = (self._load(os.path.join(self.profile, PACE_NAME)) or {}).get(self._key(hz, redraw))
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and PACE_MIN <= value <= PACE_MAX
        return value if ok else guess

    # ---- plugin side ----
    def prepare(self, effects_off=True, hz=60.0, guess=PACE_OTHER, redraw=False):
        """Call right before starting a slideshow. True if pan and zoom is off during it.

        guess: the pace to assume with a still screen; redraw: the service can keep the screen busy (pace = hz)."""
        hz = hz if hz and hz > 0 else 60.0  # what Kodi assumes too
        st = self._read()
        # an earlier slideshow may not have been restored yet: its saved values are the user's
        saved = dict(st["restore"]) if st else {}
        effects = get_value(self.execute)
        if effects is None:
            self.log.warning("Cannot read Kodi setting %s: pan/zoom left unchanged" % SETTING_ID)
        wanted = {}
        if effects and effects_off:
            wanted[SETTING_ID] = False
            saved.setdefault(SETTING_ID, True)
        off = effects is False or bool(wanted)
        now = get_setting(self.execute, STAY_ID)
        stay = saved.get(STAY_ID, now)
        pace = None
        if off and isinstance(stay, int) and not isinstance(stay, bool) and stay > 0:
            asked = corrected_stay(stay, hz, self.known_pace(hz, hz if redraw else guess, redraw))
            pace = {"stay": stay, "asked": asked, "hz": hz, "redraw": bool(redraw), "guess": guess}
            if asked != now:
                wanted[STAY_ID] = asked
                saved[STAY_ID] = stay
        if not saved and not pace:
            return off
        self.seen_active = False
        self._write({"restore": saved, "ts": self.clock(), "pace": pace})
        failed = [k for k, v in sorted(wanted.items()) if not set_value(self.execute, v, k)]
        for setting in failed:
            self.log.warning("Cannot change Kodi setting %s: left unchanged" % setting)
            saved.pop(setting, None)
        if SETTING_ID in failed:  # the effect stays on after all: Kodi's own time is right
            off = False
            if STAY_ID in saved and set_value(self.execute, stay, STAY_ID):
                saved.pop(STAY_ID)
        if failed:
            pace = None
            if not saved:
                self._remove()
                return off
            self._write({"restore": saved, "ts": self.clock(), "pace": None})
        self.log.info("Slideshow: pan and zoom %s, display time %s (Kodi's settings are restored when it ends)" % (
            "off" if off else "on", "%d s, asked to Kodi as %d s" % (pace["stay"], pace["asked"]) if pace else "left to Kodi"))
        return off

    # ---- service side ----
    def restore(self):
        """Put the saved values back. True when nothing is left to restore."""
        st = self._read()
        if not st:
            return True
        left = {k: v for k, v in st["restore"].items() if not set_value(self.execute, v, k)}
        if not left:
            self._remove()
            self.seen_active = False
            self._pace = None
            if st["restore"]:
                self.log.info("Slideshow settings restored")
            return True
        self.log.warning("Could not restore Kodi setting %s yet; will retry" % ", ".join(sorted(left)))
        return False

    def _end(self):
        """The slideshow is over: everything back, and remember the pace (once per slideshow, only when it changed)."""
        if self.redraw:
            self.redraw.off()
        if self._learned:
            key, pace = self._learned
            self._learned = None
            known = self._load(os.path.join(self.profile, PACE_NAME)) or {}
            old = known.get(key)
            if not isinstance(old, (int, float)) or abs(old - pace) > 0.05 * pace:
                try:
                    self._write(dict(known, **{key: round(pace, 1)}), os.path.join(self.profile, PACE_NAME))
                except OSError as e:
                    self.log.debug("Slideshow pace not saved: %s" % e)
        self.restore()

    def tick(self, slideshow_active, index="", paused=False, fps=""):
        """Returns True while the pace is being measured (then call again soon)."""
        st = self._read()
        self.ts = st.get("ts", 0) if st else None
        if not st:
            self.seen_active = False
            return False
        if st.get("ts") != self._ts:  # another slideshow was started since the last look: wait for its window again
            self._ts = st.get("ts")
            self.seen_active = False
            self._pace = None
        if slideshow_active:
            self.seen_active = True
            return self._measure(st, index, paused, fps)
        if self.seen_active:
            self._end()                                       # the slideshow has just ended
        elif abs(self.clock() - st.get("ts", 0)) > GRACE:  # abs: the clock of a box may be set right after the start
            self.log.warning("Slideshow window never appeared: restoring its settings")
            self.restore()
        return False

    def covered(self):
        """Keep everything as it is; when the slideshow is back its window is a new one (the pixel is added again)."""
        if self._pace is not None:
            if self.redraw:
                self.redraw.off()
            self._pace = None

    def _ask(self, st, asked):
        """Another number of seconds for Kodi, with the user's value safe on disk first."""
        p = st["pace"]
        if asked == p["asked"]:
            return False
        st["restore"].setdefault(STAY_ID, p["stay"])
        self._write(dict(st, pace=dict(p, asked=asked)))
        if not set_value(self.execute, asked, STAY_ID):
            return False
        p["asked"] = asked
        return True

    def _measure(self, st, index, paused, fps):
        p = st.get("pace")
        if not isinstance(p, dict):
            return False
        try:
            if self._pace is None:  # the slideshow has just appeared
                if p.get("redraw") and not (self.redraw and self.redraw.on()):
                    p["redraw"] = False
                    self._write(st)
                    self._ask(st, corrected_stay(p["stay"], p["hz"], self.known_pace(p["hz"], p.get("guess", PACE_OTHER))))
                self._pace = Pace(p["asked"], p["hz"])
                self._fps = Fps() if p.get("redraw") else None
                self._settled = False
            if self._fps:
                pace = self._fps.feed(self.clock(), fps)
                if self._fps.useless:  # this Kodi does not say: time the pictures
                    self._fps = None
            else:
                pace = self._pace.feed(self.clock(), index, paused)
            if pace is None:
                return self._fps is None
            if p.get("redraw") and abs(pace / p["hz"] - 1) < SAME:
                pace = p["hz"]  # the box keeps up: Kodi is right, the difference is the precision of the measure
            if p["stay"] >= LEARN_FROM or p.get("redraw"):
                self._learned = (self._key(p["hz"], p.get("redraw")), pace)
            better = corrected_stay(p["stay"], p["hz"], pace)
            if self._fps and self._settled:  # the number moves a little all the time: do not follow it
                off = [abs(period(x, p["hz"], pace) - period(p["stay"], p["hz"], p["hz"])) for x in (better, p["asked"])]
                if off[1] - off[0] < 0.1 * p["stay"]:
                    return False
            self._settled = True
            if self._ask(st, better):
                self.log.info("Slideshow: Kodi really runs at %.0f frames/s, not %.0f: display time %d s now asked as %d s"
                              % (pace, p["hz"], p["stay"], p["asked"]))
                self._pace = Pace(p["asked"], p["hz"])
        except OSError as e:
            self.log.debug("Slideshow state not saved: %s" % e)
        return self._fps is None


def service_loop(guard, monitor, is_slideshow_active, slide=lambda: ("", False, ""), is_covered=lambda: False,
                 is_ours=lambda: False, is_near=lambda: False, viewer=None):
    """Body of service.py: restore leftovers, then watch until Kodi exits.

    is_ours: the picture on the screen comes from PhotoPrism. Opened alone (no slideshow) it needs the moving pixel too,
    so that it is drawn exactly like the pictures of a slideshow.
    viewer: viewer.Viewer, told what happens to single photos.
    is_near: the user is browsing pictures, one may be opened at any moment: look more often.

    is_covered: a video of the slideshow or the screensaver has taken the screen, the slideshow comes back after it."""
    guard.restore()
    alone = False
    while not monitor.abortRequested():
        active = is_slideshow_active()
        if not active and guard.seen_active and is_covered():
            guard.covered()
            if monitor.waitForAbort(1):
                break
            continue
        measuring = guard.tick(active, *(slide() if active else ("", False, "")))
        if guard.redraw and guard.ts is None:  # not a KodiPrism slideshow
            if active and not alone and is_ours():
                alone = guard.redraw.on()
            elif alone and not active:
                guard.redraw.off()
                alone = False
        else:
            alone = False  # the slideshow has its own pixel
        near = not active and is_near()
        if viewer and near:
            viewer.browsing()
        elif viewer and active and guard.ts is None:
            viewer.opened(is_ours())
        soon = (not alone and guard.ts is None) if active else near
        if monitor.waitForAbort(0.2 if measuring else 0.3 if soon else 1):
            break
    if guard.redraw:
        guard.redraw.off()
    guard.restore()


def describe(execute, profile_dir, service_alive):
    """Text for the 'Check slideshow settings' diagnostic: which Kodi settings exist and their values."""
    lines = ["KodiPrism background service: %s" % ("running" if service_alive else "NOT running (pan/zoom option has no effect)"),
             "Settings restore pending: %s" % ("yes" if os.path.exists(os.path.join(profile_dir, STATE_NAME)) else "no"),
             "Setting used: %s = %s" % (SETTING_ID, get_value(execute)),
             "Display time: %s = %s | measured pace: %s" % (STAY_ID, get_setting(execute, STAY_ID),
                                                            Guard._load(os.path.join(profile_dir, PACE_NAME)) or "not yet"), ""]
    out = _call(execute, "Settings.GetSettings", {"level": "expert"})
    settings = ((out or {}).get("result") or {}).get("settings") or []
    found = [s for s in settings if "slideshow" in str(s.get("id", "")) or "picture" in str(s.get("id", ""))]
    lines.append("Kodi settings whose id mentions slideshow/picture (%d):" % len(found))
    for s in sorted(found, key=lambda x: x.get("id", "")):
        lines.append("  %s = %s" % (s.get("id"), s.get("value")))
    if not found:
        lines.append("  (none found: JSON-RPC may be disabled or the names differ in this Kodi version)")
    return "\n".join(lines)
