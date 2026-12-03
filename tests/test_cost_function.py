import unittest

from cost_function import (W_MISMATCH, g_cost, h_cost, schedule,
                           skill_mismatch)
from data_manager import scenario_1
from models import Member, Task


class TestCostFunction(unittest.TestCase):
    def setUp(self):
        self.members, self.tasks = scenario_1()
        self.mbn = {m.name: m for m in self.members}
        self.tbn = {t.name: t for t in self.tasks}

    def test_skill_mismatch(self):
        m = Member("A", {"research": 3}, 10)
        t = Task("T", 4, 5, "research", 5)
        self.assertEqual(skill_mismatch(m, t), 2)
        m2 = Member("B", {"research": 5}, 10)
        self.assertEqual(skill_mismatch(m2, t), 0)

    def test_schedule_respects_dependencies(self):
        assignment = (("Collect Data", "Mariam"),
                      ("Analyse Data", "Mariam"))
        finishes = schedule(assignment, self.tbn, self.mbn)
        self.assertLessEqual(finishes["Collect Data"],
                             finishes["Analyse Data"])
        # Analyse Data cannot start before Collect Data finishes.
        self.assertGreaterEqual(finishes["Analyse Data"],
                                finishes["Collect Data"])

    def test_g_is_sum_of_terms(self):
        # Perfect-skill assignment, generous deadlines -> zero cost.
        members = [Member("A", {"research": 5}, 40)]
        tasks = [Task("T", 4, 30, "research", 5)]
        cost = g_cost((("T", "A"),), {"T": tasks[0]}, {"A": members[0]})
        self.assertEqual(cost, 0.0)

    def test_overload_is_quadratic(self):
        members = [Member("A", {"research": 5}, 4)]
        tasks = [Task("T", 8, 30, "research", 5)]
        cost = g_cost((("T", "A"),), {"T": tasks[0]}, {"A": members[0]})
        self.assertEqual(cost, 2.0 * (8 - 4) ** 2)

    def test_h_is_admissible_on_full_run(self):
        # For every state on an optimal path, g + h must never exceed the
        # optimal solution cost (checked here on the empty state: h(start)
        # must be <= optimal g, since g(start) = 0).
        from astar import astar
        result = astar(self.members, self.tasks)
        h_start = h_cost(self.tasks, self.members)
        self.assertLessEqual(h_start, result.cost + 1e-9)
        # h only counts mismatch, so it equals W_MISMATCH * summed minimums.
        expected = 0.0
        for t in self.tasks:
            expected += min(skill_mismatch(m, t) for m in self.members)
        self.assertAlmostEqual(h_start, W_MISMATCH * expected)


if __name__ == "__main__":
    unittest.main()
