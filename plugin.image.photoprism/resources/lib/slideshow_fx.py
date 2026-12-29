# -*- coding: utf-8 -*-
"""Kodi settings KodiPrism changes while its slideshow runs, and puts back afterwards.

1. "Use pan and zoom effects" (`slideshow.displayeffects`) is switched off. Kodi has no per-slideshow switch.
2. "Amount of time to display each image" (`slideshow.staytime`) is corrected. Kodi counts it in *frames* (seconds x
   refresh rate), but with a still picture there is nothing to redraw, so Kodi no longer waits for the screen: it just
   sleeps 10 ms per frame on LibreELEC (GBM), i.e. ~90 frames per second instead of 60 (5 s last ~3 s), and 40 ms
   elsewhere (5 s last ~12 s). With pan and zoom on, every frame is redrawn and the time is right. The correction starts
   from a known pace; the service then measures the real one and refines it (see Pace).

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
PACE_MIN, PACE_MAX = 8.0, 130.0          # anything else is not a pace: the user skipped, a video, a slow download
STATE_NAME = "fx_restore.json"
SERVICE_PROP = "kodiprism.service"      # set on the Home window while service.py runs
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


class Guard(object):
    def __init__(self, execute, profile_dir, log, clock=time.time):
        self.execute = execute
        self.profile = profile_dir
        self.path = os.path.join(profile_dir, STATE_NAME)
        self.log = log
        self.clock = clock
        self.seen_active = False
        self._ts = None  # which prepare() the service is watching
        self._pace = None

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

    def known_pace(self, hz, guess):
        """The pace measured by earlier slideshows at this refresh rate, else the guess."""
        value = (self._load(os.path.join(self.profile, PACE_NAME)) or {}).get("%d" % round(hz))
        return value if isinstance(value, (int, float)) and PACE_MIN <= value <= PACE_MAX else guess

    # ---- plugin side ----
    def prepare(self, effects_off=True, hz=60.0, guess=PACE_OTHER):
        """Call right before starting a slideshow. True if pan and zoom is off during it."""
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
        stay = saved.get(STAY_ID, get_setting(self.execute, STAY_ID))
        pace = None
        if off and isinstance(stay, int) and not isinstance(stay, bool) and stay > 0:
            asked = corrected_stay(stay, hz, self.known_pace(hz, guess))
            pace = {"stay": stay, "asked": asked, "hz": hz}
            wanted[STAY_ID] = asked
            saved[STAY_ID] = stay
        if not saved:
            return off
        self._write({"restore": saved, "ts": self.clock(), "pace": pace})
        self.seen_active = False
        for setting, value in sorted(wanted.items()):
            if not set_value(self.execute, value, setting):
                self.log.warning("Cannot change Kodi setting %s: left unchanged" % setting)
                saved.pop(setting, None)
                if setting == SETTING_ID:
                    off = False
                else:
                    pace = None
        if not off and pace:  # the effect stays on after all: Kodi's own time is right
            set_value(self.execute, pace["stay"], STAY_ID)
            saved.pop(STAY_ID, None)
            pace = None
        if not saved:
            self._remove()
            return off
        self._write({"restore": saved, "ts": self.clock(), "pace": pace})
        self.log.info("Slideshow: pan and zoom %s, %s (restored when it ends)" % (
            "off" if off else "on", "display time %d s, asked to Kodi as %d s" % (pace["stay"], pace["asked"])
            if pace else "display time left to Kodi"))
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
            self.log.info("Slideshow settings restored")
            return True
        self.log.warning("Could not restore Kodi setting %s yet; will retry" % ", ".join(sorted(left)))
        return False

    def tick(self, slideshow_active, index="", paused=False):
        """Returns True while the pace is being measured (then call again soon)."""
        st = self._read()
        if not st:
            self.seen_active = False
            return False
        if st.get("ts") != self._ts:  # another slideshow was started since the last look: wait for its window again
            self._ts = st.get("ts")
            self.seen_active = False
            self._pace = None
        if slideshow_active:
            self.seen_active = True
            return self._measure(st, index, paused)
        if self.seen_active:
            self.restore()                                    # the slideshow has just ended
        elif self.clock() - st.get("ts", 0) > GRACE:
            self.log.warning("Slideshow window never appeared: restoring its settings")
            self.restore()
        return False

    def _measure(self, st, index, paused):
        p = st.get("pace")
        if not isinstance(p, dict):
            return False
        if self._pace is None:
            self._pace = Pace(p["asked"], p["hz"])
        pace = self._pace.feed(self.clock(), index, paused)
        if pace is None:
            return True
        try:
            known = self._load(os.path.join(self.profile, PACE_NAME)) or {}
            key = "%d" % round(p["hz"])
            if abs(known.get(key, 0) - pace) > 1:
                known[key] = round(pace, 1)
                self._write(known, os.path.join(self.profile, PACE_NAME))
            asked = corrected_stay(p["stay"], p["hz"], pace)
            if asked != p["asked"] and set_value(self.execute, asked, STAY_ID):
                self.log.info("Slideshow: Kodi runs at %.0f frames/s with a still picture, not %.0f: display time %d s "
                              "now asked as %d s" % (pace, p["hz"], p["stay"], asked))
                p["asked"] = asked
                self._write(st)
                self._pace = Pace(asked, p["hz"])
        except OSError as e:
            self.log.debug("Slideshow pace not saved: %s" % e)
        return True


def service_loop(guard, monitor, is_slideshow_active, slide=lambda: ("", False)):
    """Body of service.py: restore leftovers, then watch until Kodi exits."""
    guard.restore()
    while not monitor.abortRequested():
        active = is_slideshow_active()
        measuring = guard.tick(active, *(slide() if active else ("", False)))
        if monitor.waitForAbort(0.2 if measuring else 1):
            break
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
