# FairShare Planner — Phase 2 Submission (AIE111)

**Alamein International University** — Faculty of Computer Science & Engineering
**Course:** Artificial Intelligence (AIE111)

## Team Members
- Mariam Eid (25100214)
- Rafiq Nasr Harhash (25100215)
- Shahd Wafiq (25100161)
- Hager Ahmed (25100184)
- Mahmoud Wagih (25100308)

## 1. Project Overview & AI Formulation
FairShare Planner divides group project tasks fairly among team members based on skills, weekly available hours, task deadlines, dependencies, and current progress, and re-plans remaining work when availability changes.

- **Start State:** Empty assignment `()` with no open tasks assigned yet.
- **Possible Actions:** Pick any ready task (all prerequisite dependencies already assigned or marked `done`) and assign it to a team member.
- **Goal State:** All open tasks are assigned in valid dependency order with minimum total cost `g`:
  `g = 10 * (skill mismatches) + 5 * (days late) + 2 * sum(overload^2)`
- **Algorithms (Basic Python Only):**
  1. **A\* Search** (`heapq` priority queue) using an admissible heuristic (`h_strong`: minimum remaining skill mismatch + earliest-finish lateness + minimum team overload), with weighted A\* (`w = 1.5`, `w = 3.0`) and `greedy_dive` fallbacks for very large projects.
  2. **Greedy Best-First Search** (baseline for comparison).
- **Repeated States, Invalid Inputs & No-Solution Handling:**
  - Repeated partial assignments are pruned via `frozenset` state keys (`best_g`).
  - `validator.py` catches empty/duplicate names (case-insensitive), non-positive or >168 weekly hours, negative deadlines, `hours_done > estimated_hours`, unknown or self-dependencies, and circular dependencies (DFS cycle check for no-solution cases).

## 2. Included Files & Run Instructions

### Project Files (keep together in the same folder)
- `main.py` — Entry point (GUI by default; `--cli` for console demo)
- `gui.py` — Tkinter desktop GUI (bonus feature, 5 workspace pages)
- `models.py` — `Member` and `Task` data models, progress tracking, and date formatting
- `data_manager.py` — JSON save/load and 3 built-in sample scenarios
- `cost_function.py` — Schedule simulation, `g`-cost breakdown, `h_cost`, and `h_strong`
- `astar.py` — Exact A\*, weighted A\*, and greedy-dive fallback search
- `greedy.py` — Greedy Best-First Search baseline
- `scheduler.py` — Allocation, A\* vs. Greedy comparison, fairness metrics, and `replan()`
- `validator.py` — Input validation and DFS dependency cycle detection
- `sample_data/` — Sample JSON files (`scenario1_team_of_3.json`, `scenario2_dependency_chain.json`, `scenario3_replan_day5.json`)

### Requirements
- Python 3.8+ (uses basic Python standard library modules and built-in Tkinter only; no external libraries or `pip` installs required).

### How to Run
1. Open a terminal in the project folder.
2. Launch the desktop GUI:

    python main.py

3. Or run the console demo of Scenarios 1–3:

    python main.py --cli

*(On Windows, you can also use `py -3 main.py` or `py -3 main.py --cli`.)*

## 3. Test Results

### Normal Case 1 — Scenario 1: Balanced Workload (3 members, 6 tasks, 36h)
- **Setup:** Mariam, Sama, Shahd (14h/week each); 6 tasks with skill requirements and dependencies.
- **A\* Schedule:**
  - Research Related Work -> Mariam (finishes day 4.0, due day 7)
  - Analyse the Results -> Mariam (finishes day 6.5, due day 11)
  - Implement the Algorithm -> Shahd (finishes day 3.0, due day 6)
  - Test the Program -> Shahd (finishes day 5.5, due day 9)
  - Write the Report -> Sama (finishes day 8.5, due day 15)
  - Prepare the Demo Slides -> Sama (finishes day 12.5, due day 18)
- **A\* Metrics:** `g = 0.0` (0 mismatches, 0d late, 0 overload) | 7 states expanded (18 generated) | ~0.002 s
- **Fairness:** Mariam 13h (92.9%), Sama 12h (85.7%), Shahd 11h (78.6%), mean = 12.0h, stdev = 0.82
- **Greedy Comparison:** Greedy cost = `552.0` (7 states expanded) | Optimality gap = `552.0`

### Normal Case 2 — Scenario 2: Dependency Chain (3 members, 3 chained tasks)
- **Setup:** `Design the Solution -> Build the Prototype -> Write the Report` (12h/week per member).
- **A\* Schedule:**
  - Design the Solution -> Mariam (finishes day 2.92, due day 4)
  - Build the Prototype -> Sama (finishes day 8.17, due day 9)
  - Write the Report -> Mariam (finishes day 12.25, due day 14)
- **A\* Metrics:** `g = 0.0` | 4 states expanded | ~0.001 s
- **Greedy Comparison:** Greedy cost = `172.0` (4 states expanded) | Optimality gap = `172.0`

### Normal Case 3 — Scenario 3: Mid-Project Re-Planning (Day 5 Slip)
- **Setup:** `Research Related Work` and `Implement the Algorithm` marked `done`; Sama loses 6 weekly hours (14h -> 8h); remaining tasks re-planned from day 5.
- **A\* Re-Plan Result:**
  - Frozen (unchanged): `Research Related Work`, `Implement the Algorithm`
  - Remaining 4 open tasks reassigned (`Prepare the Demo Slides` moved from Sama to Shahd); all remaining deadlines met.
  - Re-plan cost `g = 0.0` | 5 states expanded | ~0.001 s

### Invalid / No-Solution Case A — Circular Dependency
- **Input:** `Task A` depends on `Task B`, and `Task B` depends on `Task A`.
- **Result:** Caught before search by `_check_cycles()`:
  `ValidationError: Dependency cycle detected: Task A -> Task B -> Task A.`

### Invalid Case B — Invalid Numeric Input
- **Input:** Team member `"Ali"` entered with `-5` weekly hours.
- **Result:** Rejected cleanly without crashing:
  `ValidationError: Ali: weekly hours must be positive.`

## 4. Brief Progress Update

### Completed (Steps 1–7 of Phase 1 Plan)
- **Step 1 (Data model):** Implemented in `models.py` with JSON save/load in `data_manager.py`.
- **Step 2 (States & actions):** Implemented dependency-ready task generation and full input/cycle validation in `validator.py`.
- **Step 3 (Cost & heuristic):** Implemented `g`-cost and upgraded the baseline heuristic (`h_cost`) to a stronger admissible heuristic (`h_strong`) in `cost_function.py`.
- **Step 4 (Search):** Implemented A\* (with weighted A\* and greedy-dive fallbacks) in `astar.py` and Greedy Best-First Search in `greedy.py`.
- **Step 5 (Re-planning):** Implemented in `scheduler.py`, freezing completed tasks and keeping partial `hours_done` progress.
- **Step 6 (Interface & testing):** Built the CLI scenario runner (`--cli`) and tested all three scenarios plus invalid/no-solution cases.
- **Step 7 (Bonus GUI):** Built the Tkinter desktop interface in `gui.py` (Dashboard, Team Members, Task Management, Project Plan, Optimization Results, algorithm comparison, and Re-plan button).