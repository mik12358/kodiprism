# KodiPrism

A Kodi add-on for [PhotoPrism](https://www.photoprism.app/) (add-on id `plugin.image.photoprism`). Browse albums, folders, moments, the calendar, all photos, videos and favorites of your own PhotoPrism server (/api/v1), search albums, and run slideshows. Targets Kodi 21 "Omega", Python 3. Licensed under GPL-3.0. Not affiliated with or endorsed by PhotoPrism; the PhotoPrism name and logo are their trademarks and the logo is not used here.

> **Status:** the owner uses it every day in a real Kodi (LibreELEC, Kodi 21) against a real PhotoPrism; 1.2.2 was confirmed working there. Every change is also tested with mocked Kodi modules, a fake server and, in CI, a real PhotoPrism. See [AGENTS.md](AGENTS.md).

## Install
**Recommended: from the KodiPrism repository**, so Kodi installs updates by itself.
1. Download `repository.kodiprism-<version>.zip` from the latest [release](https://github.com/mspinolo/kodiprism/releases/latest)
   (or directly: `https://raw.githubusercontent.com/mspinolo/kodiprism/repo/repository.kodiprism/repository.kodiprism-1.0.0.zip`).
2. In Kodi: *Settings > Add-ons > Install from zip file*, pick that zip. (The first time Kodi asks to allow
   *Unknown sources* in *Settings > System > Add-ons*.)
3. *Settings > Add-ons > Install from repository > KodiPrism repository > Picture add-ons > KodiPrism > Install*.
   Kodi installs the `script.module.requests` dependency from the official repository.

Already installed from a zip? Do steps 1-2, then open KodiPrism in *Install from repository* as in step 3 and
press *Update* (or *Versions* and pick the newest): from then on updates come from the repository. Your settings stay.

**Alternative: a single zip.** Download `plugin.image.photoprism-<version>.zip` from the [Releases](https://github.com/mspinolo/kodiprism/releases) page (or build it with `make build`; it lands in `dist/`) and use *Install from zip file*. Updates are then manual.

How the repository works: [`repository.kodiprism/addon.xml`](repository.kodiprism/addon.xml) points Kodi at the
`repo` branch of this project (`addons.xml`, its md5 and the zips, served by raw.githubusercontent.com). Every
release rebuilds that branch automatically (`.github/workflows/repo.yml`, also runnable by hand).

## Connect to PhotoPrism: use an app password (recommended)
KodiPrism can log in with your PhotoPrism username and password, but an **app password** made just for Kodi is
the better choice: you can withdraw Kodi's access at any time without touching anything else.

**Create one** (PhotoPrism web interface, as the user whose photos Kodi should show):
1. *Settings > Account > Apps and Devices*, then add an app password, e.g. named `Kodi living room`.
2. **Scope: Full access.** KodiPrism reads albums and photos through the PhotoPrism API; a *WebDAV*-only app
   password logs in but every list is refused (HTTP 403, *Access denied*).
3. Optionally set an expiry date. Copy the password: PhotoPrism shows it only once.
4. In Kodi: KodiPrism settings > *Server* > *Login method: App password / access token*, paste it, then
   *Test connection*.

Administrators can do the same in a terminal: `photoprism auth add -n "Kodi living room" -s "*" -e -1 <username>`
(`-e` is the lifetime in seconds, `-1` = no expiry).

**Why it is better than your account password**
| | Account password | App password |
|---|---|---|
| Stop Kodi's access | change your password, then re-enter it everywhere else | revoke this one app password; other apps, devices and your own login keep working |
| Stored on the Kodi device | your real account password, in Kodi's settings file (`userdata/addon_data/plugin.image.photoprism/settings.xml`, plain text: Kodi only hides it on screen) | a random password that is useful only for this access and can be revoked |
| What it can do if it leaks | everything you can do, including changing your password and settings | cannot change the account password or manage users |
| You change your account password | Kodi stops working until you type the new one | nothing to do in Kodi: the app password keeps working |
| Two-factor authentication (2FA) | apps can no longer log in with the password once 2FA is on | works with 2FA enabled (this is what app passwords are for) |
| Expiry | none | optional; when it expires Kodi shows *Authentication failed (401)* |
| Visibility | none | `photoprism auth ls` lists each app password with its name, scope and *Last Active* time |

**Revoke it** when you replace or give away the Kodi device: in *Settings > Account > Apps and Devices*, or as an
administrator with `photoprism auth ls` (note the *Session ID* of the app password) and
`photoprism auth rm -y <session id>`. The revocation is immediate: Kodi then shows *Authentication failed (401)*.

What KodiPrism shows in each case (checked against a real PhotoPrism):
- revoked or expired app password: *Authentication failed (401) - check username/password or app password*
- app password with the WebDAV scope only: *Access denied (403) - check the account permissions / app password scope*

## Settings
- **Server:** URL (default `http://localhost:2342`). Login method is either an **app password / access token** (Bearer, recommended, see above) or **username + password** (POST `/api/v1/session`). Nothing secret is stored in the code. The session token is saved to `<profile>/session.json` (mode 0600). A new login happens automatically when the settings change or the token expires.
- **Browsing:** items per page, **hide empty albums**, **disable pan and zoom during slideshows**, **sort order** (newest first, oldest first, name), **maximum images per slideshow** (default 2000), thumbnail size (`tile_224` to `fit_1280`), slideshow image size (**auto** by default, `fit_1280` to `fit_4096`, or `original` via `/api/v1/dl`; see *Pictures in 4K*), thumbnail prefetching (number of threads) and video format (`avc`, `hevc`, `vp9`, `av01`).
- **Cache:** an on/off switch and a folder browser for any folder or disk. A `photoprism_cache/` folder is created there. If the folder doesn't exist or can't be written to, the add-on uses the add-on profile folder instead and shows a notification. You can also set the max size in MB (default 500), the lifetime in hours (default 24) and use a **Clear cache** button. Metadata (JSON) and thumbnails are stored on disk. Old entries are removed by TTL, then least-recently-used entries are removed until the cache is under the size limit.

## Usage
- **Search...** takes PhotoPrism query syntax, e.g. `label:cat year:2023`, `country:de favorite:true`.
- **Slideshow:** use the entry at the top of any photo list, the album context menu, or the root menu. It asks for the order (newest, oldest or random first) and starts Kodi's slideshow with up to the configured maximum (2000 images by default).
- **Videos** play through `/api/v1/videos/{hash}/{previewToken}/{format}`.
- Errors such as timeouts, bad logins, an unreachable server or HTTP errors are shown as Kodi notifications.

## Albums, search and sorting
- **Albums** are loaded completely and searched, sorted and paged locally. *Search albums...* (main menu and top of the Albums list) matches every word in the title or place, ignoring case and accents.
- **Newest first** is the default everywhere. Manual PhotoPrism albums have no date of their own, so an album's date is the date of the **newest photo it contains**, shown next to the album. It is read with one small request per album the first time, then kept in the cache and only re-read for albums whose `UpdatedAt` or photo count changed (about 0.25 KB per album; 100 albums take a second or two the first time). Empty albums and albums whose lookup failed go last. Folders, moments and calendar months have their own dates and are sorted by the server.
- The sort order setting applies to albums (by last-photo date), photos and the other lists.

## Main menu
Albums, Folders, Moments, Calendar, All photos, **Recently added**, **On this day** (photos taken on today's date in any year), **Random photos** (with *Shuffle again*), Videos, Favorites, search albums, search photos (PhotoPrism query syntax), slideshow and clear cache. The interface is available in English and Italian (it follows Kodi's language).

## Slideshow
Starting a slideshow (main menu, album context menu or the *Slideshow* entry of a photo list) asks for the order: **newest first, oldest first or random**. The limit is 2000 images by default (setting). Random draws from the whole library or album, not only the newest photos. The ordered modes explicitly disable Kodi's own *Randomise* option so your choice is respected. On a picture, the context menu offers **Slideshow from here**.

**Pan and zoom.** Kodi has no per-slideshow switch for its pan-and-zoom effect, only the global *Settings > Player > Pictures* option. With *Disable pan and zoom during slideshows* on (default), a small background service of this add-on turns that option off when a KodiPrism slideshow starts and puts the previous value back when the slideshow window closes (it also recovers if Kodi quit or crashed in between). If the option seems to have no effect, restart Kodi once after installing so the service starts, and use *Troubleshooting > Check slideshow settings* to see whether it is running.

## Pictures in 4K
A slideshow picture passes three links on its way to the TV: **PhotoPrism → KodiPrism → Kodi → TV**. The weakest
link decides the sharpness, so all three must be set up. The steps below were verified on the owner's setup
(PhotoPrism 261029 on Proxmox, LibreELEC 12.2.1 / Kodi 21 on an Intel N4100 box, 4K Samsung TV).

### 1. PhotoPrism: let it deliver pictures larger than 1920 pixels
By default PhotoPrism keeps previews up to 1920 px and answers every larger request with that size. Enable
**dynamic previews**:

- **In the web interface (recommended):** log in as admin, *Settings > Advanced*, switch on **Dynamic Previews**
  and leave *Dynamic Size Limit* at 7680. It applies at once (if not, restart PhotoPrism).
  The interface writes `options.yml`, which PhotoPrism reads **after** the environment, so a value saved there
  wins over an environment variable.
- **Or in the configuration:** `PHOTOPRISM_THUMB_UNCACHED=true` (and `PHOTOPRISM_THUMB_SIZE_UNCACHED` at least 4096;
  the default 7680 is fine). Docker: in the `environment:` of `docker-compose.yml`, then
  `docker compose up -d`. Proxmox Helper-Scripts LXC: in `/opt/photoprism/config/.env`, then
  `systemctl restart photoprism`. The official Docker image already has it on.

Each picture is then rendered the first time it is asked for (0.25-1 s measured for 12-18 MP photos) and kept, so
the next time it comes back in ~30 ms. Kodi loads the next slide while the current one is shown, which hides this.

Alternative: `PHOTOPRISM_THUMB_SIZE=4096`, then run `photoprism thumbs` once to pre-render `fit_4096` for the whole
library (several GB: about 6 times the space of `fit_1920`). Do **not** use `PHOTOPRISM_THUMB_SIZE=3840`: PhotoPrism
never pre-renders `fit_3840`, so with it `fit_3840` returns a placeholder icon and `fit_4096` is cut down to
`fit_2560` (measured on 261029).

### 2. Kodi: draw the interface in 4K
Kodi draws slideshow pictures into its interface, so a picture never reaches the TV sharper than the interface.
- *Settings > System > Display > **Resolution*** → `3840x2160p`. At 60 Hz an Intel Gemini Lake box (Celeron N4100)
  sends 8-bit colour; at 30 Hz menus move less smoothly.
- On LibreELEC also check *Settings > System > Display > **Set GUI resolution limit*** (settings level *Expert*):
  it must be **Unlimited**. Any other value draws the interface at 1080p or 720p and lets the TV enlarge it.
  Restart Kodi after changing it.
- Leave the screen calibration (overscan) untouched.

### 3. KodiPrism
- *Settings > Browsing > **Slideshow / full image size*** → **auto** (the default since 1.4.0). It asks for the
  smallest PhotoPrism size that covers Kodi's interface: `fit_1920` on a 1080p interface, `fit_4096` on a 4K one.
  Smaller pictures are never enlarged on the server.
- Keep *Disable pan and zoom during slideshows* on: pan and zoom enlarge and move pictures, so they are never shown
  pixel for pixel.

### 4. Check that it works
1. *Settings > Troubleshooting > **Check picture quality (4K)***. It shows:
   - what Kodi draws at (it must say *Interface drawn at: 3840x2160*);
   - the size KodiPrism asks for (`fit_4096`);
   - PhotoPrism's `thumbLimit` (7680 with dynamic previews);
   - for the newest photos, the real pixel size, KB and time of what arrives.

   Any weak link gets a `[WARN]` line with the exact fix. The size of the first picture of every slideshow is also
   measured and shown in *Support info*.
2. *Settings > Troubleshooting > **Show sharpness test picture (4K)***: a 3840x2160 picture made by KodiPrism and
   shown by Kodi pixel for pixel (no pan/zoom), with instructions first:
   - **Top row (1 PX) shows fine lines:** Kodi and the TV are 4K.
   - **Top row flat grey or moiré, bottom row (2 PX) sharp:** the interface is at 1080p. Fix step 2.
   - **White frame on the outermost pixels missing on a side:** the TV crops the picture. Set the TV's picture
     size to *fit to screen* / *just scan*.
   - **Halos or coloured fringes along the lines:** the TV sharpens. Turn sharpness and enhancements off for that
     input.
3. End to end: put a 3840x2160 one-pixel grid (e.g. from the Kolibration pattern set) in a PhotoPrism album and
   start a slideshow of it. With the steps above it arrives at 3840x2160. PhotoPrism re-encodes it as JPEG: with
   `PHOTOPRISM_JPEG_QUALITY` 90 or more previews keep full colour resolution (4:4:4) and one-pixel lines stay
   sharp; below 90, coloured one-pixel detail bleeds a little.

The test picture checks Kodi and the TV; *Check picture quality* checks PhotoPrism and the network. Together they
cover the whole chain.

### Colour
Kodi does not apply colour profiles. PhotoPrism keeps the original profile in its previews
(`PHOTOPRISM_THUMB_COLOR=srgb` changes nothing on 261029, measured), so photos saved in Adobe RGB or Display P3 look
duller in Kodi, and photos with grey profiles show a different tone. Export or scan them as sRGB. The check samples
200 random photos and tells you how many of yours are affected. Converting in Kodi is not possible on LibreELEC
12.2: its Python imaging library has no colour management (LittleCMS). With *original* KodiPrism sends the
untouched file: no colour conversion, no size limit, and HEIC files cannot be shown by Kodi 21.

### Cost on a small box
Measured with 24 MP test photos on the CI runner, not on the TV box:
- **Bytes:** `fit_4096` is about 6 times `fit_1920` (on the owner's library at JPEG quality 90: 2.4-3.7 MB instead
  of 0.3-0.5 MB).
- **Decoding:** about 6-7 times as long.
- **Memory:** 43 MB per decoded picture instead of 8 MB, and Kodi keeps two (current and next).

With the default stay time this stays hidden. Kodi's own decode time on your box: enable debug logging in Kodi and
look for `Time for loading N images` in `kodi.log` after a slideshow.

## Troubleshooting
**Server address.** Write it as Kodi must reach it, including the protocol and, unless it is the standard one
(80 for http, 443 for https), the port: PhotoPrism listens on **2342** by default, so a standard install is
`http://192.168.1.20:2342`. Behind a reverse proxy on 443 it is just `https://photos.example.com`. Do not use
`localhost` unless PhotoPrism runs on the same device as Kodi. If you forget `http://` the add-on adds it.

**Test connection.** *Settings > Server > Test connection* checks the address, whether the server answers, the
login and the library, and tells you which step fails. It uses the *saved* settings, so press OK in the
settings dialog first.

| Message | Meaning |
|---|---|
| Connection refused by host:port | wrong port, or PhotoPrism is not running / not published on that port |
| Cannot resolve host name | typo in the name, or Kodi's DNS does not know it (try the IP address) |
| host:port is unreachable | network or firewall problem between Kodi and the server |
| does not speak HTTPS / TLS certificate error | https on a plain-http port, or a self-signed certificate (turn off *Verify TLS certificates*) |
| Timeout after N s | server too slow or silently dropping packets; raise the timeout |
| Authentication failed (401) | server reached, wrong username/password or app password |
| Not found (404) | the address answers but is not PhotoPrism's root (reverse-proxy path?) |

**Logs.** Turn on *Settings > Troubleshooting > Enable debug logging*, reproduce the problem, then open
*View add-on log* (newest entries at the bottom). The same lines are in Kodi's own log (`kodi.log`: on
LibreELEC `/storage/.kodi/temp/kodi.log`; the viewer shows the exact path), prefixed with
`[plugin.image.photoprism]`. Passwords, app passwords and tokens are masked, so the log can be shared.
On the PhotoPrism side you can raise its verbosity with `PHOTOPRISM_LOG_LEVEL=debug` (or `trace`) and read it
with `docker compose logs -f photoprism`; the add-on identifies itself with the `User-Agent`
`KodiPrism/<version>`, which also shows up in reverse-proxy access logs.

## Repository layout
```
plugin.image.photoprism/   the add-on as Kodi sees it (default.py, addon.xml, resources/)
tests/                     mocked-Kodi tests, live-server test, offline static checks
tools/                     build_zip.py, render_assets.py
assets/                    SVG sources of icon and fanart
docs/knowledge.md          API facts, Kodi patterns, design decisions, known bugs
.github/workflows/         CI (tests, lint, kodi-addon-checker, zip) and tag-based release
```
Inside the add-on: `default.py` is the entry point, `resources/lib/api.py` the REST client, `resources/lib/cache.py` the disk cache, `resources/lib/logger.py` logging (with secret masking) and `resources/lib/plugin.py` routing and UI. Settings and strings are under `resources/`, along with `icon.png` (512x512) and `fanart.jpg` (1920x1080), rendered from `assets/*.svg`.

## Development
- `make test` runs pytest (`pip install pytest hypothesis requests pillow`): the add-on with mocked xbmc modules against a fake PhotoPrism server (`tests/test_browsing.py`, `test_albums.py`, `test_features.py`, `test_errors.py`, ...), property-based tests (`test_properties.py`) and offline package checks (`test_static.py`). Every test starts from a clean state; `KODIPRISM_SHUFFLE=<seed> make test` runs them in a random order. `make test-zip` repeats the functional tests against the unpacked release zip; `make coverage` enforces a minimum coverage.
- *Troubleshooting > Support info* produces a block of text (versions, settings, timings, last log lines, no secrets) to paste into a bug report.
- `make lint` runs pyflakes and mypy (`pip install pyflakes mypy Kodistubs`). `make build` creates the zip. `make assets` re-renders the artwork (`pip install cairosvg pillow`).
- `PP_PASS=... PP_APP=<app password> PP_URL=http://host:2342 python3 tests/test_live.py` runs the add-on against a real PhotoPrism server. It expects an album named "Kodi Test" with 2 photos.
- GitHub Actions (`.github/workflows/`): `ci.yml` runs all of the above plus `kodi-addon-checker --branch omega`; `release.yml` publishes a GitHub Release with the zip when you push a tag `vX.Y.Z` that matches `addon.xml`.
- Contributors and AI agents: read [AGENTS.md](AGENTS.md) first.
