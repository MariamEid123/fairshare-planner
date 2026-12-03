"""JSON save/load and the three built-in sample scenarios."""

import json
import os
from typing import List, Tuple

from models import Member, Task

SCENARIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "sample_data")


def save_project(path: str, members: List[Member], tasks: List[Task]) -> None:
    data = {"members": [m.to_dict() for m in members],
            "tasks": [t.to_dict() for t in tasks]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_project(path: str) -> Tuple[List[Member], List[Task]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    members = [Member.from_dict(d) for d in data.get("members", [])]
    tasks = [Task.from_dict(d) for d in data.get("tasks", [])]
    return members, tasks


def scenario_1() -> Tuple[List[Member], List[Task]]:
    """Scenario 1: 3 members, 6 tasks, 36 hours of work, 14 h capacity each."""
    members = [
        Member("Mariam", {"research": 5, "writing": 4, "coding": 5}, 14),
        Member("Sama", {"research": 5, "writing": 2, "coding": 2}, 14),
        Member("Shahd", {"research": 2, "writing": 4, "coding": 3}, 14),
    ]
    tasks = [
        Task("Collect Data", 8, 7, "research", 4),
        Task("Analyse Data", 5, 11, "research", 4,
             dependencies=["Collect Data"]),
        Task("Write Report", 4, 15, "writing", 5,
             dependencies=["Analyse Data"]),
        Task("Build Prototype", 6, 6, "coding", 4),
        Task("Test Prototype", 5, 9, "coding", 4,
             dependencies=["Build Prototype"]),
        Task("Prepare Slides", 8, 18, "writing", 3,
             dependencies=["Write Report"]),
    ]
    return members, tasks


def scenario_2() -> Tuple[List[Member], List[Task]]:
    """Scenario 2: dependency chain Design Survey -> Collect Data -> Write Report."""
    members = [
        Member("Mariam", {"design": 4, "research": 3, "writing": 3}, 12),
        Member("Sama", {"design": 2, "research": 5, "writing": 4}, 12),
        Member("Shahd", {"design": 3, "research": 2, "writing": 5}, 12),
    ]
    tasks = [
        Task("Design Survey", 5, 4, "design", 3),
        Task("Collect Data", 9, 9, "research", 4,
             dependencies=["Design Survey"]),
        Task("Write Report", 7, 14, "writing", 4,
             dependencies=["Collect Data"]),
    ]
    return members, tasks


def scenario_3() -> Tuple[List[Member], List[Task], float, str, float]:
    """Scenario 3: day-5 re-planning after Sama loses 6 weekly hours.

    Returns (members, tasks, current_day, member_losing_hours, hours_lost).
    Two short tasks are already done and frozen; Sama's capacity drops from
    14 to 8 and the remaining work is re-planned from day 5.
    """
    members, tasks = scenario_1()
    by_name = {t.name: t for t in tasks}
    by_name["Collect Data"].status = "done"
    by_name["Build Prototype"].status = "done"
    return members, tasks, 5.0, "Sama", 6.0


def write_sample_files(directory: str = SCENARIO_DIR) -> None:
    """Write the three scenarios as loadable JSON files."""
    os.makedirs(directory, exist_ok=True)
    m1, t1 = scenario_1()
    save_project(os.path.join(directory, "scenario1_team_of_3.json"), m1, t1)
    m2, t2 = scenario_2()
    save_project(os.path.join(directory, "scenario2_dependency_chain.json"), m2, t2)
    m3, t3, day, who, lost = scenario_3()
    save_project(os.path.join(directory, "scenario3_replan_day5.json"), m3, t3)
