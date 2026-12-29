"""The display time of slideshow pictures: Kodi counts frames, KodiPrism corrects (docs/knowledge.md section 26)."""
import json
import os

import pytest

from support import KODI_SETTINGS, LOG, PROFILE, RPC, SCREEN, STATE, WIN, fresh, fx, kodi, plugin, run

STAY, FX = fx.STAY_ID, fx.SETTING_ID
PACE_FILE = os.path.join(PROFILE, fx.PACE_NAME)


@pytest.fixture(autouse=True)
def no_measured_pace():
    if os.path.exists(PACE_FILE):
        os.remove(PACE_FILE)
    yield
    if os.path.exists(PACE_FILE):
        os.remove(PACE_FILE)


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def guard(clock, redraw=None):
    return fx.Guard(plugin.xbmc.executeJSONRPC, PROFILE, plugin.Plugin(["x", "1", ""]).log, clock, redraw)


class Pixel:
    """Stands for service_main.Redraw."""
    def __init__(self, works=True):
        self.works, self.shown, self.times = works, False, 0

    def on(self):
        self.shown = self.works; self.times += 1
        return self.works

    def off(self):
        self.shown = False


def show(service, clock, pace, hz=60.0, pictures=12, fps=""):
    """A slideshow in a Kodi that really runs at `pace` frames per second. Returns the seconds between pictures."""
    shown, loaded = [], [KODI_SETTINGS[STAY]] * 2      # the picture on screen and the next one are already loaded
    for n in range(1, pictures + 1):
        stay = loaded.pop(0)
        loaded.append(KODI_SETTINGS[STAY])
        length = fx.period(stay, hz, pace)
        end = clock.t + length
        while clock.t < end:
            service.tick(True, "%d/99" % n, False, fps)
            clock.t += 0.2
        shown.append(length)
    return shown


@pytest.mark.parametrize("stay,hz,pace,asked", [(5, 60, 92, 7), (5, 60, 60, 5), (5, 60, 24, 2), (3, 60, 92, 4), (10, 60, 96, 15), (1, 60, 24, 1)])
def test_corrected_stay(stay, hz, pace, asked):
    """The first four and the fifth are what a real Kodi 21 confirmed."""
    assert fx.corrected_stay(stay, hz, pace) == asked


def test_correction_is_always_the_best_whole_second():
    for stay in (1, 2, 3, 5, 8, 15, 30, 100):
        for hz in (24, 30, 50, 60):
            for pace in (24, 60, 92):
                want, x = stay + fx.fade(stay), fx.corrected_stay(stay, hz, pace)
                assert 1 <= x <= 100
                assert abs(fx.period(x, hz, pace) - want) <= abs(fx.period(stay, hz, pace) - want) + 1e-9


def test_slideshow_on_libreelec_asks_for_more_and_restores():
    fresh(); kodi(); WIN[fx.SERVICE_PROP] = "1"; SCREEN["System.ScreenMode"] = "3840x2160 @ 60.000000 Hz"
    run("?action=slideshow&order=newest")
    assert KODI_SETTINGS[STAY] == 7 and KODI_SETTINGS[FX] is False
    clock = Clock(); clock.t = json.load(open(STATE))["ts"]; g = guard(clock)
    g.tick(True, "1/9"); g.tick(False)
    assert KODI_SETTINGS[STAY] == 5 and KODI_SETTINGS[FX] is True and not os.path.exists(STATE)


def test_elsewhere_the_first_guess_is_the_slow_pace():
    fresh(); kodi(); WIN[fx.SERVICE_PROP] = "1"; KODI_SETTINGS.pop("videoscreen.limitguisize"); run("?action=slideshow&order=newest")
    assert KODI_SETTINGS[STAY] == 2


def test_nothing_to_correct_with_pan_and_zoom_on():
    fresh(disable_pan_zoom="false"); kodi(); WIN[fx.SERVICE_PROP] = "1"; run("?action=slideshow&order=newest")
    assert KODI_SETTINGS[STAY] == 5 and KODI_SETTINGS[FX] is True and not os.path.exists(STATE)
    KODI_SETTINGS[FX] = False; run("?action=slideshow&order=newest")      # switched off by the user in Kodi
    assert KODI_SETTINGS[STAY] == 7 and json.load(open(STATE))["restore"] == {STAY: 5}


def test_without_the_service_nothing_is_changed():
    fresh(); kodi(); run("?action=slideshow&order=newest")
    assert KODI_SETTINGS[STAY] == 5 and KODI_SETTINGS[FX] is True and LOG["builtin"]


@pytest.mark.parametrize("real", [24.0, 45.0, 60.0, 80.0, 98.0])
def test_the_service_learns_the_real_pace(real):
    """Whatever the first guess, after a few pictures the time is right, and the next slideshow starts right."""
    kodi(); clock = Clock(); guard(clock).prepare(True, 60.0, fx.PACE_GBM); service = guard(clock)
    shown = show(service, clock, real)
    best = min(abs(fx.period(x, 60, real) - 6) for x in range(1, 101))
    assert abs(shown[-1] - 6) <= best + 0.05, shown
    service.tick(False)
    assert KODI_SETTINGS[STAY] == 5 and abs(service.known_pace(60.0, 0) - real) < real * 0.06
    guard(clock).prepare(True, 60.0, fx.PACE_GBM)
    assert abs(fx.period(KODI_SETTINGS[STAY], 60, real) - 6) <= best + 0.3
    service.restore()


def test_skipping_and_pausing_do_not_confuse_the_measure():
    p, t = fx.Pace(7, 60.0), 0.0
    for n in range(30):                       # somebody presses "next" twice a second
        t += 0.5
        assert p.feed(t, "%d/99" % n, False) is None
    p = fx.Pace(7, 60.0); results = []
    for n in range(8):
        t += fx.period(7, 60, 92)
        results.append(p.feed(t, "%d/99" % n, False))
        p.feed(t + 1, "%d/99" % n, True); t += 60       # a pause: that interval does not count
    assert results == [None] * 8


def test_a_second_slideshow_keeps_the_users_value():
    kodi(); clock = Clock(); g = guard(clock)
    g.prepare(True, 60.0, 92.0); clock.t += 1; g.prepare(True, 60.0, 92.0)
    assert KODI_SETTINGS[STAY] == 7 and g.restore() and KODI_SETTINGS[STAY] == 5


def test_refused_settings_leave_everything_as_it_was():
    kodi(fail_set=True); g = guard(Clock())
    assert g.prepare(True, 60.0, 92.0) is False
    assert KODI_SETTINGS[STAY] == 5 and KODI_SETTINGS[FX] is True and not g.pending()
    RPC["fail_set"] = False


def test_state_file_of_1_6_2_is_understood():
    kodi(); json.dump({"setting": FX, "value": True, "ts": 1.0}, open(STATE, "w")); KODI_SETTINGS[FX] = False
    assert guard(Clock()).restore() and KODI_SETTINGS[FX] is True


def test_unknown_refresh_rate_and_damaged_pace_file():
    open(PACE_FILE, "w").write('{"60": "fast"}')
    kodi(); g = guard(Clock()); g.prepare(True, 0, 92.0)
    assert KODI_SETTINGS[STAY] == 7 and g.restore()


def test_shuffle_again_replaces_the_list(monkeypatch):
    fresh(); seen = []
    monkeypatch.setattr(plugin.xbmcplugin, "endOfDirectory", lambda h, succeeded=True, updateListing=False, **k: seen.append(updateListing))
    run("?action=photos&order=random&q=x"); run("?action=photos&order=random&q=x&r=123")
    assert seen == [False, True]


def test_main_menu_forgets_the_last_search():
    fresh(); WIN["kodiprism.kb_albums"] = "roma"; run("")
    assert "kodiprism.kb_albums" not in WIN


@pytest.mark.parametrize("hz", [23.976, 25.0, 29.97, 50.0, 59.94, 60.0, 120.0])
@pytest.mark.parametrize("stay", [1, 2, 5, 20, 60, 100])
def test_with_the_moving_pixel_the_time_is_exact_at_every_refresh_rate(hz, stay):
    kodi(); KODI_SETTINGS[STAY] = stay; clock = Clock(); pixel = Pixel()
    guard(clock).prepare(True, hz, fx.PACE_GBM, redraw=True); service = guard(clock, pixel)
    shown = show(service, clock, hz, hz)
    assert KODI_SETTINGS[STAY] == stay and pixel.shown and pixel.times == 1
    assert all(abs(x - stay - fx.fade(stay)) < 0.01 for x in shown)
    service.tick(False)
    assert KODI_SETTINGS[STAY] == stay and KODI_SETTINGS[FX] is True and not pixel.shown and not os.path.exists(STATE)


def test_a_box_that_cannot_keep_up_is_corrected():
    kodi(); clock = Clock(); guard(clock).prepare(True, 60.0, 92.0, redraw=True); service = guard(clock, Pixel())
    shown = show(service, clock, 40.0, fps="40.02")
    assert shown[0] > 8 and all(abs(x - 6) < 0.85 for x in shown[3:]), shown     # the next two were loaded before
    service.tick(False)
    assert KODI_SETTINGS[STAY] == 5 and set(json.load(open(PACE_FILE))) == {"60r"}
    guard(clock).prepare(True, 60.0, 92.0, redraw=True); service = guard(clock, Pixel())
    assert KODI_SETTINGS[STAY] == 4                                              # and the next time from the first
    show(service, clock, 60.0, fps="59.98"); assert KODI_SETTINGS[STAY] == 5      # faster again: noticed too
    service.tick(False)


def test_without_kodis_number_the_pictures_are_timed():
    kodi(); clock = Clock(); guard(clock).prepare(True, 60.0, 92.0, redraw=True); service = guard(clock, Pixel())
    assert abs(show(service, clock, 40.0, fps="n/a")[-1] - 6) < 1
    service.tick(False)


def test_without_the_pixel_the_time_is_corrected_as_before():
    kodi(); clock = Clock(); guard(clock).prepare(True, 60.0, 92.0, redraw=True); service = guard(clock, Pixel(works=False))
    assert KODI_SETTINGS[STAY] == 5
    shown = show(service, clock, 92.0)
    assert KODI_SETTINGS[STAY] == 7 and abs(shown[-1] - 6) < 0.6
    service.tick(False)
    assert KODI_SETTINGS[STAY] == 5


def test_the_pace_is_written_once_per_slideshow_and_only_if_it_changed():
    def once():
        clock = Clock(); guard(clock).prepare(True, 60.0, 92.0); service = guard(clock); writes = []
        real = service._write
        service._write = lambda st, path=None: (writes.append(path), real(st, path) if path else real(st))[1]
        show(service, clock, 92.0, pictures=40); service.tick(False)
        return writes.count(PACE_FILE)
    kodi()
    assert [once(), once()] == [1, 0]
