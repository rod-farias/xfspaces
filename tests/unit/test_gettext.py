"""Ninguna función llama a _() (gettext) si uno de sus parámetros se llama _:
p. ej. un callback def f(*_), donde _ es la tupla de argumentos y _("...")
falla con «'tuple' object is not callable»."""
import ast
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def shadowed_calls(tree):
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        a = node.args
        params = [p.arg for p in a.posonlyargs + a.args + a.kwonlyargs]
        params += [p.arg for p in (a.vararg, a.kwarg) if p]
        if "_" not in params:
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) \
                    and sub.func.id == "_":
                yield sub.lineno


class GettextNotShadowed(unittest.TestCase):
    def test_no_shadowed_gettext(self):
        found = []
        for folder in ("xfspaces",):
            for base, _dirs, files in os.walk(os.path.join(ROOT, folder)):
                for name in files:
                    if not name.endswith(".py"):
                        continue
                    path = os.path.join(base, name)
                    with open(path, encoding="utf-8") as f:
                        tree = ast.parse(f.read(), path)
                    found += [f"{os.path.relpath(path, ROOT)}:{n}"
                              for n in shadowed_calls(tree)]
        self.assertEqual(found, [], "_() llamado donde _ es un parámetro")


if __name__ == "__main__":
    unittest.main()
