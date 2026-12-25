#!/usr/bin/env python3
"""Build the KodiPrism website (GitHub Pages): one English page.

    python3 tools/build_site.py          # writes site/index.html, site/sitemap.xml, site/robots.txt

Static, self-contained pages (no external fonts or scripts) with what search engines and link previews read:
title, description, canonical, Open Graph / Twitter card, JSON-LD (SoftwareApplication + FAQPage).
Images: tools/render_site.py. Published by .github/workflows/pages.yml.
"""
import html
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BASE = "https://mik12358.github.io/kodiprism/"
REPO = "https://github.com/mik12358/kodiprism"
LATEST = REPO + "/releases/latest"
COFFEE = "https://buymeacoffee.com/mich12358"
# site/screenshots/<name>.jpg, made by .github/workflows/screenshots.yml (tools/screenshots/publish.py)
SCREENSHOTS = [("albums", "Your albums with covers"), ("album", "Inside an album"), ("slideshow", "Slideshow"),
               ("menu", "Main menu"), ("picture-quality", "Check picture quality (4K)"), ("settings", "Settings")]
PHOTO_CREDITS = REPO + "/blob/main/docs/screenshot-photos.md"
GOOGLE_VERIFICATION = "Pa33BE2Lz6oRaT2in3fjYHVmXqNmTx8PDdGaQ8pcxOA"  # Google Search Console ownership (public by design)

T = {
    "en": {
        "url": BASE, "lang": "en",
        "title": "KodiPrism – PhotoPrism add-on for Kodi: albums and 4K slideshows on your TV",
        "desc": "Free Kodi add-on for PhotoPrism: browse albums, rediscover photos and run sharp 4K slideshows of "
                "your self-hosted photo library on the TV.",
        "tagline": "Your PhotoPrism library on the big screen",
        "lead": "KodiPrism brings the photos and videos of your own PhotoPrism server to Kodi. Sit on the sofa, pick "
                "an album with the remote and let a slideshow run, in full 4K if your TV can show it.",
        "cta": "Download the latest release", "src": "Source code on GitHub",
        "shots_h": "Screenshots",
        "shots_note": "Real Kodi 21 with the Estuary skin, captured automatically. Photos: CC0, from Unsplash "
                      "via Wikimedia Commons (<a href=\"%s\">credits</a>)." % PHOTO_CREDITS,
        "features_h": "What it does",
        "features": [
            ("Everything in PhotoPrism", "Albums, folders, moments, calendar, favorites, videos and all photos, with "
                                         "covers and dates."),
            ("Rediscover your photos", "On this day (the same date in past years), Random photos and Recently added."),
            ("Slideshows done right", "Newest, oldest or random first, start from any picture, no unwanted pan and "
                                      "zoom, pictures sized to your screen up to 4K."),
            ("Proven sharpness", "Built-in checks measure every link from server to TV, and a test picture shows by "
                                 "eye whether you really see 4K."),
            ("Fast and safe", "On-disk cache for thumbnails and lists; login with a revocable PhotoPrism app "
                              "password."),
            ("Search", "PhotoPrism query syntax (label:cat year:2023) and album search by name or place. Interface "
                       "in English, Italian, German, French and Spanish."),
        ],
        "install_h": "Install in three steps",
        "install": [
            "Download <code>repository.kodiprism-…zip</code> from the <a href=\"%s\">latest release</a>." % LATEST,
            "In Kodi: <em>Settings › Add-ons › Install from zip file</em> (allow <em>Unknown sources</em> the first "
            "time).",
            "<em>Install from repository › KodiPrism repository › Picture add-ons › KodiPrism</em>. Updates then "
            "arrive automatically.",
        ],
        "connect_h": "Connect to PhotoPrism",
        "connect": "Enter your server address (for example <code>http://192.168.1.20:2342</code>) and log in with "
                   "an <strong>app password</strong> created in PhotoPrism under <em>Settings › Account › Apps and "
                   "Devices</em> with <em>Full access</em>. You can revoke it at any time without changing your "
                   "password. <em>Test connection</em> tells you exactly which step fails.",
        "k4_h": "Slideshows in real 4K",
        "k4": [
            "<strong>PhotoPrism</strong>: turn on <em>Settings › Advanced › Dynamic Previews</em> so it delivers "
            "pictures larger than 1920 pixels.",
            "<strong>Kodi</strong>: resolution <code>3840x2160p</code>, <em>Set GUI resolution limit</em> = "
            "Unlimited, restart Kodi, and check the video calibration fills the screen.",
            "<strong>KodiPrism</strong>: keep the picture size on <em>auto</em>. Then run <em>Check picture quality "
            "(4K)</em> and the <em>sharpness test picture</em> to see it working.",
        ],
        "k4_more": "Full 4K guide", "faq_h": "Questions",
        "faq": [
            ("Is KodiPrism an official PhotoPrism app?", "No. It is an independent open-source add-on (GPL-3.0) "
             "that uses PhotoPrism's API. It is not affiliated with or endorsed by PhotoPrism."),
            ("Which versions does it support?", "Kodi 21 \"Omega\" and current PhotoPrism releases (CE and Plus). "
             "It is developed and tested on LibreELEC 12.2 against a real PhotoPrism server."),
            ("Can it show photos in 4K?", "Yes: it asks PhotoPrism for the size that matches Kodi's screen, up to "
             "fit_4096, and includes tools to verify that the TV receives every pixel."),
            ("Does it work with an app password and two-factor authentication?", "Yes. App passwords are the "
             "recommended login and keep working when 2FA is on or when you change your account password."),
            ("Why do some photos look duller in Kodi?", "Kodi ignores colour profiles. Photos saved in Adobe RGB "
             "or Display P3 should be exported as sRGB; KodiPrism's check tells you how many are affected."),
        ],
        "support_h": "Support the project",
        "support": "KodiPrism is free and built in spare time. If you enjoy your photos on the TV, a coffee keeps "
                   "it maintained: new features and fixes for new Kodi and PhotoPrism releases.",
        "coffee": "Buy me a coffee",
        "footer": "KodiPrism is free software (GPL-3.0). Not affiliated with or endorsed by PhotoPrism; the "
                  "PhotoPrism name and logo are trademarks of their owner.",
        "guide": REPO + "#pictures-in-4k",
    }

}

CSS = """
:root{--bg:#17132b;--panel:#221c3f;--ink:#f3f1fb;--muted:#b9b4d6;--accent:#ffdd00;--link:#9fc3ff}
*{box-sizing:border-box}body{margin:0;font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
background:var(--bg);color:var(--ink)}a{color:var(--link)}code{background:#ffffff14;padding:.1em .35em;border-radius:4px}
header.hero{background:linear-gradient(135deg,#1f1838,#2b2266 60%,#1b4f6b);padding:56px 20px}
.wrap{max-width:960px;margin:0 auto;padding:0 20px}.hero .wrap{display:flex;gap:32px;align-items:center;flex-wrap:wrap}
.hero img{width:120px;height:120px;border-radius:24px}h1{font-size:2.4rem;line-height:1.15;margin:.2em 0}
.lead{color:var(--muted);max-width:620px}.btn{display:inline-block;margin:12px 12px 0 0;padding:10px 18px;border-radius:8px;
text-decoration:none;font-weight:600}.btn.primary{background:#6c5ce7;color:#fff}.btn.ghost{border:1px solid #ffffff55;color:var(--ink)}
.btn.coffee{background:var(--accent);color:#111}section{padding:28px 0}h2{font-size:1.6rem;margin:.2em 0 .6em}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
.card{background:var(--panel);border-radius:12px;padding:16px 18px}.card h3{margin:0 0 6px;font-size:1.1rem}
.card p{margin:0;color:var(--muted)}ol li{margin:.35em 0}details{background:var(--panel);border-radius:10px;padding:12px 16px;margin:10px 0}
summary{cursor:pointer;font-weight:600}
.shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}.shots figure{margin:0}
.shots img{width:100%;height:auto;border-radius:10px;display:block}.shots figcaption{color:var(--muted);font-size:.9rem;margin-top:4px}
.note{color:var(--muted);font-size:.9rem}nav.lang{float:right;font-size:.9rem}footer{color:var(--muted);font-size:.85rem;padding:32px 0 48px}
"""


def page(code):
    t = T[code]
    e = html.escape
    ld = [{
        "@context": "https://schema.org", "@type": "SoftwareApplication", "name": "KodiPrism",
        "alternateName": "plugin.image.photoprism", "url": t["url"], "description": t["desc"],
        "applicationCategory": "MultimediaApplication", "applicationSubCategory": "Kodi add-on",
        "operatingSystem": "Kodi 21 Omega (LibreELEC, Linux, Windows, macOS, Android)",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
        "license": "https://www.gnu.org/licenses/gpl-3.0.html", "downloadUrl": LATEST,
        "image": BASE + "og.png", "sameAs": [REPO], "inLanguage": "en", "availableLanguage": ["en", "it", "de", "fr", "es"],
        "author": {"@type": "Person", "name": "mik12358", "url": "https://github.com/mik12358"},
    }, {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                       for q, a in t["faq"]],
    }]
    feats = "\n".join('<div class="card"><h3>%s</h3><p>%s</p></div>' % (e(h), e(p)) for h, p in t["features"])
    faq = "\n".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(a)) for q, a in t["faq"])
    root = ""
    shots = "\n".join('<figure><a href="screenshots/%s.jpg"><img src="screenshots/%s.jpg" alt="KodiPrism: %s" '
                       'width="1920" height="1080" loading="lazy"></a><figcaption>%s</figcaption></figure>'
                       % (n, n, e(c), e(c)) for n, c in SCREENSHOTS)
    return """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="google-site-verification" content="{gsv}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/png" href="{root}icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="KodiPrism">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="{locale}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{base}og.png">
<script type="application/ld+json">{ld}</script>
<style>{css}</style>
</head>
<body>
<header class="hero"><div class="wrap">
<img src="{root}icon.png" alt="KodiPrism icon" width="120" height="120">
<div>
<p><strong>KodiPrism</strong> · PhotoPrism add-on for Kodi</p>
<h1>{tagline}</h1>
<p class="lead">{lead}</p>
<a class="btn primary" href="{latest}">{cta}</a><a class="btn ghost" href="{repo}">{src}</a><a class="btn coffee" href="{coffee}">☕ {coffee_t}</a>
</div></div></header>
<main class="wrap">
<section><h2>{shots_h}</h2><div class="shots">
{shots}
</div><p class="note">{shots_note}</p></section>
<section><h2>{features_h}</h2><div class="grid">
{feats}
</div></section>
<section><h2>{install_h}</h2><ol>{install}</ol></section>
<section><h2>{connect_h}</h2><p>{connect}</p></section>
<section><h2>{k4_h}</h2><ol>{k4}</ol><p><a href="{guide}">{k4_more}</a></p></section>
<section><h2>{faq_h}</h2>
{faq}
</section>
<section><h2>☕ {support_h}</h2><p>{support}</p><a class="btn coffee" href="{coffee}">☕ {coffee_t}</a></section>
</main>
<footer class="wrap"><p>{footer}</p><p><a href="{repo}">GitHub</a> · <a href="{repo}/blob/main/CHANGELOG.md">Changelog</a> · <a href="{repo}/issues">Issues</a></p></footer>
</body>
</html>
""".format(lang=t["lang"], title=e(t["title"]), desc=e(t["desc"]), url=t["url"], base=BASE, root=root,
           locale="en_GB", gsv=GOOGLE_VERIFICATION, ld=json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
           css=CSS.strip(), tagline=e(t["tagline"]),
           lead=e(t["lead"]), latest=LATEST, cta=e(t["cta"]), repo=REPO, src=e(t["src"]), coffee=COFFEE,
           coffee_t=e(t["coffee"]), shots_h=e(t["shots_h"]), shots=shots,
           shots_note=t["shots_note"], features_h=e(t["features_h"]), feats=feats, install_h=e(t["install_h"]),
           install="".join("<li>%s</li>" % s for s in t["install"]), connect_h=e(t["connect_h"]),
           connect=t["connect"], k4_h=e(t["k4_h"]), k4="".join("<li>%s</li>" % s for s in t["k4"]),
           guide=t["guide"], k4_more=e(t["k4_more"]), faq_h=e(t["faq_h"]), faq=faq, support_h=e(t["support_h"]),
           support=e(t["support"]), footer=e(t["footer"]))


def main():
    site = os.path.join(ROOT, "site")
    os.makedirs(site, exist_ok=True)
    for code, path in (("en", "index.html"),):
        with open(os.path.join(site, path), "w", encoding="utf-8") as fh:
            fh.write(page(code))
    with open(os.path.join(site, "sitemap.xml"), "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        fh.write("  <url><loc>%s</loc></url>\n" % BASE)
        fh.write("</urlset>\n")
    with open(os.path.join(site, "robots.txt"), "w", encoding="utf-8") as fh:
        fh.write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
    print("site/ built")


if __name__ == "__main__":
    main()
