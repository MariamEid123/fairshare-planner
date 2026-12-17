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
    """Scenario 1: 3 members, 6 tasks, 36 hours of work, 14 h capacity each.

    Tasks are the typical pieces of a student AI course project.
    """
    members = [
        Member("Mariam", ["Research", "Programming"], 14),
        Member("Sama", ["Research", "Writing"], 14),
        Member("Shahd", ["Writing", "Programming"], 14),
    ]
    tasks = [
        Task("Research Related Work", 8, 7, "Research"),
        Task("Analyse the Results", 5, 11, "Research",
             dependencies=["Research Related Work"]),
        Task("Write the Report", 4, 15, "Writing",
             dependencies=["Analyse the Results"]),
        Task("Implement the Algorithm", 6, 6, "Programming"),
        Task("Test the Program", 5, 9, "Programming",
             dependencies=["Implement the Algorithm"]),
        Task("Prepare the Demo Slides", 8, 18, "Writing",
             dependencies=["Write the Report"]),
    ]
    return members, tasks


def scenario_2() -> Tuple[List[Member], List[Task]]:
    """Scenario 2: dependency chain
    Design the Solution -> Build the Prototype -> Write the Report."""
    members = [
        Member("Mariam", ["Design", "Writing"], 12),
        Member("Sama", ["Research", "Writing"], 12),
        Member("Shahd", ["Design", "Research"], 12),
    ]
    tasks = [
        Task("Design the Solution", 5, 4, "Design"),
        Task("Build the Prototype", 9, 9, "Research",
             dependencies=["Design the Solution"]),
        Task("Write the Report", 7, 14, "Writing",
             dependencies=["Build the Prototype"]),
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
    by_name["Research Related Work"].status = "done"
    by_name["Implement the Algorithm"].status = "done"
    return members, tasks, 5.0, "Sama", 6.0


def write_sample_files(directory: str = SCENARIO_DIR) -> None:
    """Write the three scenarios as loadable JSON files."""
    os.makedirs(directory, exist_ok=True)
    m1, t1 = scenario_1()
    save_project(os.path.join(directory, "scenario1_team_of_3.json"), m1, t1)
    m2, t2 = scenario_2()
    save_project(os.path.join(directory, "scenario2_dependency_chain.json"), m2, t2)
    m3, t3, day, who, lost = scenario_3()
    # Rafiq: the scenario says this member lost hours, but the file still had
    # the full 14, so apply it before saving.
    for m in m3:
        if m.name == who:
            m.weekly_hours -= lost
    save_project(os.path.join(directory, "scenario3_replan_day5.json"), m3, t3)
