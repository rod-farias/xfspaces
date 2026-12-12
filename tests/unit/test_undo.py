"""Deshacer al quitar un workspace: lo que no necesita un escritorio (el
recorrido completo, en tests/test-remove.py)."""
import os
import shutil
import unittest

import _env
from test_cli import run

from xfspaces import undo
from xfspaces.icons import DesktopIcons
from xfspaces.paths import UNDO_FILE
from xfspaces.util import remove_file, write_json


class Fixed(unittest.TestCase):
    def test_fixed_again(self):
        record = {"workspace": 1, "fixed": 3, "fixed_after": 2}
        self.assertEqual(undo.fixed_again(record, 2), 3)
        self.assertEqual(undo.fixed_again(record, 4), 5)            # cambió mientras tanto
        self.assertIsNone(undo.fixed_again(record, None))
        self.assertEqual(undo.fixed_again(dict(record, fixed=None, fixed_after=None), 4), 4)
        automatic = {"workspace": 3, "fixed": 3, "fixed_after": 3}
        self.assertEqual(undo.fixed_again(automatic, 3), 3)
        only = {"workspace": 0, "fixed": 1, "fixed_after": 1}       # siempre hay uno fijo
        self.assertEqual(undo.fixed_again(only, 1), 1)


class Record(unittest.TestCase):
    def setUp(self):
        _env.reset()
        remove_file(UNDO_FILE)
        self.addCleanup(remove_file, UNDO_FILE)

    def test_nothing_to_undo(self):
        for data in (None, {}, {"workspace": "1"}):
            if data is not None:
                write_json(UNDO_FILE, data)
            self.assertIsNone(undo.last_removal())
            r = run("remove", "--undo")
            self.assertEqual(r.returncode, 1)
            self.assertIn("no removed workspace", r.stderr)


class Icons(unittest.TestCase):
    """Quitado el workspace 1, sus íconos quedaron con los del 0."""

    def setUp(self):
        self.desk, self.store = _env.ENV["XFSPACES_DESKTOP"], _env.ENV["XFSPACES_DESKTOPS"]
        for folder in (self.desk, self.store):
            shutil.rmtree(folder, ignore_errors=True)
            os.makedirs(folder)
            self.addCleanup(shutil.rmtree, folder, True)
        _env.reset()

    def files(self, folder):
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def give(self, owner, folder):
        write_json(os.path.join(self.store, "state.json"),
                   {"owner": owner, "moving": None, "held": {}})
        os.makedirs(folder, exist_ok=True)
        for name in ("a.txt", "a (2).txt", "b.txt", "shared.txt"):
            open(os.path.join(folder, name), "w").close()
        _env.write("icons.json", {"shared": ["shared.txt"]})
        names = {"a.txt": "a (2).txt", "b.txt": "b.txt", "gone.txt": "gone.txt"}
        for _again in range(2):             # repetirlo (tras un corte) no cambia nada
            undo.give_icons({"from": 0, "to": 1, "names": names})
            self.assertEqual(self.files(DesktopIcons().ws_dir(1)), ["a.txt", "b.txt"])
            self.assertEqual(self.files(folder), ["a.txt", "shared.txt"])

    def test_from_the_desktop(self):
        self.give(0, self.desk)

    def test_from_the_folder_of_the_neighbor(self):
        self.give(2, os.path.join(self.store, "1"))

    def test_without_workspace_icons(self):
        open(os.path.join(self.desk, "a.txt"), "w").close()
        undo.give_icons({"from": 0, "to": 1, "names": {"a.txt": "a.txt"}})
        self.assertEqual(self.files(self.desk), ["a.txt"])


if __name__ == "__main__":
    unittest.main()
