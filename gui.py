"""Tkinter desktop UI for FairShare Planner.

Tabs: Dashboard, Team, Tasks, Results (allocation, charts, comparison,
re-planning). All project data can be saved to / loaded from JSON.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from data_manager import (load_project, save_project, scenario_1,
                          scenario_2, scenario_3)
from models import Member, Task, TASK_STATUSES, SKILL_MIN, SKILL_MAX
from scheduler import allocate, compare, fairness, replan
from validator import ValidationError, validate_member, validate_project, validate_task

BG = "#1e1e2e"
PANEL = "#2a2a3d"
FG = "#e8e8f0"
ACCENT = "#7aa2f7"
GOOD = "#9ece6a"
WARN = "#e0af68"


def _parse_skills(text: str) -> dict:
    """Parse 'research:4, writing:3' into a skills dict."""
    skills = {}
    text = text.strip()
    if not text:
        return skills
    for part in text.split(","):
        if ":" not in part:
            raise ValidationError(
                f"Skills must look like 'research:4, writing:3' (bad part: '{part.strip()}').")
        category, level = part.split(":", 1)
        category = category.strip()
        try:
            level = int(level.strip())
        except ValueError:
            raise ValidationError(f"Skill level for '{category}' must be a number 1-5.")
        skills[category] = level
    return skills


def _parse_dependencies(text: str) -> list:
    return [p.strip() for p in text.split(",") if p.strip()]


class FairShareApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FairShare Planner - A* Fair Task Allocator")
        self.geometry("1020x680")
        self.configure(bg=BG)

        self.members = []
        self.tasks = []
        self.last_plan = None      # list[(task, member)] of the latest run
        self.last_compare = None

        self._style()
        self._build_menu()
        self._build_tabs()
        self.load_scenario(1)

    # ------------------------------------------------------------- chrome
    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook", background=BG)
        style.configure("TNotebook.Tab", padding=(14, 6))
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG)
        style.configure("TButton", padding=6)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=FG, rowheight=22)
        style.map("Treeview", background=[("selected", ACCENT)])

    def _build_menu(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Save project as JSON...", command=self.save_json)
        file_menu.add_command(label="Load project from JSON...", command=self.load_json)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu)

    def _build_tabs(self):
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=8, pady=8)
        self._build_dashboard()
        self._build_team_tab()
        self._build_tasks_tab()
        self._build_results_tab()

    # --------------------------------------------------------- dashboard
    def _build_dashboard(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Dashboard")

        title = tk.Label(tab, text="FairShare Planner", bg=BG, fg=FG,
                         font=("Segoe UI", 22, "bold"))
        title.pack(pady=(18, 2))
        tk.Label(tab, text="A*-based fair task allocation for student team projects",
                 bg=BG, fg=ACCENT, font=("Segoe UI", 11)).pack()

        cards = ttk.Frame(tab)
        cards.pack(pady=18)
        self.card_members = self._card(cards, 0, "Members")
        self.card_tasks = self._card(cards, 1, "Open tasks")
        self.card_hours = self._card(cards, 2, "Total hours")
        self.card_capacity = self._card(cards, 3, "Weekly capacity")

        row = ttk.Frame(tab)
        row.pack(pady=8)
        ttk.Button(row, text="Load Scenario 1 (3x6)",
                   command=lambda: self.load_scenario(1)).pack(side="left", padx=4)
        ttk.Button(row, text="Load Scenario 2 (chain)",
                   command=lambda: self.load_scenario(2)).pack(side="left", padx=4)
        ttk.Button(row, text="Load Scenario 3 (re-plan)",
                   command=lambda: self.load_scenario(3)).pack(side="left", padx=4)

        row2 = ttk.Frame(tab)
        row2.pack(pady=8)
        ttk.Button(row2, text="Run A* allocation",
                   command=lambda: self.run_allocation("astar")).pack(side="left", padx=4)
        ttk.Button(row2, text="Compare A* vs Greedy",
                   command=self.run_compare).pack(side="left", padx=4)

        self.dash_status = tk.Label(tab, text="", bg=BG, fg=GOOD,
                                    font=("Segoe UI", 10))
        self.dash_status.pack(pady=6)

    def _card(self, parent, column, label):
        frame = tk.Frame(parent, bg=PANEL, padx=22, pady=14)
        frame.grid(row=0, column=column, padx=8)
        value = tk.Label(frame, text="0", bg=PANEL, fg=FG,
                         font=("Segoe UI", 20, "bold"))
        value.pack()
        tk.Label(frame, text=label, bg=PANEL, fg=ACCENT,
                 font=("Segoe UI", 10)).pack()
        return value

    def refresh_dashboard(self):
        open_tasks = [t for t in self.tasks if t.status != "done"]
        self.card_members.config(text=str(len(self.members)))
        self.card_tasks.config(text=str(len(open_tasks)))
        self.card_hours.config(
            text=f"{sum(t.estimated_hours for t in open_tasks):.0f} h")
        self.card_capacity.config(
            text=f"{sum(m.weekly_hours for m in self.members):.0f} h/wk")

    # ------------------------------------------------------------ members
    def _build_team_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Team")

        self.member_tree = ttk.Treeview(
            tab, columns=("hours", "skills"), show="headings", height=8)
        self.member_tree.heading("hours", text="Weekly hours")
        self.member_tree.heading("skills", text="Skills (1-5)")
        self.member_tree.column("hours", width=110, anchor="center")
        self.member_tree.pack(fill="x", padx=8, pady=8)
        self._member_tree_headings()

        form = ttk.Frame(tab)
        form.pack(fill="x", padx=8, pady=4)
        ttk.Label(form, text="Name").grid(row=0, column=0, sticky="w")
        self.m_name = ttk.Entry(form, width=20)
        self.m_name.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Weekly hours").grid(row=0, column=2, sticky="w")
        self.m_hours = ttk.Entry(form, width=8)
        self.m_hours.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Skills e.g. research:4, writing:3").grid(row=1, column=0, sticky="w")
        self.m_skills = ttk.Entry(form, width=40)
        self.m_skills.grid(row=1, column=1, columnspan=3, sticky="w", padx=4)

        buttons = ttk.Frame(tab)
        buttons.pack(pady=6)
        ttk.Button(buttons, text="Add member", command=self.add_member).pack(side="left", padx=4)
        ttk.Button(buttons, text="Delete selected", command=self.delete_member).pack(side="left", padx=4)

    def _member_tree_headings(self):
        self.member_tree.heading("#0", text="Name")
        self.member_tree["show"] = "tree headings"
        self.member_tree.column("#0", width=160)

    def refresh_members(self):
        self.member_tree.delete(*self.member_tree.get_children())
        for m in self.members:
            skills = ", ".join(f"{k}:{v}" for k, v in m.skills.items())
            self.member_tree.insert("", "end", text=m.name,
                                    values=(m.weekly_hours, skills))
        self.refresh_dashboard()

    def add_member(self):
        try:
            hours = float(self.m_hours.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Weekly hours must be a number.")
            return
        try:
            member = Member(self.m_name.get().strip(),
                            _parse_skills(self.m_skills.get()), hours)
            validate_member(member, [m.name for m in self.members])
        except ValidationError as e:
            messagebox.showerror("Invalid member", str(e))
            return
        self.members.append(member)
        self.refresh_members()
        self.m_name.delete(0, "end")
        self.m_hours.delete(0, "end")
        self.m_skills.delete(0, "end")

    def delete_member(self):
        selected = self.member_tree.selection()
        if not selected:
            return
        name = self.member_tree.item(selected[0], "text")
        self.members = [m for m in self.members if m.name != name]
        self.refresh_members()

    # -------------------------------------------------------------- tasks
    def _build_tasks_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Tasks")

        self.task_tree = ttk.Treeview(
            tab, columns=("hours", "deadline", "skill", "deps", "status"),
            show="tree headings", height=9)
        self.task_tree.heading("#0", text="Task")
        self.task_tree.heading("hours", text="Hours")
        self.task_tree.heading("deadline", text="Deadline (day)")
        self.task_tree.heading("skill", text="Required skill")
        self.task_tree.heading("deps", text="Dependencies")
        self.task_tree.heading("status", text="Status")
        self.task_tree.column("#0", width=150)
        for col in ("hours", "deadline"):
            self.task_tree.column(col, width=90, anchor="center")
        self.task_tree.pack(fill="x", padx=8, pady=8)

        form = ttk.Frame(tab)
        form.pack(fill="x", padx=8, pady=4)
        ttk.Label(form, text="Name").grid(row=0, column=0, sticky="w")
        self.t_name = ttk.Entry(form, width=18)
        self.t_name.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Hours").grid(row=0, column=2, sticky="w")
        self.t_hours = ttk.Entry(form, width=7)
        self.t_hours.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Deadline day").grid(row=0, column=4, sticky="w")
        self.t_deadline = ttk.Entry(form, width=7)
        self.t_deadline.grid(row=0, column=5, padx=4)
        ttk.Label(form, text="Skill category").grid(row=1, column=0, sticky="w")
        self.t_category = ttk.Entry(form, width=14)
        self.t_category.grid(row=1, column=1, padx=4, sticky="w")
        ttk.Label(form, text=f"Level {SKILL_MIN}-{SKILL_MAX}").grid(row=1, column=2, sticky="w")
        self.t_level = ttk.Entry(form, width=7)
        self.t_level.grid(row=1, column=3, padx=4)
        ttk.Label(form, text="Depends on (comma)").grid(row=1, column=4, sticky="w")
        self.t_deps = ttk.Entry(form, width=18)
        self.t_deps.grid(row=1, column=5, padx=4)
        ttk.Label(form, text="Status").grid(row=2, column=0, sticky="w")
        self.t_status = ttk.Combobox(form, values=TASK_STATUSES,
                                     state="readonly", width=12)
        self.t_status.set("pending")
        self.t_status.grid(row=2, column=1, padx=4, sticky="w")

        buttons = ttk.Frame(tab)
        buttons.pack(pady=6)
        ttk.Button(buttons, text="Add task", command=self.add_task).pack(side="left", padx=4)
        ttk.Button(buttons, text="Update status of selected",
                   command=self.update_task_status).pack(side="left", padx=4)
        ttk.Button(buttons, text="Delete selected", command=self.delete_task).pack(side="left", padx=4)

    def refresh_tasks(self):
        self.task_tree.delete(*self.task_tree.get_children())
        for t in self.tasks:
            self.task_tree.insert(
                "", "end", text=t.name,
                values=(t.estimated_hours, t.deadline_day,
                        f"{t.required_skill_category}:{t.required_skill_level}",
                        ", ".join(t.dependencies) or "-", t.status))
        self.refresh_dashboard()

    def add_task(self):
        try:
            hours = float(self.t_hours.get())
            deadline = float(self.t_deadline.get())
            level = int(self.t_level.get())
        except ValueError:
            messagebox.showerror("Invalid input",
                                 "Hours, deadline and level must be numbers.")
            return
        task = Task(self.t_name.get().strip(), hours, deadline,
                    self.t_category.get().strip() or "general", level,
                    _parse_dependencies(self.t_deps.get()), self.t_status.get())
        try:
            validate_task(task, [t.name for t in self.tasks])
        except ValidationError as e:
            messagebox.showerror("Invalid task", str(e))
            return
        self.tasks.append(task)
        self.refresh_tasks()
        for entry in (self.t_name, self.t_hours, self.t_deadline,
                      self.t_category, self.t_level, self.t_deps):
            entry.delete(0, "end")

    def update_task_status(self):
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showinfo("Select a task", "Select a task in the table first.")
            return
        name = self.task_tree.item(selected[0], "text")
        new_status = self.t_status.get()
        for t in self.tasks:
            if t.name == name:
                t.status = new_status
        self.refresh_tasks()

    def delete_task(self):
        selected = self.task_tree.selection()
        if not selected:
            return
        name = self.task_tree.item(selected[0], "text")
        self.tasks = [t for t in self.tasks if t.name != name]
        for t in self.tasks:
            t.dependencies = [d for d in t.dependencies if d != name]
        self.refresh_tasks()

    # ------------------------------------------------------------ results
    def _build_results_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Allocation & Charts")

        controls = ttk.Frame(tab)
        controls.pack(fill="x", padx=8, pady=6)
        ttk.Button(controls, text="Run A*",
                   command=lambda: self.run_allocation("astar")).pack(side="left", padx=4)
        ttk.Button(controls, text="Run Greedy",
                   command=lambda: self.run_allocation("greedy")).pack(side="left", padx=4)
        ttk.Button(controls, text="Compare A* vs Greedy",
                   command=self.run_compare).pack(side="left", padx=4)
        ttk.Label(controls, text="  Re-plan from day:").pack(side="left")
        self.replan_day = ttk.Entry(controls, width=6)
        self.replan_day.insert(0, "5")
        self.replan_day.pack(side="left", padx=4)
        ttk.Button(controls, text="Re-plan (freeze done)",
                   command=self.run_replan).pack(side="left", padx=4)

        self.result_tree = ttk.Treeview(
            tab, columns=("member", "finish", "deadline", "mismatch", "late"),
            show="tree headings", height=8)
        self.result_tree.heading("#0", text="Task")
        self.result_tree.heading("member", text="Member")
        self.result_tree.heading("finish", text="Finish day")
        self.result_tree.heading("deadline", text="Deadline")
        self.result_tree.heading("mismatch", text="Mismatch")
        self.result_tree.heading("late", text="Days late")
        self.result_tree.column("#0", width=180)
        for col in ("member", "finish", "deadline", "mismatch", "late"):
            self.result_tree.column(col, width=100, anchor="center")
        self.result_tree.pack(fill="x", padx=8, pady=6)

        self.result_status = tk.Label(tab, text="", bg=BG, fg=FG,
                                      font=("Segoe UI", 10), justify="left")
        self.result_status.pack(anchor="w", padx=10)

        charts = ttk.Frame(tab)
        charts.pack(fill="both", expand=True, padx=8, pady=6)
        self.workload_canvas = tk.Canvas(charts, bg=PANEL, height=190,
                                         highlightthickness=0)
        self.workload_canvas.pack(side="left", fill="both", expand=True, padx=4)
        self.compare_canvas = tk.Canvas(charts, bg=PANEL, height=190,
                                        highlightthickness=0)
        self.compare_canvas.pack(side="left", fill="both", expand=True, padx=4)

    def run_allocation(self, method):
        try:
            validate_project(self.members, self.tasks)
        except ValidationError as e:
            messagebox.showerror("Cannot allocate", str(e))
            return
        try:
            out = allocate(self.members, self.tasks, method)
        except RuntimeError as e:
            messagebox.showerror("No plan", str(e))
            return
        self.last_plan = out["plan"]
        self._show_breakdown(out["breakdown"], method.upper(),
                             out["result"].expanded, out["result"].elapsed)
        fair = fairness(self.members, out["plan"], self.tasks)
        self._draw_workload_chart(fair)
        self.tabs.select(3)

    def _show_breakdown(self, breakdown, label, expanded, elapsed):
        self.result_tree.delete(*self.result_tree.get_children())
        for row in breakdown["rows"]:
            self.result_tree.insert(
                "", "end", text=row["task"],
                values=(row["member"], row["finish_day"], row["deadline_day"],
                        row["mismatch"], row["days_late"]))
        self.result_status.config(
            text=f"{label}: cost g = {breakdown['g']}   "
                 f"(mismatch {breakdown['mismatch_total']}, "
                 f"lateness {breakdown['lateness_total']} d, "
                 f"overload^2 {breakdown['overload_total']})   "
                 f"nodes expanded {expanded}, time {elapsed:.3f}s")

    def run_compare(self):
        try:
            validate_project(self.members, self.tasks)
        except ValidationError as e:
            messagebox.showerror("Cannot compare", str(e))
            return
        comp = compare(self.members, self.tasks)
        self.last_compare = comp
        a, g = comp["astar"], comp["greedy"]
        self.result_status.config(
            text=f"A*: cost {a['cost']:.2f} (expanded {a['expanded']}, "
                 f"{a['elapsed']:.3f}s)    Greedy: cost {g['cost']:.2f} "
                 f"(expanded {g['expanded']}, {g['elapsed']:.3f}s)    "
                 f"gap {comp['optimal_gap']:.2f}")
        self._draw_compare_chart(a["cost"], g["cost"])
        self.tabs.select(3)

    def run_replan(self):
        try:
            day = float(self.replan_day.get())
        except ValueError:
            messagebox.showerror("Invalid day", "Re-plan day must be a number.")
            return
        try:
            validate_project(self.members, self.tasks)
        except ValidationError as e:
            messagebox.showerror("Cannot re-plan", str(e))
            return
        try:
            out = replan(self.members, self.tasks, day)
        except RuntimeError as e:
            messagebox.showerror("No plan", str(e))
            return
        self.last_plan = out["plan"]
        self._show_breakdown(out["breakdown"],
                             f"RE-PLAN from day {day:g} "
                             f"(frozen: {', '.join(out['frozen']) or 'none'})",
                             out["result"].expanded, out["result"].elapsed)
        self.tabs.select(3)

    # ------------------------------------------------------------- charts
    def _draw_workload_chart(self, fair):
        c = self.workload_canvas
        c.delete("all")
        c.create_text(10, 8, anchor="nw", text="Workload per member (hours)",
                      fill=FG, font=("Segoe UI", 10, "bold"))
        hours = fair["hours"]
        if not hours:
            return
        max_h = max(hours.values()) or 1
        width = c.winfo_width() or 460
        bar_w = min(70, (width - 60) / max(1, len(hours)) - 12)
        x = 40
        for name, h in hours.items():
            height = 130 * (h / max_h)
            c.create_rectangle(x, 165 - height, x + bar_w, 165,
                               fill=ACCENT, outline="")
            c.create_text(x + bar_w / 2, 172, text=name, fill=FG,
                          font=("Segoe UI", 9))
            c.create_text(x + bar_w / 2, 158 - height, text=f"{h:g}",
                          fill=WARN, font=("Segoe UI", 9, "bold"))
            x += bar_w + 12
        c.create_text(10, 30, anchor="nw",
                      text=f"mean {fair['mean']} h   stdev {fair['stdev']}   "
                           f"utilization: " + ", ".join(
                               f"{k} {v}%" for k, v in fair["utilization_pct"].items()),
                      fill=GOOD, font=("Segoe UI", 9))

    def _draw_compare_chart(self, astar_cost, greedy_cost):
        c = self.compare_canvas
        c.delete("all")
        c.create_text(10, 8, anchor="nw", text="Plan cost: A* vs Greedy",
                      fill=FG, font=("Segoe UI", 10, "bold"))
        max_c = max(astar_cost, greedy_cost, 1)
        for i, (label, cost, color) in enumerate(
                (("A*", astar_cost, ACCENT), ("Greedy", greedy_cost, WARN))):
            height = 130 * (cost / max_c)
            x = 90 + i * 130
            c.create_rectangle(x, 165 - height, x + 70, 165, fill=color, outline="")
            c.create_text(x + 35, 172, text=label, fill=FG, font=("Segoe UI", 9))
            c.create_text(x + 35, 158 - height, text=f"{cost:.1f}",
                          fill=FG, font=("Segoe UI", 9, "bold"))

    # -------------------------------------------------------------- data
    def save_json(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        save_project(path, self.members, self.tasks)
        self.dash_status.config(text=f"Saved to {path}")

    def load_json(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            self.members, self.tasks = load_project(path)
            validate_project(self.members, self.tasks)
        except (ValidationError, KeyError, ValueError) as e:
            messagebox.showerror("Load failed", str(e))
            return
        self.refresh_members()
        self.refresh_tasks()
        self.dash_status.config(text=f"Loaded {path}")

    def load_scenario(self, number):
        if number == 1:
            self.members, self.tasks = scenario_1()
            note = "Scenario 1 loaded: 3 members, 6 tasks, 36 h, 14 h capacity each."
        elif number == 2:
            self.members, self.tasks = scenario_2()
            note = "Scenario 2 loaded: Design Survey -> Collect Data -> Write Report."
        else:
            self.members, self.tasks, day, who, lost = scenario_3()
            for m in self.members:
                if m.name == who:
                    m.weekly_hours -= lost
            self.replan_day.delete(0, "end")
            self.replan_day.insert(0, str(int(day)))
            note = (f"Scenario 3 loaded: 2 tasks done, {who} now has "
                    f"{14 - lost:.0f} h/week. Press 'Re-plan (freeze done)'.")
        self.refresh_members()
        self.refresh_tasks()
        self.dash_status.config(text=note)


def run_app():
    app = FairShareApp()
    app.mainloop()
