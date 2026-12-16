import unittest

from models import Member, Task


class TestModels(unittest.TestCase):
    def test_daily_hours(self):
        m = Member("A", ["research"], 14)
        self.assertAlmostEqual(m.daily_hours, 2.0)

    def test_has_skill(self):
        m = Member("A", ["research"], 10)
        self.assertTrue(m.has_skill("research"))
        self.assertFalse(m.has_skill("coding"))

    def test_roundtrip(self):
        m = Member("A", ["research", "coding"], 14)
        self.assertEqual(Member.from_dict(m.to_dict()), m)
        t = Task("T", 5, 7, "research", ["X"], "in_progress")
        self.assertEqual(Task.from_dict(t.to_dict()), t)

    def test_old_levelled_formats_migrate_to_plain_tags(self):
        # Members saved with skill levels keep just the skill names.
        m = Member.from_dict({"name": "A",
                              "skills": {"research": 4, "coding": 5},
                              "weekly_hours": 10})
        self.assertEqual(m.skills, ["research", "coding"])
        m2 = Member.from_dict({"name": "B",
                               "skills": "research:4, writing:3",
                               "weekly_hours": 10})
        self.assertEqual(m2.skills, ["research", "writing"])
        # Tasks saved with category + level keep just the skill name.
        t = Task.from_dict({"name": "T", "estimated_hours": 4,
                            "deadline_day": 5,
                            "required_skill_category": "research",
                            "required_skill_level": 4})
        self.assertEqual(t.required_skill, "research")


if __name__ == "__main__":
    unittest.main()
