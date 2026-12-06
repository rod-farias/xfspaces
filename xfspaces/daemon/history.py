"""Los workspaces por los que pasaste: en cuál estabas a cada hora (para abrir
una aplicación donde se lanzó) y el anterior (para xfspaces back)."""
import time

from ..paths import PREVIOUS_FILE
from ..util import write_json
from .launch import LAUNCH_MAX_SECONDS


class History:
    def __init__(self, daemon):
        self.d = daemon
        active = daemon.active_workspace()
        # (hora, workspace activo desde entonces)
        self.changes = [(time.time(), active)]
        # El workspace anterior (el último distinto del activo).
        self.current, self.previous = active, None
        daemon.connect("active-workspace-changed", self.on_active_changed)

    def on_active_changed(self, *_):
        now = time.time()
        current = self.d.active_workspace()
        self.changes.append((now, current))
        if current is not None and current != self.current:
            self.previous, self.current = self.current, current
            write_json(PREVIOUS_FILE, {"previous": self.previous})
        while len(self.changes) > 2 and self.changes[1][0] < now - 2 * LAUNCH_MAX_SECONDS:
            self.changes.pop(0)

    def workspace_at(self, when):
        """El workspace activo a esa hora, o None si es de antes del daemon."""
        if when < self.changes[0][0]:
            return None
        return [ws for t, ws in self.changes if t <= when][-1]
