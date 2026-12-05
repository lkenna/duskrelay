import unittest
from random import Random

from tactics.field import neighbors, paths, visible
from tactics.landscape import BUILDERS, Canvas, Survey, create_field
from tactics.signals import (
    Conditions,
    cast_modifiers,
    draw_conditions,
    recovery,
    step_cost,
)


class RouteTests(unittest.TestCase):
    def test_neighbors_clipped_to_bounds(self):
        self.assertEqual(set(neighbors(["..", ".."], (0, 0))), {(0, 1), (1, 0)})

    def test_wall_is_not_neighbor(self):
        self.assertEqual(list(neighbors([".#", ".."], (0, 0))), [(0, 1)])

    def test_zero_budget(self):
        self.assertEqual(paths(["..."], (1, 0), set(), 0), {(1, 0): 0})

    def test_cannot_pass_through_units(self):
        result = paths(["...."], (0, 0), {(1, 0)}, 20)
        self.assertNotIn((2, 0), result)

    def test_can_detour_around_units(self):
        result = paths(["....", "...."], (0, 0), {(1, 0)}, 4)
        self.assertEqual(result[(2, 0)], 4)
        self.assertNotIn((3, 0), result)

    def test_returns_least_cost(self):
        result = paths([".:::.", "....."], (0, 0), set(), 7)
        self.assertEqual(result[(4, 0)], 6)

    def test_soft_ground_cost(self):
        env = Conditions("still", "soft", "bright")
        self.assertNotIn((1, 0), paths([".:"], (0, 0), set(), 2, env))
        self.assertEqual(paths([".:"], (0, 0), set(), 3, env)[1, 0], 3)

    def test_visible_along_axis(self):
        self.assertTrue(visible(["...."], (0, 0), (3, 0)))
        self.assertFalse(visible([".#.."], (0, 0), (3, 0)))

    def test_closed_diagonal_corner(self):
        self.assertFalse(visible([".#", "#."], (0, 0), (1, 1)))
        self.assertTrue(visible(["..", "#."], (0, 0), (1, 1)))

    def test_sight_is_reciprocal(self):
        rows = create_field(12, 11, 7, 65, "foundry")
        points = [
            (x, y) for y, row in enumerate(rows) for x, t in enumerate(row) if t != "#"
        ]
        for p in points:
            for q in points:
                self.assertEqual(visible(rows, p, q), visible(rows, q, p))


class LandscapeTests(unittest.TestCase):
    def test_all_fields_have_accessible_objective_and_gates(self):
        for seed in range(10):
            for pattern in BUILDERS:
                with self.subTest(seed=seed, pattern=pattern):
                    rows = create_field(seed, 9, 7, 80, pattern)
                    survey = Survey.measure(rows)
                    self.assertEqual(survey.crossing_cost, 8)
                    self.assertEqual(survey.signal_cost, 4)
                    self.assertEqual(rows[3], "." * 9)

    def test_horizontal_fairness(self):
        for pattern in BUILDERS:
            rows = create_field(30, 15, 11, 55, pattern)
            self.assertTrue(all(row == row[::-1] for row in rows))
            self.assertTrue(all(row[:2] == row[-2:] == ".." for row in rows))

    def test_density_zero(self):
        for pattern in BUILDERS:
            rows = create_field(9, 15, 11, 0, pattern)
            self.assertEqual(set("".join(rows)), {"."})

    def test_generation_reproducible(self):
        for pattern in BUILDERS:
            self.assertEqual(
                create_field(4, 11, 9, 40, pattern), create_field(4, 11, 9, 40, pattern)
            )

    def test_survey_on_separated_pockets(self):
        rows = ["..#..", "..#..", "..#.."]
        result = Survey.measure(rows)
        self.assertEqual(result.connected_cells, 6)
        self.assertEqual(result.passable_cells, 12)
        self.assertEqual(result.crossing_cost, -1)
        self.assertEqual(result.sight_lines, 0)

    def test_invalid_tile_rejected(self):
        with self.assertRaises(ValueError):
            Canvas(9, 7).paint(2, 0, "!")

    def test_drawing_tools_respect_protected_cells(self):
        c = Canvas(9, 7)
        c.rectangle(-3, -3, 20, 20, "#")
        c.cross(3, 2, 4, "+")
        c.walk(Random(3), (2, 1), 40, ":")
        rows = c.finish()
        self.assertEqual(rows[3], "." * 9)
        self.assertTrue(
            all(row.startswith("..") and row.endswith("..") for row in rows)
        )


class ConditionsTests(unittest.TestCase):
    def test_neutral_has_no_penalties(self):
        env = draw_conditions(88, "neutral")
        self.assertEqual(cast_modifiers(env, "arc", 4, 6), {})
        self.assertEqual(step_cost(env, ":"), 0)
        self.assertEqual(recovery(env, "+"), 8)

    def test_mist_applies_only_at_distance(self):
        env = Conditions("mist", "firm", "bright")
        self.assertEqual(cast_modifiers(env, "thread", 1, 0), {})
        self.assertEqual(sum(cast_modifiers(env, "thread", 4, 0).values()), -9)

    def test_static_benefits_arc(self):
        env = Conditions("static", "firm", "bright")
        self.assertEqual(sum(cast_modifiers(env, "arc", 2, 0).values()), 6)
        self.assertEqual(cast_modifiers(env, "pulse", 2, 0), {})
        self.assertEqual(recovery(env, "."), 9)

    def test_light_and_cover_interact(self):
        glare = Conditions("still", "firm", "glare")
        dusk = Conditions("still", "firm", "dusk")
        self.assertEqual(sum(cast_modifiers(glare, "thread", 1, 0).values()), -4)
        self.assertEqual(cast_modifiers(glare, "thread", 1, 14), {})
        self.assertEqual(sum(cast_modifiers(dusk, "thread", 1, 14).values()), -4)

    def test_slick_slows_only_screens(self):
        env = Conditions("still", "slick", "bright")
        self.assertEqual(step_cost(env, "+"), 1)
        self.assertEqual(step_cost(env, ":"), 0)
