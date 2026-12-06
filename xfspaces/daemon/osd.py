"""El nombre del workspace en pantalla: al cambiar de workspace, su nombre y
dónde está entre los demás, un momento en el centro del monitor donde está el
puntero. No recibe clics ni el foco."""
from gi.repository import Gdk, GLib, Gtk

# Cuánto se ve el nombre del workspace al cambiar (y después se desvanece).
OSD_MS = 700
FADE_STEPS, FADE_STEP_MS = 6, 30

CSS = b"""
    .xfspaces-osd-window { background: transparent; }
    .xfspaces-osd { background: rgba(20, 20, 20, 0.88); border-radius: 14px;
                    padding: 16px 34px; }
    .xfspaces-osd label { color: #ffffff; }
    .xfspaces-osd .name { font-size: 22pt; font-weight: bold; }
    .xfspaces-osd .dots { font-size: 11pt; color: rgba(255, 255, 255, 0.55); }
"""


class Osd:
    def __init__(self, daemon):
        self.d = daemon
        self.win = None
        self.timer = 0
        self.shown = daemon.active_workspace()
        daemon.connect("active-workspace-changed", self.show)

    def _build(self):
        win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        win.set_app_paintable(True)
        visual = win.get_screen().get_rgba_visual()
        if visual is not None:
            win.set_visual(visual)
        win.get_style_context().add_class("xfspaces-osd-window")
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.get_style_context().add_class("xfspaces-osd")
        Gtk.StyleContext.add_provider_for_screen(win.get_screen(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.name = Gtk.Label()
        self.name.get_style_context().add_class("name")
        self.dots = Gtk.Label()
        self.dots.get_style_context().add_class("dots")
        box.pack_start(self.name, False, False, 0)
        box.pack_start(self.dots, False, False, 0)
        win.add(box)
        box.show_all()
        win.realize()
        import cairo
        win.input_shape_combine_region(cairo.Region())     # los clics pasan de largo
        self.win = win
        return win

    def _hide(self, step=0):
        if step >= FADE_STEPS:
            self.win.hide()
            self.timer = 0
            return False
        Gtk.Widget.set_opacity(self.win, 1 - step / FADE_STEPS)
        self.timer = GLib.timeout_add(FADE_STEP_MS, self._hide, step + 1)
        return False

    def show(self, *_):
        screen = self.d.screen
        ws = screen.get_active_workspace()
        if not self.d.features["osd"] or ws is None or ws.get_number() == self.shown:
            self.shown = ws.get_number() if ws else None
            return
        self.shown = ws.get_number()
        win = self.win or self._build()
        count = screen.get_workspace_count()
        self.name.set_text(ws.get_name() or str(ws.get_number() + 1))
        self.dots.set_markup("  ".join(
            "<span foreground='#ffffff'>●</span>" if i == ws.get_number() else "●"
            for i in range(count)))
        if self.timer:
            GLib.source_remove(self.timer)
        win.resize(1, 1)
        _req, natural = win.get_preferred_size()
        display = Gdk.Display.get_default()
        _scr, x, y = display.get_default_seat().get_pointer().get_position()
        geo = display.get_monitor_at_point(x, y).get_workarea()
        win.move(geo.x + (geo.width - natural.width) // 2,
                 geo.y + (geo.height - natural.height) // 2)
        Gtk.Widget.set_opacity(win, 1)
        win.show()
        self.timer = GLib.timeout_add(OSD_MS, self._hide)
