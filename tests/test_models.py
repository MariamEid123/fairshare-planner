import unittest

from models import Member, Task


class TestModels(unittest.TestCase):
    def test_daily_hours(self):
        m = Member("A", {"research": 3}, 14)
        self.assertAlmostEqual(m.daily_hours, 2.0)

    def test_skill_in_defaults_to_zero(self):
        m = Member("A", {}, 10)
        self.assertEqual(m.skill_in("coding"), 0)

    def test_roundtrip(self):
        m = Member("A", {"research": 3}, 14)
        self.assertEqual(Member.from_dict(m.to_dict()), m)
        t = Task("T", 5, 7, "research", 3, ["X"], "in_progress")
        self.assertEqual(Task.from_dict(t.to_dict()), t)


if __name__ == "__main__":
    unittest.main()
