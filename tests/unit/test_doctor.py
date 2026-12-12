"""xfspaces doctor: lo que revisa sin necesitar un escritorio, y que nunca
termine con un traceback ni cambie nada."""
import os
import unittest
from unittest import mock

import _env
from test_cli import run

from xfspaces.commands import doctor

NAMES = ["CASA", "TRABAJO"]


def levels(results):
    return [level for level, _text, _fix in results]


class Command(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_without_display(self):
        r = run("doctor")
        self.assertEqual(r.returncode, 1)
        self.assertIn("No X11 screen.", r.stdout)
        self.assertIn("xfspaces start", r.stdout)
        self.assertEqual(os.listdir(_env.CFG), [])

    def test_damaged_settings(self):
        _env.write("assign.json", "{nope")
        _env.write("auto.json", "[]")
        _env.write("actions.json", {"workspaces": {}})
        os.makedirs(os.path.join(_env.CFG, "features.json"))
        out = run("doctor").stdout
        for name, shown in (("assign.json", True), ("auto.json", True), ("features.json", True),
                            ("actions.json", False)):
            self.assertEqual(name in out, shown, name)

    def test_a_check_that_fails_is_a_result(self):
        def check_broken():
            yield doctor.OK, "antes", None
            raise RuntimeError("x")
        results = doctor.run_check(check_broken)
        self.assertEqual(levels(results), [doctor.OK, doctor.WARNING])
        self.assertIn("RuntimeError: x", results[1][1])


class Report(unittest.TestCase):
    def test_summary(self):
        error, warning = (doctor.ERROR, "a", "b"), (doctor.WARNING, "c", None)
        for results, text in (([], "No problems found."),
                              ([(doctor.OK, "x", None), (doctor.NOTE, "y", None)],
                               "No problems found."),
                              ([error], "1 problem"), ([warning] * 2, "2 warnings"),
                              ([error, error, warning], "2 problems, 1 warning")):
            self.assertEqual(doctor.summary(results), text)

    def test_report(self):
        lines = doctor.report([(doctor.ERROR, "a", "b"), (doctor.OK, "c", None)]).splitlines()
        self.assertIn("xfspaces ", lines[0])
        self.assertEqual(lines[2:], [" ✗ a", "     → b", " ✓ c", "", "1 problem"])


class Xfspaces(unittest.TestCase):
    def setUp(self):
        _env.reset()

    def test_autostart(self):
        self.assertEqual(levels(doctor.check_autostart()), [doctor.NOTE])
        os.makedirs(_env.ENV["XFSPACES_AUTOSTART"])
        entry = os.path.join(_env.ENV["XFSPACES_AUTOSTART"], "xfspaces.desktop")
        for prog, level in ((_env.PROG, doctor.OK), ("/no/existe/xfspaces", doctor.ERROR)):
            with open(entry, "w") as f:
                f.write(f'[Desktop Entry]\nExec="{prog}" daemon\n')
            self.assertEqual(levels(doctor.check_autostart()), [level], prog)

    def test_updated_since_start(self):
        # este proceso hace de daemon: arrancó después de que se escribió el código
        with mock.patch.object(doctor, "package_dir", return_value=os.path.join(
                _env.ROOT, "xfspaces")), mock.patch("builtins.open", mock.mock_open(
                    read_data=f"python3\0{_env.PROG}\0daemon\0")):
            for age, updated in ((0, False), (10 ** 10, True)):
                with mock.patch.object(doctor, "process_age", return_value=age):
                    self.assertEqual(doctor.updated_since_start(1), updated)

    def test_package_dir(self):
        self.assertTrue(os.path.samefile(doctor.package_dir(_env.PROG),
                                         os.path.join(_env.ROOT, "xfspaces")))
        self.assertIsNone(doctor.package_dir("/no/existe/xfspaces"))


class Features(unittest.TestCase):
    def test_xfce_settings(self):
        on = {"assign": True, "launch": True, "wallpaper": True}
        for value, level in (("bring", doctor.WARNING), (None, doctor.WARNING),
                             ("switch", doctor.OK)):
            with mock.patch.object(doctor, "get_property", return_value=value), \
                    mock.patch.object(doctor, "load_assign", return_value={}):
                self.assertEqual(levels(doctor.check_assign(on)), [level], value)
        for value, level in ((True, doctor.WARNING), (None, doctor.WARNING), (False, doctor.OK)):
            with mock.patch.object(doctor, "get_property", return_value=value):
                self.assertEqual(levels(doctor.check_wallpaper(on)), [level], value)

    def test_features_off_are_not_checked(self):
        off = dict.fromkeys(doctor.FEATURE_DEFAULTS, False)
        for check in (doctor.check_assign, doctor.check_wallpaper, doctor.check_icons,
                      doctor.check_actions, doctor.check_tray):
            self.assertEqual(list(check(off)), [], check.__name__)

    def test_missing_targets(self):
        rules = {"a": {"workspace": 1}, "b": {"workspace": 2}, "c": {"workspace": "sticky"}}
        self.assertEqual(doctor.missing_targets(rules, 2), [{"workspace": 2}])

    def test_actions(self):
        with mock.patch.object(doctor, "load_actions", return_value={0: {"dnd": True}}), \
                mock.patch.object(doctor, "actions_limit", return_value=None):
            for support, level in (({"dnd": "xfce4-notifyd", "layout": None}, doctor.WARNING),
                                   ({"dnd": None, "layout": "setxkbmap"}, doctor.OK)):
                with mock.patch.object(doctor, "action_support", return_value=support):
                    self.assertEqual(levels(doctor.check_actions({"actions": True})), [level])


class Shortcuts(unittest.TestCase):
    def conflicts(self, props):
        return doctor.shortcut_conflicts(props, NAMES)

    def test_conflicts(self):
        # la misma tecla con otro nombre de los modificadores
        found = self.conflicts({"/xfwm4/custom/<Primary>F1": "workspace_1_key",
                                "/commands/custom/<Control>F1": "thunar"})
        self.assertEqual(len(found), 1)
        self.assertIn("thunar", found[0][1])

    def test_not_conflicts(self):
        for props in (
                # ninguna es de workspaces
                {"/xfwm4/custom/<Alt>F4": "close_window_key", "/commands/custom/<Alt>F4": "x"},
                # un workspace que no existe
                {"/xfwm4/custom/<Primary>F9": "workspace_9_key",
                 "/commands/custom/<Primary>F9": "thunar"},
                # los de fábrica no rigen
                {"/xfwm4/default/<Super>Tab": "next_workspace_key",
                 "/commands/custom/<Super>Tab": "xfspaces back"}):
            self.assertEqual(self.conflicts(props), [], props)

    def test_unknown_programs(self):
        folder = os.path.dirname(_env.PROG)
        props = {"/commands/custom/<Super>a": "xfspaces back",
                 "/commands/custom/<Super>b": f"{_env.PROG} back",
                 "/commands/custom/<Super>c": "~/.local/bin/xfspaces back",
                 "/commands/custom/<Super>d": "no-existe",
                 "/commands/custom/<Super>e": "'sin cerrar"}
        self.assertEqual([a for a, _p in doctor.unknown_programs(props, folder)], ["<Super>c"])
        self.assertEqual([a for a, _p in doctor.unknown_programs(props, "/no/existe")],
                         ["<Super>a", "<Super>c"])


if __name__ == "__main__":
    unittest.main()
