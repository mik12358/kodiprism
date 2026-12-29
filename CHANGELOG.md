# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/). Versions follow `addon.xml`.

## [1.6.4] - 2026-12-29
Another review of the whole add-on. Each bug was reproduced or traced in the code before fixing it, and has its own test.
### Fixed
- **Display time with a slow network** (introduced in 1.6.3): when pictures took longer to arrive than the time set in
  Kodi, KodiPrism took it for a slow box and asked for shorter and shorter times (3 seconds became 1). It now relies on
  the frame rate Kodi reports, which does not depend on the network.
- ***Slideshow from here* on a photo beyond the slideshow limit** (2000 by default) started from the first photo of the
  list. It now starts from the chosen one. The same happened with size *original* on files Kodi cannot decode (HEIC,
  RAW...), and when the PhotoPrism session had expired in the meantime.
- If a screensaver with its own window appears over a paused slideshow, pan and zoom stays off when the slideshow is back.
- An empty *Folders*, *Moments* or *Calendar* list now says so instead of just showing nothing.
- A full or read-only disk no longer stops the add-on: it works without the cache.
- An app password with impossible characters gives a clear message instead of "unexpected error".
- Two KodiPrism processes writing the session at the same time could cause an extra login.
- An error in the main menu, or an unknown address, closes the folder properly.

## [1.6.3] - 2026-12-29
### Fixed
- **Slideshow pictures now stay on screen for the time set in Kodi** (Settings > Player > Pictures), at every refresh
  rate. Kodi counts that time in frames and loses the pace when the picture does not move, so with pan and zoom off
  (KodiPrism's default) 5 seconds lasted about 3 on LibreELEC at 60 Hz, under 2 at 24 Hz, and 12 on a PC. KodiPrism
  now keeps Kodi at the pace of the screen during its slideshows; if the box is too slow for that, it measures the
  real pace and corrects the time (your setting is put back at the end). Checked in a real Kodi 21 with
  LibreELEC-style graphics at 23.976, 25, 30, 50 and 59.94 Hz: at most 0.1 s off.
- *Shuffle again*: Back now leaves the random photos instead of walking through every earlier draw.
- After going back to the main menu, a search always starts with an empty keyboard.
### Changed
- **Far fewer disk writes** (kind to SD cards): opening again a screen already in the cache writes nothing (before:
  a test file at every step, the time of last use of every thumbnail, the album dates, statistics). Slideshow lists
  are no longer cached, and lists keep only the photo details KodiPrism uses.
- Photo thumbnails, which never change, are no longer downloaded and written again every day: the cache lifetime now
  applies to lists and album covers (the size limit still applies to everything).

## [1.6.2] - 2026-12-29
A review of the whole add-on; every bug was reproduced first, the important ones on a real PhotoPrism and a real Kodi.
### Fixed
- **Slideshows and Random photos left out Live Photos (iPhone) and RAW files.** They are now shown, as still pictures
  in slideshows.
- **Photos with several files** (JPEG + JPEG XL, HEIC, video) could appear twice, in lists and in slideshows.
- **Back after a search** opened the keyboard again; now it returns to the results.
- **HTTPS with a self-signed certificate** (*Verify TLS certificates* off): Kodi refused every picture and video.
- **Pictures or videos not loading after PhotoPrism was restarted**, or in a list left open for a long time.
- Dates of photos taken around midnight could be one day off (UTC was shown instead of local time).
- Starting a slideshow downloaded all its thumbnails in the background (up to thousands), slowing down the box.
- *On this day* added to Kodi's favourites kept the day it was added.
- *Check picture quality* reported JPEG XL photos in sRGB as "not sRGB".
- PhotoPrism's placeholder icon could stay in the cache as a photo's thumbnail for a day.
- After changing user, lists of the previous user could be shown for up to 10 minutes.
- *Support info* could contain the server name and the user name in its log lines.
- With *original* size, files Kodi cannot decode are now requested as JPEG.
- A server that redirects http to https is now explained instead of a generic error; a network folder (`smb://`) as
  cache folder is refused; damaged state files, a wrong clock or a full disk no longer cause errors; the add-on no
  longer delays Kodi's shutdown; pan and zoom stays off when a second slideshow follows at once.
- Two report windows still had PhotoPrism in the title instead of KodiPrism.

## [1.6.1] - 2026-12-25
### Changed
- The add-on's background picture (fanart) now says **KodiPrism** instead of PhotoPrism, with the tagline
  "PhotoPrism photos & 4K slideshows on Kodi"; the provider shown in Kodi is `mik12358` and the fallback
  User-Agent is `KodiPrism`. Nothing changes in how the add-on works.
### Added
- **Screenshots** in Kodi's add-on information (addon.xml `<screenshot>`), in the README and on the website. They
  come from a real Kodi 21 against a real PhotoPrism with 30 CC0 photos, captured by the new `screenshots`
  workflow, which runs by itself only when the add-on's code, strings or artwork change. Photo credits:
  `docs/screenshot-photos.md`.

## [1.6.0] - 2026-12-22
### Added
- **German, French and Spanish** interface (`resource.language.de_de`, `fr_fr`, `es_es`): every menu, setting,
  notification and the test-picture instructions; KodiPrism follows Kodi's language. Add-on summary and description
  in the same languages. The technical reports (connection test, picture quality check, support info) stay in
  English on purpose, as before.
- Tests: every translation must have all string ids, translated, with the English placeholders; every language
  folder must be covered.

## [1.5.3] - 2026-12-22
### Changed
- The project's GitHub account is now `mik12358`: every link points to `github.com/mik12358/kodiprism`, and the
  repository add-on **1.0.1** reads the Kodi repository from `raw.githubusercontent.com/mik12358/kodiprism/repo/`.
  Installed copies of the repository add-on 1.0.0 still work through GitHub's redirect and update themselves to
  1.0.1, so nothing needs to be done in Kodi.
- Website (GitHub Pages, English and Italian), social preview image and descriptive release titles for search
  engines; no change to what the add-on does.

## [1.5.2] - 2026-12-08
### Fixed
- The interface size now comes from what Kodi really renders (`xbmcgui.getScreenWidth/Height`, i.e.
  `CGraphicContext::GetWidth/Height`), no longer only from the settings: Kodi applies *Set GUI resolution limit*
  only when it starts, so after changing it without a restart the check (and *auto*) used a size Kodi was not
  drawing at. Found on the owner's box: limit set to Unlimited, test picture still grey.
### Added
- *Check picture quality (4K)* warns when the GUI limit changed but Kodi has not been restarted, and when Kodi
  outputs a mode wider than 16:9 4K (4096x2160 "DCI"): TV panels are 3840x2160 and rescale it, so one-pixel detail
  turns grey whatever else is right.
- The sharpness test picture's instructions start with the size Kodi is drawing at right now, warn about
  4096x2160, explain that moire in the 2 PX row means an odd scale factor (720p interface, 4096x2160 output or a TV
  that enlarges the picture), and remind that the GUI limit needs a restart.

## [1.5.1] - 2026-12-08
### Added
- **Settings > About > Support KodiPrism**: shows a picture with a QR code of the project's Buy me a coffee page
  (`resources/media/support.png`, rendered by `tools/render_support.py`, part of `make assets`); the link is also in
  the add-on description (English and Italian) and GitHub shows a *Sponsor* button (`.github/FUNDING.yml`).
### Changed
- Add-on summary and description rewritten (and translated to Italian).
- README rewritten: shorter, feature overview first, status section removed.

## [1.5.0] - 2026-12-07
### Added
- **Troubleshooting > Show sharpness test picture (4K)**: a 3840x2160 grey picture drawn by KodiPrism (pure Python,
  about 50 KB, created once in the profile folder) and shown with Kodi's `ShowPicture`, which displays a single
  picture without pan/zoom and scales it exactly to the screen.
  - **Top row:** one-pixel lines and checkerboard. Sharp only if Kodi's interface and the TV are 4K.
  - **Bottom row:** the same at two pixels. Still visible at 1080p, so it is the reference.
  - **Edges:** a white frame on the outermost pixels plus 1 % and 3 % frames, to spot overscan.

  Instructions in English and Italian are shown before the picture.
### Changed
- README: *Pictures in 4K* rewritten as a step-by-step guide (PhotoPrism dynamic previews in the web interface or the
  configuration, Kodi resolution and GUI limit, KodiPrism settings, how to verify each link).

## [1.4.1] - 2026-12-07
### Added
- *Check picture quality (4K)* also samples the colour profiles of 200 random photos (first 64 KB of each `fit_720`
  preview, 4 parallel requests) and says how many carry a profile other than sRGB, which Kodi would show wrongly.
  Measured on the owner's library: about 1 photo in 10 (Adobe RGB scans, iPhone Display P3, grey profiles).

## [1.4.0] - 2026-12-06
### Added
- **Slideshow / full image size: auto** (new default). KodiPrism asks PhotoPrism for the smallest size that covers
  the size Kodi really draws at: the output mode (`System.ScreenWidth/Height`) reduced by LibreELEC's *Set GUI
  resolution limit* (`videoscreen.limitguisize`), as Kodi 21 does. Falls back to 1920x1080 when Kodi reports
  nothing. Also new: `fit_4096` as a fixed choice.
- **Troubleshooting > Check picture quality (4K)**: Kodi output mode, interface size, GUI limit and pan/zoom;
  PhotoPrism version, `thumbLimit` and (admin accounts) its picture options; then downloads the newest photos at
  `fit_1920` and at the chosen size and shows their real pixel size, format, colour profile, KB and time on your
  network, with the exact fix for each weak link (Kodi setting, KodiPrism setting, PhotoPrism variable).
- The first picture of every slideshow is measured (one 128 KB Range request after the list is handed to Kodi):
  *Support info* shows the interface and the last picture received, and the log warns when PhotoPrism sent less
  than asked or a placeholder.
- `resources/lib/display.py`: pure, tested functions for JPEG/PNG headers (size, ICC profile name, chroma
  subsampling; SVG/HEIC/AVIF detection), Kodi's interface size and PhotoPrism's size rules.
- `tests/live_4k.py` and the manual workflow *live-4k*: what a real PhotoPrism returns for each size under six
  server configurations.
### Changed for existing installs
- If you never changed *Slideshow / full image size*, Kodi switches it to the new default **auto** (Kodi resets
  settings stored as default when the default changes). On a 1080p interface auto means `fit_1920`, exactly as
  before. On a 4K interface it asks for `fit_4096`: a PhotoPrism with default settings still answers `fit_1920`
  (nothing changes until the server is configured, see README *Pictures in 4K*); a server that allows it sends
  about 6 times the bytes per picture. A value you chose yourself is kept.

## [1.3.0] - 2026-11-27
### Added
- **Kodi repository** `repository.kodiprism` (1.0.0): install it once from its zip, then KodiPrism installs and
  updates from it like any Kodi add-on. It is served from the `repo` branch of this project
  (`addons.xml` + md5 + zips + artwork) and rebuilt by every release (`.github/workflows/repo.yml`, also runnable
  by hand). The repository add-on zip is attached to each release. `tools/build_repo.py` builds the content
  (newest version of each add-on, numeric version order, deterministic); `make repo` builds it locally.
### Changed
- Tests moved to **pytest**: 50 independent functional tests in six files (the 158 checks are unchanged), shared
  fakes in `tests/support.py`, state reset before every test in `tests/conftest.py`, `KODIPRISM_SHUFFLE=<seed>`
  for a random order. Static checks, Hypothesis properties and the new repository tests are pytest tests too.
- CI also runs `kodi-addon-checker` on the repository add-on and uploads the repository content as an artifact.
- No change to what the add-on does in Kodi.

## [1.2.2] - 2026-11-24
### Fixed
- The root-menu items *Slideshow* and *Clear cache* (and the *> Slideshow* item at the top of photo lists) never
  closed the list, which in Kodi can leave a busy spinner. They are now regular entries that close the list as
  "failed" (Kodi stays where it is); started with *RunPlugin* (context menu) nothing is touched.
- HTTP 403 ("not allowed", e.g. an app password with too narrow a scope) is no longer treated as an expired
  session: no pointless second login, a clear message instead.
- Photo and album listings are read again from the server after 10 minutes even with the default 24 h cache
  lifetime, so new photos show up quickly (thumbnails still use the long lifetime).
### Added
- `tests/live_scale.py` and a scale step in the *live-photoprism* workflow (manual and weekly, never blocking):
  2100 photos, 100 albums, a request for 2000 photos and the cold/warm album catalogue timings against a real
  PhotoPrism. Tests for the three fixes (162 checks).

### Changed
- CI/release/live workflows use `actions/checkout@v6`, `setup-python@v6` and `upload-artifact@v6` (Node 24; the
  Node 20 deprecation warning is gone). `release.yml` can also be started by hand from the Actions tab.

## [1.2.1] - 2026-11-24
### Fixed
- *Search albums* never closed the directory when the server could not be reached, which can leave Kodi waiting.
  Every action that builds a directory now fails cleanly.
- Server addresses with spaces or control characters, or an unbalanced `[`, are rejected with a clear message
  (they used to be accepted or raised an internal error).
### Added
- **Troubleshooting > Support info (for bug reports)**: add-on/Kodi/OS/skin/language, key settings, cache usage,
  background-service state, the latest album-date and slideshow-list timings and the last log lines, in one
  block of text with no passwords, tokens or server name.
- Tests: error paths (session expiring during the album dates, HTML instead of JSON, 403/429/5xx, missing
  credentials, status page asking for login), property-based tests (Hypothesis) for addresses, search, sorting,
  log redaction and the pan/zoom state machine, a test of the **unpacked release zip**, and a coverage
  threshold (95% measured). CI now runs on Python 3.8, 3.11 and 3.13.

## [1.2.0] - 2026-11-23
### Added
- **Italian translation** (closes #3). Every menu label, prompt and notification now goes through
  `strings.po`; Kodi falls back to English for other languages. Technical messages (connection errors, the
  test-connection and log viewers) stay in English.
- **Pan and zoom off during slideshows** (new setting, on by default). Kodi only has a global switch
  (`slideshow.displayeffects`), so a small background service turns it off when a KodiPrism slideshow starts
  and restores the previous value when the slideshow window closes (also after a crash or when Kodi quits).
  *Troubleshooting > Check slideshow settings* shows the service state and the relevant Kodi settings.
- Main menu: **Recently added** (server order `added`, never cached), **On this day** (`month:M day:D`) and
  **Random photos** (one random draw, *Shuffle again* entry).
- **Slideshow from here** (context menu on a picture).
- Photos show their date as second label and report their resolution to Kodi.
- **Hide empty albums** setting (on by default).
- **First-run guide**: when the server address was never set, offers once to open the settings.
### Changed
- The service's logic lives in `resources/lib/service_main.py`; `service.py` is a 4-line entry point (the add-on checker
  rejects entry points over 15 lines and the `start` attribute on `xbmc.service`).
- Random lists are never cached; lists marked `fresh` (Recently added) are never cached either.

## [1.1.0] - 2026-11-22
### Added
- **Search albums** (main menu and top of the Albums list): every word must appear in the title or place;
  case and accents are ignored.
- **Sort order** setting (newest first by default, oldest first, name) applied to every list. Albums have no
  date of their own on a typical server (Year/Month/Day are 0), so they are sorted by the date of the **newest
  photo they contain**, shown as the album's second label. Dates are read once per album (6 in parallel, with a
  background progress dialog) and cached; only albums whose `UpdatedAt` / photo count changed are re-read.
- **Slideshow order prompt**: newest first, oldest first or random, from every entry point. Random is drawn by
  the server over the whole library/album; ordered modes pass `notrandom` so Kodi's global *Randomise* option
  cannot override the choice.
- **Maximum images per slideshow** setting (default 2000, was a fixed 1000).
### Changed
- Display name is now **KodiPrism** (the add-on id stays `plugin.image.photoprism`, so updates keep working);
  description states that it is not affiliated with PhotoPrism. The PhotoPrism logo is not used.
- User-Agent is `KodiPrism/<version>`. Root menu: *Search...* is now *Search photos...*.
- Albums are always fetched fresh (one request); only their dates are cached.

## [1.0.3] - 2026-11-22
### Fixed
- Album covers were not displayed on a real server. The add-on used the album-specific cover endpoint
  (`/albums/<uid>/t/...`); it now uses the album's `Thumb` (cover photo hash) with the normal thumbnail
  endpoint, the same one photo thumbnails use (and share their cache entries). Albums without a recorded cover
  still fall back to the old endpoint.

## [1.0.2] - 2026-11-22
### Added
- **Troubleshooting** settings section: *Enable debug logging*, *View add-on log* (opens the log inside Kodi, no
  SSH needed) and *Clear add-on log*; **Test connection** button in the Server section that checks, step by
  step, the address, reachability, login and library access and shows the result in a text viewer.
- Add-on log file (`debug.log` in the add-on profile, rotated at 256 KB) in addition to `kodi.log`. With debug
  logging on, every HTTP request is logged with status and timing (also written to `kodi.log` at INFO level so
  Kodi's global debug mode is not needed). Passwords, app passwords, session/preview/download tokens and token
  URL segments are always masked.
- The add-on sends `User-Agent: Kodi-PhotoPrism/<version>` so its requests can be recognised in proxy logs.
### Changed
- The server address is corrected automatically: `http://` is added when missing; spaces, a trailing `/` and a
  pasted `/api/v1` are removed. Unusable addresses (empty, wrong scheme, bad port, embedded credentials) get a
  specific message.
- Connection errors now say what is wrong: connection refused (check the port), unknown host name, host
  unreachable, TLS/certificate problem, http/https mismatch, timeout, wrong address (404), server error (5xx).
- Unexpected exceptions are logged with a traceback and shown as a notification instead of failing silently.
- Error notifications stay on screen for 8 s.

## [1.0.1] - 2026-11-22
### Fixed
- Session fingerprint used Python's `hash()`, which is randomised per interpreter start, so the saved
  session was discarded and a new login happened after every Kodi restart. Now SHA-256 (no plaintext
  secret in `session.json`).
- `session.json` is created with mode 0600 from the start (previously created with default permissions
  and tightened afterwards).
- Cache `evict()` deleted *every* file when the cache path contained the text `.tmp`; it now only drops
  leftover `*.tmp*` files by file name.
- Type-annotation fixes reported by mypy (`api` is optional, `_prefetch` initialised in `__init__`).
### Changed
- `addon.xml` license is now `GPL-3.0-only`, matching the `LICENSE` file (it said MIT). Added website/source.
- Repository restructured: add-on sources live in `plugin.image.photoprism/`, tests in `tests/` (shared
  Kodi mocks), tools in `tools/`, notes in `docs/`. The release zip is no longer committed.
### Added
- `tools/build_zip.py` (clean, deterministic zip), `tools/render_assets.py` (SVG -> icon/fanart).
- Regression tests for the fixes above and offline static checks (`tests/test_static.py`).
- GitHub Actions workflows: CI (tests, pyflakes, mypy, kodi-addon-checker, zip artifact) and tag-based release.

## [1.0.0] - 2026-11-21
- First version, generated by Claude Opus: browse albums/folders/moments/calendar, all photos, videos,
  favorites, PhotoPrism search syntax, slideshow, password or app-password login, disk cache with
  TTL + LRU, thumbnail prefetch.
