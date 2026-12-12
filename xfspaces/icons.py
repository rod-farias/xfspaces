"""Íconos por workspace: cada workspace con sus propios archivos en el
escritorio."""
import ctypes
import errno
import os
import re
import time

from .i18n import _
from .paths import DESKTOPS_DIR, xdg
from .process import running_pid
from .settings import load_icons, set_feature
from .util import log, read_json, write_json

RENAME_NOREPLACE = 1
AT_FDCWD = -100


def _load_renameat2():
    try:
        fn = ctypes.CDLL(None, use_errno=True).renameat2
    except (OSError, AttributeError):
        return None
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    return fn


_RENAMEAT2 = _load_renameat2()


def move_noreplace(src, dst):
    """Mueve src a dst (mismo disco, atómico) sin pisar nunca un archivo existente."""
    if _RENAMEAT2 is not None:
        if _RENAMEAT2(AT_FDCWD, os.fsencode(src), AT_FDCWD, os.fsencode(dst),
                      RENAME_NOREPLACE) == 0:
            return
        err = ctypes.get_errno()
        if err not in (errno.EINVAL, errno.ENOSYS):   # EINVAL: el disco no lo soporta
            raise OSError(err, os.strerror(err), dst)
    if os.path.lexists(dst):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dst)
    os.rename(src, dst)


def free_name(folder, name):
    """name, o "name (2)", "name (3)"... el primero que no exista en folder."""
    if not os.path.lexists(os.path.join(folder, name)):
        return name
    stem, ext = os.path.splitext(name)
    if not stem:                       # ".algo" sin extensión
        stem, ext = name, ""
    n = 2
    while os.path.lexists(os.path.join(folder, f"{stem} ({n}){ext}")):
        n += 1
    return f"{stem} ({n}){ext}"


def desktop_dir():
    """La carpeta que muestra xfdesktop (XDG_DESKTOP_DIR)."""
    if os.environ.get("XFSPACES_DESKTOP"):
        return os.environ["XFSPACES_DESKTOP"]
    home = os.path.expanduser("~")
    try:
        with open(xdg("XDG_CONFIG_HOME", "~/.config", "user-dirs.dirs"), encoding="utf-8") as f:
            for line in f:
                m = re.match(r'\s*XDG_DESKTOP_DIR\s*=\s*"(.*)"\s*$', line)
                if m:
                    path = m.group(1).replace("$HOME", home)
                    if os.path.isabs(path):
                        return path
    except OSError:
        pass
    return os.path.join(home, "Desktop")


def visible_entries(folder):
    """Los archivos y carpetas de folder que xfdesktop muestra (no los ocultos)."""
    try:
        return sorted(n for n in os.listdir(folder) if not n.startswith("."))
    except FileNotFoundError:
        return []


def busy_entries(folder, names):
    """Los de names que algún proceso tiene abiertos (o como carpeta de trabajo)."""
    prefix = os.path.realpath(folder) + os.sep
    found = set()
    me = str(os.getpid())
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or pid == me:
            continue
        base = f"/proc/{pid}"
        try:
            links = [f"{base}/fd/{fd}" for fd in os.listdir(base + "/fd")]
        except OSError:
            links = []
        links.append(base + "/cwd")
        for link in links:
            try:
                target = os.readlink(link)
            except OSError:
                continue
            if target.startswith(prefix):
                found.add(target[len(prefix):].split(os.sep, 1)[0])
    return found & set(names)


class DesktopIcons:
    """Cada workspace con sus propios íconos en el escritorio.

    xfdesktop muestra una sola carpeta (~/Escritorio) en todos los workspaces.
    Al cambiar de workspace, los archivos del escritorio se mueven a la carpeta
    del workspace que se deja (STORE/<n>) y se traen los del que se entra.
    Mover dentro del mismo disco no copia nada y no puede pisar un archivo.

    - Los archivos abiertos por alguna aplicación no se mueven: se quedan en el
      escritorio, recordando su workspace, y vuelven a él cuando se cierran.
    - Los nombres en icons.json "shared" se ven en todos los workspaces.
    - El estado (de qué workspace son los íconos del escritorio, y si quedó un
      cambio a medias) se guarda antes de cada paso, para retomarlo al arrancar.
    """

    def __init__(self, desktop=None, store=None):
        self.desktop = desktop or desktop_dir()
        self.store = store or DESKTOPS_DIR
        self.state_file = os.path.join(self.store, "state.json")
        self.enabled = False
        self.state = self._load()

    # ------------------------------------------------------------ estado
    def _load(self):
        s = read_json(self.state_file)
        held = s.get("held") if isinstance(s.get("held"), dict) else {}
        return {"owner": s.get("owner"), "moving": s.get("moving"),
                "held": {k: v for k, v in held.items() if isinstance(v, int)}}

    def _save(self):
        write_json(self.state_file, self.state)

    def ws_dir(self, n):
        return os.path.join(self.store, str(n + 1))     # carpetas 1, 2, 3... como en el panel

    def has_icons(self, n):
        """¿Tiene el workspace n íconos propios? Los guardados en su carpeta,
        los suyos retenidos en el escritorio (abiertos) y, si es el dueño del
        escritorio, los de ahí que no son compartidos ni retenidos de otro."""
        if not self.enabled:
            return False
        if visible_entries(self.ws_dir(n)) or n in self.state["held"].values():
            return True
        if self.state["owner"] != n:
            return False
        others = set(load_icons()["shared"]) | set(self.state["held"])
        return any(name not in others for name in visible_entries(self.desktop))

    def problem(self):
        """Por qué no se puede activar, o None."""
        desk = os.path.realpath(self.desktop)
        if not os.path.isdir(desk):
            return _("the desktop folder does not exist ({path})").format(path=self.desktop)
        if desk in (os.path.realpath(os.path.expanduser("~")), "/"):
            return _("the desktop folder is the home folder; it cannot be split")
        os.makedirs(self.store, exist_ok=True)
        store = os.path.realpath(self.store)
        if store.startswith(desk + os.sep):
            return _("the workspaces folder is inside the desktop")
        if os.stat(desk).st_dev != os.stat(store).st_dev:
            return _("{store} and {desktop} are on different disks").format(
                store=self.store, desktop=self.desktop)
        return None

    # ------------------------------------------------------------ mover
    def _move(self, src_dir, name, dst_dir):
        return self.move_as(src_dir, name, dst_dir) is not None

    def move_as(self, src_dir, name, dst_dir, wanted=None):
        """Mueve name a dst_dir, con el nombre wanted (o el suyo) si está libre.
        El nombre con que quedó, o None si no se pudo."""
        os.makedirs(dst_dir, exist_ok=True)
        for _attempt in range(3):
            target = free_name(dst_dir, wanted or name)
            try:
                move_noreplace(os.path.join(src_dir, name), os.path.join(dst_dir, target))
                if target != (wanted or name):
                    log(_("'{name}' already existed in {folder}; it is now '{target}'").format(
                        name=wanted or name, folder=dst_dir, target=target))
                return target
            except FileExistsError:
                continue                                # alguien lo creó justo ahora
            except OSError as e:
                log(_("could not move '{name}' to {folder}: {error}").format(
                    name=name, folder=dst_dir, error=e))
                return None
        return None

    def _move_out(self, owner):
        """Guarda los íconos del escritorio en la carpeta de su workspace."""
        shared = set(load_icons()["shared"])
        names = [n for n in visible_entries(self.desktop) if n not in shared]
        busy = busy_entries(self.desktop, names) if names else set()
        held = self.state["held"]
        for name in list(held):
            if name not in names:
                del held[name]                          # ya no está (borrado o renombrado)
        moved = 0
        for name in names:
            who = held.get(name, owner)
            if name in busy:
                if name not in held:
                    log(_("'{name}' is open; it stays on the desktop for now").format(name=name))
                held[name] = who
                continue
            held.pop(name, None)
            moved += self._move(self.desktop, name, self.ws_dir(who))
        return moved

    def _move_in(self, ws):
        """Trae al escritorio los íconos guardados del workspace ws."""
        src = self.ws_dir(ws)
        moved = sum(self._move(src, name, self.desktop) for name in visible_entries(src))
        for name, who in list(self.state["held"].items()):
            if who == ws:
                del self.state["held"][name]            # ya está en su workspace
        return moved

    def _recover(self):
        mv = self.state.get("moving")
        if not isinstance(mv, dict):
            self.state["moving"] = None
            return
        log(_("resuming an interrupted icon switch (ws{frm} → ws{to})").format(
            frm=mv["from"], to=mv["to"]))
        if mv.get("phase") == 1 and mv.get("from") is not None:
            self._move_out(mv["from"])
        self._move_in(mv["to"])
        self.state.update(owner=mv["to"], moving=None)
        self._save()

    # ------------------------------------------------------------ API
    def enable(self, active):
        problem = self.problem()
        if problem:
            log(_("per-workspace desktop icons: cannot be turned on: {problem}").format(
                problem=problem))
            return False
        self.state = self._load()
        self._recover()
        if self.state["owner"] is None:
            if active is None:
                return False
            self.state["owner"] = active
            self._save()
            log(_("per-workspace desktop icons: the current icons stay on ws{n}").format(
                n=active))
        self.enabled = True
        self.switch(active)
        log(_("per-workspace desktop icons: on"))
        return True

    def switch(self, to):
        if not self.enabled or to is None or to == self.state["owner"]:
            return
        start = time.monotonic()
        frm = self.state["owner"]
        self.state["moving"] = {"from": frm, "to": to, "phase": 1}
        self._save()
        out = self._move_out(frm)
        self.state["moving"]["phase"] = 2
        self._save()
        inn = self._move_in(to)
        self.state.update(owner=to, moving=None)
        self._save()
        log(_("icons: ws{frm} → ws{to} ({out} stored, {inn} brought back, {ms} ms)").format(
            frm=frm, to=to, out=out, inn=inn, ms=round(1000 * (time.monotonic() - start))))

    def adopt_orphans(self, count):
        """Trae al escritorio los íconos de workspaces que ya no existen."""
        if not self.enabled:
            return
        for name in visible_entries(self.store):
            path = os.path.join(self.store, name)
            if name.isdigit() and int(name) > count and os.path.isdir(path):
                n = sum(self._move(path, e, self.desktop) for e in visible_entries(path))
                if n:
                    log(_("workspace {name} no longer exists; its {n} icons go to the "
                          "current one").format(name=name, n=n))

    def disable(self):
        """Devuelve al escritorio todos los íconos guardados."""
        self.enabled = False
        if not os.path.isdir(self.store):
            return 0
        self.state = self._load()
        self._recover()
        moved = 0
        for name in visible_entries(self.store):
            path = os.path.join(self.store, name)
            if name.isdigit() and os.path.isdir(path):
                moved += sum(self._move(path, e, self.desktop) for e in visible_entries(path))
                try:
                    os.rmdir(path)
                except OSError:
                    pass                                # quedó algo oculto: no se borra
        self.state = {"owner": None, "moving": None, "held": {}}
        self._save()
        log(_("per-workspace desktop icons: off ({n} icons back on the desktop)").format(
            n=moved))
        return moved

    def in_use(self):
        """¿Hay íconos repartidos en las carpetas de los workspaces?"""
        return self._load()["owner"] is not None


class IconsError(str):
    """Un aviso de set_icons_feature que es un error: no se activó."""


def set_icons_feature(on, wait=True):
    """Activa o desactiva los íconos por workspace. Devuelve un aviso (un
    IconsError si no se pudo activar) o None."""
    if on:
        problem = DesktopIcons().problem()
        if problem:
            return IconsError(_("Cannot turn on: {problem}.").format(problem=problem))
        set_feature("icons", True)
        return None if running_pid() else _("Warning: the daemon is not running (xfspaces start).")
    set_feature("icons", False)
    icons = DesktopIcons()
    if not running_pid():
        icons.disable()               # sin daemon, los junta este mismo proceso
        return None
    for _attempt in range(50 if wait else 0):  # el daemon los junta al ver el cambio
        if not icons.in_use():
            return None
        time.sleep(0.1)
    return _("Warning: the daemon has not finished gathering the icons yet.") if wait else None
