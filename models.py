"""Data models for FairShare Planner.

A Member has skills (plain tags like "research" or "coding") and weekly
available hours. A Task has estimated hours, a deadline (in project days),
required skills (plain tags), dependencies (names of tasks that must be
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
    # Kept for callers and project files that only support a single skill.
    required_skill: str = "general"
    dependencies: List[str] = field(default_factory=list)
    status: str = "pending"
    # Rafiq: how many hours of this task are already done. Before, an
    # in_progress task was planned as if nothing was done yet. The default is 0,
    # so old JSON files still load.
    hours_done: float = 0.0
    required_skills: List[str] = field(default_factory=list)

    def __post_init__(self):
        self.required_skills = _clean_skills(
            self.required_skills or self.required_skill)
        self.required_skill = (
            self.required_skills[0] if self.required_skills else "")

    @property
    def remaining_hours(self) -> float:
        """Hours still to do (estimate minus progress, never negative)."""
        return max(0.0, self.estimated_hours - self.hours_done)

    def to_dict(self) -> dict:
        data = {"name": self.name,
                "estimated_hours": self.estimated_hours,
                "deadline_day": self.deadline_day,
                "required_skill": self.required_skill,
                "required_skills": list(self.required_skills),
                "dependencies": list(self.dependencies),
                "status": self.status}
        if self.hours_done:                 # only written when there is progress
            data["hours_done"] = self.hours_done
        return data

    @staticmethod
    def from_dict(d: dict) -> "Task":
        # Accept the old levelled format too: a task that stored
        # "required_skill_category" (+ a level) keeps just the skill name.
        skills = d.get("required_skills")
        if skills is None:
            skill = d.get("required_skill") or d.get(
                "required_skill_category", "general")
            skills = [str(skill).split(":")[0].strip() or "general"]
        else:
            skills = _clean_skills(skills)
            if not skills:
                skill = d.get("required_skill") or d.get(
                    "required_skill_category", "general")
                skills = [str(skill).split(":")[0].strip() or "general"]
        return Task(name=d["name"],
                    estimated_hours=float(d.get("estimated_hours", 0.0)),
                    deadline_day=float(d.get("deadline_day", 0.0)),
                    required_skill=skills[0],
                    required_skills=skills,
                    dependencies=list(d.get("dependencies", [])),
                    status=d.get("status", "pending"),
                    hours_done=float(d.get("hours_done", 0.0)))
