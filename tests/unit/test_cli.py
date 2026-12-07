"""La línea de comandos: el programa de verdad (bin/xfspaces) con la
configuración aislada y sin pantalla (DISPLAY vacío), como en la integración
continua. Ningún comando debe terminar con un traceback."""
import os
import subprocess
import sys
import unittest

import _env

from xfspaces.commands import COMMANDS


def run(*args, display=False):
    env = dict(os.environ, **_env.ENV)
    if not display:
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
    r = subprocess.run([sys.executable, _env.PROG, *args], env=env, capture_output=True,
                       text=True, timeout=60)
    if "Traceback" in r.stderr:
        raise AssertionError(f"xfspaces {' '.join(args)}: traceback\n{r.stderr}")
    return r


class Basics(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_version(self):
        with open(os.path.join(_env.ROOT, "VERSION")) as f:
            version = f.read().strip()
        r = run("--version")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, f"xfspaces {version}"))

    def test_help_and_usage_errors(self):
        self.assertEqual(run("--help").returncode, 0)
        self.assertIn("Usage:", run("--help").stdout)
        self.assertEqual(run("nope").returncode, 2)
        self.assertEqual(run("status", "extra").returncode, 2)     # no recibe argumentos

    def test_every_command_with_bad_arguments(self):
        # nada de lo que no entiende hace algo, ni termina con un traceback
        for cmd in COMMANDS:
            if cmd in ("daemon", "start", "toggle", "menu"):
                continue
            r = run(cmd, "zz", "zz", "zz")
            self.assertNotEqual(r.returncode, 0, cmd)
        self.assertEqual(sorted(os.listdir(_env.CFG)), [])

    def test_without_display(self):
        self.assertEqual(run("status").returncode, 3)              # 3: en pausa
        for args in (["daemon"], ["go", "1"], ["new"], ["remove"], ["insert"], ["back"]):
            r = run(*args)
            self.assertEqual(r.returncode, 1, args)


class Assign(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_rules(self):
        self.assertEqual(run("assign", "Firefox", "2").returncode, 0)
        self.assertEqual(run("assign", "Thunar", "always").returncode, 0)
        r = run("assign", "Firefox", "casa", "--title", "Gmail")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Firefox, title «Gmail» opens on CASA", r.stdout)
        rules = _env.read("assign.json")
        self.assertEqual(rules["firefox"]["workspace"], 1)
        self.assertEqual(rules["thunar"]["workspace"], "sticky")
        self.assertEqual(rules["firefox|gmail"],
                         {"name": "Firefox", "workspace": 0, "class": "firefox",
                          "title": "Gmail"})
        out = run("assign", "list").stdout
        self.assertIn("Firefox, title «Gmail»", out)
        self.assertIn("always visible", out)
        # sin --title, solo la de toda la aplicación
        run("assign", "forget", "firefox")
        self.assertEqual(sorted(_env.read("assign.json")), ["firefox|gmail", "thunar"])
        run("assign", "forget", "Firefox", "--title", "gmail")
        self.assertEqual(sorted(_env.read("assign.json")), ["thunar"])

    def test_errors(self):
        self.assertEqual(run("assign", "Firefox", "9").returncode, 1)
        self.assertEqual(run("assign", "Firefox", "nope").returncode, 1)
        self.assertEqual(run("assign", "forget", "nope").returncode, 1)
        self.assertEqual(run("assign", "Firefox", "1", "--title", "").returncode, 2)
        self.assertEqual(run("assign", "list", "--title", "x").returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(_env.CFG, "assign.json")))

    def test_on_off(self):
        run("assign", "off")
        self.assertFalse(_env.read("features.json")["assign"])
        run("assign", "on")
        self.assertTrue(_env.read("features.json")["assign"])


class Features(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_wallpaper(self):
        self.assertEqual(run("wallpaper", "per-workspace", "CASA").returncode, 0)
        self.assertEqual(_env.read("wallpaper.json")["mode"], "per-workspace")
        self.assertEqual(_env.read("wallpaper.json")["fixed"], [0])
        self.assertTrue(_env.read("features.json")["wallpaper"])
        run("wallpaper", "off")
        self.assertFalse(_env.read("features.json")["wallpaper"])
        self.assertEqual(run("wallpaper", "nope").returncode, 2)

    def test_auto(self):
        self.assertEqual(run("auto", "fixed", "2").returncode, 0)
        self.assertEqual(_env.read("auto.json")["fixed"], 2)
        self.assertEqual(run("auto", "fixed", "0").returncode, 2)
        run("auto", "on")
        self.assertTrue(_env.read("features.json")["auto"])
        # (fijos 2: el tercero, OCIO, no tiene nombre de automático; no se renombra nada)
        r = run("auto", "prefix", "AUTO")
        self.assertEqual(r.returncode, 0)
        self.assertIn("AUTO3", r.stdout)
        self.assertEqual(_env.read("auto.json"), {"fixed": 2, "prefix": "AUTO"})
        self.assertEqual(run("auto", "prefix").returncode, 0)
        self.assertEqual(_env.read("auto.json")["prefix"], "")
        self.assertEqual(run("auto", "prefix", "A", "B").returncode, 2)

    def test_autostart(self):
        entry = os.path.join(_env.ENV["XFSPACES_AUTOSTART"], "xfspaces.desktop")
        self.assertIn("off", run("autostart").stdout)
        run("autostart", "on")
        with open(entry) as f:
            text = f.read()
        self.assertIn(" daemon\n", text)
        self.assertNotIn("Hidden", text)
        run("autostart", "off")
        run("autostart", "off")
        with open(entry) as f:
            self.assertEqual(f.read().count("Hidden=true"), 1)
        self.assertIn("Start with the session: off", run("status").stdout)
        run("autostart", "on")
        self.assertIn("Start with the session: on", run("status").stdout)

    def test_tray_off_does_nothing(self):
        r = run("tray")                         # sin activarlo: termina enseguida
        self.assertEqual(r.returncode, 0)


class BrokenConfig(unittest.TestCase):
    FILES = ["features.json", "assign.json", "wallpaper.json", "icons.json", "auto.json",
             "actions.json", "saved.json"]

    def setUp(self):
        _env.reset()

    def test_broken_files(self):
        for text in ("{nope", "[]", '{"workspaces": 3, "saved": {}, "fixed": "x"}', "\xff"):
            for name in self.FILES:
                _env.write(name, text)
            for args in (["status"], ["tooltip"], ["assign", "list"], ["actions"], ["saved"],
                         ["wallpaper"], ["auto"], ["icons"]):
                r = run(*args)
                self.assertIn(r.returncode, (0, 3), (text, args, r.stderr))

    def test_folder_instead_of_a_file(self):
        os.makedirs(os.path.join(_env.CFG, "features.json"))
        r = run("status")
        self.assertEqual(r.returncode, 1)
        self.assertIn("features.json", r.stderr)


if __name__ == "__main__":
    unittest.main()
