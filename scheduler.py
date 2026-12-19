"""Scheduling orchestration: allocation, comparison, fairness."""
import statistics
from typing import List, Tuple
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
            "optimal": r.optimal, "note": r.note}  

def compare(members: List[Member], tasks: List[Task]) -> dict:
    """Run both algorithms on the same input and compare them."""
    a = allocate(members, tasks, "astar")
    g = allocate(members, tasks, "greedy")
    return {
        "astar": _summary(a),
        "greedy": _summary(g),
        "optimal_gap":g["result"].cost - a["result"].cost,}

def fairness(members: List[Member], plan: List[Tuple[str, str]], tasks: List[Task]) -> dict:
    # الساعات الباقية في كل تاسك / hours left in each task
    task_hours = {}
    for task in tasks:
        task_hours[task.name] = task.remaining_hours

    # ساعات كل عضو: نبدأ من صفر ونضيف ساعات كل تاسك واخده
    # each member's hours: start at zero and add every task they took
    hours = {}
    for member in members:
        hours[member.name] = 0.0
    for pair in plan:
        task_name = pair[0]
        member_name = pair[1]
        hours[member_name] = hours[member_name] + task_hours[task_name]

   
    loads = list(hours.values())
    if len(loads) == 0:
        mean = 0.0
    else:
        mean = statistics.fmean(loads)
    if len(loads) > 1:
        stdev = statistics.pstdev(loads)
    else:
        stdev = 0.0

    utilization = {}
    for member in members:
        if member.weekly_hours > 0:
            utilization[member.name] = hours[member.name] / member.weekly_hours * 100.0
        else:
            utilization[member.name] = 0.0

    # round for display
    hours_rounded = {}
    utilization_rounded = {}
    for member in members:
        hours_rounded[member.name] = round(hours[member.name], 2)
        utilization_rounded[member.name] = round(utilization[member.name], 1)

    return {"hours": hours_rounded,
            "mean": round(mean, 2),
            "stdev": round(stdev, 2),
            "utilization_pct": utilization_rounded}
