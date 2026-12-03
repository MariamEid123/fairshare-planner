# FairShare Planner

An A*-based fair task allocator for student team projects, with a Tkinter
desktop UI. Given a team (each member's skills and weekly available hours)
and a task list (estimated hours, deadlines, required skills, dependencies
and statuses), FairShare Planner searches the space of possible assignments
and returns the lowest-cost plan: the right person on each task, deadlines
met, workload balanced. When the project changes mid-way (a task is
finished, a member loses hours), it re-plans automatically from the current
state with completed work frozen.

## Run it

Requires Python 3.8+ and Tkinter (bundled with Python on Windows/macOS;
on Linux: `sudo apt install python3-tk`). No third-party packages.

```
python main.py          # desktop app
python main.py --cli    # headless demo of the three scenarios
python -m unittest discover -v    # run the test suite
```

## Features

- **Dashboard** - live counts of members, open tasks, total hours and
  weekly capacity; one-click scenario loading.
- **Team management** - add/delete members with skills as plain
  tags (picked from a list or typed) and weekly available hours.
- **Task management** - add/delete tasks with estimated hours, deadline
  (project day; day 0 = 1/12 and dates show as day/month, e.g. 7/12),
  required skill picked from a list or typed as a plain word, dependencies and
  status (pending / in_progress / done).
- **Allocation results** - per-task assignment table with finish day,
  deadline, skill mismatch and days late, plus the total plan cost.
- **Re-planning** - completed tasks stay frozen on their original member;
  remaining tasks are re-planned from any chosen current day, honouring
  any edits to member availability (e.g. a member losing hours).
- **Fairness analysis** - hours per member, mean, standard deviation and
  utilization percentage.
- **Charts** - workload-per-member bar chart and an A* vs Greedy cost
  bar chart, drawn on Tkinter canvases.
- **JSON save/load** - projects round-trip through plain JSON files;
  three ready-made scenarios ship in `sample_data/`.
- **Input validation** - numeric checks, duplicate
  names, unknown dependencies, self-dependencies and dependency cycles
  are all rejected with clear messages.
- **A* vs Greedy comparison** - both algorithms run on the same input;
  the app reports plan cost, nodes expanded and runtime for each.

## The search

**State**: a partial task assignment (ordered `(task, member)` pairs).
**Actions**: assign one ready task (all dependencies already assigned) to
one member. **Goal**: every open task assigned - dependencies are respected
by construction because only ready tasks can be assigned.

**Cost** `g(n) = missing-skill penalty + lateness + quadratic overload penalty`:

```
g(n) = 10 * (assigned tasks whose member lacks the required skill)
     +  5 * sum(days each assigned task finishes after its deadline)
     +  2 * sum((member's assigned hours - weekly capacity)^2, if positive)
```

**Heuristic** `h(n)`: for every unassigned task, the minimum missing-skill
it could still achieve across all members, times the mismatch weight.
`f(n) = g(n) + h(n)`.

**Why h(n) is admissible**: every unassigned task must eventually be
assigned to some member, so it will contribute *at least* its minimum
mismatch cost to `g`. The lateness and overload terms are always
non-negative, so ignoring them can only underestimate. Therefore `h(n)`
never overestimates the true remaining cost, and A* returns an optimal
plan. Assumptions: all weights non-negative; mismatch, lateness and
overload penalties are non-negative for every assignment.

**Time model**: each member works through their assigned tasks in
assignment order at `weekly_hours / 7` hours per project day; a task
starts when both the member and all its dependencies are free/done.

The frontier is a `heapq` binary heap keyed on `(f, counter)`, and states
are deduplicated through a best-`g` table keyed on the assignment set, so
no state is expanded twice at a higher cost.

## Sample scenarios (`sample_data/`)

1. **scenario1_team_of_3.json** - 3 members, 6 tasks, 36 hours of work,
   14 hours/week capacity each. A* finds the optimal plan (cost 10);
   Greedy Best-First, chasing mismatch alone, lands on a plan that
   overloads a member (cost 50) - a live demonstration of why optimality
   matters.
2. **scenario2_dependency_chain.json** - the chain
   *Design the Solution -> Build the Prototype -> Write the Report*, showing dependency
   handling.
3. **scenario3_replan_day5.json** - day-5 re-planning: two tasks are done
   (frozen) and one member has lost 6 weekly hours; the remaining work is
   re-allocated from day 5.

Load any of them from the Dashboard buttons or via *File > Load project*.

## Project layout

| Module             | Responsibility                                        |
|--------------------|-------------------------------------------------------|
| `main.py`          | Entry point: GUI, or `--cli` headless demo            |
| `gui.py`           | Tkinter UI: dashboard, team/tasks tabs, results, charts |
| `models.py`        | `Member` and `Task` data models + JSON (de)serialisation |
| `astar.py`         | A* from scratch: state space, heapq frontier, dedup    |
| `greedy.py`        | Greedy Best-First baseline (`f(n) = h(n)`)             |
| `cost_function.py` | `g(n)`, `h(n)`, schedule generation, cost breakdown    |
| `scheduler.py`     | Allocation, comparison, fairness, re-planning          |
| `validator.py`     | Input and project validation (incl. cycle detection)   |
| `data_manager.py`  | JSON save/load + the three sample scenarios            |
| `tests/`           | 27 unittest tests covering search, cost, validation, re-planning, persistence |
| `sample_data/`     | The three scenarios as loadable JSON                   |

## JSON format

```json
{
  "members": [{"name": "Mariam", "skills": ["research"], "weekly_hours": 14}],
  "tasks": [{"name": "Research Related Work", "estimated_hours": 8, "deadline_day": 7,
             "required_skill": "research",
             "dependencies": [], "status": "pending"}]
}
```
