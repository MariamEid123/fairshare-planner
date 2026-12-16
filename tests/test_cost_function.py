import unittest

from cost_function import (W_MISMATCH, g_cost, h_cost, schedule,
                           skill_mismatch)
from models import Member, Task


class TestCostFunction(unittest.TestCase):
    def test_skill_mismatch_is_binary(self):
        t = Task("T", 4, 5, "research")
        self.assertEqual(skill_mismatch(Member("A", ["coding"], 10), t), 1)
        self.assertEqual(skill_mismatch(Member("B", ["research"], 10), t), 0)

    def test_schedule_respects_dependencies(self):
        # Different members isolate the dependency from same-member scheduling.
        members = {name: Member(name, ["research"], 14) for name in ("A", "B")}
        tasks = {"First": Task("First", 4, 10, "research"),
                 "Second": Task("Second", 2, 10, "research", ["First"])}
        finishes = schedule((("First", "A"), ("Second", "B")), tasks, members)
        self.assertAlmostEqual(finishes["First"], 2.0)
        self.assertAlmostEqual(finishes["Second"], 3.0)

    def test_perfect_assignment_has_zero_cost(self):
        # Perfect-skill assignment, generous deadlines -> zero cost.
        members = [Member("A", ["research"], 40)]
        tasks = [Task("T", 4, 30, "research")]
        cost = g_cost((("T", "A"),), {"T": tasks[0]}, {"A": members[0]})
        self.assertEqual(cost, 0.0)

    def test_overload_is_quadratic(self):
        members = [Member("A", ["research"], 4)]
        tasks = [Task("T", 8, 30, "research")]
        cost = g_cost((("T", "A"),), {"T": tasks[0]}, {"A": members[0]})
        self.assertEqual(cost, 2.0 * (8 - 4) ** 2)

    def test_heuristic_at_start(self):
        members = [Member("A", ["research"], 14)]
        tasks = [Task("Research", 4, 10, "research"),
                 Task("Code", 4, 10, "coding")]
        # Only Code has no matching member, so the estimate is one penalty.
        self.assertEqual(h_cost(tasks, members), W_MISMATCH)
        self.assertEqual(h_cost([], members), 0)
        # The estimate cannot exceed the cost of this forced complete plan.
        task_map = {task.name: task for task in tasks}
        member_map = {"A": members[0]}
        plan = (("Research", "A"), ("Code", "A"))
        self.assertLessEqual(h_cost(tasks, members),
                             g_cost(plan, task_map, member_map))


if __name__ == "__main__":
    unittest.main()
