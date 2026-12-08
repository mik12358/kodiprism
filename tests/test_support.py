"""Support KodiPrism (1.5.1): the About button shows a picture whose QR code opens the Buy me a coffee page."""
import os

import pytest

from support import LOG, ADDON_DIR, plugin, check, run, fresh

URL = "https://buymeacoffee.com/mich12358"
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def test_support_action_shows_the_picture():
    fresh(); run("?action=support")
    pic = os.path.join(ADDON_DIR, "resources", "media", "support.png")
    check(LOG["builtin"] == ["ShowPicture(%s)" % os.path.normpath(pic)] and os.path.exists(pic), "picture shown: %s" % LOG["builtin"])
    check(plugin.SUPPORT_URL == URL, "one link everywhere")


def test_picture_and_qr_code():
    Image = pytest.importorskip("PIL.Image")
    pic = os.path.join(ADDON_DIR, "resources", "media", "support.png")
    im = Image.open(pic)
    check(im.size == (1920, 1080) and im.mode == "RGB", "1920x1080 RGB")
    cv2 = pytest.importorskip("cv2")
    text = cv2.QRCodeDetector().detectAndDecode(cv2.imread(pic))[0]
    check(text == URL, "QR code decodes to %r" % text)


def test_link_in_metadata_github_and_readme():
    if os.environ.get("KODIPRISM_ADDON_DIR"):
        pytest.skip("source tree checks")
    addon = open(os.path.join(ROOT, "plugin.image.photoprism", "addon.xml"), encoding="utf-8").read()
    check(addon.count(URL) == 2, "addon.xml: link in the English and Italian description")
    check(open(os.path.join(ROOT, ".github", "FUNDING.yml")).read().strip() == "buy_me_a_coffee: mich12358", "GitHub Sponsor button")
    check(URL in open(os.path.join(ROOT, "README.md"), encoding="utf-8").read(), "README links the page")
