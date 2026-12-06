"""Los textos traducidos (gettext, dominio xfspaces)."""
import gettext
import os

from . import APP


def _translation():
    """El catálogo de traducciones: junto al programa instalado
    (~/.local/lib/xfspaces/xfspaces → ~/.local/share/locale), en XDG_DATA_HOME
    o en el sistema."""
    here = os.path.dirname(os.path.realpath(__file__))
    dirs = [os.environ.get("XFSPACES_LOCALEDIR"),
            os.path.join(here, "..", "..", "..", "share", "locale"),
            os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")),
                         "locale"),
            "/usr/local/share/locale", "/usr/share/locale"]
    for d in dirs:
        if d and gettext.find(APP, d):
            return gettext.translation(APP, d)
    return gettext.NullTranslations()


_tr = _translation()
_ = _tr.gettext
ngettext = _tr.ngettext
