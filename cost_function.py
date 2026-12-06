
from typing import Dict, List, Tuple
from models import Member, Task

# Cost weights
W_MISMATCH = 10.0
W_LATENESS = 5.0
W_OVERLOAD = 2.0

Assignment = Tuple[Tuple[str, str], ...]


def skill_mismatch(member: Member, task: Task) -> int:
    if member.has_skill(task.required_skill):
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

        
        finish = start + task.estimated_hours / member.daily_hours

        finishes[task_name] = finish
        member_free_day[member_name] = finish

    return finishes



def g_cost(assignment: Assignment,
           tasks_by_name: Dict[str, Task],
           members_by_name: Dict[str, Member]) -> float:

    finishes = schedule(assignment, tasks_by_name, members_by_name)

    mismatch_total = 0
    lateness_total = 0
    hours_per_member = {name: 0.0 for name in members_by_name}

    for task_name, member_name in assignment:

        task = tasks_by_name[task_name]
        member = members_by_name[member_name]

        mismatch_total += skill_mismatch(member, task)

       
        lateness_total += max(0, finishes[task_name] - task.deadline_day)

        
        hours_per_member[member_name] += task.estimated_hours

   
    overload_total = 0

    for name, hours in hours_per_member.items():
        extra_hours = max(0, hours - members_by_name[name].weekly_hours)
        overload_total += extra_hours ** 2

   
    total_cost = (
        W_MISMATCH * mismatch_total
        + W_LATENESS * lateness_total
        + W_OVERLOAD * overload_total
    )

    return total_cost



def h_cost(unassigned: List[Task], members: List[Member]) -> float:

    total = 0

    for task in unassigned:

        best_cost = min(skill_mismatch(member, task) for member in members)

        total += best_cost

    return W_MISMATCH * total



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
        hours_per_member[member_name] += task.estimated_hours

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

    return {
        "rows": rows,
        "mismatch_total": mismatch_total,
        "lateness_total": round(lateness_total, 2),
        "overload_total": round(overload_total, 2),
        "hours_per_member": {
            name: round(hours, 2)
            for name, hours in hours_per_member.items()
        },
        "g": round(g_cost(assignment, tasks_by_name, members_by_name), 2)
    }
