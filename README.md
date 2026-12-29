# KodiPrism – PhotoPrism add-on for Kodi

[![Website](https://img.shields.io/badge/website-mik12358.github.io%2Fkodiprism-6c5ce7?logo=githubpages&logoColor=white)](https://mik12358.github.io/kodiprism/)
[![Latest release](https://img.shields.io/github/v/release/mik12358/kodiprism)](https://github.com/mik12358/kodiprism/releases/latest)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-support-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/mich12358)

**Your PhotoPrism library on the big screen.** KodiPrism brings the photos and videos of your own
[PhotoPrism](https://www.photoprism.app/) server to Kodi: sit on the sofa, pick an album with the remote and let
a slideshow run, in full 4K if your TV can show it.

**[🌐 Visit the website](https://mik12358.github.io/kodiprism/)** · **[⬇️ Download the latest release](https://github.com/mik12358/kodiprism/releases/latest)** · **[📖 4K guide](#pictures-in-4k)**

- **Everything you have in PhotoPrism:** albums, folders, moments, calendar, favorites, videos, all photos.
- **Rediscover your photos:** *On this day* (the same date in past years), *Random photos*, *Recently added*.
- **Slideshows done right:** newest, oldest or random first, start from any picture, no unwanted pan and zoom,
  pictures sized to your screen up to 4K.
- **Proven sharpness:** built-in checks measure every link from server to TV, and a test picture shows by eye
  whether you really see 4K.
- **Fast and safe:** on-disk cache for thumbnails and lists; log in with a revocable app password.
- **Search** with PhotoPrism's own query syntax (`label:cat year:2023`), and search albums by name or place.
- Interface in English, Italian, German, French and Spanish (follows Kodi's language).

Kodi 21 "Omega" (tested on LibreELEC 12.2), PhotoPrism CE or Plus. Add-on id `plugin.image.photoprism`.

## Screenshots
[![Albums with their covers](site/screenshots/albums.jpg)](site/screenshots/albums.jpg)

| Inside an album | Slideshow | Main menu |
|---|---|---|
| [![Inside an album](site/screenshots/album.jpg)](site/screenshots/album.jpg) | [![Slideshow](site/screenshots/slideshow.jpg)](site/screenshots/slideshow.jpg) | [![Main menu](site/screenshots/menu.jpg)](site/screenshots/menu.jpg) |
| **Check picture quality (4K)** | **Settings** | |
| [![Check picture quality](site/screenshots/picture-quality.jpg)](site/screenshots/picture-quality.jpg) | [![Settings](site/screenshots/settings.jpg)](site/screenshots/settings.jpg) | |

<sub>Real Kodi 21 (Estuary skin) against a real PhotoPrism, captured automatically by
[a workflow](.github/workflows/screenshots.yml). Photos: CC0, from Unsplash via Wikimedia Commons
([credits](docs/screenshot-photos.md)).</sub>

> ☕ **KodiPrism is free, open source and built in my spare time.** If it brings your photos to the TV, a coffee
> keeps it maintained and growing: new features, fixes for new Kodi and PhotoPrism releases.
>
> [![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-ffdd00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/mich12358)

## Install
**From the KodiPrism repository** (recommended: Kodi then updates it by itself):
1. Download `repository.kodiprism-<version>.zip` from the [latest release](https://github.com/mik12358/kodiprism/releases/latest).
2. In Kodi: *Settings > Add-ons > Install from zip file* and pick it. The first time, Kodi asks you to allow
   *Unknown sources*.
3. *Install from repository > KodiPrism repository > Picture add-ons > KodiPrism > Install*.

Already installed from a zip? Do steps 1-2, then press *Update* on KodiPrism in *Install from repository*; your
settings stay. Prefer a single zip? Install `plugin.image.photoprism-<version>.zip` from the
[releases](https://github.com/mik12358/kodiprism/releases) (updates are then manual).

## Connect to PhotoPrism
Open KodiPrism's settings, enter the server address (e.g. `http://192.168.1.20:2342`) and log in. Use an
**app password** made just for Kodi rather than your account password:

1. In PhotoPrism: *Settings > Account > Apps and Devices*, add an app password (e.g. `Kodi living room`) with
   scope **Full access** (a WebDAV-only one is refused with *Access denied (403)*). Copy it: it is shown once.
2. In KodiPrism: *Server > Login method: App password*, paste it, then *Test connection*.

Why: you can revoke Kodi's access at any time without changing your password; a leaked app password cannot change
your account; it keeps working when you change your password and with two-factor authentication on. Kodi stores
whatever you enter in plain text in its settings file, so better a password that is only good for this.

Revoke it in *Apps and Devices* (or `photoprism auth ls`, then `photoprism auth rm -y <session id>`); Kodi then
shows *Authentication failed (401)*. Administrators can create one with
`photoprism auth add -n "Kodi living room" -s "*" -e -1 <username>`.

## Using KodiPrism
- **Main menu:** Albums, Folders, Moments, Calendar, All photos, Recently added, On this day, Random photos (with
  *Shuffle again*), Videos, Favorites, search albums, search photos, slideshow of everything, clear cache.
- **Albums** are sorted newest first by the date of the newest photo they contain (shown next to each album).
  Dates are read once and cached; empty albums can be hidden.
- **Slideshow:** from the top of any photo list, an album's context menu or the main menu. Choose newest, oldest
  or random first (up to 2000 pictures by default). On a picture, the context menu offers *Slideshow from here*.
- **Pan and zoom** is a global Kodi setting; KodiPrism switches it off for its own slideshows and puts it back
  afterwards (restart Kodi once after installing so its background service starts).
- **Display time:** set it in Kodi (*Settings > Player > Pictures > Amount of time to display each image*). With pan
  and zoom off Kodi itself gets this time wrong (5 seconds last about 3 on LibreELEC at 60 Hz, under 2 at 24 Hz);
  KodiPrism makes it right during its own slideshows, at every refresh rate. Kodi adds a cross-fade of 20 % (1 second
  for 5).

## Settings
- **Server:** address, login method, timeout, TLS verification, *Test connection*.
- **Browsing:** items per page, sort order, slideshow limit, hide empty albums, pan and zoom, thumbnail size,
  slideshow picture size (**auto** follows your screen; or `fit_1280` to `fit_4096`, or `original`), prefetching,
  video format.
- **Cache:** on/off, folder (any disk; falls back to the add-on folder if not writable), size limit, lifetime (lists and album covers),
  *Clear cache*.
- **Troubleshooting:** debug log, log viewer, slideshow settings, picture quality check, sharpness test picture,
  support info.
- **About:** support the project.

## Pictures in 4K
A slideshow picture travels **PhotoPrism → KodiPrism → Kodi → TV**; the weakest link decides the sharpness.

1. **PhotoPrism must deliver more than 1920 px.** As admin: *Settings > Advanced >* turn on **Dynamic Previews**
   (keep *Dynamic Size Limit* at 7680). It applies at once. Equivalent configuration:
   `PHOTOPRISM_THUMB_UNCACHED=true` (Docker `environment:`, or `/opt/photoprism/config/.env` on a Proxmox
   Helper-Scripts LXC), but a value saved in the web interface wins over it. Each picture is rendered on first view
   (0.25-1 s) and then served from PhotoPrism's cache; Kodi preloads the next slide, so you do not notice.
   Alternatively `PHOTOPRISM_THUMB_SIZE=4096` and `photoprism thumbs` pre-render everything (several GB).
   Avoid `PHOTOPRISM_THUMB_SIZE=3840`: `fit_3840` is never pre-rendered and then returns a placeholder.
2. **Kodi must draw its interface in 4K.** *Settings > System > Display > Resolution* `3840x2160p` (not
   `4096x2160`: that cinema format is rescaled by a 16:9 TV), and on LibreELEC *Set GUI resolution limit* =
   *Unlimited* (Expert settings level). **Restart Kodi**: the limit only changes when Kodi starts.
   **Interface only in the top-left quarter** after switching to 3840x2160 (or the test picture's white frame not
   at the screen edges)? The video calibration saved for that mode still holds 1080p values, and Kodi also draws
   slideshow pictures inside it. Fix: *Settings > System > Display > Video calibration*, move the top-left corner
   to 0,0 and the bottom-right corner to the real corner of the screen (or set `left`/`top` 0 and `right`/`bottom`
   3840/2160 for that resolution in `userdata/guisettings.xml`, with Kodi stopped). At 60 Hz an Intel
   N4100-class box sends 8-bit colour; at 30 Hz the menus move less smoothly.
3. **KodiPrism:** keep *Slideshow / full image size* on **auto** (asks for `fit_4096` on a 4K interface,
   `fit_1920` on 1080p) and *Disable pan and zoom* on.

**Check it** in *Settings > Troubleshooting*:
- **Check picture quality (4K)** measures every link: Kodi's interface size, the size requested, PhotoPrism's
  limit, and the real size, weight and download time of your newest photos. Each weak link gets a `[WARN]` with
  the exact fix.
- **Show sharpness test picture (4K)** shows a 3840x2160 picture pixel for pixel:
  - fine lines in the top row (1 PX) mean you see 4K;
  - a grey top row with a sharp bottom row (2 PX) means the interface is at 1080p;
  - moiré in the bottom row means an odd scale factor: a 720p interface, a 4096x2160 output, or a TV that enlarges
    the picture;
  - a missing white edge means the TV crops the picture (set its picture size to *fit to screen* / *just scan*) or
    Kodi's video calibration is off (see step 2).

**Colour.** Kodi ignores colour profiles and PhotoPrism keeps them in its previews (no setting changes that), so
photos saved in Adobe RGB or Display P3 look duller in Kodi. The quality check tells you how many of yours are
affected; export or scan them as sRGB. With *original*, KodiPrism sends the untouched file (HEIC cannot be shown
by Kodi 21).

**Cost.** A 4K picture is about 6 times the bytes of a 1080p one (2.5-4 MB) and takes 43 MB of memory once
decoded; small boxes handle it, as Kodi decodes the next picture while showing the current one.

*Enjoying your photos in 4K? [Buy me a coffee](https://buymeacoffee.com/mich12358) ☕*

## Troubleshooting
Start with *Settings > Server > Test connection*: it checks address, server, login and library and names the
failing step (it uses the saved settings: press OK first).

| Message | What to check |
|---|---|
| Connection refused | port (PhotoPrism's default is 2342) or PhotoPrism not running |
| Cannot resolve host name | typo, or use the IP address |
| Unreachable / Timeout | network, firewall, or raise the timeout |
| does not speak HTTPS / TLS certificate error | use `http://`, or turn off *Verify TLS certificates* for a self-signed certificate |
| Authentication failed (401) | wrong, expired or revoked password / app password |
| Access denied (403) | app password without *Full access* |
| Not found (404) | the address is not PhotoPrism's root (reverse-proxy path?) |

Write the address as Kodi must reach it: `http://192.168.1.20:2342`, or `https://photos.example.com` behind a
reverse proxy; not `localhost` unless PhotoPrism runs on the Kodi device.

For a bug report, turn on *Enable debug logging*, reproduce the problem, then use *View add-on log* and
*Support info*: passwords, app passwords and tokens are masked, so both can be shared. The add-on appears in
reverse-proxy logs as `KodiPrism/<version>`.

## ☕ Support the project
KodiPrism is free and open source, and every release is tested against a real PhotoPrism and a real Kodi box.
If you enjoy your photos on the big screen, please consider supporting it: it is what pays for the time spent on
new features, on keeping up with new Kodi and PhotoPrism versions, and on answering issues.

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-ffdd00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/mich12358)

- **From your computer or phone:** [buymeacoffee.com/mich12358](https://buymeacoffee.com/mich12358)
- **From the TV:** *KodiPrism settings > About > Support KodiPrism* shows a QR code to scan with your phone.
- **For free:** star the repository on GitHub and tell other PhotoPrism users about it.

Thank you!

## Development
- `make test` (pytest, with fake Kodi modules and a fake PhotoPrism), `make lint`, `make build`, `make check`
  for everything. Requirements: `pip install pytest hypothesis requests pillow`.
- CI runs the tests on Python 3.8-3.13, `kodi-addon-checker`, and on demand against a real PhotoPrism in Docker.
  *Actions > Release > Run workflow* publishes a release and updates the Kodi repository.
- Contributors and AI agents: start with [AGENTS.md](AGENTS.md), then [docs/knowledge.md](docs/knowledge.md)
  (API facts, Kodi behaviour, measurements, design decisions).

## Website
Overview, install steps and FAQ on one page: **[mik12358.github.io/kodiprism](https://mik12358.github.io/kodiprism/)**.

## License
GPL-3.0 ([LICENSE](LICENSE)). KodiPrism is not affiliated with or endorsed by PhotoPrism; the PhotoPrism name and
logo are trademarks of their owner, and the logo is not used here.
