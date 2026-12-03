import unittest

from models import Member, Task
from validator import (ValidationError, validate_member, validate_project,
                       validate_task)


class TestValidator(unittest.TestCase):
    def test_member_hours_must_be_positive(self):
        with self.assertRaises(ValidationError):
            validate_member(Member("A", {"x": 3}, 0))

    def test_skill_level_bounds(self):
        with self.assertRaises(ValidationError):
            validate_member(Member("A", {"x": 6}, 10))
        with self.assertRaises(ValidationError):
            validate_task(Task("T", 4, 5, "research", 0))

    def test_duplicate_member_rejected(self):
        with self.assertRaises(ValidationError):
            validate_member(Member("A", {"x": 3}, 10), ["A"])

    def test_unknown_dependency_rejected(self):
        members = [Member("A", {"x": 3}, 10)]
        tasks = [Task("T", 4, 5, "x", 3, ["ghost"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_dependency_cycle_rejected(self):
        members = [Member("A", {"x": 3}, 10)]
        tasks = [Task("T1", 4, 5, "x", 3, ["T2"]),
                 Task("T2", 4, 5, "x", 3, ["T1"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_self_dependency_rejected(self):
        members = [Member("A", {"x": 3}, 10)]
        tasks = [Task("T", 4, 5, "x", 3, ["T"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_valid_project_passes(self):
        members = [Member("A", {"x": 3}, 10)]
        tasks = [Task("T1", 4, 5, "x", 3),
                 Task("T2", 4, 6, "x", 3, ["T1"])]
        validate_project(members, tasks)  # should not raise


if __name__ == "__main__":
    unittest.main()
