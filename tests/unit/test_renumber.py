"""Los mapas de la renumeración: quitar, agregar y reordenar workspaces."""
import unittest

import _env

from xfspaces.renumber import _remap, insert_mapping, remove_mapping, reorder_mapping

# una configuración vacía y aislada
setUpModule = _env.reset


class Mappings(unittest.TestCase):
    def test_remove(self):
        self.assertEqual(remove_mapping(4, 0), {0: 0, 1: 0, 2: 1, 3: 2})
        self.assertEqual(remove_mapping(4, 2), {0: 0, 1: 1, 2: 1, 3: 2})
        self.assertEqual(remove_mapping(4, 3), {0: 0, 1: 1, 2: 2, 3: 2})

    def test_remove_keeps_the_others_in_order(self):
        for count in range(2, 8):
            for k in range(count):
                m = remove_mapping(count, k)
                kept = [m[o] for o in range(count) if o != k]
                self.assertEqual(kept, list(range(count - 1)), (count, k))
                self.assertIn(m[k], range(count - 1))
                self.assertEqual(m[k], k - 1 if k > 0 else 0)

    def test_insert(self):
        self.assertEqual(insert_mapping(4, 2), {0: 0, 1: 1, 2: 3, 3: 4})
        self.assertEqual(insert_mapping(3, 0), {0: 1, 1: 2, 2: 3})
        self.assertEqual(insert_mapping(3, 3), {0: 0, 1: 1, 2: 2})

    def test_insert_leaves_one_free(self):
        for count in range(1, 8):
            for k in range(count + 1):
                m = insert_mapping(count, k)
                self.assertEqual(sorted(m.values()), [n for n in range(count + 1) if n != k])

    def test_reorder_is_a_permutation(self):
        for count in range(1, 7):
            for frm in range(count):
                for to in range(count):
                    m = reorder_mapping(count, frm, to)
                    self.assertEqual(sorted(m.values()), list(range(count)), (count, frm, to))
                    self.assertEqual(m[frm], to)
                    # los demás conservan su orden
                    others = sorted((o for o in range(count) if o != frm), key=m.get)
                    self.assertEqual(others, [o for o in range(count) if o != frm])

    def test_reorder_examples(self):
        self.assertEqual(reorder_mapping(4, 0, 2), {0: 2, 1: 0, 2: 1, 3: 3})
        self.assertEqual(reorder_mapping(4, 3, 1), {0: 0, 1: 2, 2: 3, 3: 1})

    def test_remap(self):
        m = {0: 0, 1: 0, 2: 1}
        self.assertEqual(_remap(2, m), 1)
        self.assertEqual(_remap(5, m), 5)
        self.assertEqual(_remap("sticky", m), "sticky")
        self.assertIs(_remap(True, m), True)     # un bool no es un workspace


if __name__ == "__main__":
    unittest.main()
