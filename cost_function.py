from typing import Dict, List, Tuple
from models import Member, Task

# Cost weights
W_MISMATCH = 10.0
W_LATENESS = 5.0
W_OVERLOAD = 2.0

Assignment = Tuple[Tuple[str, str], ...]
def skill_mismatch(member: Member, task: Task) -> int:
    if all(member.has_skill(skill) for skill in task.required_skills):
        return 0
    return 1

def schedule(assignment: Assignment,
             tasks_by_name: Dict[str, Task],
             members_by_name: Dict[str, Member]) -> Dict[str, float]:

    finishes = {}
    member_free_day = {name: 0.0 for name in members_by_name}

    for task_name, member_name in assignment:

        task = tasks_by_name[task_name]
        member = members_by_name[member_name]

        start = member_free_day[member_name]

        for dep in task.dependencies:
            if dep in finishes:
                start = max(start, finishes[dep])

    
        finish = start + task.remaining_hours / member.daily_hours

        finishes[task_name] = finish
        member_free_day[member_name] = finish

    return finishes


def g_components(assignment: Assignment,
                 tasks_by_name: Dict[str, Task],
                 members_by_name: Dict[str, Member]):
    finishes = schedule(assignment, tasks_by_name, members_by_name)

    mismatch_total = 0
    lateness_total = 0.0
    hours_per_member = {name: 0.0 for name in members_by_name}

    for task_name, member_name in assignment:
        task = tasks_by_name[task_name]
        member = members_by_name[member_name]

        mismatch_total += skill_mismatch(member, task)
        lateness_total += max(0, finishes[task_name] - task.deadline_day)
        hours_per_member[member_name] += task.remaining_hours

    overload_squares = 0.0
    for name, hours in hours_per_member.items():
        extra_hours = max(0, hours - members_by_name[name].weekly_hours)
        overload_squares += extra_hours ** 2

    total_cost = (W_MISMATCH * mismatch_total
                  + W_LATENESS * lateness_total
                  + W_OVERLOAD * overload_squares)
    return total_cost, finishes, overload_squares


def g_cost(assignment: Assignment,
           tasks_by_name: Dict[str, Task],
           members_by_name: Dict[str, Member]) -> float:
    return g_components(assignment, tasks_by_name, members_by_name)[0]


def h_cost(unassigned: List[Task], members: List[Member]) -> float:
    """Original mismatch-only baseline heuristic (superseded by h_strong)."""
    total = 0

    for task in unassigned:
        best_cost = min(skill_mismatch(member, task) for member in members)
        total += best_cost

    return W_MISMATCH * total
class BoundContext:
    """Per-project constants used by h_strong (computed once per search)."""

    def __init__(self, open_tasks: List[Task], members: List[Member],
                 done_names=()):
        self.order = topological_order(open_tasks, done_names)
        self.fastest = max((m.daily_hours for m in members), default=1.0)
        self.min_mismatch = {
            t.name: min((skill_mismatch(m, t) for m in members), default=0)
            for t in open_tasks}
        total_hours = sum(t.remaining_hours for t in open_tasks)
        capacity = sum(m.weekly_hours for m in members)
        excess = max(0.0, total_hours - capacity)
        self.overload_lb = W_OVERLOAD * excess * excess / max(1, len(members))


def topological_order(open_tasks: List[Task], done_names=()) -> List[Task]:
    """Open tasks ordered so that prerequisites come first."""
    placed = set(done_names)
    waiting = list(open_tasks)
    order: List[Task] = []
    while waiting:
        ready = [t for t in waiting
                 if all(d in placed for d in t.dependencies)]
        if not ready:
            raise RuntimeError(
                "No valid assignment exists (check dependencies for cycles).")
        for task in ready:
            order.append(task)
            placed.add(task.name)
        waiting = [t for t in waiting if t.name not in placed]
    return order


def h_strong(finishes: Dict[str, float], overload_squares: float,
             ctx: BoundContext) -> float:
    """Admissible estimate of the cost still to come (see comment above).

    `finishes` holds exactly the already-assigned tasks.
    """
    earliest = dict(finishes)
    total = 0.0
    for task in ctx.order:
        if task.name in finishes:
            continue
        start = max((earliest.get(d, 0.0) for d in task.dependencies),
                    default=0.0)
        earliest[task.name] = start + task.remaining_hours / ctx.fastest
        total += W_MISMATCH * ctx.min_mismatch[task.name]
        total += W_LATENESS * max(0.0, earliest[task.name] - task.deadline_day)
    total += max(0.0, ctx.overload_lb - W_OVERLOAD * overload_squares)
    return total


def cost_breakdown(assignment: Assignment,
                   tasks_by_name: Dict[str, Task],
                   members_by_name: Dict[str, Member]) -> dict:

    finishes = schedule(assignment, tasks_by_name, members_by_name)

    rows = []
    mismatch_total = 0
    lateness_total = 0
    hours_per_member = {name: 0.0 for name in members_by_name}

    for task_name, member_name in assignment:

        task = tasks_by_name[task_name]
        member = members_by_name[member_name]

        mismatch = skill_mismatch(member, task)
        late = max(0, finishes[task_name] - task.deadline_day)

        mismatch_total += mismatch
        lateness_total += late
        hours_per_member[member_name] += task.remaining_hours

        rows.append({
            "task": task_name,
            "member": member_name,
            "finish_day": round(finishes[task_name], 2),
            "deadline_day": task.deadline_day,
            "mismatch": mismatch,
            "days_late": round(late, 2)
        })

    overload_total = 0

    for name, hours in hours_per_member.items():
        extra_hours = max(0, hours - members_by_name[name].weekly_hours)
        overload_total += extra_hours ** 2

    return { "rows": rows,"mismatch_total": mismatch_total,"lateness_total": round(lateness_total, 2),"overload_total": round(overload_total, 2),"hours_per_member": {
            name: round(hours, 2)
            for name, hours in hours_per_member.items()
        },
        "g": round(g_cost(assignment, tasks_by_name, members_by_name), 2)
    }
