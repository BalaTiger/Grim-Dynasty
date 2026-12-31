"""Regression checks against the native helper used by the game window."""
import tempfile
import unittest

from r1_collider import level_triangles, surface_height
from r1_detour_paths import DetourPaths


def surface(x, z, preferred_height=0.0):
    return x, surface_height(x, z, prefer_y=preferred_height)[0], z


class ClickPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session = tempfile.TemporaryDirectory()
        cls.addClassCleanup(session.cleanup)
        cls.nav = DetourPaths(triangles=level_triangles(), session_dir=session.name)
        cls.addClassCleanup(cls.nav.close)
        cls.nav.require_running()

    def test_clear_ground_keeps_exact_diagonal(self):
        start = surface(-24, 0)
        for x, z in [(-16, 8), (-17.625, 1.25), (-25.375, -6.75), (-16, 0)]:
            goal = surface(x, z)
            for a, b in [(start, goal), (goal, start)]:
                with self.subTest(a=a, b=b):
                    route = self.nav.query(a, b)
                    self.assertIsNotNone(route)
                    self.assertEqual([p[::2] for p in route], [a[::2], b[::2]])

    def test_bridge_requires_a_route_between_levels(self):
        floor = surface(0, 0)
        deck = surface(0, 0, 8.0)
        for a, b in [(floor, deck), (deck, floor)]:
            with self.subTest(start_layer=a[1]):
                route = self.nav.query(a, b)
                self.assertIsNotNone(route)
                self.assertGreater(len(route), 2)
                self.assertLess(abs(route[0][1] - a[1]), 1.2)
                self.assertLess(abs(route[-1][1] - b[1]), 1.2)
                self.assertGreaterEqual(max(abs(p[2]) for p in route), 8)

    def test_valid_click_after_no_path(self):
        start, goal = surface(-24, 0), surface(-18, 4)
        self.assertIsNone(self.nav.query((-100, 0, 0), goal))
        route = self.nav.query(start, goal)
        self.assertIsNotNone(route)
        self.assertEqual([p[::2] for p in route], [start[::2], goal[::2]])


if __name__ == '__main__':
    unittest.main()
