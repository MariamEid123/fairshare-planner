import unittest

from models import Member, Task
from validator import (ValidationError, validate_member, validate_project,
                       validate_task)


class TestValidator(unittest.TestCase):
    def test_member_hours_must_be_positive(self):
        with self.assertRaises(ValidationError):
            validate_member(Member("A", ["x"], 0))

    def test_empty_skill_name_rejected(self):
        # Member skills are cleaned in the model, so only tasks can carry
        # a blank required skill into validation.
        with self.assertRaises(ValidationError):
            validate_task(Task("T", 4, 5, "  "))

    def test_duplicate_member_rejected(self):
        with self.assertRaises(ValidationError):
            validate_member(Member("A", ["x"], 10), ["A"])

    def test_unknown_dependency_rejected(self):
        members = [Member("A", ["x"], 10)]
        tasks = [Task("T", 4, 5, "x", ["ghost"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_dependency_cycle_rejected(self):
        members = [Member("A", ["x"], 10)]
        tasks = [Task("T1", 4, 5, "x", ["T2"]),
                 Task("T2", 4, 5, "x", ["T1"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_self_dependency_rejected(self):
        members = [Member("A", ["x"], 10)]
        tasks = [Task("T", 4, 5, "x", ["T"])]
        with self.assertRaises(ValidationError):
            validate_project(members, tasks)

    def test_valid_project_passes(self):
        members = [Member("A", ["x"], 10)]
        tasks = [Task("T1", 4, 5, "x"),
                 Task("T2", 4, 6, "x", ["T1"])]
        validate_project(members, tasks)  # should not raise


if __name__ == "__main__":
    unittest.main()
