"""La lectura de la configuración: archivos que faltan, rotos o con valores
equivocados, y las reglas del workspace de cada aplicación."""
import json
import os
import unittest

import _env

from xfspaces import settings as s
from xfspaces.util import read_json, write_json


class Files(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_read_json_broken(self):
        for text in ("{nope", "", "[1, 2]", "null", '"text"', "[" * 100000):
            path = _env.write("x.json", text)
            self.assertEqual(read_json(path), {}, text[:20])
        with open(path, "wb") as f:
            f.write(b'{"a": "\xff\xfe"}')               # no es UTF-8
        self.assertEqual(read_json(path), {})
        self.assertEqual(read_json(os.path.join(_env.CFG, "missing.json")), {})

    def test_read_json_folder_is_an_error(self):
        # una carpeta en su lugar no cuenta como vacío: no se pisa la configuración
        os.makedirs(os.path.join(_env.CFG, "dir.json"))
        with self.assertRaises(OSError):
            read_json(os.path.join(_env.CFG, "dir.json"))

    def test_write_json_leaves_no_temporary(self):
        path = os.path.join(_env.CFG, "a.json")
        write_json(path, {"b": 1, "a": "ñ"})
        self.assertEqual(read_json(path), {"a": "ñ", "b": 1})
        os.makedirs(os.path.join(_env.CFG, "dir.json"))
        with self.assertRaises(OSError):
            write_json(os.path.join(_env.CFG, "dir.json"), {})
        self.assertEqual(sorted(os.listdir(_env.CFG)), ["a.json", "dir.json"])


class Features(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_defaults(self):
        f = s.load_features()
        self.assertEqual(f, s.FEATURE_DEFAULTS)
        self.assertFalse(f["tray"])

    def test_wrong_types_are_ignored(self):
        _env.write("features.json", {"assign": "yes", "launch": False, "nope": True})
        f = s.load_features()
        self.assertEqual(f["assign"], s.FEATURE_DEFAULTS["assign"])
        self.assertFalse(f["launch"])
        self.assertNotIn("nope", f)

    def test_set_feature(self):
        s.set_feature("tray", True)
        self.assertTrue(_env.read("features.json")["tray"])
        self.assertTrue(s.load_features()["tray"])


class Assign(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_invalid_entries_are_ignored(self):
        _env.write("assign.json", {
            "ok": {"name": "Ok", "workspace": 1},
            "sticky": {"workspace": "sticky"},
            "neg": {"name": "N", "workspace": -1},
            "bool": {"name": "B", "workspace": True},
            "text": {"name": "T", "workspace": "2"},
            "list": [1, 2]})
        rules = s.load_assign()
        self.assertEqual(rules, {"ok": {"name": "Ok", "workspace": 1},
                                 "sticky": {"name": "sticky", "workspace": "sticky"}})

    def test_title_rules(self):
        _env.write("assign.json", {
            "firefox|gmail": {"name": "Firefox", "workspace": 2, "title": " Gmail ",
                              "class": "Firefox"},
            "old|x": {"name": "Old", "workspace": 0, "title": "X"},     # sin "class"
            "blank": {"name": "B", "workspace": 0, "title": "  "}})
        rules = s.load_assign()
        self.assertEqual(rules["firefox|gmail"]["title"], "Gmail")
        self.assertEqual(rules["firefox|gmail"]["class"], "firefox")
        self.assertEqual(rules["old|x"]["class"], "old")
        self.assertNotIn("title", rules["blank"])               # un título vacío no cuenta

    def test_keys_and_labels(self):
        self.assertEqual(s.assign_key("Firefox"), "firefox")
        self.assertEqual(s.assign_key("Firefox", " Gmail "), "firefox|gmail")
        self.assertEqual(s.assign_key("Firefox", "  "), "firefox")
        self.assertEqual(s.rule_class("firefox|gmail", {"class": "firefox"}), "firefox")
        self.assertEqual(s.rule_class("thunar", {}), "thunar")
        self.assertEqual(s.rule_label({"name": "Firefox"}), "Firefox")
        self.assertEqual(s.rule_label({"name": "Firefox", "title": "Gmail"}),
                         "Firefox, title «Gmail»")

    def test_sticky_migration(self):
        _env.write("sticky.json", {"vieja": "Vieja"})
        rules = s.load_assign()
        self.assertEqual(rules["vieja"], {"name": "Vieja", "workspace": "sticky"})
        self.assertFalse(os.path.exists(os.path.join(_env.CFG, "sticky.json")))
        self.assertTrue(os.path.exists(os.path.join(_env.CFG, "sticky.json.migrado")))


class Workspaces(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_names(self):
        self.assertEqual(s.workspace_names(), _env.NAMES)
        self.assertEqual(s.ws_label(1, _env.NAMES), "TRABAJO")
        self.assertEqual(s.ws_label(7, _env.NAMES), "Workspace 8")
        self.assertEqual(s.ws_label(0, [""]), "Workspace 1")

    def test_parse(self):
        self.assertEqual(s.parse_workspaces(["2", "casa", "TRABAJO"], _env.NAMES), [0, 1])
        for bad in (["0"], ["4"], ["nope"], ["-1"]):
            with self.assertRaises(ValueError):
                s.parse_workspaces(bad, _env.NAMES)


class Others(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_wallpaper(self):
        _env.write("wallpaper.json", {"mode": "nope", "fixed": [2, "x", 0], "interleave": 3})
        wp = s.load_wallpaper()
        self.assertIn(wp["mode"], s.WALLPAPER_MODES)
        self.assertEqual(wp["fixed"], [])                   # con un valor malo, nada
        self.assertEqual(wp["interleave"], [])

    def test_actions(self):
        _env.write("actions.json", {"workspaces": {
            "0": {"dnd": True, "pause": "yes", "layout": " us ", "enter": ""},
            "x": {"dnd": True}, "1": "nope", "2": {}}})
        self.assertEqual(s.load_actions(), {0: {"dnd": True, "layout": "us"}})
        _env.write("actions.json", {"workspaces": [1, 2]})
        self.assertEqual(s.load_actions(), {})

    def test_auto(self):
        self.assertIsNone(s.load_auto()["fixed"])
        _env.write("auto.json", {"fixed": 0})
        self.assertIsNone(s.load_auto()["fixed"])
        _env.write("auto.json", {"fixed": 3})
        self.assertEqual(s.load_auto()["fixed"], 3)

    def test_auto_prefix(self):
        self.assertEqual(s.load_auto()["prefix"], "AUTO ")          # el de fábrica
        self.assertEqual(s.auto_name(3), "AUTO 4")
        _env.write("auto.json", {"prefix": ""})                       # elegido: ninguno
        self.assertEqual(s.auto_name(3), "4")
        for raw, clean in (("AUTO", "AUTO"), ("AUTO ", "AUTO "), ("  AUTO", "AUTO"),
                           ("A\nB", "A B"), (7, ""), (None, ""), ("X" * 40, "X" * 20)):
            _env.write("auto.json", {"prefix": raw})
            self.assertEqual(s.load_auto()["prefix"], clean, raw)
        self.assertEqual(s.auto_name(3, "AUTO "), "AUTO 4")
        # guardar una parte conserva lo demás
        _env.write("auto.json", {"fixed": 2, "prefix": "AUTO"})
        s.save_auto({"fixed": 3})
        self.assertEqual(s.load_auto(), {"fixed": 3, "prefix": "AUTO"})

    def test_set_auto_prefix_renames_only_auto_named(self):
        from unittest import mock
        _env.write("features.json", {"auto": True})
        _env.write("auto.json", {"fixed": 1, "prefix": ""})
        names = ["CASA", "2", "MIO", "4"]          # MIO lo renombraste a mano
        with open(_env.NAMES_FILE, "w") as f:
            json.dump({"names": names}, f)
        with mock.patch("xfspaces.xfconf.set_workspace_name") as set_name:
            self.assertEqual(s.set_auto_prefix("AUTO"), "AUTO")
        self.assertEqual(set_name.call_args_list, [mock.call(1, "AUTO2"), mock.call(3, "AUTO4")])
        self.assertEqual(s.load_auto()["prefix"], "AUTO")
        # con los automáticos apagados, solo se guarda
        _env.write("features.json", {"auto": False})
        with mock.patch("xfspaces.xfconf.set_workspace_name") as set_name:
            s.set_auto_prefix("WS")
        set_name.assert_not_called()
        self.assertEqual(s.load_auto()["prefix"], "WS")

    def test_saved(self):
        _env.write("saved.json", {"saved": [{"name": "A", "apps": []}, {"name": 3},
                                            {"apps": []}, "x"]})
        items = s.load_saved()
        self.assertEqual([i["name"] for i in items], ["A"])
        self.assertEqual(s.find_saved(items, "1"), 0)
        self.assertEqual(s.find_saved(items, "a"), 0)
        self.assertIsNone(s.find_saved(items, "2"))


if __name__ == "__main__":
    unittest.main()
