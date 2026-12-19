import heapq
import itertools
import time
from typing import List, Optional

from cost_function import BoundContext, g_components, g_cost, h_strong
from models import Member, Task


# ============================================================================
# 1) الثوابت / The constants
# ============================================================================
EXACT_TIME_LIMIT = 10.0
GREEDY_TIME_LIMIT = 5.0
# رقم كبير جداً معناه "لسه مش عارفين التكلفة". بنستخدمه كقيمة مبدئية.
INFINITY = float("inf")
class SearchLimitReached(Exception):
    pass

class SearchResult:
    def __init__(self, plan, cost, expanded, generated, elapsed,
                 optimal=True, note=""):
        self.plan = plan
        self.cost = cost
        self.expanded = expanded#cases was already expanded (popped from the frontier).
        self.generated = generated#pushed in frontier
        self.elapsed = elapsed#time of search
        self.optimal = optimal
        self.note = note

    def __repr__(self):
        return (f"SearchResult(cost={self.cost:.2f}, expanded={self.expanded},generated={self.generated}, elapsed={self.elapsed:.3f}s,optimal={self.optimal})")
# ============================================================================
# 2) دوال صغيرة بتجهز البيانات / Small helpers that prepare the data
# ============================================================================

def split_open_and_done(tasks: List[Task]):
    open_tasks = []
    done_names = set()
    for task in tasks:
        if task.status == "done":
            done_names.add(task.name)
        else:
            open_tasks.append(task)
    return open_tasks, done_names


def make_task_lookup(open_tasks: List[Task]):
    tasks_by_name = {}
    for task in open_tasks:
        tasks_by_name[task.name] = task
    return tasks_by_name


def make_member_lookup(members: List[Member]):
    members_by_name = {}
    for member in members:
        members_by_name[member.name] = member
    return members_by_name
# ============================================================================
# 3) البحث الأساسي / The main search
# ============================================================================

def best_first_search(members: List[Member], tasks: List[Task],
                      use_g: bool = True,
                      time_limit: Optional[float] = None,
                      upper_bound: Optional[float] = None) -> SearchResult:
    # Split open tasks from finished ones, and build the lookups we need.
    open_tasks, done_names = split_open_and_done(tasks)
    tasks_by_name = make_task_lookup(open_tasks)
    members_by_name = make_member_lookup(members)
    ctx = BoundContext(open_tasks, members, done_names)
    counter = itertools.count()
    frontier = [(0.0, 0, next(counter), 0.0, ())]#empty plan 
    best_g = {}
    best_g[frozenset()] = 0.0

    expanded = 0
    generated = 1
    start = time.perf_counter()
    if time_limit:
        deadline = start + time_limit
    else:
        deadline = None
    # The main loop: as long as there are states waiting, keep going.
    while len(frontier) > 0:
        entry = heapq.heappop(frontier)
        g = entry[3]                # [3] = التكلفة الفعلية / the real cost
        assignment = entry[4]       # [4] = الخطة نفسها / the plan itself
        state_key = frozenset(assignment)
        if state_key in best_g:
            best_known = best_g[state_key]
        else:
            best_known = INFINITY
        if g > best_known:
            continue
        expanded += 1
        if len(assignment) == len(open_tasks):
            # No task is left, so we stop here.
            return SearchResult(
                assignment, g, expanded, generated, time.perf_counter() - start,
                # دقيق بس لو A* عادي (مش Greedy).
                # Exact only for plain A* (not Greedy).
                optimal=use_g)
        if deadline and expanded % 128 == 0 and time.perf_counter() > deadline:
            raise SearchLimitReached()
        assigned = set()
        for name in done_names:
            assigned.add(name)
        for pair in assignment:
            assigned.add(pair[0])       # pair[0] = اسم التاسك / task name

        # unassigned: التاسكات اللي لسه ما اتوزعتش.
        # unassigned: tasks that have not been assigned yet.
        unassigned = []
        for task in open_tasks:
            if task.name not in assigned:
                unassigned.append(task)
        ready = []
        for task in unassigned:
            all_deps_ready = True
            for dep in task.dependencies:
                if dep not in assigned:
                    all_deps_ready = False
                    break
            if all_deps_ready:
                ready.append(task)

        # نجرب كل تاسك جاهز مع كل عضو.
        # Try every ready task with every member.
        for task in ready:
            for member in members:

                # الخطة الجديدة = الخطة القديمة + توزيع التاسك ده للعضو ده.
                # The new plan = the old plan + this task given to this member.
                new_assignment = assignment + ((task.name, member.name),)

                # g_components بترجع 3 قيم. بناخدهم بالرقم مع توضيح كل واحد.
                # g_components returns 3 values. We take them by index and say
                # what each one is.
                components = g_components(new_assignment, tasks_by_name,
                                          members_by_name)
                # [0] = التكلفة الكلية للخطة الجديدة / total cost of the new plan
                new_g = components[0]
                # [1] = يوم انتهاء كل تاسك / the finish day of every task
                finishes = components[1]
                # [2] = مجموع مربعات الساعات الزيادة / sum of squared overload
                overload_sq = components[2]

                key = frozenset(new_assignment)
                if key in best_g:
                    cheapest_for_this_set = best_g[key]
                else:
                    cheapest_for_this_set = INFINITY

                if new_g < cheapest_for_this_set:
                    best_g[key] = new_g

                    # h: تقدير التكلفة اللي لسه جاية (ما بتزيدش عن الحقيقة أبداً).
                    # h: an estimate of the cost still to come (never too high).
                    h = h_strong(finishes, overload_sq, ctx)
                    if use_g:
                        if upper_bound is not None and new_g + h > upper_bound + 1e-9:
                            del best_g[key]
                            continue
                        # f = التكلفة الفعلية + التقدير.
                        # f = real cost + the estimate.
                        priority = (new_g + h,
                                    -len(new_assignment),
                                    next(counter))
                    else:
                        # Greedy: بيمشي ورا التقدير h بس، من غير التكلفة.
                        # Greedy: follows the estimate h alone, without the cost.
                        priority = (h, -len(new_assignment), next(counter))

                    heapq.heappush(frontier,
                                   priority + (new_g, new_assignment))
                    generated += 1

    # الـ frontier فضيت من غير ما نلاقي خطة كاملة.
    # The frontier emptied without finding a complete plan.
    raise RuntimeError("No valid assignment exists (check dependencies for cycles).")


# ============================================================================
# 4) الخطة السريعة الاحتياطية / The fast fallback plan
# ============================================================================

def greedy_dive(members: List[Member], tasks: List[Task]) -> SearchResult:
    start = time.perf_counter()
    open_tasks, done_names = split_open_and_done(tasks)
    tasks_by_name = make_task_lookup(open_tasks)
    members_by_name = make_member_lookup(members)

    assignment = ()
    remaining = list(open_tasks)
    while len(remaining) > 0:

        # assigned: كل الأسماء اللي اتقرر مصيرها لحد دلوقتي.
        # assigned: every name settled so far.
        assigned = set()
        for name in done_names:
            assigned.add(name)
        for pair in assignment:
            assigned.add(pair[0])       # pair[0] = اسم التاسك / task name

        # ready: التاسكات اللي كل متطلباتها اتقررت.
        # ready: tasks whose dependencies are all settled.
        ready = []
        for task in remaining:
            all_deps_ready = True
            for dep in task.dependencies:
                if dep not in assigned:
                    all_deps_ready = False
                    break
            if all_deps_ready:
                ready.append(task)

        # لو مفيش ولا تاسك جاهز وفيه شغل لسه، يبقى المتطلبات بترجع لبعضها.
        # If nothing is ready while work is left, the dependencies loop.
        if len(ready) == 0:
            raise RuntimeError( "No valid assignment exists (check dependencies for cycles).")
        chosen_task = ready[0]
        for task in ready:
            if task.deadline_day < chosen_task.deadline_day:
                chosen_task = task
            elif task.deadline_day == chosen_task.deadline_day:
                if task.name < chosen_task.name:
                    chosen_task = task
        if len(members) == 0:
            raise ValueError("min() arg is an empty sequence")
        chosen_member = members[0]
        best_cost = g_cost(assignment + ((chosen_task.name, chosen_member.name),),
                           tasks_by_name, members_by_name)
        for member in members:
            candidate_plan = assignment + ((chosen_task.name, member.name),)
            candidate_cost = g_cost(candidate_plan, tasks_by_name,
                                    members_by_name)
            if candidate_cost < best_cost:
                best_cost = candidate_cost
                chosen_member = member
        assignment = assignment + ((chosen_task.name, chosen_member.name),)
        remaining.remove(chosen_task)

    cost = g_cost(assignment, tasks_by_name, members_by_name)
    return SearchResult(
        assignment, cost, len(open_tasks), len(open_tasks) * len(members),
        time.perf_counter() - start, optimal=False,
        note="Too many open tasks for a guaranteed search - this plan is a quick "
             "estimate (earliest deadline first) and may not be the cheapest.")


# ============================================================================
# 5) الدالة اللي بتستخدمها باقي الملفات / The function the rest of the app uses
# ============================================================================

def astar(members: List[Member], tasks: List[Task]) -> SearchResult:
    started = time.perf_counter()

    open_tasks, done_names = split_open_and_done(tasks)
    quick = greedy_dive(members, tasks)
    # root_bound: the lowest possible cost from the start (h at the beginning).
    ctx = BoundContext(open_tasks, members, done_names)
    root_bound = h_strong({}, 0.0, ctx)
    # Try the exact search once.
    try:
        result = best_first_search(members, tasks, use_g=True,time_limit=EXACT_TIME_LIMIT,upper_bound=quick.cost)
    except SearchLimitReached:
        if quick.cost <= root_bound :
            quick.optimal = True
            quick.note = ""
        quick.elapsed = time.perf_counter() - started
        return quick
    if result.cost > quick.cost:
        quick.elapsed = time.perf_counter() - started
        return quick

    result.elapsed = time.perf_counter() - started
    return result
