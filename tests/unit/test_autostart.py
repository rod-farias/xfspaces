"""El Autoarranque del daemon con la entrada del sistema (la que instala el
paquete en /etc/xdg/autostart): rige si no hay una propia, y apagarlo deja
una propia con Hidden=true, copia de la del sistema."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _env

from xfspaces import autostart

SYSTEM = """[Desktop Entry]
Type=Application
Name=xfspaces
Exec=/usr/bin/xfspaces daemon
OnlyShowIn=XFCE;
"""


class SystemAutostart(unittest.TestCase):
    def setUp(self):
        _env.reset()
        self.system = tempfile.mkdtemp(prefix="xfspaces-unit-xdg-")
        self.addCleanup(shutil.rmtree, self.system, True)
        patcher = mock.patch.object(autostart, "SYSTEM_AUTOSTART_DIRS", [self.system])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.own = autostart.DAEMON_AUTOSTART

    def system_entry(self, text=SYSTEM):
        with open(os.path.join(self.system, "xfspaces.desktop"), "w") as f:
            f.write(text)

    def own_text(self):
        with open(self.own) as f:
            return f.read()

    def test_none(self):
        self.assertFalse(autostart.daemon_autostart())

    def test_system_entry_rules(self):
        self.system_entry()
        self.assertTrue(autostart.daemon_autostart())
        autostart.set_daemon_autostart(True)      # ya rige: no hace falta una propia
        self.assertFalse(os.path.exists(self.own))

    def test_turn_off_and_on(self):
        self.system_entry()
        autostart.set_daemon_autostart(False)
        self.assertFalse(autostart.daemon_autostart())
        text = self.own_text()
        self.assertIn("Exec=/usr/bin/xfspaces daemon", text)     # copia de la del sistema
        self.assertEqual(text.count("Hidden=true"), 1)
        autostart.set_daemon_autostart(True)
        self.assertTrue(autostart.daemon_autostart())
        self.assertNotIn("Hidden", self.own_text())

    def test_own_entry_wins(self):
        self.system_entry()
        os.makedirs(os.path.dirname(self.own), exist_ok=True)
        with open(self.own, "w") as f:
            f.write(SYSTEM + "Hidden=true\n")
        self.assertFalse(autostart.daemon_autostart())

    def test_system_entry_hidden(self):
        self.system_entry(SYSTEM + "Hidden=true\n")
        self.assertFalse(autostart.daemon_autostart())
        autostart.set_daemon_autostart(True)
        self.assertTrue(autostart.daemon_autostart())


if __name__ == "__main__":
    unittest.main()
