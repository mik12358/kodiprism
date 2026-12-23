"""The website (site/, GitHub Pages, English only): up to date with tools/build_site.py and carrying what search engines read."""
import json, os, re, subprocess, sys, tempfile, shutil

import pytest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
pytestmark = pytest.mark.skipif(bool(os.environ.get("KODIPRISM_ADDON_DIR")), reason="source tree checks")


def test_site_is_built_from_the_generator():
    tmp = tempfile.mkdtemp()
    shutil.copytree(os.path.join(ROOT, "tools"), os.path.join(tmp, "tools"))
    subprocess.check_call([sys.executable, os.path.join(tmp, "tools", "build_site.py")], stdout=subprocess.DEVNULL)
    for f in ("index.html", "sitemap.xml", "robots.txt"):
        assert open(os.path.join(tmp, "site", f), encoding="utf-8").read() == \
            open(os.path.join(ROOT, "site", f), encoding="utf-8").read(), "site/%s is stale: run make site" % f


@pytest.mark.parametrize("page,lang", [("index.html", "en")])
def test_seo_essentials(page, lang):
    s = open(os.path.join(ROOT, "site", page), encoding="utf-8").read()
    title = re.search(r"<title>(.*?)</title>", s).group(1)
    desc = re.search(r'name="description" content="(.*?)"', s).group(1)
    assert "KodiPrism" in title and "PhotoPrism" in title and "Kodi" in title and len(title) <= 80, title
    assert 90 <= len(desc) <= 160, len(desc)
    assert '<html lang="%s">' % lang in s and 'rel="canonical"' in s
    for prop in ("og:title", "og:description", "og:image", "og:url", "twitter:card"):
        assert prop in s, prop
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))
    assert {d["@type"] for d in data} == {"SoftwareApplication", "FAQPage"}
    assert '<meta name="google-site-verification" content="Pa33BE2Lz6oRaT2in3fjYHVmXqNmTx8PDdGaQ8pcxOA">' in s
    assert "buymeacoffee.com/mich12358" in s and len(re.findall(r"<h1>", s)) == 1
    for img in ("og.png", "icon.png"):
        assert os.path.exists(os.path.join(ROOT, "site", img)), img


def test_documentation_is_english_only():
    assert not os.path.exists(os.path.join(ROOT, "site", "it")), "no Italian website page"
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    assert "In italiano" not in readme and "pagina in italiano" not in readme
