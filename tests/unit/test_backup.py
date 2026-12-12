"""xfspaces export e import, sin tocar el panel: con base None, o con las
opciones del selector simuladas."""
import contextlib
import io
import json
import os
import unittest
from unittest import mock

import _env

from xfspaces import backup
from xfspaces.commands import backup as commands

BASE = "/plugins/plugin-7"
FILE = os.path.join(_env.WORK, "respaldo.json")


def content(**parts):
    data = {"xfspaces-settings": 1, "settings": parts.pop("settings", {}), **parts}
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(data, f)


def tree():
    return {name: _env.read(name) for name in os.listdir(_env.CFG)
            if not name.startswith("before-import-")}


class Backup(unittest.TestCase):
    def setUp(self):
        _env.reset()
        with contextlib.suppress(FileNotFoundError):
            os.remove(FILE)

    def test_round_trip(self):
        _env.write("assign.json", {"gimp": {"name": "Gimp", "workspace": 2}})
        _env.write("auto.json", {"fixed": 3})
        _env.write("features.json", dict(backup.FEATURE_DEFAULTS, osd=True, auto=True))
        saved = tree()
        backup.export_settings(FILE, None)
        _env.write("assign.json", {})
        _env.write("actions.json", {"workspaces": {"0": {"dnd": True}}})   # no está en el respaldo
        _env.write("features.json", dict(backup.FEATURE_DEFAULTS, focus=False))
        changed = tree()
        before, warnings = backup.import_settings(FILE, None)
        self.assertEqual((tree(), warnings), (saved, []))
        again, _warnings = backup.import_settings(before, None)            # deshacer
        self.assertNotEqual(again, before)                  # aunque sea en el mismo segundo
        self.assertEqual(tree(), changed)

    def test_rejected_files_change_nothing(self):
        _env.write("auto.json", {"fixed": 3})
        for text in ("", "{nope", "[]", "{}", '{"xfspaces-settings": 2, "settings": {}}',
                     '{"xfspaces-settings": 1}',
                     '{"xfspaces-settings": 1, "settings": {"auto": 3}}',
                     '{"xfspaces-settings": 1, "settings": {}, "switcher": []}'):
            with open(FILE, "w") as f:
                f.write(text)
            with self.assertRaises(backup.BackupError, msg=text):
                backup.import_settings(FILE, None)
        self.assertEqual(os.listdir(_env.CFG), ["auto.json"])
        with self.assertRaises(backup.BackupError):
            backup.import_settings("/no/existe", None)

    def test_unknown_parts_and_types_are_ignored(self):
        content(settings={"../x": {"a": 1}, "features": {"osd": "yes", "focus": False, "zz": True}})
        backup.import_settings(FILE, None)
        self.assertEqual(tree(), {"features.json": dict(backup.FEATURE_DEFAULTS, focus=False)})

    def test_damaged_settings(self):
        path = _env.write("assign.json", "{nope")
        with self.assertRaises(backup.BackupError):
            backup.export_settings(FILE, None)
        content()
        backup.import_settings(FILE, None)                  # import sirve para arreglarlo
        self.assertFalse(os.path.exists(path))
        with open(path + ".damaged") as f:
            self.assertEqual(f.read(), "{nope")

    def test_export_does_not_overwrite_other_files(self):
        with open(FILE, "w") as f:
            f.write("una carta")
        with self.assertRaises(backup.BackupError):
            backup.export_settings(FILE, None)
        with open(FILE) as f:
            self.assertEqual(f.read(), "una carta")
        content()
        backup.export_settings(FILE, None)                  # uno anterior, sí

    def test_icons_and_tray_use_their_functions(self):
        content(settings={"features": {"icons": True, "tray": True}})
        with mock.patch("xfspaces.backup.set_icons_feature", return_value="aviso") as icons, \
                mock.patch("xfspaces.backup.set_tray", return_value=None) as tray:
            _before, warnings = backup.import_settings(FILE, None)
        icons.assert_called_once_with(True)
        tray.assert_called_once_with(True)
        self.assertEqual(warnings, ["aviso"])

    def test_switcher(self):
        props = {f"{BASE}/rows": "2", f"{BASE}/icon-view": "true", f"{BASE}/active-font": "Sans 9",
                 f"{BASE}/icons-padding": "-1", f"{BASE}/other": "1",
                 "/plugins/plugin-70/rows": "4"}
        now = {"rows": 2, "icon-view": True, "active-font": "Sans 9"}
        self.assertEqual(backup.switcher_settings(BASE, props), now)
        with mock.patch.object(backup, "read_channel", return_value=props), \
                mock.patch.object(backup, "panel_set") as panel_set:
            backup.set_switcher(BASE, {"rows": 3, "icon-view": True, "wrap-workspaces": 1, "zz": 1})
        self.assertEqual(sorted(c.args for c in panel_set.call_args_list),
                         [(f"{BASE}/active-font", None), (f"{BASE}/rows", 3)])

    def test_import_without_the_plugin(self):
        content(switcher={"rows": 2})
        _before, warnings = backup.import_settings(FILE, None)
        self.assertEqual(len(warnings), 1)

    def test_import_shows_the_commands(self):
        content(settings={"actions": {"workspaces": {"0": {"enter": "echo hola"}}}})
        out = io.StringIO()
        with mock.patch.object(commands, "panel_plugin_base", return_value=None), \
                contextlib.redirect_stdout(out):
            self.assertEqual(commands.cmd_import([FILE]), 0)
        self.assertIn("echo hola", out.getvalue())


if __name__ == "__main__":
    unittest.main()
