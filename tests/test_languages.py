"""1.6.0: the menu follows Kodi's language in every translation."""
import pytest

from support import LANG, check, run, fresh, labels

WANT = {"en_gb": "Albums", "it_it": "Album", "de_de": "Alben", "fr_fr": "Albums", "es_es": "Álbumes"}
ON_THIS_DAY = {"en_gb": "On this day", "it_it": "In questo giorno", "de_de": "An diesem Tag", "fr_fr": "Ce jour-là",
               "es_es": "Tal día como hoy"}


@pytest.mark.parametrize("code", sorted(WANT))
def test_root_menu_in_each_language(code):
    LANG["code"] = code
    fresh(); run("")
    got = labels()
    check(got[0] == WANT[code] and ON_THIS_DAY[code] in got, "%s root menu: %s" % (code, got[:7]))
