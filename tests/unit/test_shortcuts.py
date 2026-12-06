"""Los atajos de teclado: cómo se comparan y se muestran, qué acciones de xfwm4
son de workspaces, y qué cambia el traspaso a xfspaces (sin xfconf)."""
import unittest

import _env

from xfspaces import shortcuts as sc

PROPS = {
    "/xfwm4/custom/override": "true", "/commands/custom/override": "true",
    "/xfwm4/custom/<Primary>F1": "workspace_1_key",
    "/xfwm4/custom/<Primary><Alt>KP_1": "move_window_workspace_1_key",
    "/xfwm4/custom/<Primary><Alt>End": "move_window_next_workspace_key",
    "/xfwm4/custom/<Primary><Alt>Left": "left_workspace_key",
    "/xfwm4/custom/<Alt>Insert": "add_workspace_key",
    "/xfwm4/custom/<Shift><Alt>Insert": "add_adjacent_workspace_key",
    "/xfwm4/custom/<Shift><Alt>Delete": "del_active_workspace_key",
    "/commands/custom/<Super>e": "thunar",
}


def setUpModule():
    _env.reset()            # una configuración vacía y aislada
    # el programa con ruta completa, como cuando xfspaces no está en el PATH
    # (así está en la integración continua)
    sc.xfspaces_program = lambda: "/opt/xfspaces/bin/xfspaces"


def apply(props, changes):
    out = dict(props)
    for old, new, value in changes:
        out.pop(old)
        out[new] = value
    return out


class Keys(unittest.TestCase):
    def test_accel_id(self):
        self.assertEqual(sc.accel_id("<Control><Mod4>a"), sc.accel_id("<Super><Primary>A"))
        self.assertNotEqual(sc.accel_id("<Super>a"), sc.accel_id("<Super><Shift>a"))

    def test_accel_text(self):
        self.assertEqual(sc.accel_text("<Primary><Alt>KP_1"), "Ctrl+Alt+Num 1")
        self.assertEqual(sc.accel_text("<Super>u"), "Super+U")
        self.assertEqual(sc.accel_text("<Primary><Alt>Left"), "Ctrl+Alt+←")
        self.assertEqual(sc.accel_text("<Super>BackSpace"), "Super+BackSpace")

    def test_xfwm_shortcut(self):
        names = ["CASA", "TRABAJO"]
        self.assertEqual(sc.xfwm_shortcut("workspace_2_key", names)[:2], ("go", 2))
        self.assertIn("TRABAJO", sc.xfwm_shortcut("workspace_2_key", names)[2])
        self.assertEqual(sc.xfwm_shortcut("workspace_3_key", names), "missing")
        self.assertEqual(sc.xfwm_shortcut("move_window_workspace_1_key", names)[0], "move")
        self.assertEqual(sc.xfwm_shortcut("del_active_workspace_key", names)[0], "manage")
        self.assertIsNone(sc.xfwm_shortcut("close_window_key", names))

    def test_free_key(self):
        props = {"/xfwm4/default/<Super>Tab": "x", "/commands/custom/<Mod4>BackSpace": "y"}
        self.assertEqual(sc.free_key(sc.BACK_KEYS, props), "<Super>Escape")


class Takeover(unittest.TestCase):
    def test_go(self):
        got = apply(PROPS, sc.takeover_changes(PROPS, "go", True))
        self.assertTrue(got["/commands/custom/<Primary>F1"].endswith(" go 1"))
        self.assertNotIn("/xfwm4/custom/<Primary>F1", got)
        self.assertEqual(got["/xfwm4/custom/<Primary><Alt>Left"], "left_workspace_key")
        self.assertEqual(apply(got, sc.takeover_changes(got, "go", False)), PROPS)

    def test_move(self):
        got = apply(PROPS, sc.takeover_changes(PROPS, "move", True))
        self.assertTrue(got["/commands/custom/<Primary><Alt>KP_1"].endswith(" move 1 --follow"))
        self.assertTrue(got["/commands/custom/<Primary><Alt>End"].endswith(" move next --follow"))
        self.assertEqual(apply(got, sc.takeover_changes(got, "move", False)), PROPS)

    def test_manage(self):
        self.assertEqual(sc.manage_shortcuts(PROPS), (True, False))
        self.assertFalse(sc.takeover_state(PROPS)["manage"])
        got = apply(PROPS, sc.takeover_changes(PROPS, "manage", True))
        self.assertTrue(got["/commands/custom/<Shift><Alt>Insert"].endswith(" insert"))
        self.assertTrue(got["/commands/custom/<Shift><Alt>Delete"].endswith(" remove"))
        self.assertEqual(got["/xfwm4/custom/<Alt>Insert"], "add_workspace_key")
        self.assertEqual(sc.manage_shortcuts(got), (False, True))
        self.assertTrue(sc.takeover_state(got)["manage"])
        self.assertEqual(apply(got, sc.takeover_changes(got, "manage", False)), PROPS)

    def test_each_kind_touches_only_its_own(self):
        for kind in ("go", "move", "manage"):
            changed = {old for old, _n, _v in sc.takeover_changes(PROPS, kind, True)}
            others = {old for k in ("go", "move", "manage") if k != kind
                      for old, _n, _v in sc.takeover_changes(PROPS, k, True)}
            self.assertFalse(changed & others, kind)


if __name__ == "__main__":
    unittest.main()
