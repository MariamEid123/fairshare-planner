import unittest

from astar import astar
from cost_function import schedule
from data_manager import scenario_1, scenario_2
from greedy import greedy
from scheduler import compare, fairness


class TestAStar(unittest.TestCase):
    def setUp(self):
        self.members, self.tasks = scenario_1()

    def test_assigns_every_open_task_exactly_once(self):
        result = astar(self.members, self.tasks)
        assigned = [t for t, _ in result.plan]
        self.assertEqual(len(assigned), len(set(assigned)))
        self.assertEqual(set(assigned), {t.name for t in self.tasks})

    def test_dependencies_finish_before_dependents_start(self):
        result = astar(self.members, self.tasks)
        tbn = {t.name: t for t in self.tasks}
        mbn = {m.name: m for m in self.members}
        finishes = schedule(result.plan, tbn, mbn)
        assigned_members = dict(result.plan)
        for task in self.tasks:
            member = mbn[assigned_members[task.name]]
            duration = task.estimated_hours / member.daily_hours
            start = finishes[task.name] - duration
            for dependency in task.dependencies:
                self.assertLessEqual(finishes[dependency], start + 1e-9)

    def test_optimal_for_scenario_2_chain(self):
        members, tasks = scenario_2()
        result = astar(members, tasks)
        # Each task has a member with zero mismatch and the chain fits all
        # deadlines, so the optimal cost is 0.
        self.assertAlmostEqual(result.cost, 0.0)

    def test_astar_cost_not_higher_in_scenario_1(self):
        comp = compare(self.members, self.tasks)
        self.assertLessEqual(comp["astar"]["cost"],
                             comp["greedy"]["cost"] + 1e-9)

    def test_greedy_returns_complete_plan(self):
        result = greedy(self.members, self.tasks)
        self.assertEqual(len(result.plan), len(self.tasks))

    def test_fairness_reports_all_members(self):
        result = astar(self.members, self.tasks)
        fair = fairness(self.members, result.plan, self.tasks)
        self.assertEqual(set(fair["hours"]), {m.name for m in self.members})
        total = sum(fair["hours"].values())
        self.assertAlmostEqual(total,
                               sum(t.estimated_hours for t in self.tasks))


if __name__ == "__main__":
    unittest.main()
