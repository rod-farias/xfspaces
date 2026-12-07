"""Propiedades → Escritorio: los íconos del escritorio y los fondos por
workspace."""
from gi.repository import Gtk

from ..i18n import _
from . import icons, wallpapers
from .widgets import page


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    box = page(nb, _("Desktop"), scroll=True)
    icons.section(box)
    box.pack_start(Gtk.Separator(margin_top=6, margin_bottom=6), False, False, 0)
    wallpapers.section(box, names)
