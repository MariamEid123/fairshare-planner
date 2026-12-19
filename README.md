# FairShare Planner — Phase 3 (AIE111)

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
- `sample_data/` — Sample JSON files (`scenario1_team_of_3.json`, `scenario2_dependency_chain.json`, `scenario3_replan_day5.json`, `difficult1_overloaded_team.json`, `difficult2_large_team_5x12.json`, `invalid_cycle_test.json`)

### Requirements
- Python 3.8+ (uses basic Python standard library modules and built-in Tkinter only; no external libraries or `pip` installs required).

### How to Run
1. Open a terminal in the project folder.
2. Launch the desktop GUI:

    python main.py

3. Or run the console demo of Scenarios 1–3:

    python main.py --cli

*(On Windows, you can also use `py -3 main.py` or `py -3 main.py --cli`. To test the difficult or invalid JSON files in the GUI, click **Open file** in the top bar and select a file from `sample_data/`.)*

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

### Difficult Case 1 — Overloaded Team & Tight Deadlines (3 members, 6 tasks, 42h vs. 30h capacity)
- **Setup:** 3 members (Ali, Adam, Ahmed) with 10h/week each (30h total capacity) assigned 6 interdependent tasks totaling 42h with tight deadlines (`sample_data/difficult1_overloaded_team.json`).
- **A\* Result:** Exact optimal cost `g = 140.5` (0 mismatches, 6.5d late, overload^2 = 54.0) | 94 states expanded | `0.002 s`
  - Loads: Ali 15h, Adam 15h, Ahmed 12h (`stdev = 1.41`) — overload is spread evenly across the team.
- **Greedy Comparison:** Cost `g = 875.5` (4 mismatches, 19.1d late, overload^2 = 370.0) | 7 states expanded | `<0.001 s`
  - Loads: Ali 29h, Adam 13h, Ahmed 0h (`stdev = 11.86`) | Optimality gap = `735.0`

### Difficult Case 2 — Large Project Scalability (5 members, 12 tasks, 70h)
- **Setup:** 5-member team (Ali, Adam, Ahmed, Omar, Karim — 14h/week each) with 12 interdependent project tasks totaling 70h across 7 skills (`sample_data/difficult2_large_team_5x12.json`).
- **A\* Result:** Exact optimal cost `g = 50.0` (1 mismatch, 6.0d late, overload^2 = 5.0) | 2,848 states expanded | `0.207 s`
  - Loads: Ali 13h, Adam 13h, Ahmed 13h, Omar 16h, Karim 15h (`stdev = 1.26`) — balanced optimal plan found in 0.21 seconds thanks to `h_strong` and `best_g` pruning.
- **Greedy Comparison:** Cost `g = 1607.5` (8 mismatches, 7.5d late, overload^2 = 745.0) | 13 states expanded | `0.001 s`
  - Loads: Ali 41h, Adam 18h, Ahmed 11h, Omar 0h, Karim 0h (`stdev = 15.14`) | Optimality gap = `1557.5`

### Invalid / No-Solution Case A — Circular Dependency
- **Input:** `Task A` depends on `Task B`, and `Task B` depends on `Task A` (`sample_data/invalid_cycle_test.json` via **Open file** or backend validation).
- **Result:** Caught before search by `_check_cycles()`:
  `ValidationError: Dependency cycle detected: Task A -> Task B -> Task A.` (Manual GUI editing also proactively prevents cyclic dependencies.)

### Invalid Case B — Invalid Numeric Input
- **Input:** Team member `"Ali"` entered with `-5` weekly hours.
- **Result:** Rejected cleanly without crashing:
  `ValidationError: Ali: weekly hours must be positive.`