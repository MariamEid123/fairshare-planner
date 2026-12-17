"""Scheduling orchestration: allocation, comparison, fairness, re-planning."""
import statistics
from typing import Dict, List, Tuple

from astar import astar
from cost_function import cost_breakdown
from greedy import greedy
from models import Member, Task

def allocate(members: List[Member], tasks: List[Task],method: str = "astar") -> dict:
    if method == "astar":
        result = astar(members, tasks)
    elif method == "greedy":
        result = greedy(members, tasks)
    else:
        raise ValueError(f"unknown method: {method}")
    breakdown = cost_breakdown(result.plan, {t.name: t for t in tasks}, {m.name: m for m in members})
    return {"method": method, "result": result, "breakdown": breakdown,
            "plan": list(result.plan)}

def _summary(run: dict) -> dict:
    r = run["result"]
    return {"cost": r.cost, "expanded": r.expanded, "generated": r.generated,
            "elapsed": r.elapsed, "plan": run["plan"],
            "optimal": r.optimal, "note": r.note}     # Rafiq: so the GUI can show the note

def compare(members: List[Member], tasks: List[Task]) -> dict:
    """Run both algorithms on the same input and compare them."""
    a = allocate(members, tasks, "astar")
    g = allocate(members, tasks, "greedy")
    return {
        "astar": _summary(a),
        "greedy": _summary(g),
        "optimal_gap":g["result"].cost - a["result"].cost,}

def fairness(members: List[Member], plan: List[Tuple[str, str]], tasks: List[Task]) -> dict:
    # Rafiq: count the hours still left, same as the cost function does.
    task_hours = {t.name: t.remaining_hours for t in tasks}
    hours = {m.name: 0.0 for m in members}
    for task_name, member_name in plan:
        hours[member_name] += task_hours[task_name]

    loads = list(hours.values())
    mean = statistics.fmean(loads) if loads else 0.0
    stdev = statistics.pstdev(loads) if len(loads) > 1 else 0.0
    utilization = {
        m.name: hours[m.name] / m.weekly_hours * 100.0 if m.weekly_hours > 0 else 0.0
        for m in members
    }
    return {"hours": {k: round(v, 2) for k, v in hours.items()},
            "mean": round(mean, 2),
            "stdev": round(stdev, 2),
            "utilization_pct": {k: round(v, 1) for k, v in utilization.items()}}



def replan(members: List[Member], tasks: List[Task], current_day: float) -> dict:
    done = [t for t in tasks if t.status == "done"]
    done_names = {t.name for t in done}

    open_tasks = [
        Task(name=t.name,
             estimated_hours=t.estimated_hours,
             deadline_day=t.deadline_day - current_day, # removed max
             required_skill=t.required_skill,
             required_skills=list(t.required_skills),
             dependencies=[d for d in t.dependencies if d not in done_names],
             status=t.status,
             hours_done=t.hours_done)      # Rafiq: this was being dropped
        for t in tasks if t.status != "done"
    ]
    team = [Member(name=m.name, skills=list(m.skills), weekly_hours=m.weekly_hours)
            for m in members]

    result = astar(team, open_tasks)
    breakdown = cost_breakdown(
        result.plan,
        {t.name: t for t in open_tasks},
        {m.name: m for m in team},
    )
    for row in breakdown["rows"]:
        row["finish_day"] = round(row["finish_day"] + current_day, 2)
        row["deadline_day"] = round(row["deadline_day"] + current_day, 2)
    return {"frozen": [t.name for t in done],
            "plan": list(result.plan),
            "breakdown": breakdown,
            "result": result}
