"""Data models for FairShare Planner.

A Member has skills (plain tags like "research" or "coding") and weekly
available hours. A Task has estimated hours, a deadline (in project days),
a required skill (a plain tag), dependencies (names of tasks that must be
scheduled before it), and a status.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List

DAYS_PER_WEEK = 7.0

TASK_STATUSES = ("pending", "in_progress", "done")

# Skill names suggested in the GUI dropdowns (free-text skills are still
# accepted by the validator and in JSON files).
SKILL_CATEGORIES = ("coding", "research", "writing", "design",
                    "presentation", "testing")

# Project day 0 maps to this calendar date, so deadlines can be shown as
# day/month (e.g. day 6 -> "7/12").
PROJECT_START = date(2026, 12, 1)


def format_day(day: float) -> str:
    """Calendar date of a project day as 'day/month', e.g. 6 -> '7/12'."""
    d = PROJECT_START + timedelta(days=float(day))
    return f"{d.day}/{d.month}"


def format_day_full(day: float) -> str:
    """'7/12 (day 6)' - date first, project day for reference."""
    return f"{format_day(day)} (day {day:g})"


def _clean_skills(raw) -> List[str]:
    """Normalise skills from any older format into a list of plain names.

    Accepts a list of names, a dict {name: level} (old levelled format -
    the level is dropped), or a comma-separated string whose items may
    carry a legacy ":level" suffix ("research:4" -> "research").
    """
    if raw is None:
        return []
    if isinstance(raw, dict):
        items = list(raw.keys())
    elif isinstance(raw, str):
        items = raw.split(",")
    else:
        items = list(raw)
    skills = []
    for item in items:
        name = str(item).split(":")[0].strip()
        if name and name not in skills:
            skills.append(name)
    return skills


@dataclass
class Member:
    name: str
    skills: List[str] = field(default_factory=list)
    weekly_hours: float = 0.0

    def __post_init__(self):
        self.skills = _clean_skills(self.skills)
        self.weekly_hours = float(self.weekly_hours)

    @property
    def daily_hours(self) -> float:
        """Average productive hours per project day."""
        return self.weekly_hours / DAYS_PER_WEEK

    # Changed: Case insensitive
    def has_skill(self, skill: str) -> bool:
        target = skill.strip().casefold()
        for member_skill in self.skills:
            if member_skill.casefold() == target:
                return True
        return False

    def to_dict(self) -> dict:
        return {"name": self.name, "skills": list(self.skills),
                "weekly_hours": self.weekly_hours}

    @staticmethod
    def from_dict(d: dict) -> "Member":
        return Member(name=d["name"],
                      skills=_clean_skills(d.get("skills", [])),
                      weekly_hours=float(d.get("weekly_hours", 0.0)))


@dataclass
class Task:
    name: str
    estimated_hours: float
    deadline_day: float
    required_skill: str = "general"
    dependencies: List[str] = field(default_factory=list)
    status: str = "pending"

    def to_dict(self) -> dict:
        return {"name": self.name,
                "estimated_hours": self.estimated_hours,
                "deadline_day": self.deadline_day,
                "required_skill": self.required_skill,
                "dependencies": list(self.dependencies),
                "status": self.status}

    @staticmethod
    def from_dict(d: dict) -> "Task":
        # Accept the old levelled format too: a task that stored
        # "required_skill_category" (+ a level) keeps just the skill name.
        skill = d.get("required_skill") or d.get("required_skill_category",
                                                 "general")
        skill = str(skill).split(":")[0].strip() or "general"
        return Task(name=d["name"],
                    estimated_hours=float(d.get("estimated_hours", 0.0)),
                    deadline_day=float(d.get("deadline_day", 0.0)),
                    required_skill=skill,
                    dependencies=list(d.get("dependencies", [])),
                    status=d.get("status", "pending"))
