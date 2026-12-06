"""Qué regla del workspace de cada aplicación le toca a una ventana, con
ventanas falsas (sin X), y el --title de la línea de comandos."""
import unittest

import _env

from xfspaces.commands.features import take_title
from xfspaces.daemon.assign import app_classes, find_rule, has_title_rules, matches

# una configuración vacía y aislada
setUpModule = _env.reset


class Window:
    def __init__(self, group, instance=None, title=""):
        self.group, self.instance, self.title = group, instance or group.lower(), title

    def get_class_group_name(self):
        return self.group

    def get_class_instance_name(self):
        return self.instance

    def get_name(self):
        return self.title


RULES = {
    "firefox": {"name": "Firefox", "workspace": 1},
    "firefox|gmail": {"name": "Firefox", "workspace": 2, "class": "firefox", "title": "Gmail"},
    "firefox|música": {"name": "Firefox", "workspace": "sticky", "class": "firefox",
                       "title": "Música"},
    "crx_abc": {"name": "App web", "workspace": 0},
}


class Rules(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(app_classes(Window("Google-chrome", "crx_abc")),
                         {"google-chrome", "crx_abc"})

    def test_class_rule(self):
        self.assertEqual(find_rule(Window("Firefox", title="Inicio"), RULES)[0], "firefox")

    def test_title_rule_comes_first(self):
        win = Window("Firefox", title="Bandeja de entrada - GMAIL")
        self.assertEqual(find_rule(win, RULES)[0], "firefox|gmail")
        self.assertEqual(find_rule(Window("Firefox", title="música — x"), RULES)[0],
                         "firefox|música")

    def test_title_rule_alone(self):
        rules = {k: v for k, v in RULES.items() if k != "firefox"}
        self.assertIsNone(find_rule(Window("Firefox", title="Inicio"), rules))
        self.assertTrue(matches("firefox|gmail", rules["firefox|gmail"],
                                Window("Firefox", title="gmail")))

    def test_instance(self):
        self.assertEqual(find_rule(Window("Google-chrome", "crx_abc", "x"), RULES)[0], "crx_abc")
        self.assertIsNone(find_rule(Window("Google-chrome", "google-chrome", "x"), RULES))

    def test_has_title_rules(self):
        self.assertTrue(has_title_rules(Window("Firefox"), RULES))
        self.assertFalse(has_title_rules(Window("Thunar"), RULES))

    def test_no_title(self):
        win = Window("Firefox", title=None)
        self.assertEqual(find_rule(win, RULES)[0], "firefox")


class TakeTitle(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(take_title(["a", "1"]), (["a", "1"], None))
        self.assertEqual(take_title(["a", "1", "--title", "G m"]), (["a", "1"], "G m"))
        self.assertEqual(take_title(["--title=G", "a", "1"]), (["a", "1"], "G"))
        self.assertEqual(take_title(["forget", "a", "--title", "G"]), (["forget", "a"], "G"))

    def test_empty(self):
        with self.assertRaises(ValueError):
            take_title(["a", "1", "--title", " "])


if __name__ == "__main__":
    unittest.main()
