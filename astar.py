"""A* search over task-assignment states, implemented from scratch.

State: a partial task assignment - an ordered tuple of (task_name,
member_name) pairs. The order is the order in which the search assigned
the tasks; each member's tasks run in that assignment order.

Actions: assign one ready task to one team member. A task is ready when it
is unassigned and all of its dependencies are already assigned (they will
therefore finish earlier in the generated schedule).

Goal: every task assigned, with dependencies respected by construction.

f(n) = g(n) + h(n) where g and h come from cost_function.py. The frontier
is a binary heap (heapq) keyed on (f, insertion counter); states are
deduplicated through a best-g table keyed on the set of assignments.
"""

import heapq
import itertools
import time
from typing import Dict, List, Tuple

from cost_function import Assignment, g_cost, h_cost, schedule
from models import Member, Task


class SearchResult:
    def __init__(self, plan: Assignment, cost: float, expanded: int,
                 generated: int, elapsed: float):
        self.plan = plan              # ordered ((task, member), ...) pairs
        self.cost = cost              # g of the goal state
        self.expanded = expanded      # nodes popped from the frontier
        self.generated = generated    # nodes pushed onto the frontier
        self.elapsed = elapsed        # seconds

    def __repr__(self):
        return (f"SearchResult(cost={self.cost:.2f}, expanded={self.expanded}, "
                f"generated={self.generated}, elapsed={self.elapsed:.3f}s)")


def _ready_tasks(unassigned: List[Task], assigned_names: set) -> List[Task]:
    return [t for t in unassigned
            if all(dep in assigned_names for dep in t.dependencies)]


def best_first_search(members: List[Member], tasks: List[Task],
                      use_g: bool = True) -> SearchResult:
    """Uniform engine for A* (use_g=True) and Greedy Best-First (use_g=False).

    With use_g=False the priority is h(n) alone, which is exactly Greedy
    Best-First search.
    """
    open_tasks = [t for t in tasks if t.status != "done"]
    # Dependencies on completed tasks are already satisfied, so treat done
    # task names as assigned from the start. Without this, a pending task
    # that depends on a done one can never become ready and the search
    # wrongly reports "no valid assignment".
    done_names = {t.name for t in tasks if t.status == "done"}
    tasks_by_name: Dict[str, Task] = {t.name: t for t in open_tasks}
    members_by_name: Dict[str, Member] = {m.name: m for m in members}

    counter = itertools.count()
    start: Assignment = ()
    start_h = h_cost(open_tasks, members)
    # Heap entries are (priority, insertion counter, g, assignment). The
    # counter comes before g so that equal priorities pop in insertion
    # order; g is only carried along for the stale-entry check, never used
    # for ordering (otherwise Greedy would silently become uniform-cost).
    frontier: List[Tuple[float, int, float, Assignment]] = []
    heapq.heappush(frontier, (start_h, next(counter), 0.0, start))
    best_g: Dict[frozenset, float] = {frozenset(): 0.0}

    expanded = 0
    generated = 1
    t0 = time.perf_counter()

    while frontier:
        f, _, g, assignment = heapq.heappop(frontier)
        key = frozenset(assignment)
        if g > best_g.get(key, float("inf")):
            continue  # stale heap entry; a cheaper path to this state exists
        expanded += 1

        assigned_names = done_names | {t for t, _ in assignment}
        if len(assignment) == len(open_tasks):
            elapsed = time.perf_counter() - t0
            return SearchResult(assignment, g, expanded, generated, elapsed)

        unassigned = [t for t in open_tasks if t.name not in assigned_names]
        for task in _ready_tasks(unassigned, assigned_names):
            for member in members:
                new_assignment = assignment + ((task.name, member.name),)
                new_g = g_cost(new_assignment, tasks_by_name, members_by_name)
                new_key = frozenset(new_assignment)
                if new_g < best_g.get(new_key, float("inf")):
                    best_g[new_key] = new_g
                    remaining = [t for t in unassigned if t.name != task.name]
                    new_h = h_cost(remaining, members)
                    priority = (new_g + new_h) if use_g else new_h
                    heapq.heappush(frontier,
                                   (priority, next(counter), new_g,
                                    new_assignment))
                    generated += 1

    raise RuntimeError("No valid assignment exists (check dependencies for cycles).")


def astar(members: List[Member], tasks: List[Task]) -> SearchResult:
    """A*: optimal under the admissible heuristic in cost_function.h_cost."""
    return best_first_search(members, tasks, use_g=True)
