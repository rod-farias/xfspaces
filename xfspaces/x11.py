"""Ventanas y workspaces de X11: libwnck (PyGObject) y libX11 (ctypes)."""
import ctypes
import os
import sys
import time

from .i18n import _
from .process import running_pid
from .settings import load_auto, load_features, parse_workspaces
from .util import log

GI_VERSIONS = {"Gtk": "3.0", "Gdk": "3.0", "GdkX11": "3.0", "Wnck": "3.0"}


def gi_init():
    """Las versiones de las bibliotecas de PyGObject que usa xfspaces. Se
    importan después (from gi.repository import ...), solo donde hacen falta:
    así los comandos que no las usan arrancan rápido."""
    import gi
    for name, version in GI_VERSIONS.items():
        gi.require_version(name, version)


# ================================================================ workspaces (libwnck)

class X11:
    """La pantalla de libwnck, con la hora del servidor X (xfwm4 la usa para
    el foco al activar un workspace o una ventana) y flush."""

    def __init__(self, screen):
        from gi.repository import Gtk
        self.screen = screen
        self._clock = Gtk.Invisible()
        self._clock.realize()

    def time(self):
        from gi.repository import GdkX11
        return GdkX11.x11_get_server_time(self._clock.get_window())

    @staticmethod
    def flush():
        from gi.repository import Gdk
        Gdk.Display.get_default().flush()


def wnck_screen():
    """La pantalla de libwnck, o None si no hay pantalla. Sin pantalla,
    algunas versiones de libwnck se caen (segfault) en vez de devolver None:
    por eso se pregunta antes a GDK."""
    gi_init()
    from gi.repository import Gdk
    if not Gdk.init_check([])[0]:
        return None
    from gi.repository import Wnck
    return Wnck.Screen.get_default()


def x11_session():
    """Un X11 con la pantalla al día, o None (con un aviso) si no hay
    pantalla X11."""
    screen = wnck_screen()
    if screen is None:
        print(_("No X11 screen."), file=sys.stderr)
        return None
    screen.force_update()
    return X11(screen)


def window_on(win, ws):
    """¿Ocupa la ventana ese workspace? (Las siempre visibles, no.)"""
    from gi.repository import Wnck
    return (win.get_window_type() not in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK)
            and not win.is_pinned() and win.get_workspace() == ws)


def target_workspace(screen, token):
    """El workspace de "next", "prev", un número (desde 1) o un nombre, o None
    (con un aviso)."""
    count = screen.get_workspace_count()
    active = screen.get_active_workspace()
    n = active.get_number() if active else 0
    if token in ("next", "prev"):
        # el vacío del final de los automáticos no cuenta, como en el selector
        real = count
        fixed = load_auto()["fixed"] if load_features()["auto"] and running_pid() else None
        last = screen.get_workspace(count - 1)
        if (fixed is not None and fixed <= count - 1
                and not any(window_on(w, last) for w in screen.get_windows())):
            real = count - 1
        if token == "next":
            return screen.get_workspace(n + 1 if n + 1 < real else 0)
        return screen.get_workspace(min(n, real) - 1 if n > 0 else real - 1)
    names = [screen.get_workspace(i).get_name() for i in range(count)]
    try:
        found = parse_workspaces([token], names)
    except ValueError as e:
        print(e, file=sys.stderr)
        return None
    return screen.get_workspace(found[0])


def wait_for_count(screen, done, tries):
    """Procesa los eventos hasta que la cantidad de workspaces cumpla done(n)
    (cada 50 ms, hasta tries veces). ¿Se cumplió?"""
    from gi.repository import Gtk
    for _attempt in range(tries):
        while Gtk.events_pending():
            Gtk.main_iteration()
        screen.force_update()
        if done(screen.get_workspace_count()):
            return True
        time.sleep(0.05)
    return False


def empty_workspace(screen, exclude=None):
    """Un workspace vacío: el último, si lo está (sin contar la ventana
    exclude) y, con los workspaces automáticos, no es uno de los fijos; si
    no, agrega uno al final. None si no se pudo agregar."""
    count = screen.get_workspace_count()
    last = screen.get_workspace(count - 1)
    fixed = (load_auto()["fixed"] or 0) if load_features()["auto"] else 0
    if count - 1 >= fixed and not any(window_on(w, last) for w in screen.get_windows()
                                      if w != exclude):
        return last
    screen.change_workspace_count(count + 1)
    if wait_for_count(screen, lambda n: n > count, 40):
        return screen.get_workspace(screen.get_workspace_count() - 1)
    return None


# ================================================================ ventanas: cuándo se lanzaron

def process_age(pid):
    """Segundos desde que arrancó el proceso, o None si no se sabe."""
    # la hora de arranque del proceso se cuenta desde que arrancó el equipo,
    # en centésimas: se compara con el mismo reloj (btime de /proc/stat viene
    # en segundos enteros y erraría hasta un segundo)
    try:
        with open(f"/proc/{pid}/stat") as f:
            start = int(f.read().rsplit(")", 1)[1].split()[19])
        return time.clock_gettime(time.CLOCK_BOOTTIME) - start / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return None


class XProperty:
    """Lee propiedades de texto de una ventana X (libX11 con ctypes)."""

    def __init__(self):
        self.x11 = None
        try:
            x11 = ctypes.CDLL("libX11.so.6")
        except OSError:
            return
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XGetWindowProperty.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
            ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
        x11.XFree.argtypes = [ctypes.c_void_p]
        x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        self.dpy = x11.XOpenDisplay(None)
        if self.dpy:
            # una ventana que ya se cerró no debe terminar el daemon
            self._handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(
                lambda *_: 0)
            x11.XSetErrorHandler(ctypes.cast(self._handler, ctypes.c_void_p))
            self.x11 = x11

    def text(self, xid, name):
        if self.x11 is None:
            return None
        x11 = self.x11
        atom = x11.XInternAtom(self.dpy, name.encode(), 1)
        if not atom:
            return None
        kind, fmt = ctypes.c_ulong(), ctypes.c_int()
        count, after, data = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        if x11.XGetWindowProperty(self.dpy, xid, atom, 0, 1024, 0, 0, ctypes.byref(kind),
                                  ctypes.byref(fmt), ctypes.byref(count), ctypes.byref(after),
                                  ctypes.byref(data)) != 0 or not data.value:
            return None
        try:
            return ctypes.string_at(data.value, count.value).decode(errors="replace") \
                if fmt.value == 8 else None
        finally:
            x11.XFree(data)


def parse_startup_message(text):
    """Un mensaje de inicio de aplicación (_NET_STARTUP_INFO), como
    'new: ID="x" NAME="Prueba\\ lenta" DESKTOP=1': ("new", {"ID": "x", ...})."""
    kind, _sep, rest = text.partition(":")
    fields, i, n = {}, 0, len(rest)
    while i < n:
        while i < n and rest[i] == " ":
            i += 1
        eq = rest.find("=", i)
        if eq < 0:
            break
        key, i, value, quoted = rest[i:eq].strip(), eq + 1, [], False
        while i < n and (quoted or rest[i] != " "):
            c = rest[i]
            if c == "\\" and i + 1 < n:
                value.append(rest[i + 1])
                i += 2
                continue
            if c == '"':
                quoted = not quoted
            else:
                value.append(c)
            i += 1
        fields[key] = "".join(value)
    return kind.strip(), fields


class StartupWatcher:
    """Escucha los avisos de inicio de aplicaciones (_NET_STARTUP_INFO): los
    mandan el panel, los menús y los lanzadores al abrir una aplicación, con su
    identificador, su programa, su .desktop y a veces su workspace. Por cada
    "new:" llama a on_new(campos)."""

    CLIENT_MESSAGE = 33
    PROPERTY_CHANGE_MASK = 1 << 22

    def __init__(self, GLib, on_new):
        self.on_new = on_new
        self.parts = {}
        try:
            x11 = ctypes.CDLL("libX11.so.6")
        except OSError:
            return
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XSelectInput.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XConnectionNumber.argtypes = [ctypes.c_void_p]
        x11.XPending.argtypes = [ctypes.c_void_p]
        x11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        x11.XFlush.argtypes = [ctypes.c_void_p]
        self.x11, self.dpy = x11, x11.XOpenDisplay(None)
        if not self.dpy:
            return
        self.begin = x11.XInternAtom(self.dpy, b"_NET_STARTUP_INFO_BEGIN", 0)
        self.more = x11.XInternAtom(self.dpy, b"_NET_STARTUP_INFO", 0)
        # los avisos se mandan a la ventana raíz para quien escuche sus propiedades
        x11.XSelectInput(self.dpy, x11.XDefaultRootWindow(self.dpy), self.PROPERTY_CHANGE_MASK)
        x11.XFlush(self.dpy)
        self.event = (ctypes.c_long * 24)()
        GLib.io_add_watch(x11.XConnectionNumber(self.dpy), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN, self._read)

    def _read(self, *_args):
        x11 = self.x11
        while x11.XPending(self.dpy):
            x11.XNextEvent(self.dpy, self.event)
            raw = ctypes.string_at(self.event, ctypes.sizeof(self.event))
            # XClientMessageEvent en 64 bits: type, ..., window @32,
            # message_type @40, format @48, data (20 bytes) @56
            if int.from_bytes(raw[0:4], sys.byteorder) != self.CLIENT_MESSAGE:
                continue
            sender = int.from_bytes(raw[32:40], sys.byteorder)
            atom = int.from_bytes(raw[40:48], sys.byteorder)
            if atom not in (self.begin, self.more):
                continue
            if atom == self.begin:
                self.parts[sender] = b""
            elif sender not in self.parts:
                continue
            chunk = raw[56:76]
            self.parts[sender] += chunk.split(b"\0")[0]
            if b"\0" in chunk:
                text = self.parts.pop(sender).decode(errors="replace")
                kind, fields = parse_startup_message(text)
                if kind == "new":
                    try:
                        self.on_new(fields)
                    except Exception as e:      # un aviso raro no detiene el daemon
                        log(_("invalid startup notification ({error}): {text}").format(
                            error=e, text=text[:120]))
        return True


def desktop_wmclass(path):
    """StartupWMClass de un archivo .desktop, o None."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("StartupWMClass="):
                    return line.split("=", 1)[1].strip() or None
    except OSError:
        pass
    return None
