"""Cost function for FairShare Planner.

g(n) = missing-skill penalty + lateness + quadratic overload penalty, over
the tasks assigned so far in a partial assignment.

h(n) = sum, over unassigned tasks, of the minimum possible missing-skill
cost for that task across all members.

Admissibility of h(n): every unassigned task must eventually be assigned to
some member, so it will contribute at least its minimum missing-skill cost
to g. The lateness and overload terms of g are always non-negative, so
ignoring them in h can only underestimate. Therefore h(n) never
overestimates the true remaining cost and A* with this heuristic returns an
optimal plan.

Assumptions behind admissibility:
  * all weights below are non-negative;
  * the missing-skill cost is non-negative (a member who has the required
    skill costs 0, never negative);
  * lateness and overload penalties are non-negative for any assignment.

Time model: each member works through their assigned tasks in assignment
order at (weekly_hours / 7) hours per project day. A task cannot start
before its dependencies finish. Day numbers are project days (floats).
"""

from typing import Dict, List, Tuple

from models import Member, Task

W_MISMATCH = 10.0   # cost when the assigned member lacks the required skill
W_LATENESS = 5.0    # cost per project day a task finishes after its deadline
W_OVERLOAD = 2.0    # multiplier on (overloaded hours)^2 per member

Assignment = Tuple[Tuple[str, str], ...]  # ((task_name, member_name), ...)


def skill_mismatch(member: Member, task: Task) -> int:
    """1 when the member lacks the task's required skill, else 0."""
    return 0 if member.has_skill(task.required_skill) else 1


def schedule(assignment: Assignment,
             tasks_by_name: Dict[str, Task],
             members_by_name: Dict[str, Member]) -> Dict[str, float]:
    """Return the finish day of every assigned task, honouring per-member
    queue order and task dependencies. Dependencies are guaranteed to be
    assigned earlier because the search only assigns ready tasks."""
    finishes: Dict[str, float] = {}
    member_free_day: Dict[str, float] = {m: 0.0 for m in members_by_name}
    for task_name, member_name in assignment:
        task = tasks_by_name[task_name]
        member = members_by_name[member_name]
        start = member_free_day[member_name]
        for dep in task.dependencies:
            if dep in finishes:
                start = max(start, finishes[dep])
        finish = start + task.estimated_hours / member.daily_hours
        finishes[task_name] = finish
        member_free_day[member_name] = finish
    return finishes


def g_cost(assignment: Assignment,
           tasks_by_name: Dict[str, Task],
           members_by_name: Dict[str, Member]) -> float:
    """Path cost of a (partial) assignment."""
    finishes = schedule(assignment, tasks_by_name, members_by_name)

    mismatch_total = 0.0
    lateness_total = 0.0
    hours_per_member: Dict[str, float] = {m: 0.0 for m in members_by_name}

    for task_name, member_name in assignment:
        task = tasks_by_name[task_name]
        member = members_by_name[member_name]
        mismatch_total += skill_mismatch(member, task)
        lateness_total += max(0.0, finishes[task_name] - task.deadline_day)
        hours_per_member[member_name] += task.estimated_hours

    overload_total = 0.0
    for name, hours in hours_per_member.items():
        over = max(0.0, hours - members_by_name[name].weekly_hours)
        overload_total += over ** 2

    return (W_MISMATCH * mismatch_total
            + W_LATENESS * lateness_total
            + W_OVERLOAD * overload_total)


def h_cost(unassigned: List[Task], members: List[Member]) -> float:
    """Admissible heuristic: minimum achievable missing-skill cost."""
    total = 0.0
    for task in unassigned:
        best = min(skill_mismatch(m, task) for m in members)
        total += best
    return W_MISMATCH * total


def cost_breakdown(assignment: Assignment,
                   tasks_by_name: Dict[str, Task],
                   members_by_name: Dict[str, Member]) -> dict:
    """Human-readable breakdown used by the GUI and the CLI demo."""
    finishes = schedule(assignment, tasks_by_name, members_by_name)
    rows = []
    mismatch_total = lateness_total = 0.0
    hours_per_member: Dict[str, float] = {m: 0.0 for m in members_by_name}
    for task_name, member_name in assignment:
        task = tasks_by_name[task_name]
        member = members_by_name[member_name]
        mis = skill_mismatch(member, task)
        late = max(0.0, finishes[task_name] - task.deadline_day)
        mismatch_total += mis
        lateness_total += late
        hours_per_member[member_name] += task.estimated_hours
        rows.append({"task": task_name, "member": member_name,
                     "finish_day": round(finishes[task_name], 2),
                     "deadline_day": task.deadline_day,
                     "mismatch": mis, "days_late": round(late, 2)})
    overload_total = 0.0
    for name, hours in hours_per_member.items():
        overload_total += max(0.0, hours - members_by_name[name].weekly_hours) ** 2
    return {
        "rows": rows,
        "mismatch_total": mismatch_total,
        "lateness_total": round(lateness_total, 2),
        "overload_total": round(overload_total, 2),
        "hours_per_member": {k: round(v, 2) for k, v in hours_per_member.items()},
        "g": round(g_cost(assignment, tasks_by_name, members_by_name), 2),
    }
