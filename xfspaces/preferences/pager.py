"""Las opciones del selector de workspaces del plugin del panel, en xfconf."""
import subprocess

from ..i18n import _
from ..paths import PANEL_CHANNEL

# Opciones del selector de workspaces: las mismas propiedades y valores por
# defecto que el selector nativo de xfce4-panel (y que panel-plugin/).
PAGER_DEFAULTS = {"workspace-scrolling": True, "wrap-workspaces": False,
                  "miniature-view": True, "rows": 1, "numbering": False,
                  # propias del plugin xfspaces: mostrar el selector, el ícono de estado
                  # (siempre visible si no hay selector) y el ancho de los botones
                  # en píxeles (0: el del nombre más largo)
                  "show-pager": True, "show-status": True, "button-width": 0,
                  # giro del texto de los botones en un panel vertical
                  "label-angle": 270,
                  # botón único con el workspace activo (manda sobre miniature-view)
                  # y lo que hace su clic: "next" (el siguiente) o "list" (la lista)
                  "single-button": False, "click-action": "next",
                  # el nombre del workspace dentro de cada miniatura
                  "miniature-names": True,
                  # dónde va: "auto" (en un panel horizontal, arriba si cabe, si
                  # no en línea; en uno vertical, arriba), "inline" (encima de la
                  # miniatura; a la izquierda de los íconos), "top" o "bottom"
                  "name-position": "auto",
                  # el fondo de pantalla de cada workspace en su miniatura
                  "miniature-wallpaper": True,
                  # vista de íconos (manda sobre miniature-view, como el botón
                  # único) y, en un panel horizontal, todos en una fila
                  "icon-view": False, "icons-single-row": False,
                  # en ella, sin las ventanas que están en todos los workspaces
                  "icons-hide-pinned": False,
                  # en ella, el clic derecho en un ícono abre el menú de la ventana
                  "icons-window-menu": True, "icons-drag": True,
                  # y sin las ventanas minimizadas (si no, se ven atenuadas)
                  "icons-hide-minimized": False,
                  # lugar para al menos tantos íconos por workspace, para que el
                  # plugin no cambie de tamaño con cada aplicación (0: el justo)
                  "icons-reserve": 0,
                  # separación a los lados de cada workspace, en píxeles (-1: la
                  # por defecto de la vista, ICONS_PADDING en la de íconos)
                  "button-padding": -1, "icons-padding": -1,
                  # líneas tenues entre los workspaces y en los bordes del plugin
                  "separators": False,
                  # un punto en los workspaces con ventanas que piden atención
                  "attention": True}
ICONS_PADDING = 6
MIN_LINE_BUTTONS = 20   # lo mínimo de una fila de workspaces (como el plugin)
MIN_LINE_MINI = 24
LONG_NAME = 10      # un nombre más largo no suele caber en una miniatura
LABEL_ANGLES = [(270, _("Top to bottom")), (90, _("Bottom to top")),
                (0, _("Horizontal"))]
NAME_POSITIONS = [("auto", _("Automatic")), ("inline", _("Inline")),
                  ("top", _("Above")), ("bottom", _("Below"))]
BUTTON_WIDTH = 80   # el que se propone al activar el ancho fijo
ICONS_RESERVE = 4   # los íconos que se proponen al reservar espacio
MAX_ICONS_RESERVE = 30     # como el plugin
# Estilo personalizado de los botones (custom-style): por estado, fondo, fondo
# con el mouse encima, letra
# (tipo, tamaño y estilo, como descripción de Pango) y color de la letra. Sin
# la propiedad, ese atributo queda como en el tema. Valores que se proponen al
# activar cada uno:
STYLE_STATES = [("active", _("Active workspace")), ("inactive", _("The others"))]
STYLE_PROPOSED = {"active-background": "rgba(255,255,255,0.25)",
                  "inactive-background": "rgba(0,0,0,0)",
                  "active-hover-background": "rgba(255,255,255,0.35)",
                  "inactive-hover-background": "rgba(255,255,255,0.15)",
                  "active-color": "rgb(255,255,255)",
                  "inactive-color": "rgba(255,255,255,0.6)"}


def panel_get(prop, default):
    try:
        out = subprocess.run(["xfconf-query", "-c", PANEL_CHANNEL, "-p", prop],
                             capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return default
    value = out.stdout.strip()
    if out.returncode != 0 or not value:
        return default
    if isinstance(default, bool):
        return value.lower() == "true"
    if isinstance(default, str):
        return value
    try:
        return int(value)
    except ValueError:
        return default


def plugin_panel(base):
    """El modo y el tamaño del panel del plugin /plugins/plugin-N. El modo: 0
    horizontal, 1 vertical, 2 deskbar (texto horizontal)."""
    plugin_id = base.rsplit("-", 1)[1]
    try:
        panels = subprocess.run(["xfconf-query", "-c", PANEL_CHANNEL, "-p", "/panels"],
                                capture_output=True, text=True, timeout=3).stdout.split()
        for n in (p for p in panels if p.isdigit()):
            ids = subprocess.run(["xfconf-query", "-c", PANEL_CHANNEL,
                                  "-p", f"/panels/panel-{n}/plugin-ids"],
                                 capture_output=True, text=True, timeout=3).stdout.split()
            if plugin_id in ids:
                return (panel_get(f"/panels/panel-{n}/mode", 0),
                        panel_get(f"/panels/panel-{n}/size", 30))
    except (OSError, subprocess.TimeoutExpired):
        pass
    return 0, 30


def panel_set(prop, value):
    """Escribe una propiedad del panel; None la borra."""
    if value is None:
        subprocess.run(["xfconf-query", "-c", PANEL_CHANNEL, "-p", prop, "-r"],
                       capture_output=True, timeout=3)
        return
    if isinstance(value, bool):
        kind, text = "bool", str(value).lower()
    elif isinstance(value, str):
        kind, text = "string", value
    else:
        kind, text = "uint", str(value)
    subprocess.run(["xfconf-query", "-c", PANEL_CHANNEL, "-p", prop, "-n", "-t", kind, "-s", text],
                   capture_output=True, timeout=3)
