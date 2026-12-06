"""Las acciones de cada workspace.

Al quedarte en un workspace se aplican sus acciones. No molestar, la
distribución del teclado y la salida de audio se deshacen solas al salir
(vuelven a como estaban, salvo que las hayas cambiado tú mientras tanto), y la
música pausada se reanuda. Los comandos propios corren al entrar y al salir.
"""
import os

from gi.repository import GLib

from ..i18n import _
from ..paths import ACTIONS_RUNTIME
from ..settings import load_actions
from ..system import (Mpris, action_support, audio_default, audio_set, audio_sinks, dnd_get,
                      dnd_set, parse_layout, xkb_get, xkb_set)
from ..util import log, read_json, remove_file, write_json

# Las acciones de un workspace se aplican si te quedas en él este tiempo: al
# pasar por varios workspaces seguidos (con la rueda del mouse) no se disparan.
ACTIONS_DELAY_MS = 500


def restore(saved, done, key, get, put):
    """Si key se cambió (y sigue como se dejó), vuelve a como estaba."""
    if key in saved:
        if get() == done.get(key):
            put(saved[key])
        saved.pop(key)
        done.pop(key, None)


class Actions:
    def __init__(self, daemon):
        self.d = daemon
        self.applied = None         # el workspace cuyas acciones rigen
        self.timer = 0
        self.conf = load_actions()
        # lo que se cambió ("set") y cómo estaba antes ("saved"); los reproductores pausados
        self.state = read_json(ACTIONS_RUNTIME)
        for k in ("saved", "set"):
            self.state.setdefault(k, {})
        self.state.setdefault("paused", [])
        self.mpris = Mpris()
        daemon.connect("active-workspace-changed", self.changed)
        self.apply()

    def _builtins(self, conf):
        """Deja No molestar, el teclado, el audio y la música como piden las
        acciones de conf (un workspace, o {} para ninguno)."""
        st = self.state
        saved, done = st["saved"], st["set"]
        support = action_support()
        if conf.get("dnd") and not support["dnd"]:
            current = dnd_get()
            saved.setdefault("dnd", current)
            if not current:
                dnd_set(True)
            done["dnd"] = True
        else:
            restore(saved, done, "dnd", dnd_get, dnd_set)
        want = parse_layout(conf.get("layout")) if not support["layout"] else None
        if want:
            current = xkb_get()
            if current is not None:
                saved.setdefault("layout", current)
                if current != want:
                    xkb_set(want)
                done["layout"] = xkb_get()      # lo que quedó (si no era válida, nada)
        else:
            restore(saved, done, "layout", xkb_get, xkb_set)
        sink = conf.get("sink") if not support["sink"] else None
        if sink and sink in {s["name"] for s in audio_sinks()}:    # si está conectada
            current = audio_default()
            if current is not None:
                saved.setdefault("sink", current)
                if current != sink:
                    audio_set(sink)
                done["sink"] = audio_default()
        else:
            restore(saved, done, "sink", audio_default, audio_set)
        mpris = self.mpris
        if conf.get("pause"):
            for name in mpris.players():
                if mpris.playback(name) == "Playing":
                    mpris.do(name, "Pause")
                    if name not in st["paused"]:
                        st["paused"].append(name)
        elif st["paused"]:
            for name in st["paused"]:
                if mpris.playback(name) == "Paused":      # si no lo cambiaste tú
                    mpris.do(name, "Play")
            st["paused"] = []
        if saved or st["paused"]:
            write_json(ACTIONS_RUNTIME, st)
        else:
            remove_file(ACTIONS_RUNTIME)

    def undo(self):
        """Todo vuelve a como estaba (al pausar xfspaces)."""
        self._builtins({})

    def _ws_name(self, n):
        ws = self.d.screen.get_workspace(n) if n is not None else None
        return ws.get_name() if ws else ""

    def _run_command(self, n, event, frm, to):
        command = self.conf_of(n).get(event)
        if not command:
            return
        name = self._ws_name
        env = dict(os.environ, XFSPACES_WORKSPACE=str(n + 1), XFSPACES_WORKSPACE_NAME=name(n),
                   XFSPACES_EVENT=event,
                   XFSPACES_FROM="" if frm is None else str(frm + 1), XFSPACES_FROM_NAME=name(frm),
                   XFSPACES_TO="" if to is None else str(to + 1), XFSPACES_TO_NAME=name(to))
        try:
            pid = GLib.spawn_async(["sh", "-c", command], [f"{k}={v}" for k, v in env.items()],
                                   os.path.expanduser("~"),
                                   GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.DO_NOT_REAP_CHILD
                                   | GLib.SpawnFlags.STDIN_FROM_DEV_NULL)[0]
        except GLib.Error as e:
            log(f"{command}: {e.message}")
            return

        def finished(child, status):
            GLib.spawn_close_pid(child)
            code = os.waitstatus_to_exitcode(status)
            if code:
                log(_("{workspace}: the command on {event} failed ({code}): {command}").format(
                    workspace=name(n), event=_("entering") if event == "enter"
                    else _("leaving"), code=code, command=command))
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, finished)

    def conf_of(self, n):
        """Las acciones del workspace n; con los workspaces automáticos, solo
        las de los fijos."""
        if n is None or (self.d.features["auto"] and n >= self.d.auto.fixed()):
            return {}
        return self.conf.get(n, {})

    def apply(self):
        """Aplica las acciones del workspace activo (o ninguna, si están apagadas)."""
        self.timer = 0
        n = self.d.active_workspace() if self.d.features["actions"] else None
        old = self.applied
        if n == old:
            return False
        if old is not None and n is not None:
            self._run_command(old, "leave", old, n)
        self._builtins(self.conf_of(n))
        self.applied = n
        if n is not None:
            self._run_command(n, "enter", old, n)
        return False

    def changed(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(ACTIONS_DELAY_MS, self.apply)

    def reload(self):
        self.conf = load_actions()
        if self.applied is not None:
            self._builtins(self.conf_of(self.applied))
        return False
