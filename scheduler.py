"""Scheduling orchestration: allocation, comparison, fairness, re-planning."""

import statistics
from typing import Dict, List, Tuple

from astar import astar, SearchResult
from cost_function import cost_breakdown
from greedy import greedy
from models import Member, Task


def _index(members: List[Member], tasks: List[Task]):
    return ({m.name: m for m in members}, {t.name: t for t in tasks})


def allocate(members: List[Member], tasks: List[Task],
             method: str = "astar") -> dict:
    """Run one algorithm and return the plan plus its cost breakdown."""
    if method == "astar":
        result = astar(members, tasks)
    elif method == "greedy":
        result = greedy(members, tasks)
    else:
        raise ValueError(f"unknown method: {method}")
    members_by_name, tasks_by_name = _index(members, tasks)
    breakdown = cost_breakdown(result.plan, tasks_by_name, members_by_name)
    return {"method": method, "result": result, "breakdown": breakdown,
            "plan": list(result.plan)}


def compare(members: List[Member], tasks: List[Task]) -> dict:
    """Run both algorithms on the same input and compare them."""
    a = allocate(members, tasks, "astar")
    g = allocate(members, tasks, "greedy")
    return {
        "astar": {"cost": a["result"].cost, "expanded": a["result"].expanded,
                  "generated": a["result"].generated,
                  "elapsed": a["result"].elapsed, "plan": a["plan"]},
        "greedy": {"cost": g["result"].cost, "expanded": g["result"].expanded,
                   "generated": g["result"].generated,
                   "elapsed": g["result"].elapsed, "plan": g["plan"]},
        "optimal_gap": g["result"].cost - a["result"].cost,
    }


def fairness(members: List[Member], plan: List[Tuple[str, str]],
             tasks: List[Task]) -> dict:
    """Workload distribution statistics for a plan."""
    tasks_by_name = {t.name: t for t in tasks}
    hours = {m.name: 0.0 for m in members}
    for task_name, member_name in plan:
        hours[member_name] += tasks_by_name[task_name].estimated_hours

    loads = list(hours.values())
    mean = statistics.fmean(loads) if loads else 0.0
    stdev = statistics.pstdev(loads) if len(loads) > 1 else 0.0
    utilization = {}
    for m in members:
        cap = m.weekly_hours
        utilization[m.name] = (hours[m.name] / cap * 100.0) if cap > 0 else 0.0

    return {"hours": {k: round(v, 2) for k, v in hours.items()},
            "mean": round(mean, 2),
            "stdev": round(stdev, 2),
            "utilization_pct": {k: round(v, 1) for k, v in utilization.items()}}


def replan(members: List[Member], tasks: List[Task],
           current_day: float) -> dict:
    """Re-plan the unfinished work as of `current_day`.

    Completed tasks are frozen: they keep their original member and their
    hours are subtracted from that member's remaining capacity. Deadlines of
    the remaining tasks are shifted so day 0 of the new search is
    `current_day` of the project. Member availability edits (for example a
    member losing hours mid-project) are applied to `members` before
    calling this.
    """
    done = [t for t in tasks if t.status == "done"]
    open_tasks = [t for t in tasks if t.status != "done"]

    remaining_members: List[Member] = [
        Member(name=m.name, skills=dict(m.skills), weekly_hours=m.weekly_hours)
        for m in members
    ]

    # Shift deadlines into the new frame and drop dependencies on done tasks
    # (they are already satisfied).
    done_names = {t.name for t in done}
    shifted: List[Task] = []
    for t in open_tasks:
        shifted.append(Task(
            name=t.name,
            estimated_hours=t.estimated_hours,
            deadline_day=max(0.0, t.deadline_day - current_day),
            required_skill_category=t.required_skill_category,
            required_skill_level=t.required_skill_level,
            dependencies=[d for d in t.dependencies if d not in done_names],
            status=t.status))

    result = astar(remaining_members, shifted)
    members_by_name = {m.name: m for m in remaining_members}
    tasks_by_name = {t.name: t for t in shifted}
    breakdown = cost_breakdown(result.plan, tasks_by_name, members_by_name)
    # Shift finish days and deadlines back into project time for display.
    for row in breakdown["rows"]:
        row["finish_day"] = round(row["finish_day"] + current_day, 2)
        row["deadline_day"] = round(row["deadline_day"] + current_day, 2)
    return {"frozen": [t.name for t in done],
            "plan": list(result.plan),
            "breakdown": breakdown,
            "result": result}
