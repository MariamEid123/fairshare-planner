"""Entry point for FairShare Planner.

Run the desktop app:        python main.py
Run the headless CLI demo:  python main.py --cli
"""

import sys


def run_cli() -> None:
    """Headless walkthrough of the three scenarios (also used for demos)."""
    from data_manager import scenario_1, scenario_2, scenario_3
    from models import format_day_full
    from scheduler import allocate, compare, fairness, replan

    def show_plan(title, alloc):
        print(f"\n== {title} ==")
        b = alloc["breakdown"]
        for row in b["rows"]:
            print(f"  {row['task']:<24} -> {row['member']:<8} "
                  f"finishes {format_day_full(row['finish_day'])} "
                  f"(due {format_day_full(row['deadline_day'])}) "
                  f"missing skill {row['mismatch']} late {row['days_late']}d")
        print(f"  cost g = {b['g']}  (mismatch {b['mismatch_total']}, "
              f"lateness {b['lateness_total']}d, overload^2 {b['overload_total']})")

    members, tasks = scenario_1()
    print("SCENARIO 1: 3 members, 6 tasks, 36 h of work, 14 h capacity each")
    alloc = allocate(members, tasks, "astar")
    show_plan("A* plan", alloc)
    print("  fairness:", fairness(members, alloc["plan"], tasks))
    comp = compare(members, tasks)
    print(f"  A* cost {comp['astar']['cost']:.2f} "
          f"(expanded {comp['astar']['expanded']}) | "
          f"Greedy cost {comp['greedy']['cost']:.2f} "
          f"(expanded {comp['greedy']['expanded']}) | "
          f"gap {comp['optimal_gap']:.2f}")

    members, tasks = scenario_2()
    print("\nSCENARIO 2: Design the Solution -> Build the Prototype -> Write the Report")
    alloc = allocate(members, tasks, "astar")
    show_plan("A* plan", alloc)

    members, tasks, day, who, lost = scenario_3()
    print(f"\nSCENARIO 3: re-planning at day {day:.0f}; "
          f"{who} loses {lost:.0f} weekly hours")
    for m in members:
        if m.name == who:
            m.weekly_hours -= lost
    out = replan(members, tasks, day)
    print(f"  frozen (done): {', '.join(out['frozen'])}")
    for row in out["breakdown"]["rows"]:
        print(f"  {row['task']:<24} -> {row['member']:<8} "
              f"finishes {format_day_full(row['finish_day'])} "
              f"(due {format_day_full(row['deadline_day'])})")
    print(f"  re-plan cost g = {out['breakdown']['g']}")


def main() -> None:
    if "--cli" in sys.argv:
        run_cli()
        return
    from gui import run_app
    run_app()


if __name__ == "__main__":
    main()
