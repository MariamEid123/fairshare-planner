"""Greedy Best-First baseline.

Identical state space, actions and goal test to astar.py, but the frontier
priority is h(n) alone (f(n) = h(n)). It is fast but not optimal, which is
why the app compares its plan cost against A*'s.
"""

from typing import List

from astar import SearchResult, best_first_search
from models import Member, Task


def greedy(members: List[Member], tasks: List[Task]) -> SearchResult:
    return best_first_search(members, tasks, use_g=False)
