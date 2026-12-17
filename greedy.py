from typing import List

from astar import (GREEDY_TIME_LIMIT, MAX_EXPANSIONS, SearchLimitReached,
                   SearchResult, best_first_search, greedy_dive)
from models import Member, Task


def greedy(members: List[Member], tasks: List[Task]) -> SearchResult:
    # Rafiq: Greedy can also blow up on big projects, so it gets the same time
    # limit as A* and falls back to the quick plan instead of hanging.
    try:
        return best_first_search(members, tasks, use_g=False,
                                 time_limit=GREEDY_TIME_LIMIT,
                                 max_expansions=MAX_EXPANSIONS)
    except SearchLimitReached:
        return greedy_dive(members, tasks)
