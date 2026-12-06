
from typing import List

from astar import SearchResult, best_first_search
from models import Member, Task


def greedy(members: List[Member], tasks: List[Task]) -> SearchResult:

    result = best_first_search(members, tasks, use_g=False)

    return result
