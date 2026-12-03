"""Data models for FairShare Planner.

A Member has skills (category -> level 1..5) and weekly available hours.
A Task has estimated hours, a deadline (in project days), a required skill
(category + minimum level), dependencies (names of tasks that must be
scheduled before it), and a status.
"""

from dataclasses import dataclass, field
from typing import Dict, List

DAYS_PER_WEEK = 7.0

TASK_STATUSES = ("pending", "in_progress", "done")
SKILL_MIN, SKILL_MAX = 1, 5


@dataclass
class Member:
    name: str
    skills: Dict[str, int] = field(default_factory=dict)
    weekly_hours: float = 0.0

    @property
    def daily_hours(self) -> float:
        """Average productive hours per project day."""
        return self.weekly_hours / DAYS_PER_WEEK

    def skill_in(self, category: str) -> int:
        return int(self.skills.get(category, 0))

    def to_dict(self) -> dict:
        return {"name": self.name, "skills": dict(self.skills),
                "weekly_hours": self.weekly_hours}

    @staticmethod
    def from_dict(d: dict) -> "Member":
        return Member(name=d["name"],
                      skills={k: int(v) for k, v in d.get("skills", {}).items()},
                      weekly_hours=float(d.get("weekly_hours", 0.0)))


@dataclass
class Task:
    name: str
    estimated_hours: float
    deadline_day: float
    required_skill_category: str
    required_skill_level: int
    dependencies: List[str] = field(default_factory=list)
    status: str = "pending"

    def to_dict(self) -> dict:
        return {"name": self.name,
                "estimated_hours": self.estimated_hours,
                "deadline_day": self.deadline_day,
                "required_skill_category": self.required_skill_category,
                "required_skill_level": self.required_skill_level,
                "dependencies": list(self.dependencies),
                "status": self.status}

    @staticmethod
    def from_dict(d: dict) -> "Task":
        return Task(name=d["name"],
                    estimated_hours=float(d.get("estimated_hours", 0.0)),
                    deadline_day=float(d.get("deadline_day", 0.0)),
                    required_skill_category=d.get("required_skill_category", "general"),
                    required_skill_level=int(d.get("required_skill_level", SKILL_MIN)),
                    dependencies=list(d.get("dependencies", [])),
                    status=d.get("status", "pending"))
