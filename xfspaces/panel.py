"""El ícono de Generic Monitor (el indicador de antes del plugin del panel)."""
import os
import subprocess

from . import APP

ICON = "view-pin-symbolic"
# En pausa se muestra el mismo pin atenuado (muchos temas no tienen un "unpin" distinto).
OPACITY_ON, OPACITY_OFF = "1.0", "0.35"


def refresh_genmon():
    """Pide a los Generic Monitor de xfspaces que se actualicen ya."""
    try:
        out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-l", "-v"],
                             capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.TimeoutExpired):
        return
    ids = []
    for line in out.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].endswith("/command") and APP in parts[1]:
            ids.append(parts[0].split("/")[2])  # /plugins/plugin-N/command
    if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "xfce4-panel"],
                      capture_output=True).returncode != 0:
        return  # sin panel, xfce4-panel --plugin-event se quedaría esperando
    for pid in ids:
        # Sin esperar: si falla, el ícono se actualiza solo en el siguiente ciclo.
        subprocess.Popen(["timeout", "3", "xfce4-panel",
                          f"--plugin-event=genmon-{pid.split('-')[1]}:refresh:bool:true"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
