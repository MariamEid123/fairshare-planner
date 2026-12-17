"""Tkinter desktop interface for FairShare Planner."""

import copy
import os
import threading
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from cost_function import cost_breakdown
from data_manager import (load_project, save_project, scenario_1, scenario_2,
                          scenario_3)
from models import Member, Task, TASK_STATUSES, PROJECT_START, format_day
from scheduler import allocate, compare, fairness, replan
from validator import (ValidationError, validate_member, validate_project,
                       validate_dependencies, validate_task)


COLORS = {
    "primary": "#3448A5",
    "accent": "#7567D8",
    "background": "#F5F6FA",
    "surface": "#FFFFFF",
    "text": "#20243A",
    "muted": "#858BA3",
    "success": "#24A47A",
    "warning": "#E9A23B",
    "danger": "#E05D65",
    "border": "#E5E8F0",
}

TASK_TEMPLATES = (
    "Requirements Analysis",
    "Research",
    "UI/UX Design",
    "Coding / Implementation",
    "Algorithm Development",
    "Unit Testing",
    "Integration Testing",
    "Debugging",
    "Documentation",
    "Writing Report",
    "Presentation Preparation",
    "Final Review",
    "Deployment",
)
CUSTOM_TASK = "Custom Task"
TASK_SKILLS = (
    "Writing",
    "Design",
    "Programming",
    "Python",
    "GUI Development",
    "UI/UX Design",
    "Algorithm Design",
    "Testing",
    "Unit Testing",
    "Debugging",
    "Documentation",
    "Research",
    "Data Analysis",
    "Presentation",
    "Git / Version Control",
)


def _parse_deadline(text):
    """Accept a project-day number or the day/month date shown in the task list."""
    text = text.strip()
    try:
        return float(text)
    except ValueError:
        pass

    error_message = (
        "Enter a project day or a date in day/month format, such as 8/12.")
    try:
        day, month = (int(piece.strip()) for piece in text.split("/"))
        date(2000, month, day)
    except ValueError as error:
        raise ValueError(error_message) from error

    for year in range(PROJECT_START.year, PROJECT_START.year + 5):
        try:
            deadline = date(year, month, day)
        except ValueError:
            continue
        if deadline >= PROJECT_START:
            return float((deadline - PROJECT_START).days)
    raise ValueError(error_message)


def _status_text(row):
    """Short text for one row of the plan: on time / late / no skill."""
    parts = []
    if row["days_late"] > 0:
        parts.append(f"late {row['days_late']:g} d")
    if row["mismatch"]:
        parts.append("no skill")
    return ", ".join(parts) or "on time"


def _search_popup(anchor, title, width, height):
    popup = tk.Toplevel(anchor.winfo_toplevel())
    popup.title(title)
    popup.transient(anchor.winfo_toplevel())
    popup.resizable(False, False)
    popup.update_idletasks()
    x = min(anchor.winfo_rootx(),
            anchor.winfo_screenwidth() - width)
    y = anchor.winfo_rooty() + anchor.winfo_height()
    if y + height > anchor.winfo_screenheight():
        y = anchor.winfo_rooty() - height
    popup.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
    popup.grab_set()
    return popup


class SearchableChoice(ttk.Frame):
    def __init__(self, parent, options, value="", on_change=None):
        super().__init__(parent)
        self.options = tuple(options)
        self.value = ""
        self.on_change = on_change
        self.value_var = tk.StringVar()
        ttk.Button(self, textvariable=self.value_var,
                   command=self._open_picker).pack(fill="x")
        self.set(value)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value if value in self.options else ""
        self.value_var.set(self.value or "Choose a task template")

    def _open_picker(self):
        popup = _search_popup(self, "Choose task template", 380, 390)
        content = ttk.Frame(popup, padding=12)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Search task templates").pack(anchor="w")
        search = ttk.Entry(content)
        search.pack(fill="x", pady=(4, 8))
        list_frame = ttk.Frame(content)
        list_frame.pack(fill="both", expand=True)
        listbox = tk.Listbox(
            list_frame, exportselection=False, height=12,
            font=("Segoe UI", 10), foreground=COLORS["text"],
            selectbackground=COLORS["primary"], selectforeground="#FFFFFF",
            highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        visible = []

        def render(*_):
            term = search.get().strip().casefold()
            visible[:] = [option for option in self.options
                          if term in option.casefold()]
            listbox.delete(0, "end")
            for option in visible:
                listbox.insert("end", option)

        def choose(_event=None):
            selected = listbox.curselection()
            if selected:
                value = visible[selected[0]]
                self.set(value)
                if self.on_change:
                    self.on_change(value)
                popup.destroy()
                self.focus_set()

        search.bind("<KeyRelease>", render)
        listbox.bind("<Double-Button-1>", choose)
        listbox.bind("<Return>", choose)
        search.bind("<Return>", lambda _event: listbox.focus_set())
        buttons = ttk.Frame(content)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Cancel",
                   command=popup.destroy).pack(side="right")
        ttk.Button(buttons, text="Select", command=choose).pack(
            side="right", padx=(0, 8))
        render()
        search.focus_set()


class SearchableMultiSelect(ttk.Frame):
    def __init__(self, parent, options, selected=(), button_text="Select"):
        super().__init__(parent)
        self.options = list(options)
        self.selected = []
        self.button_text = button_text
        self.summary_var = tk.StringVar()
        ttk.Button(self, text=button_text,
                   command=self._open_picker).pack(fill="x")
        ttk.Label(self, textvariable=self.summary_var, wraplength=570,
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        self.set(selected)

    def get(self):
        return list(self.selected)

    def set(self, values):
        selected = set(values)
        self.selected = [option for option in self.options
                         if option in selected]
        self.summary_var.set(
            ", ".join(self.selected) if self.selected else "None selected")

    def set_options(self, options):
        self.options = list(options)
        self.set(self.selected)

    def _open_picker(self):
        popup = _search_popup(self, self.button_text, 390, 370)
        content = ttk.Frame(popup, padding=12)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text=f"Search {self.button_text.lower()}").pack(
            anchor="w")
        search = ttk.Entry(content)
        search.pack(fill="x", pady=(4, 8))
        list_frame = ttk.Frame(content)
        list_frame.pack(fill="both", expand=True)
        listbox = tk.Listbox(
            list_frame, selectmode="multiple", exportselection=False,
            height=10, font=("Segoe UI", 10), foreground=COLORS["text"],
            selectbackground=COLORS["primary"], selectforeground="#FFFFFF",
            highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        visible = []
        working = set(self.selected)

        def capture_visible_selection(_event=None):
            selected_indices = set(listbox.curselection())
            for index, option in enumerate(visible):
                if index in selected_indices:
                    working.add(option)
                else:
                    working.discard(option)

        def render(*_):
            capture_visible_selection()
            term = search.get().strip().casefold()
            visible[:] = [option for option in self.options
                          if term in option.casefold()]
            listbox.delete(0, "end")
            for index, option in enumerate(visible):
                listbox.insert("end", option)
                if option in working:
                    listbox.selection_set(index)

        def clear():
            capture_visible_selection()
            working.clear()
            visible.clear()
            listbox.delete(0, "end")
            render()

        def finish():
            capture_visible_selection()
            self.set([option for option in self.options
                      if option in working])
            popup.destroy()
            self.focus_set()

        search.bind("<KeyRelease>", render)
        listbox.bind("<<ListboxSelect>>", capture_visible_selection)
        listbox.bind("<Escape>", lambda _event: popup.destroy())
        buttons = ttk.Frame(content)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Cancel",
                   command=popup.destroy).pack(side="right")
        ttk.Button(buttons, text="Done", command=finish).pack(
            side="right", padx=(0, 8))
        ttk.Button(buttons, text="Clear", command=clear).pack(
            side="left")
        render()
        search.focus_set()


class TaskEditorDialog(tk.Toplevel):
    def __init__(self, parent, task=None):
        super().__init__(parent)
        self.parent_app = parent
        self.original_task = task
        self.original_name = task.name if task else None
        task_name = task.name if task else ""
        template = task_name if task_name in TASK_TEMPLATES else CUSTOM_TASK

        self.title("Edit task" if task else "Add task")
        self.geometry("700x690")
        self.minsize(650, 620)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.grab_set()

        content = ttk.Frame(self, padding=20)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content, text="Edit task" if task else "Add task",
            style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(
            content,
            text="Choose a task template, required skills, and prerequisites.",
            style="Muted.TLabel").pack(anchor="w", pady=(3, 12))

        name_box = ttk.LabelFrame(
            content, text="Task name", style="Section.TLabelframe",
            padding=10)
        name_box.pack(fill="x", pady=(0, 8))
        self.template_choice = SearchableChoice(
            name_box, TASK_TEMPLATES + (CUSTOM_TASK,), value=template,
            on_change=self._template_changed)
        self.template_choice.pack(fill="x")
        self.custom_name_frame = ttk.Frame(name_box)
        ttk.Label(self.custom_name_frame, text="Custom task name").pack(
            anchor="w")
        self.custom_name_entry = ttk.Entry(self.custom_name_frame)
        self.custom_name_entry.pack(fill="x", pady=(3, 0))
        self.custom_name_entry.insert(0, task_name if template == CUSTOM_TASK else "")
        self._template_changed(template)

        detail_row = ttk.Frame(content)
        detail_row.pack(fill="x", pady=6)
        for column in (0, 1):
            detail_row.columnconfigure(column, weight=1, uniform="task-details")
        hours_frame, self.hours_entry = self._entry_field(
            detail_row, "Required hours", task.estimated_hours if task else "")
        hours_frame.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        done_frame, self.hours_done_entry = self._entry_field(
            detail_row, "Hours done", task.hours_done if task else "0")
        done_frame.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        schedule_row = ttk.Frame(content)
        schedule_row.pack(fill="x", pady=6)
        for column in (0, 1):
            schedule_row.columnconfigure(column, weight=1, uniform="task-details")
        deadline_frame, self.deadline_entry = self._entry_field(
            schedule_row, "Deadline (project day or date)",
            task.deadline_day if task else "")
        deadline_frame.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        status_frame = ttk.Frame(schedule_row)
        status_frame.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ttk.Label(status_frame, text="Status").pack(anchor="w")
        self.status_choice = ttk.Combobox(
            status_frame, values=TASK_STATUSES, state="readonly")
        self.status_choice.set(task.status if task else "pending")
        self.status_choice.pack(fill="x", pady=(3, 0))

        skills_box = ttk.LabelFrame(
            content, text="Skills needed", style="Section.TLabelframe",
            padding=10)
        skills_box.pack(fill="x", pady=6)
        skill_options = list(task.required_skills) if task else []
        existing_skill_keys = {skill.casefold() for skill in skill_options}
        skill_options.extend(
            skill for skill in TASK_SKILLS
            if skill.casefold() not in existing_skill_keys)
        self.skills_choice = SearchableMultiSelect(
            skills_box, skill_options,
            selected=task.required_skills if task else (),
            button_text="Select skills")
        self.skills_choice.pack(fill="x")

        dependency_box = ttk.LabelFrame(
            content, text="Dependencies", style="Section.TLabelframe",
            padding=10)
        dependency_box.pack(fill="x", pady=6)
        self.dependencies_choice = SearchableMultiSelect(
            dependency_box, self._available_dependencies(),
            selected=task.dependencies if task else (),
            button_text="Select dependencies")
        self.dependencies_choice.pack(fill="x")

        buttons = ttk.Frame(content)
        buttons.pack(fill="x", side="bottom", pady=(12, 0))
        ttk.Button(buttons, text="Cancel",
                   command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save task", style="Accent.TButton",
                   command=self._save).pack(side="right", padx=(0, 8))

        self.update_idletasks()
        width, height = self.winfo_width(), self.winfo_height()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        x = max(0, min(x, self.winfo_screenwidth() - width))
        y = max(0, min(y, self.winfo_screenheight() - height))
        self.geometry(f"+{x}+{y}")
        self.focus_set()

    @staticmethod
    def _entry_field(parent, label, value):
        frame = ttk.Frame(parent)
        ttk.Label(frame, text=label).pack(anchor="w")
        entry = ttk.Entry(frame)
        entry.pack(fill="x", pady=(3, 0))
        if value != "":
            entry.insert(0, str(value))
        return frame, entry

    def _template_changed(self, value):
        if value == CUSTOM_TASK:
            self.custom_name_frame.pack(fill="x", pady=(8, 0))
        else:
            self.custom_name_frame.pack_forget()

    def _available_dependencies(self):
        if not self.original_task:
            return [task.name for task in self.parent_app.tasks]

        blocked = {self.original_name}
        changed = True
        while changed:
            changed = False
            for task in self.parent_app.tasks:
                if (task.name not in blocked
                        and any(dep in blocked for dep in task.dependencies)):
                    blocked.add(task.name)
                    changed = True
        return [task.name for task in self.parent_app.tasks
                if task.name not in blocked]

    def _read_task(self):
        template = self.template_choice.get()
        if not template:
            raise ValidationError("Choose a task template or Custom Task.")
        name = (self.custom_name_entry.get().strip()
                if template == CUSTOM_TASK else template)
        skills = self.skills_choice.get()
        return Task(
            name=name,
            estimated_hours=float(self.hours_entry.get()),
            deadline_day=_parse_deadline(self.deadline_entry.get()),
            required_skill=skills[0] if skills else "",
            required_skills=skills,
            dependencies=self.dependencies_choice.get(),
            status=self.status_choice.get(),
            hours_done=float(self.hours_done_entry.get() or 0),
        )

    def _save(self):
        try:
            task = self._read_task()
        except ValueError as error:
            messagebox.showerror("Task", str(error), parent=self)
            return
        if self.parent_app.save_task(task, self.original_task, self):
            self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FairShare Planner")
        self.geometry("1280x820")
        self.minsize(1000, 680)
        self.configure(background=COLORS["background"])

        self.members, self.tasks = scenario_1()
        self.previous_plan = None
        self.busy = False
        self.answer = None
        self.displayed_plan = None
        self.project_name = tk.StringVar(value="Scenario 1")
        self.current_project_key = "Scenario 1"
        self.status = tk.StringVar(value="Ready")
        self.project_states = {
            "Scenario 1": self._make_project_state(
                self.members, self.tasks, None, "5", "Scenario 1")
        }

        self._configure_styles()
        self.build_shell()
        self.build_dashboard_page()
        self.build_members_page()
        self.build_tasks_page()
        self.build_plan_page()
        self.build_results_page()
        self.show_page("Dashboard")
        self.refresh_members()
        self.refresh_tasks()

    # ------------------------------------------------------------------ layout
    def _configure_styles(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure(".", font=("Segoe UI", 10), foreground=COLORS["text"])
        style.configure("TFrame", background=COLORS["background"])
        style.configure("Surface.TFrame", background=COLORS["surface"])
        style.configure("TLabel", background=COLORS["background"],
                        foreground=COLORS["text"])
        style.configure("Muted.TLabel", foreground=COLORS["muted"])
        style.configure("HeaderTitle.TLabel", font=("Segoe UI", 18, "bold"),
                        foreground=COLORS["text"])
        style.configure("HeaderSubtitle.TLabel", font=("Segoe UI", 9),
                        foreground=COLORS["muted"])
        style.configure("PageTitle.TLabel", font=("Segoe UI", 20, "bold"),
                        foreground=COLORS["text"])
        style.configure("CardTitle.TLabel", font=("Segoe UI", 10, "bold"))
        style.configure("Metric.TLabel", font=("Segoe UI", 23, "bold"),
                        foreground=COLORS["primary"])
        style.configure("Section.TLabelframe", background=COLORS["surface"],
                        bordercolor=COLORS["border"], relief="solid")
        style.configure("Section.TLabelframe.Label",
                        background=COLORS["surface"], foreground=COLORS["text"],
                        font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=(12, 7), background=COLORS["surface"])
        style.map("TButton", foreground=[("disabled", COLORS["muted"])])
        style.configure("Accent.TButton", padding=(13, 8),
                        background=COLORS["primary"], foreground="#FFFFFF",
                        font=("Segoe UI", 10, "bold"), borderwidth=0)
        style.map("Accent.TButton",
                  background=[("active", "#293B91"), ("pressed", "#293B91")],
                  foreground=[("active", "#FFFFFF")])
        style.configure("Danger.TButton", padding=(12, 7),
                        foreground=COLORS["danger"])
        style.configure("Treeview", background=COLORS["surface"],
                        fieldbackground=COLORS["surface"],
                        foreground=COLORS["text"], rowheight=32,
                        bordercolor=COLORS["border"], relief="flat")
        style.configure("Treeview.Heading", background="#EEF0F7",
                        foreground=COLORS["muted"],
                        font=("Segoe UI", 9, "bold"), padding=(8, 8))
        style.map("Treeview", background=[("selected", "#E6E9FB")],
                  foreground=[("selected", COLORS["text"])])
        style.configure("Horizontal.TProgressbar", troughcolor="#E9EBF3",
                        background=COLORS["accent"], bordercolor="#E9EBF3",
                        lightcolor=COLORS["accent"], darkcolor=COLORS["accent"])

    def build_shell(self):
        header = ttk.Frame(self, style="Surface.TFrame", padding=(24, 14))
        header.pack(fill="x")
        header.columnconfigure(1, weight=1)

        title_box = ttk.Frame(header, style="Surface.TFrame")
        title_box.grid(row=0, column=0, sticky="w")
        ttk.Label(title_box, text="FairShare Planner",
                  style="HeaderTitle.TLabel").pack(anchor="w")
        ttk.Label(title_box, text="TEAM WORKLOAD OPTIMIZATION",
                  style="HeaderSubtitle.TLabel").pack(anchor="w", pady=(1, 0))

        project_box = ttk.Frame(header, style="Surface.TFrame")
        project_box.grid(row=0, column=1, sticky="e", padx=20)
        ttk.Label(project_box, text="CURRENT PROJECT",
                  style="HeaderSubtitle.TLabel").pack(anchor="w")
        ttk.Label(project_box, textvariable=self.project_name,
                  style="CardTitle.TLabel").pack(anchor="w", pady=(2, 0))

        self.scenario_combo = ttk.Combobox(
            header, state="readonly", width=17,
            values=("Scenario 1", "Scenario 2", "Scenario 3", "Loaded project"))
        self.scenario_combo.set("Scenario 1")
        self.scenario_combo.grid(row=0, column=2, padx=(0, 10), sticky="e")
        self.scenario_combo.bind("<<ComboboxSelected>>", self._scenario_selected)
        ttk.Button(header, text="Open file", command=self.open_file).grid(
            row=0, column=3, padx=(0, 8))
        ttk.Button(header, text="Save file", command=self.save_file,
                   style="Accent.TButton").grid(row=0, column=4)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(body, bg="#202B58", width=218)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.content = ttk.Frame(body, padding=(26, 22))
        self.content.pack(side="left", fill="both", expand=True)

        tk.Label(self.sidebar, text="WORKSPACE", bg="#202B58", fg="#AEB7DF",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(
                     fill="x", padx=22, pady=(28, 12))
        self.page_buttons = {}
        for page in ("Dashboard", "Team Members", "Task Management",
                     "Project Plan", "Optimization Results"):
            button = tk.Label(
                self.sidebar, text=page, anchor="w", padx=18, pady=11,
                cursor="hand2", font=("Segoe UI", 10))
            button.bind("<Button-1>",
                        lambda _event, name=page: self.show_page(name))
            button.pack(fill="x", padx=10, pady=2)
            self.page_buttons[page] = button

        footer = ttk.Frame(self, style="Surface.TFrame", padding=(20, 7))
        footer.pack(fill="x", side="bottom")
        ttk.Label(footer, text="FAIRSHARE PLANNER",
                  style="HeaderSubtitle.TLabel").pack(side="left")
        ttk.Label(footer, textvariable=self.status,
                  style="Muted.TLabel").pack(side="right")

        self.pages = {}
        for name in ("Dashboard", "Team Members", "Task Management",
                     "Project Plan", "Optimization Results"):
            page = ttk.Frame(self.content)
            self.pages[name] = page

    def show_page(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        for page_name, button in self.page_buttons.items():
            selected = page_name == name
            button.configure(
                bg="#3448A5" if selected else "#202B58",
                fg="#FFFFFF" if selected else "#D7DCF2")

    def _page_heading(self, parent, title, subtitle):
        heading = ttk.Frame(parent)
        heading.pack(fill="x", pady=(0, 18))
        ttk.Label(heading, text=title, style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(heading, text=subtitle, style="Muted.TLabel").pack(
            anchor="w", pady=(4, 0))

    def _make_tree(self, parent, columns, headings, widths, height=8):
        frame = ttk.Frame(parent, style="Surface.TFrame")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height)
        for column, heading, width in zip(columns, headings, widths):
            tree.heading(column, text=heading)
            tree.column(column, width=width, minwidth=60, anchor="w",
                        stretch=True)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal",
                                   command=tree.xview)
        tree.configure(yscrollcommand=vertical.set,
                       xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        return frame, tree

    def _card(self, parent, title, value, note, column):
        card = ttk.Frame(parent, style="Surface.TFrame", padding=(18, 15))
        card.grid(row=0, column=column, sticky="nsew", padx=5)
        ttk.Label(card, text=title.upper(), style="HeaderSubtitle.TLabel").pack(
            anchor="w")
        ttk.Label(card, textvariable=value, style="Metric.TLabel").pack(
            anchor="w", pady=(8, 1))
        ttk.Label(card, text=note, style="Muted.TLabel").pack(anchor="w")
        return card

    # ---------------------------------------------------------------- dashboard
    def build_dashboard_page(self):
        page = self.pages["Dashboard"]
        self._page_heading(page, "Dashboard",
                           "A quick overview of your team and current workload.")
        cards = ttk.Frame(page)
        cards.pack(fill="x", pady=(0, 18))
        for column in range(5):
            cards.columnconfigure(column, weight=1, uniform="metric")
        self.member_count = tk.StringVar(value="0")
        self.task_count = tk.StringVar(value="0")
        self.completed_count = tk.StringVar(value="0")
        self.pending_count = tk.StringVar(value="0")
        self.progress_value = tk.StringVar(value="0%")
        self._card(cards, "Team members", self.member_count, "People in this project", 0)
        self._card(cards, "Total tasks", self.task_count, "Tracked project tasks", 1)
        self._card(cards, "Completed", self.completed_count, "Tasks marked done", 2)
        self._card(cards, "Pending", self.pending_count, "Tasks not yet complete", 3)
        self._card(cards, "Progress", self.progress_value, "Overall completion", 4)

        self.dashboard_workload = ttk.LabelFrame(
            page, text="Team workload", style="Section.TLabelframe", padding=18)
        self.dashboard_workload.pack(fill="both", expand=True)
        ttk.Label(
            self.dashboard_workload,
            text="Planned task hours compared with each member's weekly availability.",
            style="Muted.TLabel").pack(anchor="w", pady=(0, 14))
        self.dashboard_workload_rows = ttk.Frame(
            self.dashboard_workload, style="Surface.TFrame")
        self.dashboard_workload_rows.pack(fill="x", anchor="n")
        self.dashboard_empty = ttk.Label(
            self.dashboard_workload,
            text="Add team members to see the workload overview.",
            style="Muted.TLabel")

    # --------------------------------------------------------------- team page
    def build_members_page(self):
        page = self.pages["Team Members"]
        self._page_heading(page, "Team members",
                           "Manage availability and skills for everyone on the team.")
        actions = ttk.Frame(page)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Add member", style="Accent.TButton",
                   command=self.add_member).pack(side="left")
        ttk.Button(actions, text="Update selected",
                   command=self.update_member).pack(side="left", padx=8)
        ttk.Button(actions, text="Delete selected", style="Danger.TButton",
                   command=self.delete_member).pack(side="left")

        table_card = ttk.LabelFrame(page, text="Team directory",
                                   style="Section.TLabelframe", padding=10)
        table_card.pack(fill="both", expand=True, pady=(0, 12))
        self.member_table_host = ttk.Frame(table_card, style="Surface.TFrame")
        self.member_table_host.pack(fill="both", expand=True)
        self.member_table_frame, self.member_table = self._make_tree(
            self.member_table_host, ("name", "hours", "skills"),
            ("Name", "Hours per week", "Skills"), (200, 150, 500), height=7)
        self.member_table_frame.pack(fill="both", expand=True)
        self.member_table_empty = ttk.Label(
            self.member_table_host,
            text="No team members yet. Add a member to get started.",
            style="Muted.TLabel", justify="center")
        self.member_table.bind("<<TreeviewSelect>>", self.fill_member_form)

        form = ttk.LabelFrame(page, text="Member details",
                              style="Section.TLabelframe", padding=12)
        form.pack(fill="x")
        form.columnconfigure(2, weight=1)
        self.m_name = self.make_entry(form, "Name", 22, 0)
        self.m_hours = self.make_entry(form, "Hours per week", 17, 1)
        ttk.Label(form, text="Skills").grid(
            row=0, column=2, sticky="w", padx=4)
        self.m_skills = SearchableMultiSelect(
            form, TASK_SKILLS, button_text="Select skills")
        self.m_skills.grid(
            row=1, column=2, padx=4, pady=(2, 5), sticky="ew")

    # --------------------------------------------------------------- task page
    def build_tasks_page(self):
        page = self.pages["Task Management"]
        self._page_heading(page, "Task management",
                           "Track requirements, progress, deadlines and dependencies.")
        actions = ttk.Frame(page)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Add task", style="Accent.TButton",
                   command=self.add_task).pack(side="left")
        ttk.Button(actions, text="Edit selected",
                   command=self.edit_task).pack(side="left", padx=8)
        ttk.Button(actions, text="Delete selected", style="Danger.TButton",
                   command=self.delete_task).pack(side="left")
        ttk.Button(actions, text="Mark as done",
                   command=self.mark_done).pack(side="left", padx=8)

        table_card = ttk.LabelFrame(page, text="Project tasks",
                                   style="Section.TLabelframe", padding=10)
        table_card.pack(fill="both", expand=True, pady=(0, 12))
        self.task_table_host = ttk.Frame(table_card, style="Surface.TFrame")
        self.task_table_host.pack(fill="both", expand=True)
        columns = ("name", "hours", "done", "deadline", "skill", "deps", "status")
        headings = ("Task name", "Required hours", "Hours done", "Deadline",
                    "Skills needed", "Dependencies", "Status")
        widths = (220, 110, 100, 145, 130, 210, 115)
        self.task_table_frame, self.task_table = self._make_tree(
            self.task_table_host, columns, headings, widths, height=7)
        self.task_table_frame.pack(fill="both", expand=True)
        self.task_table_empty = ttk.Label(
            self.task_table_host, text="No tasks yet. Add a task to get started.",
            style="Muted.TLabel", justify="center")
        self.task_table.tag_configure("pending", foreground=COLORS["muted"])
        self.task_table.tag_configure("in_progress", foreground=COLORS["warning"])
        self.task_table.tag_configure("done", foreground=COLORS["success"])
        ttk.Label(
            page,
            text="Add a task or select one in the table to edit its details.",
            style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    # ------------------------------------------------------------- plan page
    def build_plan_page(self):
        page = self.pages["Project Plan"]
        self._page_heading(page, "Project plan",
                           "Review task ownership, projected finish dates and deadline status.")
        card = ttk.LabelFrame(page, text="Assignment schedule",
                             style="Section.TLabelframe", padding=10)
        card.pack(fill="both", expand=True)
        self.plan_table_host = ttk.Frame(card, style="Surface.TFrame")
        self.plan_table_host.pack(fill="both", expand=True)
        self.plan_empty = ttk.Label(
            self.plan_table_host,
            text="No plan yet\nRun A*, Greedy or Compare Algorithms to create a schedule.",
            style="Muted.TLabel", justify="center")
        self.plan_empty.pack(fill="both", expand=True, pady=40)
        self.plan_table_frame, self.plan_table = self._make_tree(
            self.plan_table_host,
            ("task", "who", "finishes", "due", "status"),
            ("Assigned task", "Team member", "Finishes", "Deadline", "Schedule status"),
            (260, 160, 140, 140, 210), height=12)
        self.plan_table.tag_configure("bad", foreground=COLORS["danger"])
        self.plan_table.tag_configure("done", foreground=COLORS["muted"])

    # -------------------------------------------------------------- results page
    def build_results_page(self):
        page = self.pages["Optimization Results"]
        self._page_heading(page, "Optimization results",
                           "Choose an allocation strategy and review its workload distribution.")
        actions = ttk.Frame(page)
        actions.pack(fill="x", pady=(0, 12))
        ttk.Button(actions, text="Run A*", style="Accent.TButton",
                   command=lambda: self.start_search("astar")).pack(side="left")
        ttk.Button(actions, text="Run Greedy",
                   command=lambda: self.start_search("greedy")).pack(
                       side="left", padx=8)
        ttk.Button(actions, text="Compare algorithms",
                   command=lambda: self.start_search("compare")).pack(side="left")

        replan_box = ttk.Frame(actions)
        replan_box.pack(side="right")
        ttk.Button(replan_box, text="Re-plan",
                   command=lambda: self.start_search("replan")).pack(side="right")
        ttk.Label(replan_box, text="from day").pack(side="right", padx=(0, 8))
        self.replan_day = ttk.Entry(replan_box, width=7)
        self.replan_day.insert(0, "5")
        self.replan_day.pack(side="right", padx=(0, 8))

        self.result_status = ttk.Label(page, textvariable=self.status,
                                       style="Muted.TLabel")
        self.result_status.pack(anchor="w", pady=(0, 10))
        columns = ttk.Frame(page)
        columns.pack(fill="both", expand=True)
        columns.columnconfigure(0, weight=3)
        columns.columnconfigure(1, weight=2)
        columns.rowconfigure(0, weight=1)

        summary_box = ttk.LabelFrame(columns, text="Run summary",
                                     style="Section.TLabelframe", padding=12)
        summary_box.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.summary = tk.Text(
            summary_box, height=14, wrap="word", relief="flat",
            padx=10, pady=10, font=("Segoe UI", 10),
            background=COLORS["surface"], foreground=COLORS["text"],
            insertbackground=COLORS["text"])
        self.summary.pack(fill="both", expand=True)
        self.summary.configure(state="disabled")

        self.workload = ttk.LabelFrame(
            columns, text="Workload distribution", style="Section.TLabelframe",
            padding=14)
        self.workload.grid(row=0, column=1, sticky="nsew")
        ttk.Label(
            self.workload,
            text="Allocated task hours vs. weekly availability.",
            style="Muted.TLabel", wraplength=250).pack(anchor="w", pady=(0, 12))
        self.workload_content = ttk.Frame(self.workload, style="Surface.TFrame")
        self.workload_content.pack(fill="both", expand=True, anchor="n")
        self.workload_empty = ttk.Label(
            self.workload_content, text="No workload data yet.",
            style="Muted.TLabel", wraplength=240)
        self.workload_empty.pack(anchor="w", pady=6)

    def make_entry(self, parent, label, width, column):
        """Create a labeled entry for the member or task editor."""
        ttk.Label(parent, text=label).grid(
            row=0, column=column, sticky="w", padx=4)
        entry = ttk.Entry(parent, width=width)
        entry.grid(row=1, column=column, padx=4, pady=(2, 5), sticky="ew")
        return entry

    # ------------------------------------------------------------- team members
    def refresh_members(self):
        children = self.member_table.get_children()
        if children:
            self.member_table.delete(*children)
        for member in self.members:
            self.member_table.insert("", "end", values=(
                member.name, f"{member.weekly_hours:g}", ", ".join(member.skills)))
        if self.members:
            self.member_table_empty.pack_forget()
            if not self.member_table_frame.winfo_manager():
                self.member_table_frame.pack(fill="both", expand=True)
        else:
            self.member_table_frame.pack_forget()
            self.member_table_empty.pack(fill="both", expand=True)
        self.refresh_dashboard()

    def fill_member_form(self, _event=None):
        """Copy the selected member into the editor."""
        selected = self.member_table.selection()
        if not selected:
            return
        name = self.member_table.item(selected[0], "values")[0]
        member = next((item for item in self.members if item.name == name), None)
        if member is None:
            return
        for entry, text in ((self.m_name, member.name),
                            (self.m_hours, f"{member.weekly_hours:g}")):
            entry.delete(0, "end")
            entry.insert(0, text)
        skill_options = list(member.skills)
        existing_skill_keys = {skill.casefold() for skill in skill_options}
        skill_options.extend(
            skill for skill in TASK_SKILLS
            if skill.casefold() not in existing_skill_keys)
        self.m_skills.set_options(skill_options)
        self.m_skills.set(member.skills)

    def read_member(self, other_names):
        """Build a Member from the form, or show an error and return None."""
        try:
            member = Member(self.m_name.get().strip(),
                            self.m_skills.get(),
                            float(self.m_hours.get()))
            validate_member(member, other_names)
        except ValueError as error:
            messagebox.showerror("Member", str(error))
            return None
        return member

    def clear_entry_member(self):
        self.m_name.delete(0, "end")
        self.m_hours.delete(0, "end")
        self.m_skills.set_options(TASK_SKILLS)
        self.m_skills.set([])

    def add_member(self):
        member = self.read_member([item.name for item in self.members])
        if member:
            self.members.append(member)
            self.refresh_members()
            self.clear_entry_member()
            self.invalidate_displayed_plan()
            self._store_current_project_state()
            self.status.set(f"Added {member.name}.")

    def update_member(self):
        selected = self.member_table.selection()
        if not selected:
            messagebox.showinfo("Member", "Select a member in the table first.")
            return
        old_name = self.member_table.item(selected[0], "values")[0]
        member = self.read_member(
            [item.name for item in self.members if item.name != old_name])
        if member:
            self.members = [member if item.name == old_name else item
                            for item in self.members]
            self.refresh_members()
            self.clear_entry_member()
            self.invalidate_displayed_plan()
            self._store_current_project_state()
            self.status.set(f"Updated {member.name}.")

    def delete_member(self):
        selected = self.member_table.selection()
        if not selected:
            messagebox.showinfo("Member", "Select a member in the table first.")
            return
        name = self.member_table.item(selected[0], "values")[0]
        if not messagebox.askyesno(
                "Delete member", f"Delete {name} from this project?"):
            return
        self.members = [member for member in self.members if member.name != name]
        self.refresh_members()
        self.clear_entry_member()
        self.invalidate_displayed_plan()
        self._store_current_project_state()
        self.status.set(f"Deleted {name}.")

    # -------------------------------------------------------------------- tasks
    def refresh_tasks(self):
        children = self.task_table.get_children()
        if children:
            self.task_table.delete(*children)
        for task in self.tasks:
            self.task_table.insert(
                "", "end", tags=(task.status,), values=(
                    task.name, f"{task.estimated_hours:g}", f"{task.hours_done:g}",
                    f"{format_day(task.deadline_day)} (day {task.deadline_day:g})",
                    ", ".join(task.required_skills),
                    ", ".join(task.dependencies) or "-",
                    task.status.replace("_", " ").title()))
        if self.tasks:
            self.task_table_empty.pack_forget()
            if not self.task_table_frame.winfo_manager():
                self.task_table_frame.pack(fill="both", expand=True)
        else:
            self.task_table_frame.pack_forget()
            self.task_table_empty.pack(fill="both", expand=True)
        self.refresh_dashboard()

    def add_task(self):
        TaskEditorDialog(self)

    def edit_task(self):
        selected = self.task_table.selection()
        if not selected:
            messagebox.showinfo("Task", "Select a task in the table first.")
            return
        name = self.task_table.item(selected[0], "values")[0]
        task = next((item for item in self.tasks if item.name == name), None)
        if task is not None:
            TaskEditorDialog(self, task)

    def save_task(self, candidate, original_task=None, dialog=None):
        old_name = original_task.name if original_task else None
        existing_names = [task.name for task in self.tasks
                          if task is not original_task]
        try:
            validate_task(candidate, existing_names)
            updated_tasks = []
            replaced = False
            for task in self.tasks:
                if task is original_task:
                    updated_tasks.append(candidate)
                    replaced = True
                    continue
                updated = copy.copy(task)
                if old_name and old_name != candidate.name:
                    updated.dependencies = [
                        candidate.name if dependency == old_name else dependency
                        for dependency in task.dependencies]
                updated_tasks.append(updated)
            if not replaced:
                updated_tasks.append(candidate)
            validate_dependencies(updated_tasks)
        except ValueError as error:
            messagebox.showerror("Task", str(error), parent=dialog or self)
            return False

        self.tasks = updated_tasks
        self.refresh_tasks()
        self.invalidate_displayed_plan()
        self._store_current_project_state()
        action = "Updated" if original_task else "Added"
        self.status.set(f"{action} {candidate.name}.")
        return True

    def delete_task(self):
        selected = self.task_table.selection()
        if not selected:
            messagebox.showinfo("Task", "Select a task in the table first.")
            return
        name = self.task_table.item(selected[0], "values")[0]
        if not messagebox.askyesno("Delete task", f"Delete '{name}' from this project?"):
            return
        self.tasks = [task for task in self.tasks if task.name != name]
        for task in self.tasks:
            task.dependencies = [dependency for dependency in task.dependencies
                                 if dependency != name]
        self.refresh_tasks()
        self.invalidate_displayed_plan()
        self._store_current_project_state()
        self.status.set(f"Deleted {name}.")

    def mark_done(self):
        selected = self.task_table.selection()
        if not selected:
            messagebox.showinfo("Task", "Select a task in the table first.")
            return
        name = self.task_table.item(selected[0], "values")[0]
        next(task for task in self.tasks if task.name == name).status = "done"
        self.refresh_tasks()
        self.invalidate_displayed_plan()
        self._store_current_project_state()
        self.status.set(f"Marked {name} as done.")

    # ----------------------------------------------------------- dashboard data
    def refresh_dashboard(self):
        if not hasattr(self, "member_count"):
            return
        total = len(self.tasks)
        completed = sum(task.status == "done" for task in self.tasks)
        pending = sum(task.status != "done" for task in self.tasks)
        self.member_count.set(str(len(self.members)))
        self.task_count.set(str(total))
        self.completed_count.set(str(completed))
        self.pending_count.set(str(pending))
        self.progress_value.set(f"{round(completed / total * 100)}%" if total else "0%")

        for child in self.dashboard_workload_rows.winfo_children():
            child.destroy()
        if not self.members:
            self.dashboard_empty.pack(anchor="w", pady=8)
            return
        self.dashboard_empty.pack_forget()
        task_by_name = {task.name: task for task in self.tasks}
        assigned = {member.name: 0.0 for member in self.members}
        for task_name, member_name in self.displayed_plan or ():
            task = task_by_name.get(task_name)
            if task is not None and member_name in assigned:
                assigned[member_name] += task.remaining_hours
        for member in self.members:
            hours = assigned[member.name]
            ratio = hours / member.weekly_hours * 100 if member.weekly_hours > 0 else 0
            row = ttk.Frame(self.dashboard_workload_rows, style="Surface.TFrame")
            row.pack(fill="x", pady=7)
            row.columnconfigure(0, weight=1)
            ttk.Label(row, text=member.name, style="CardTitle.TLabel").grid(
                row=0, column=0, sticky="w")
            ttk.Label(row, text=f"{hours:g} / {member.weekly_hours:g} h "
                                f"({ratio:.0f}%)",
                      style="Muted.TLabel").grid(row=0, column=1, sticky="e")
            bar = ttk.Progressbar(row, maximum=100, value=min(100, ratio))
            bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

    def invalidate_displayed_plan(self):
        self.displayed_plan = None
        self.clear_plan_display()
        self.write_summary("")
        self.clear_workload_display()
        self.refresh_dashboard()

    # ------------------------------------------------------------- optimization
    def start_search(self, kind):
        """Run the selected optimizer on a worker thread."""
        if self.busy:
            return
        try:
            validate_project(self.members, self.tasks)
            if all(task.status == "done" for task in self.tasks):
                raise ValidationError("Every task is done, nothing to plan.")
            day = float(self.replan_day.get()) if kind == "replan" else 0
        except ValueError as error:
            messagebox.showerror("Cannot plan", str(error))
            return

        members, tasks = copy.deepcopy(self.members), copy.deepcopy(self.tasks)

        def work():
            try:
                if kind == "compare":
                    result = compare(members, tasks)
                elif kind == "replan":
                    result = replan(members, tasks, day)
                else:
                    result = allocate(members, tasks, kind)
                self.answer = ("ok", result)
            except Exception as error:
                self.answer = ("error", str(error))

        self.busy, self.answer = True, None
        self.status.set("Searching...")
        self.show_page("Optimization Results")
        threading.Thread(target=work, daemon=True).start()
        self.after(100, lambda: self.wait_for_answer(kind, members, tasks, day))

    def wait_for_answer(self, kind, members, tasks, day):
        if self.answer is None:
            self.after(100, lambda: self.wait_for_answer(kind, members, tasks, day))
            return
        self.busy = False
        state, result = self.answer
        if state == "error":
            self.status.set("No plan was produced.")
            messagebox.showerror("No plan", result)
        elif kind == "compare":
            self.show_comparison(result, members, tasks)
        else:
            self.show_plan(result, kind, members, tasks, day)

    # ------------------------------------------------------------------ results
    def show_table(self, rows, frozen_names=()):
        self.plan_table.delete(*self.plan_table.get_children())
        for row in rows:
            bad = row["days_late"] > 0 or row["mismatch"]
            self.plan_table.insert("", "end", tags=("bad",) if bad else (), values=(
                row["task"], row["member"], format_day(row["finish_day"]),
                format_day(row["deadline_day"]), _status_text(row)))
        for name in frozen_names:
            self.plan_table.insert("", "end", tags=("done",),
                                   values=(name, "-", "done", "-", "Completed"))
        self.plan_empty.pack_forget()
        self.plan_table_frame.pack(fill="both", expand=True)

    def clear_plan_display(self):
        if hasattr(self, "plan_table"):
            self.plan_table.delete(*self.plan_table.get_children())
            self.plan_table_frame.pack_forget()
            self.plan_empty.pack(fill="both", expand=True, pady=40)

    def show_workload(self, members, plan, tasks):
        for child in self.workload_content.winfo_children():
            child.destroy()
        hours = fairness(members, plan, tasks)["hours"]
        for member in members:
            allocated = hours[member.name]
            capacity = member.weekly_hours
            over = allocated > capacity
            ratio = allocated / capacity * 100 if capacity > 0 else 0
            row = ttk.Frame(self.workload_content, style="Surface.TFrame")
            row.pack(fill="x", pady=7)
            ttk.Label(row, text=member.name, style="CardTitle.TLabel").pack(
                anchor="w")
            ttk.Label(
                row, text=f"{allocated:g} / {capacity:g} h"
                + ("  - over capacity" if over else ""),
                foreground=COLORS["danger"] if over else COLORS["muted"]).pack(
                    anchor="w", pady=(2, 4))
            ttk.Progressbar(row, maximum=100, value=min(100, ratio)).pack(
                fill="x")
        if not members:
            ttk.Label(self.workload_content, text="No team members.",
                      style="Muted.TLabel").pack(anchor="w")
        self.refresh_dashboard()

    def clear_workload_display(self):
        for child in self.workload_content.winfo_children():
            child.destroy()
        self.workload_empty = ttk.Label(
            self.workload_content, text="No workload data yet.",
            style="Muted.TLabel", wraplength=240)
        self.workload_empty.pack(anchor="w", pady=6)

    def write_summary(self, text):
        if not hasattr(self, "summary"):
            return
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", text)
        self.summary.configure(state="disabled")

    def show_plan(self, result, kind, members, tasks, day):
        breakdown = result["breakdown"]
        search = result["result"]
        name = {"astar": "A*", "greedy": "Greedy", "replan": "Re-plan"}[kind]
        title = "Re-plan" if kind == "replan" else f"{name} plan"
        lines = [f"{title} - total cost {breakdown['g']:g}",
                 f"Tasks given to someone without the skill: "
                 f"{breakdown['mismatch_total']:g}",
                 f"Days late: {breakdown['lateness_total']:g}",
                 f"Overload penalty: {breakdown['overload_total']:g}",
                 f"Looked at {search.expanded} states in {search.elapsed:.2f} s"]
        if kind == "replan":
            lines.insert(1, f"Re-planned from day {day:g}")
        if search.note:
            lines.append("\nNote: " + search.note)

        new_plan = dict(result["plan"])
        if kind == "replan":
            if self.previous_plan is None:
                lines.append("\nThere was no earlier plan to compare with.")
            else:
                moved = [f"  {task}: {self.previous_plan[task]} -> {member}"
                         for task, member in new_plan.items()
                         if task in self.previous_plan
                         and self.previous_plan[task] != member]
                lines.append("\nTasks that moved to someone else:" if moved
                             else "\nNo task had to move.")
                lines += moved
            self.previous_plan = {**(self.previous_plan or {}), **new_plan}
        else:
            self.previous_plan = new_plan

        self.displayed_plan = list(result["plan"])
        self.show_table(breakdown["rows"], result.get("frozen", ()))
        self.show_workload(members, result["plan"], tasks)
        self.write_summary("\n".join(lines))
        self.status.set(f"{name} finished.")
        self._store_current_project_state()

    def show_comparison(self, comparison, members, tasks):
        lines = []
        for key, name in (("astar", "A*"), ("greedy", "Greedy")):
            run = comparison[key]
            lines.append(f"{name}: cost {run['cost']:g}, looked at "
                         f"{run['expanded']} states in {run['elapsed']:.2f} s")
            if run["note"]:
                lines.append("  Note: " + run["note"])
        lines.append(f"\nGreedy costs {comparison['optimal_gap']:g} more than A*.")
        lines.append("\nGreedy plan (who gets what):")
        lines += [f"  {task} -> {member}"
                  for task, member in comparison["greedy"]["plan"]]
        lines.append("\nThe schedule and workload bars show the A* plan.")

        rows = cost_breakdown(
            comparison["astar"]["plan"], {task.name: task for task in tasks},
            {member.name: member for member in members})["rows"]
        self.previous_plan = dict(comparison["astar"]["plan"])
        self.displayed_plan = list(comparison["astar"]["plan"])
        self.show_table(rows)
        self.show_workload(members, comparison["astar"]["plan"], tasks)
        self.write_summary("\n".join(lines))
        self.status.set("Algorithm comparison finished.")
        self._store_current_project_state()

    # ---------------------------------------------------- scenarios and files
    @staticmethod
    def _make_project_state(members, tasks, previous_plan, replan_day, title):
        return {
            "members": copy.deepcopy(members),
            "tasks": copy.deepcopy(tasks),
            "previous_plan": copy.deepcopy(previous_plan),
            "replan_day": replan_day,
            "title": title,
        }

    def _store_current_project_state(self):
        if not hasattr(self, "replan_day"):
            return
        self.project_states[self.current_project_key] = self._make_project_state(
            self.members, self.tasks, self.previous_plan,
            self.replan_day.get(), self.project_name.get())

    def _scenario_selected(self, _event=None):
        selected = self.scenario_combo.get()
        if selected != self.current_project_key:
            self.load_scenario(selected)

    def load_scenario(self, number):
        target = f"Scenario {number}" if isinstance(number, int) else str(number)
        if target == self.current_project_key:
            return
        self._store_current_project_state()
        state = self.project_states.get(target)
        if state is None and target == "Loaded project":
            self.scenario_combo.set(self.current_project_key)
            return
        if state is None:
            if target == "Scenario 2":
                members, tasks = scenario_2()
                previous_plan = None
            elif target == "Scenario 3":
                first_members, first_tasks = scenario_1()
                previous_plan = dict(
                    allocate(first_members, first_tasks, "astar")["plan"])
                members, tasks, day, who, lost = scenario_3()
                for member in members:
                    if member.name == who:
                        member.weekly_hours -= lost
                self.replan_day.delete(0, "end")
                self.replan_day.insert(0, f"{day:g}")
            else:
                members, tasks = scenario_1()
                previous_plan = None
            state = self._make_project_state(
                members, tasks, previous_plan, self.replan_day.get(), target)
            self.project_states[target] = state

        self.current_project_key = target
        self.members = copy.deepcopy(state["members"])
        self.tasks = copy.deepcopy(state["tasks"])
        self.previous_plan = copy.deepcopy(state["previous_plan"])
        self.project_name.set(state["title"])
        self.replan_day.delete(0, "end")
        self.replan_day.insert(0, state["replan_day"])
        self.scenario_combo.set(target)
        self.invalidate_displayed_plan()
        self.refresh_members()
        self.refresh_tasks()
        self.clear_entry_member()
        self.status.set(f"{target} loaded. Your edits to each scenario are retained.")

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            members, tasks = load_project(path)
            validate_project(members, tasks)
        except (ValueError, KeyError, OSError) as error:
            messagebox.showerror("Open file", str(error))
            return
        self._store_current_project_state()
        self.current_project_key = "Loaded project"
        self.members, self.tasks, self.previous_plan = members, tasks, None
        self.project_name.set(os.path.splitext(os.path.basename(path))[0])
        self.project_states["Loaded project"] = self._make_project_state(
            members, tasks, None, self.replan_day.get(), self.project_name.get())
        self.scenario_combo.set("Loaded project")
        self.invalidate_displayed_plan()
        self.refresh_members()
        self.refresh_tasks()
        self.clear_entry_member()
        self.status.set("Project opened successfully.")

    def save_file(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            save_project(path, self.members, self.tasks)
        except OSError as error:
            messagebox.showerror("Save file", str(error))
            return
        if self.current_project_key == "Loaded project":
            self.project_name.set(os.path.splitext(os.path.basename(path))[0])
        self._store_current_project_state()
        self.status.set("Project saved successfully.")


def run_app():
    App().mainloop()
