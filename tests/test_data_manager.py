import os
import tempfile
import unittest

from data_manager import (load_project, save_project, scenario_1,
                          scenario_2, scenario_3, write_sample_files)
from scheduler import allocate, compare, replan
from validator import validate_project


class TestDataManager(unittest.TestCase):
    def test_save_load_roundtrip(self):
        members, tasks = scenario_1()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.json")
            save_project(path, members, tasks)
            m2, t2 = load_project(path)
        self.assertEqual(members, m2)
        self.assertEqual(tasks, t2)

    def test_sample_files_are_written_and_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_sample_files(tmp)
            files = sorted(os.listdir(tmp))
            self.assertEqual(len(files), 3)
            for f in files:
                members, tasks = load_project(os.path.join(tmp, f))
                validate_project(members, tasks)

    def test_scenario_1_shape(self):
        members, tasks = scenario_1()
        self.assertEqual(len(members), 3)
        self.assertEqual(len(tasks), 6)
        self.assertAlmostEqual(sum(t.estimated_hours for t in tasks), 36)
        for m in members:
            self.assertEqual(m.weekly_hours, 14)

    def test_scenario_2_chain(self):
        _, tasks = scenario_2()
        by_name = {t.name: t for t in tasks}
        self.assertEqual(by_name["Build the Prototype"].dependencies,
                         ["Design the Solution"])
        self.assertEqual(by_name["Write the Report"].dependencies,
                         ["Build the Prototype"])


class TestReplan(unittest.TestCase):
    def test_done_tasks_are_frozen_out_of_the_plan(self):
        members, tasks, day, who, lost = scenario_3()
        for m in members:
            if m.name == who:
                m.weekly_hours -= lost
        out = replan(members, tasks, day)
        self.assertEqual(set(out["frozen"]),
                         {"Research Related Work", "Implement the Algorithm"})
        planned = {t for t, _ in out["plan"]}
        self.assertNotIn("Research Related Work", planned)
        self.assertNotIn("Implement the Algorithm", planned)
        # Every remaining open task is planned.
        open_names = {t.name for t in tasks if t.status != "done"}
        self.assertEqual(planned, open_names)

    def test_dependencies_on_done_tasks_are_satisfied(self):
        members, tasks, day, who, lost = scenario_3()
        for m in members:
            if m.name == who:
                m.weekly_hours -= lost
        out = replan(members, tasks, day)  # must not raise


class TestAllocateWithDoneTasks(unittest.TestCase):
    """Regression: plain allocate/compare on a project that already has
    done tasks must not report 'no valid assignment' (done tasks satisfy
    dependencies; only open tasks are planned)."""

    def test_astar_ignores_done_tasks_but_respects_their_dependencies(self):
        members, tasks, day, who, lost = scenario_3()
        out = allocate(members, tasks, "astar")  # must not raise
        planned = {t for t, _ in out["plan"]}
        open_names = {t.name for t in tasks if t.status != "done"}
        self.assertEqual(planned, open_names)

    def test_greedy_and_compare_also_work_with_done_tasks(self):
        members, tasks, day, who, lost = scenario_3()
        g = allocate(members, tasks, "greedy")  # must not raise
        self.assertTrue(g["plan"])
        comp = compare(members, tasks)  # must not raise
        self.assertGreaterEqual(comp["astar"]["cost"], 0)


if __name__ == "__main__":
    unittest.main()
