from typing import List

from astar import (GREEDY_TIME_LIMIT, SearchLimitReached,
                   SearchResult, best_first_search, greedy_dive)
from models import Member, Task


def greedy(members: List[Member], tasks: List[Task]) -> SearchResult:
    try:
        return best_first_search(members, tasks, use_g=False,
                                 time_limit=GREEDY_TIME_LIMIT)
    except SearchLimitReached:
        return greedy_dive(members, tasks)

