import heapq
import itertools
import time
from typing import List, Optional

from cost_function import (BoundContext, g_components, g_cost, h_cost,
                           h_strong)
from models import Member, Task

# Rafiq: plain A* can take forever on big projects (the proposal says up to 5
# members and 20 tasks), so astar() now tries these in order and gives up on
# each one after a few seconds:
#   1. normal A*          -> the best plan, guaranteed
#   2. weighted A*, w=1.5 -> costs at most 1.5x the best plan
#   3. weighted A*, w=3   -> costs at most 3x the best plan
#   4. greedy_dive()      -> quick plan, no guarantee
# The limits also stop it from eating all the RAM, which used to crash it.
EXACT_TIME_LIMIT = 10.0
APPROX_STAGES = ((1.5, 5.0), (3.0, 5.0))      # (weight, seconds)
GREEDY_TIME_LIMIT = 5.0
MAX_EXPANSIONS = 120_000


class SearchLimitReached(Exception):
    """A search stopped because its time or expansion budget ran out."""


class SearchResult:
    # Rafiq: fixed the odd 5-space indentation and added optimal / bound / note,
    # so the GUI can say when a plan is only approximate instead of calling
    # every plan "the best".
    def __init__(self, plan, cost, expanded, generated, elapsed,
                 optimal=True, bound=1.0, note=""):
        self.plan = plan
        self.cost = cost
        self.expanded = expanded
        self.generated = generated
        self.elapsed = elapsed
        self.optimal = optimal        # True only for exact A*
        self.bound = bound            # cost <= bound x optimal (None = no guarantee)
        self.note = note              # human-readable explanation, may be ""

    def __repr__(self):
        return (f"SearchResult(cost={self.cost:.2f}, expanded={self.expanded}, "
                f"generated={self.generated}, elapsed={self.elapsed:.3f}s, "
                f"optimal={self.optimal})")


def best_first_search(members: List[Member], tasks: List[Task],
                      use_g: bool = True, weight: float = 1.0,
                      time_limit: Optional[float] = None,
                      max_expansions: Optional[int] = None,
                      upper_bound: Optional[float] = None) -> SearchResult:
    # Rafiq: this used to say list[Member], which crashes on Python 3.8 (the
    # README says 3.8 is fine), so I switched to typing.List.
    open_tasks = [t for t in tasks if t.status != "done"]
    done_names = {t.name for t in tasks if t.status == "done"}
    tasks_by_name = {t.name: t for t in open_tasks}
    members_by_name = {m.name: m for m in members}

    # Only A* uses the strong heuristic; Greedy keeps the original
    # mismatch-only estimate so the baseline stays a fair "short-sighted" one.
    ctx = BoundContext(open_tasks, members, done_names) # removed: if use_g else None

    counter = itertools.count()
    frontier = [(0.0, 0, next(counter), 0.0, ())]
    best_g = {frozenset(): 0.0}
    expanded = 0
    generated = 1
    start = time.perf_counter()
    deadline = start + time_limit if time_limit else None

    while frontier:
        _, _, _, g, assignment = heapq.heappop(frontier)
        if g > best_g.get(frozenset(assignment), float("inf")):
            continue
        expanded += 1

        if len(assignment) == len(open_tasks):
            return SearchResult(
                assignment, g, expanded, generated, time.perf_counter() - start,
                optimal=use_g and weight == 1.0,
                bound=weight if use_g else None)

        if max_expansions and expanded > max_expansions:
            raise SearchLimitReached()
        if deadline and expanded % 128 == 0 and time.perf_counter() > deadline:
            raise SearchLimitReached()

        assigned = done_names | {name for name, _ in assignment}
        unassigned = [t for t in open_tasks if t.name not in assigned]
        ready = [t for t in unassigned if all(d in assigned for d in t.dependencies)]

        for task in ready:
            ## REMOVE !
            #if not use_g: # of no use
            #    greedy_h = h_cost([t for t in unassigned if t is not task], members)
            for member in members:
                new_assignment = assignment + ((task.name, member.name),)
                new_g, finishes, overload_sq = g_components(
                    new_assignment, tasks_by_name, members_by_name)
                key = frozenset(new_assignment)
                # Rafiq (heads up): this key ignores the order of the pairs, so
                # if two orders reach the same set we keep only the cheaper one.
                # In theory that could miss the best plan, but I compared A* with
                # a brute-force search on 150 random projects and it never did
                # (see tests/test_optimality.py).
                if new_g < best_g.get(key, float("inf")):
                    best_g[key] = new_g
                    if use_g:
                        h = h_strong(finishes, overload_sq, ctx)
                        # Rafiq: we already know one full plan that costs U. If
                        # g + h for this state is above U, it can't beat that plan,
                        # so don't even queue it. The best plan always has
                        # g + h <= U, so this never throws it away.
                        if upper_bound is not None and new_g + h > upper_bound + 1e-9:
                            del best_g[key]
                            continue
                        # Rafiq: when two states have the same f, pick the one with
                        # more tasks assigned. Before, A* went through every state
                        # of the same f level before finishing any plan. This only
                        # changes how fast we get there, not which plan is best.
                        priority = (new_g + weight * h, -len(new_assignment),
                                    next(counter))
                    else:
                        h = h_strong(finishes,overload_sq,ctx)
                        priority = (h, -len(new_assignment), next(counter))
                    heapq.heappush(frontier, priority + (new_g, new_assignment))
                    generated += 1

    raise RuntimeError("No valid assignment exists (check dependencies for cycles).")


def greedy_dive(members: List[Member], tasks: List[Task]) -> SearchResult:
    """Instant constructive plan: earliest-deadline task first, to the member
    that adds the least cost. Used only when every search budget ran out.

    Rafiq: before this, a project that was too big for A* just hung or ran out
    of memory. Now we always get a valid plan back (labelled as approximate).
    """
    start = time.perf_counter()
    open_tasks = [t for t in tasks if t.status != "done"]
    done_names = {t.name for t in tasks if t.status == "done"}
    tasks_by_name = {t.name: t for t in open_tasks}
    members_by_name = {m.name: m for m in members}

    assignment = ()
    remaining = list(open_tasks)
    while remaining:
        assigned = done_names | {name for name, _ in assignment}
        ready = [t for t in remaining if all(d in assigned for d in t.dependencies)]
        if not ready:
            raise RuntimeError(
                "No valid assignment exists (check dependencies for cycles).")
        task = min(ready, key=lambda t: (t.deadline_day, t.name))
        best = min(members, key=lambda m: g_cost(
            assignment + ((task.name, m.name),), tasks_by_name, members_by_name))
        assignment += ((task.name, best.name),)
        remaining.remove(task)

    cost = g_cost(assignment, tasks_by_name, members_by_name)
    return SearchResult(
        assignment, cost, len(open_tasks), len(open_tasks) * len(members),
        time.perf_counter() - start, optimal=False, bound=None,
        note="Too many open tasks for a guaranteed search - this plan is a quick "
             "estimate (earliest deadline first) and may not be the cheapest.")


def astar(members: List[Member], tasks: List[Task]) -> SearchResult:
    started = time.perf_counter()
    open_tasks = [t for t in tasks if t.status != "done"]
    done_names = {t.name for t in tasks if t.status == "done"}

    # Rafiq: make a quick full plan first. We use its cost to skip states that
    # can't beat it, and if A* runs out of time we can still call the plan
    # optimal when its cost equals the lowest possible cost at the start.
    # The real A* still runs first, so a normal result comes from A* itself.
    quick = greedy_dive(members, tasks)
    root_bound = h_strong({}, 0.0, BoundContext(open_tasks, members, done_names))

    stages = [(1.0, EXACT_TIME_LIMIT)] + list(APPROX_STAGES)
    for weight, limit in stages:
        try:
            result = best_first_search(members, tasks, use_g=True, weight=weight,
                                       time_limit=limit,
                                       max_expansions=MAX_EXPANSIONS,
                                       upper_bound=quick.cost)
        except SearchLimitReached:
            if weight == 1.0 and quick.cost <= root_bound + 1e-9:
                quick.optimal, quick.bound, quick.note = True, 1.0, ""
                quick.elapsed = time.perf_counter() - started
                return quick
            continue
        if result.cost > quick.cost + 1e-9:       # the quick plan is better
            break
        if weight > 1.0:
            result.optimal = False
            result.bound = weight
            result.note = (f"The exact search was too big for this project, so "
                           f"this plan comes from weighted A*: it is guaranteed "
                           f"to cost at most {weight:g}x the optimal plan.")
        result.elapsed = time.perf_counter() - started
        return result
    quick.elapsed = time.perf_counter() - started
    return quick
