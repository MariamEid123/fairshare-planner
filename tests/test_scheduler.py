import unittest

from data_manager import scenario_1, scenario_3
from models import Member, Task
from scheduler import allocate, compare, fairness, replan
from cost_function import skill_mismatch


class TestScheduler(unittest.TestCase):
    def test_greedy_assigns_each_task_once(self):
        members, tasks = scenario_1()
        run = allocate(members, tasks, 'greedy')
        assigned = [task for task, member in run['plan']]
        self.assertCountEqual(assigned, [task.name for task in tasks])
        self.assertTrue(all(member in {m.name for m in members}
                            for task, member in run['plan']))

    def test_comparison_gap_matches_cost_difference(self):
        members, tasks = scenario_1()
        result = compare(members, tasks)
        self.assertAlmostEqual(result['optimal_gap'],
                               result['greedy']['cost'] - result['astar']['cost'])

    def test_unknown_method_rejected(self):
        members, tasks = scenario_1()
        with self.assertRaises(ValueError):
            allocate(members, tasks, 'unknown')

    def test_replan_excludes_completed_tasks(self):
        members, tasks, day, name, lost = scenario_3()
        for member in members:
            if member.name == name:
                member.weekly_hours -= lost
        result = replan(members, tasks, day)
        self.assertCountEqual(result['frozen'],
                              [t.name for t in tasks if t.status == 'done'])
        self.assertCountEqual([t for t, m in result['plan']],
                              [t.name for t in tasks if t.status != 'done'])

    def test_replan_preserves_progress_and_deadline(self):
        members = [Member('A', ['coding'], 14)]
        tasks = [Task('Code', 8, 10, 'coding', status='in_progress', hours_done=4)]
        result = replan(members, tasks, 5)
        row = result['breakdown']['rows'][0]
        self.assertAlmostEqual(row['finish_day'], 7)
        self.assertAlmostEqual(row['deadline_day'], 10)
        self.assertEqual(tasks[0].hours_done, 4)
        self.assertEqual(tasks[0].deadline_day, 10)

    def test_replan_penalizes_overdue_task(self):
        members = [Member('A', ['coding'], 14)]
        tasks = [Task('Code', 4, 4, 'coding')]
        result = replan(members, tasks, 5)
        self.assertAlmostEqual(result['breakdown']['lateness_total'], 3)
        self.assertAlmostEqual(result['result'].cost, 15)

    def test_fairness_counts_remaining_hours(self):
        members = [Member('A', ['coding'], 14)]
        tasks = [Task('Code', 8, 10, 'coding', hours_done=4)]
        result = fairness(members, [('Code', 'A')], tasks)
        self.assertEqual(result['hours']['A'], 4)

    def test_multiple_skills_are_case_insensitive(self):
        task = Task('Code', 4, 10, required_skills=['Coding', 'Testing'])
        self.assertEqual(skill_mismatch(Member('A', ['coding', 'testing'], 14), task), 0)
        self.assertEqual(skill_mismatch(Member('B', ['coding'], 14), task), 1)


if __name__ == '__main__':
    unittest.main()
