import heapq
import itertools
import time
from typing import Dict, List, Tuple

from cost_function import Assignment, g_cost, h_cost
from models import Member, Task


class SearchResult:
     def __init__(self, plan, cost, expanded, generated, elapsed):
        self.plan = plan              
        self.cost = cost              
        self.expanded = expanded      
        self.generated = generated    
        self.elapsed = elapsed        

     def __repr__(self):
        return (f"SearchResult(cost={self.cost:.2f}, expanded={self.expanded}, "
                f"generated={self.generated}, elapsed={self.elapsed:.3f}s)")
     

def best_first_search(members: list[Member], tasks: list[Task], use_g: bool = True) -> SearchResult:
    open_tasks = [t for t in tasks if t.status != "done"]
    done_names = {t.name for t in tasks if t.status == "done"}
    tasks_by_name = {t.name: t for t in open_tasks}
    members_by_name = {m.name: m for m in members}

    counter = itertools.count()
    frontier = [(0.0, next(counter), 0.0, ())]
    best_g = {frozenset(): 0.0}
    expanded = 0
    generated = 1
    start = time.perf_counter()

    while frontier:
        _, _, g, assignment = heapq.heappop(frontier)
        if g > best_g.get(frozenset(assignment), float("inf")):
            continue
        expanded += 1

        if len(assignment) == len(open_tasks):
            return SearchResult(assignment, g, expanded, generated,
                                time.perf_counter() - start)

        assigned = done_names | {name for name, _ in assignment}
        unassigned = [t for t in open_tasks if t.name not in assigned]
        ready = [t for t in unassigned if all(d in assigned for d in t.dependencies)]

        for task in ready:
            remaining = [t for t in unassigned if t is not task]
            new_h = h_cost(remaining, members)
            for member in members:
                new_assignment = assignment + ((task.name, member.name),)
                new_g = g_cost(new_assignment, tasks_by_name, members_by_name)
                key = frozenset(new_assignment)
                if new_g < best_g.get(key, float("inf")):
                    best_g[key] = new_g
                    priority = new_g + new_h if use_g else new_h
                    heapq.heappush(frontier, (priority, next(counter), new_g, new_assignment))
                    generated += 1

    raise RuntimeError("No valid assignment exists (check dependencies for cycles).")


def astar(members: list[Member], tasks: list[Task]) -> SearchResult:
    return best_first_search(members, tasks, use_g=True)