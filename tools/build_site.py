#!/usr/bin/env python3
"""Build the KodiPrism website (GitHub Pages) from one template and two languages.

    python3 tools/build_site.py          # writes site/index.html, site/it/index.html, site/sitemap.xml, site/robots.txt

Static, self-contained pages (no external fonts or scripts) with what search engines and link previews read:
title, description, canonical, hreflang, Open Graph / Twitter card, JSON-LD (SoftwareApplication + FAQPage).
Images: tools/render_site.py. Published by .github/workflows/pages.yml.
"""
import html
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BASE = "https://mspinolo.github.io/kodiprism/"
REPO = "https://github.com/mspinolo/kodiprism"
LATEST = REPO + "/releases/latest"
COFFEE = "https://buymeacoffee.com/mich12358"

T = {
    "en": {
        "url": BASE, "lang": "en", "other": ("it", BASE + "it/", "Italiano"),
        "title": "KodiPrism – PhotoPrism add-on for Kodi: albums and 4K slideshows on your TV",
        "desc": "Free Kodi add-on for PhotoPrism: browse albums, rediscover photos and run sharp 4K slideshows of "
                "your self-hosted photo library on the TV.",
        "tagline": "Your PhotoPrism library on the big screen",
        "lead": "KodiPrism brings the photos and videos of your own PhotoPrism server to Kodi. Sit on the sofa, pick "
                "an album with the remote and let a slideshow run, in full 4K if your TV can show it.",
        "cta": "Download the latest release", "src": "Source code on GitHub",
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
            ("Search", "PhotoPrism query syntax (label:cat year:2023) and album search by name or place. English "
                       "and Italian interface."),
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
    },
    "it": {
        "url": BASE + "it/", "lang": "it", "other": ("en", BASE, "English"),
        "title": "KodiPrism – add-on PhotoPrism per Kodi: album e slideshow in 4K sul TV",
        "desc": "Add-on gratuito di Kodi per PhotoPrism: sfoglia gli album, riscopri le foto e avvia slideshow in "
                "4K della tua libreria self-hosted sul TV.",
        "tagline": "La tua libreria PhotoPrism sul grande schermo",
        "lead": "KodiPrism porta su Kodi le foto e i video del tuo server PhotoPrism. Dal divano scegli un album "
                "con il telecomando e fai partire uno slideshow, in 4K se il tuo TV lo supporta.",
        "cta": "Scarica l'ultima versione", "src": "Codice sorgente su GitHub",
        "features_h": "Cosa fa",
        "features": [
            ("Tutto quello che hai in PhotoPrism", "Album, cartelle, momenti, calendario, preferiti, video e tutte "
                                                   "le foto, con copertine e date."),
            ("Riscopri le tue foto", "In questo giorno (la stessa data negli anni passati), Foto casuali e Aggiunte "
                                     "di recente."),
            ("Slideshow fatti bene", "Dalle più recenti, dalle più vecchie o in ordine casuale, partenza da "
                                     "qualsiasi foto, niente pan e zoom indesiderati, foto alla risoluzione dello "
                                     "schermo fino al 4K."),
            ("Nitidezza verificata", "Controlli integrati misurano ogni anello dal server al TV e un'immagine di "
                                     "prova mostra a occhio se vedi davvero il 4K."),
            ("Veloce e sicuro", "Cache su disco per miniature ed elenchi; accesso con una password per app di "
                                "PhotoPrism revocabile."),
            ("Ricerca", "Sintassi di ricerca di PhotoPrism (label:cat year:2023) e ricerca degli album per nome o "
                        "luogo. Interfaccia in italiano e inglese."),
        ],
        "install_h": "Installazione in tre passi",
        "install": [
            "Scarica <code>repository.kodiprism-…zip</code> dall'<a href=\"%s\">ultima versione</a>." % LATEST,
            "In Kodi: <em>Impostazioni › Add-on › Installa da file zip</em> (la prima volta consenti le <em>Sorgenti "
            "sconosciute</em>).",
            "<em>Installa da repository › KodiPrism repository › Add-on immagini › KodiPrism</em>. Gli "
            "aggiornamenti poi arrivano da soli.",
        ],
        "connect_h": "Collegamento a PhotoPrism",
        "connect": "Inserisci l'indirizzo del server (per esempio <code>http://192.168.1.20:2342</code>) e accedi "
                   "con una <strong>password per app</strong> creata in PhotoPrism in <em>Impostazioni › Account › "
                   "App e dispositivi</em> con <em>accesso completo</em>. Puoi revocarla quando vuoi senza cambiare "
                   "la password. <em>Prova la connessione</em> indica esattamente quale passo non va.",
        "k4_h": "Slideshow in vero 4K",
        "k4": [
            "<strong>PhotoPrism</strong>: attiva <em>Impostazioni › Avanzate › Dynamic Previews</em>, così invia "
            "foto più grandi di 1920 pixel.",
            "<strong>Kodi</strong>: risoluzione <code>3840x2160p</code>, <em>Set GUI resolution limit</em> = "
            "Unlimited, riavvia Kodi e controlla che la calibrazione video copra tutto lo schermo.",
            "<strong>KodiPrism</strong>: lascia la dimensione delle foto su <em>auto</em>, poi usa <em>Verifica "
            "qualità delle foto (4K)</em> e l'<em>immagine di prova della nitidezza</em> per vederlo funzionare.",
        ],
        "k4_more": "Guida 4K completa (in inglese)", "faq_h": "Domande",
        "faq": [
            ("KodiPrism è un'app ufficiale di PhotoPrism?", "No. È un add-on open source indipendente (GPL-3.0) che "
             "usa le API di PhotoPrism. Non è affiliato né approvato da PhotoPrism."),
            ("Quali versioni supporta?", "Kodi 21 \"Omega\" e le versioni attuali di PhotoPrism (CE e Plus). È "
             "sviluppato e provato su LibreELEC 12.2 con un vero server PhotoPrism."),
            ("Mostra le foto in 4K?", "Sì: chiede a PhotoPrism la dimensione adatta allo schermo di Kodi, fino a "
             "fit_4096, e include strumenti per verificare che il TV riceva ogni pixel."),
            ("Funziona con password per app e autenticazione a due fattori?", "Sì. La password per app è l'accesso "
             "consigliato e continua a funzionare con la 2FA attiva o se cambi la password dell'account."),
            ("Perché alcune foto in Kodi sembrano spente?", "Kodi ignora i profili colore. Le foto salvate in Adobe "
             "RGB o Display P3 vanno esportate in sRGB; la verifica di KodiPrism dice quante sono."),
        ],
        "support_h": "Sostieni il progetto",
        "support": "KodiPrism è gratuito e sviluppato nel tempo libero. Se ti piace vedere le tue foto sul TV, un "
                   "caffè aiuta a mantenerlo: nuove funzioni e aggiornamenti per le nuove versioni di Kodi e "
                   "PhotoPrism.",
        "coffee": "Offrimi un caffè",
        "footer": "KodiPrism è software libero (GPL-3.0). Non affiliato né approvato da PhotoPrism; il nome e il logo "
                  "PhotoPrism sono marchi del rispettivo titolare.",
        "guide": REPO + "#pictures-in-4k",
    },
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
summary{cursor:pointer;font-weight:600}nav.lang{float:right;font-size:.9rem}footer{color:var(--muted);font-size:.85rem;padding:32px 0 48px}
"""


def page(code):
    t = T[code]
    e = html.escape
    other_code, other_url, other_name = t["other"]
    ld = [{
        "@context": "https://schema.org", "@type": "SoftwareApplication", "name": "KodiPrism",
        "alternateName": "plugin.image.photoprism", "url": t["url"], "description": t["desc"],
        "applicationCategory": "MultimediaApplication", "applicationSubCategory": "Kodi add-on",
        "operatingSystem": "Kodi 21 Omega (LibreELEC, Linux, Windows, macOS, Android)",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
        "license": "https://www.gnu.org/licenses/gpl-3.0.html", "downloadUrl": LATEST,
        "image": BASE + "og.png", "sameAs": [REPO], "inLanguage": ["en", "it"],
        "author": {"@type": "Person", "name": "Michele Spinolo", "url": "https://github.com/mspinolo"},
    }, {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                       for q, a in t["faq"]],
    }]
    feats = "\n".join('<div class="card"><h3>%s</h3><p>%s</p></div>' % (e(h), e(p)) for h, p in t["features"])
    faq = "\n".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(a)) for q, a in t["faq"])
    root = "" if code == "en" else "../"
    return """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{base}">
<link rel="alternate" hreflang="it" href="{base}it/">
<link rel="alternate" hreflang="x-default" href="{base}">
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
<nav class="lang"><a href="{other_url}" hreflang="{other_code}" lang="{other_code}">{other_name}</a></nav>
<p><strong>KodiPrism</strong> · PhotoPrism add-on for Kodi</p>
<h1>{tagline}</h1>
<p class="lead">{lead}</p>
<a class="btn primary" href="{latest}">{cta}</a><a class="btn ghost" href="{repo}">{src}</a><a class="btn coffee" href="{coffee}">☕ {coffee_t}</a>
</div></div></header>
<main class="wrap">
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
           locale="it_IT" if code == "it" else "en_GB", ld=json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
           css=CSS.strip(), other_url=other_url, other_code=other_code, other_name=other_name, tagline=e(t["tagline"]),
           lead=e(t["lead"]), latest=LATEST, cta=e(t["cta"]), repo=REPO, src=e(t["src"]), coffee=COFFEE,
           coffee_t=e(t["coffee"]), features_h=e(t["features_h"]), feats=feats, install_h=e(t["install_h"]),
           install="".join("<li>%s</li>" % s for s in t["install"]), connect_h=e(t["connect_h"]),
           connect=t["connect"], k4_h=e(t["k4_h"]), k4="".join("<li>%s</li>" % s for s in t["k4"]),
           guide=t["guide"], k4_more=e(t["k4_more"]), faq_h=e(t["faq_h"]), faq=faq, support_h=e(t["support_h"]),
           support=e(t["support"]), footer=e(t["footer"]))


def main():
    site = os.path.join(ROOT, "site")
    os.makedirs(os.path.join(site, "it"), exist_ok=True)
    for code, path in (("en", "index.html"), ("it", os.path.join("it", "index.html"))):
        with open(os.path.join(site, path), "w", encoding="utf-8") as fh:
            fh.write(page(code))
    with open(os.path.join(site, "sitemap.xml"), "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                 'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n')
        for url in (BASE, BASE + "it/"):
            fh.write("  <url><loc>%s</loc>\n" % url)
            fh.write('    <xhtml:link rel="alternate" hreflang="en" href="%s"/>\n' % BASE)
            fh.write('    <xhtml:link rel="alternate" hreflang="it" href="%sit/"/>\n  </url>\n' % BASE)
        fh.write("</urlset>\n")
    with open(os.path.join(site, "robots.txt"), "w", encoding="utf-8") as fh:
        fh.write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
    print("site/ built")


if __name__ == "__main__":
    main()
