"""Tkinter desktop UI for FairShare Planner - "Academic Paper" design.

Tabs: Dashboard, Team, Tasks, Allocation & Charts (allocation, charts,
comparison, re-planning). All project data can be saved to / loaded from JSON.
Only the standard library is used; every widget below is plain tkinter/ttk.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, font as tkfont

# On Windows, mark the app DPI-aware before any window exists so text and
# shapes render crisply on scaled (high-DPI) displays instead of blurry.
import sys as _sys
if _sys.platform.startswith("win"):
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

from data_manager import (load_project, save_project, scenario_1,
                          scenario_2, scenario_3)
from models import (Member, Task, TASK_STATUSES,
                    SKILL_CATEGORIES, format_day, format_day_full)
from scheduler import allocate, compare, fairness, replan
from validator import ValidationError, validate_member, validate_project, validate_task

# ---------------------------------------------------------- palette & fonts
BG = "#f7f3ec"          # warm paper
TEAL = "#12403c"        # deep teal (header band, primary)
GOLD = "#c9a24b"        # gold (rules, secondary actions)
TERRA = "#bf573c"       # terracotta (danger / greedy)
SAGE = "#6b8e23"        # sage (done / ok)
WHITE = "#ffffff"
INK = "#26221a"         # main text
MUT = "#7a7058"         # muted text
BORD = "#e7decb"        # card borders
STRIPE = "#faf7f0"      # zebra stripe
CHIP_BG = "#efe9db"     # scenario chips
SUBTLE = "#b2cec8"      # subtitle on the teal band

SERIF = "Georgia"       # serif titles (ships with Windows/macOS/Linux)
SANS = "Segoe UI"       # UI text; Tk falls back gracefully elsewhere

F_TITLE = (SERIF, 26, "bold")
F_SUB = (SANS, 11)
F_CARD_TITLE = (SANS, 13, "bold")
F_LABEL = (SANS, 9, "bold")
F_TEXT = (SANS, 11)
F_VALUE = (SERIF, 22, "bold")
F_PILL = (SANS, 11, "bold")
F_SMALL = (SANS, 9)
F_NOTE = (SANS, 10)

BAR_COLORS = [TEAL, GOLD, TERRA, SAGE]


def _parse_dependencies(text: str) -> list:
    return [p.strip() for p in text.split(",") if p.strip()]


def _shade(hex_color: str, factor: float) -> str:
    """Lighten (factor>0) or darken (factor<0) a #rrggbb color."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    if factor >= 0:
        r += (255 - r) * factor
        g += (255 - g) * factor
        b += (255 - b) * factor
    else:
        r *= 1 + factor
        g *= 1 + factor
        b *= 1 + factor
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def _rrect(canvas, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle on a canvas (smooth polygon)."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


class Pill(tk.Canvas):
    """A rounded pill button drawn on a canvas (the only way in Tkinter).

    kind="solid":   filled with `color`, text `fg`.
    kind="outline": white fill, `color` border and text.
    kind="chip":    soft beige fill, muted text (scenario chips).
    """

    def __init__(self, parent, text, command, kind="solid", color=TEAL,
                 fg=WHITE, height=42, padx=24, font=F_PILL):
        self._font = tkfont.Font(font=font)
        w = self._font.measure(text) + padx * 2
        super().__init__(parent, width=w, height=height, bg=parent["bg"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self._text, self._command = text, command
        self._kind, self._color, self._fg = kind, color, fg
        self._h = height
        self.bind("<Enter>", lambda e: self._draw(hover=True))
        self.bind("<Leave>", lambda e: self._draw(hover=False))
        self.bind("<Button-1>", lambda e: self._command())
        self._draw(hover=False)

    def _draw(self, hover):
        self.delete("all")
        w, h = int(self["width"]), self._h
        if self._kind == "solid":
            fill = _shade(self._color, 0.12) if hover else self._color
            _rrect(self, 1, 1, w - 1, h - 1, h / 2, fill=fill, outline="")
            fg = self._fg
        elif self._kind == "outline":
            fill = _shade(self._color, 0.92) if hover else WHITE
            _rrect(self, 1, 1, w - 2, h - 2, h / 2, fill=fill,
                   outline=self._color, width=2)
            fg = self._color
        else:  # chip
            fill = _shade(CHIP_BG, -0.06) if hover else CHIP_BG
            _rrect(self, 1, 1, w - 2, h - 2, h / 2, fill=fill,
                   outline=BORD, width=1)
            fg = "#6d6146"
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)


class Card(tk.Frame):
    """White card: thin border, colored top bar, bold title."""

    def __init__(self, parent, title=None, bar=TEAL, **kw):
        super().__init__(parent, bg=WHITE, highlightbackground=BORD,
                         highlightthickness=1, bd=0, **kw)
        tk.Frame(self, bg=bar, height=5).pack(fill="x")
        self.body = tk.Frame(self, bg=WHITE)
        self.body.pack(fill="both", expand=True, padx=18, pady=(12, 14))
        if title:
            tk.Label(self.body, text=title, bg=WHITE, fg=INK,
                     font=F_CARD_TITLE).pack(anchor="w")


class NoteStrip(tk.Frame):
    """White strip with a colored left edge, a heading and body text."""

    def __init__(self, parent, heading, text, edge=GOLD, head_color="#786028"):
        super().__init__(parent, bg=WHITE, highlightbackground=BORD,
                         highlightthickness=1, bd=0)
        tk.Frame(self, bg=edge, width=5).pack(side="left", fill="y")
        inner = tk.Frame(self, bg=WHITE)
        inner.pack(side="left", fill="both", expand=True, padx=14, pady=10)
        tk.Label(inner, text=heading, bg=WHITE, fg=head_color,
                 font=(SANS, 10, "bold")).pack(anchor="w")
        tk.Label(inner, text=text, bg=WHITE, fg=MUT, font=F_NOTE,
                 justify="left", wraplength=700).pack(anchor="w", pady=(2, 0))


def _entry(parent, width):
    return tk.Entry(parent, width=width, bg=WHITE, fg=INK, relief="flat",
                    highlightbackground=BORD, highlightcolor=TEAL,
                    highlightthickness=1, insertbackground=INK, font=F_TEXT)


class FairShareApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FairShare Planner - A* Fair Task Allocator")
        self.geometry("1160x800")
        self.minsize(1040, 720)
        self.configure(bg=BG)

        self.members = []
        self.tasks = []
        self.last_plan = None      # list[(task, member)] of the latest run
        self.last_compare = None

        self._style()
        self._build_menu()
        self._build_header()
        self._build_tab_bar()
        self._build_pages()
        self.load_scenario(1)

    # ------------------------------------------------------------- chrome
    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Paper.Treeview", background=WHITE,
                        fieldbackground=WHITE, foreground=INK,
                        rowheight=30, bordercolor=BORD, font=F_TEXT)
        style.configure("Paper.Treeview.Heading", background="#fbf9f4",
                        foreground=MUT, font=(SANS, 9, "bold"),
                        relief="flat", padding=(6, 6))
        style.map("Paper.Treeview.Heading", background=[("active", "#f3eee2")])
        style.map("Paper.Treeview", background=[("selected", _shade(TEAL, 0.85))],
                  foreground=[("selected", INK)])
        style.configure("TCombobox", fieldbackground=WHITE, background=WHITE,
                        foreground=INK)

    def _build_menu(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Save project as JSON...", command=self.save_json)
        file_menu.add_command(label="Load project from JSON...", command=self.load_json)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu)

    def _build_header(self):
        band = tk.Frame(self, bg=TEAL)
        band.pack(fill="x")
        inner = tk.Frame(band, bg=TEAL)
        inner.pack(fill="x", padx=40, pady=(18, 16))
        left = tk.Frame(inner, bg=TEAL)
        left.pack(side="left")
        tk.Label(left, text="FairShare Planner", bg=TEAL, fg=BG,
                 font=F_TITLE).pack(anchor="w")
        tk.Label(left, text="A*-based fair task allocation for student team projects",
                 bg=TEAL, fg=SUBTLE, font=F_SUB).pack(anchor="w", pady=(2, 0))
        tk.Label(inner, text="AIE111 · Phase 2", bg=TEAL, fg=GOLD,
                 font=(SANS, 11, "bold")).pack(side="right", anchor="ne", pady=8)
        tk.Frame(self, bg=GOLD, height=4).pack(fill="x")

    def _build_tab_bar(self):
        bar = tk.Frame(self, bg=WHITE)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=WHITE)
        inner.pack(anchor="w", padx=40)
        self._tab_labels = []
        self._tab_rules = []
        self._tab_names = ["Dashboard", "Team", "Tasks", "Allocation & Charts"]
        for i, name in enumerate(self._tab_names):
            cell = tk.Frame(inner, bg=WHITE)
            cell.pack(side="left", padx=(0, 8), pady=(6, 0))
            lbl = tk.Label(cell, text=name, bg=WHITE, fg=MUT, font=F_TEXT,
                           cursor="hand2", padx=12)
            lbl.pack()
            rule = tk.Frame(cell, bg=WHITE, height=3)
            rule.pack(fill="x", pady=(4, 0))
            idx = i
            lbl.bind("<Button-1>", lambda e, n=idx: self.select_tab(n))
            self._tab_labels.append(lbl)
            self._tab_rules.append(rule)
        tk.Frame(self, bg=BORD, height=1).pack(fill="x")

        self.pages = tk.Frame(self, bg=BG)
        self.pages.pack(fill="both", expand=True)

    def select_tab(self, index):
        for i, (lbl, rule) in enumerate(zip(self._tab_labels, self._tab_rules)):
            active = i == index
            lbl.config(fg=TEAL if active else MUT,
                       font=(SANS, 11, "bold") if active else F_TEXT)
            rule.config(bg=GOLD if active else WHITE)
        self._page_frames[index].lift()

    def _build_pages(self):
        self._page_frames = []
        for i in range(4):
            f = tk.Frame(self.pages, bg=BG)
            f.place(relwidth=1, relheight=1)
            self._page_frames.append(f)
        self._build_dashboard(self._page_frames[0])
        self._build_team_tab(self._page_frames[1])
        self._build_tasks_tab(self._page_frames[2])
        self._build_results_tab(self._page_frames[3])
        self.select_tab(0)

    # --------------------------------------------------------- dashboard
    def _build_dashboard(self, tab):
        content = tk.Frame(tab, bg=BG)
        content.pack(fill="both", expand=True, padx=40, pady=22)

        cards = tk.Frame(content, bg=BG)
        cards.pack(fill="x")
        cards.columnconfigure((0, 1, 2, 3), weight=1, uniform="c")
        self.card_members = self._stat_card(cards, 0, "TEAM MEMBERS", "●", TEAL)
        self.card_tasks = self._stat_card(cards, 1, "OPEN TASKS", "◆", GOLD)
        self.card_hours = self._stat_card(cards, 2, "HOURS OF WORK TO DO", "▲", TERRA, "0 h")
        self.card_capacity = self._stat_card(cards, 3, "TEAM HOURS PER WEEK", "■", SAGE, "0 h")

        actions = tk.Frame(content, bg=BG)
        actions.pack(anchor="w", pady=(20, 0))
        Pill(actions, "Run A* Allocation",
             lambda: self.run_allocation("astar"), kind="solid",
             color=TEAL, fg=BG).pack(side="left", padx=(0, 12))
        Pill(actions, "Compare A* vs Greedy", self.run_compare,
             kind="outline", color=GOLD, height=42).pack(side="left")

        self.dash_status = tk.Label(content, text="", bg=BG, fg=SAGE,
                                    font=F_NOTE)
        self.dash_status.pack(anchor="w", pady=(10, 0))

        tk.Label(content, text="LOAD A SAMPLE PROJECT", bg=BG, fg=MUT,
                 font=F_LABEL).pack(anchor="w", pady=(18, 8))
        chips = tk.Frame(content, bg=BG)
        chips.pack(anchor="w")
        Pill(chips, "Scenario 1  ·  Team of 3", lambda: self.load_scenario(1),
             kind="chip", height=34, font=F_TEXT).pack(side="left", padx=(0, 10))
        Pill(chips, "Scenario 2  ·  Dependency chain", lambda: self.load_scenario(2),
             kind="chip", height=34, font=F_TEXT).pack(side="left", padx=(0, 10))
        Pill(chips, "Scenario 3  ·  Day-5 re-plan", lambda: self.load_scenario(3),
             kind="chip", height=34, font=F_TEXT).pack(side="left")

        chart_card = Card(content, "Hours each member will do", bar=TEAL)
        chart_card.pack(fill="both", expand=True, pady=(22, 0))
        self.dash_workload_canvas = tk.Canvas(chart_card.body, bg=WHITE,
                                              height=200, highlightthickness=0)
        self.dash_workload_canvas.pack(fill="both", expand=True, pady=(8, 0))

    def _stat_card(self, parent, column, label, glyph, color, initial="0"):
        card = Card(parent, bar=color)
        card.grid(row=0, column=column, padx=(0 if column == 0 else 9, 0),
                  sticky="nsew")
        top = tk.Frame(card.body, bg=WHITE)
        top.pack(anchor="w", fill="x")
        chip = tk.Canvas(top, width=34, height=34, bg=WHITE,
                         highlightthickness=0)
        chip.pack(side="left")
        _rrect(chip, 1, 1, 33, 33, 17, fill=color, outline="")
        chip.create_text(17, 18, text=glyph, fill=WHITE,
                         font=(SANS, 12, "bold"))
        tk.Label(top, text=label, bg=WHITE, fg=MUT,
                 font=F_LABEL).pack(side="left", padx=(10, 0), pady=6)
        value = tk.Label(card.body, text=initial, bg=WHITE, fg=INK,
                         font=F_VALUE)
        value.pack(anchor="w", pady=(6, 0))
        return value

    def refresh_dashboard(self):
        open_tasks = [t for t in self.tasks if t.status != "done"]
        self.card_members.config(text=str(len(self.members)))
        self.card_tasks.config(text=str(len(open_tasks)))
        self.card_hours.config(
            text=f"{sum(t.estimated_hours for t in open_tasks):.0f} h")
        self.card_capacity.config(
            text=f"{sum(m.weekly_hours for m in self.members):.0f} h")

    # ------------------------------------------------------------ members
    def _build_team_tab(self, tab):
        content = tk.Frame(tab, bg=BG)
        content.pack(fill="both", expand=True, padx=40, pady=22)
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)

        table_card = Card(content, "Team members", bar=TEAL)
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.member_tree = ttk.Treeview(
            table_card.body, columns=("name", "hours", "skills"),
            show="headings", height=5, style="Paper.Treeview")
        self.member_tree.heading("name", text="NAME")
        self.member_tree.heading("hours", text="HOURS PER WEEK")
        self.member_tree.heading("skills", text="SKILLS")
        self.member_tree.column("name", width=140)
        self.member_tree.column("hours", width=150, anchor="center")
        self.member_tree.column("skills", width=300)
        self.member_tree.pack(fill="both", expand=True, pady=(10, 0))

        form_card = Card(content, "Add a member", bar=TEAL)
        form_card.grid(row=0, column=1, sticky="nsew")
        form = tk.Frame(form_card.body, bg=WHITE)
        form.pack(fill="both", expand=True)
        tk.Label(form, text="Name", bg=WHITE, fg=MUT,
                 font=F_LABEL).grid(row=0, column=0, sticky="w", pady=(10, 2))
        tk.Label(form, text="Hours per week", bg=WHITE, fg=MUT,
                 font=F_LABEL).grid(row=0, column=1, sticky="w", pady=(10, 2))
        self.m_name = _entry(form, 18)
        self.m_name.grid(row=1, column=0, sticky="w", padx=(0, 8), ipady=3)
        self.m_hours = _entry(form, 8)
        self.m_hours.grid(row=1, column=1, sticky="w", ipady=3)
        tk.Label(form, text="Skills: pick from the list or type your own, then Add skill",
                 bg=WHITE, fg=MUT, font=F_LABEL).grid(
                     row=2, column=0, columnspan=3, sticky="w", pady=(10, 2))
        self.m_skill_cat = ttk.Combobox(form, values=SKILL_CATEGORIES,
                                        width=14, font=F_TEXT)
        self.m_skill_cat.set("coding")
        self.m_skill_cat.grid(row=3, column=0, sticky="w", padx=(0, 6))
        Pill(form, "Add skill", self.add_skill_row, kind="outline",
             color=TEAL, height=32).grid(row=3, column=1, sticky="w")
        self.m_skill_box = tk.Listbox(form, height=3, width=34, bg=WHITE,
                                      fg=INK, font=F_TEXT, relief="flat",
                                      highlightbackground=BORD,
                                      highlightthickness=1,
                                      activestyle="none")
        self.m_skill_box.grid(row=4, column=0, columnspan=2, sticky="we",
                              pady=(6, 0))
        Pill(form, "Remove selected skill", self.remove_skill_row,
             kind="outline", color=TERRA, height=30).grid(
                 row=4, column=2, sticky="nw", pady=(6, 0))
        btns = tk.Frame(form, bg=WHITE)
        btns.grid(row=5, column=0, columnspan=3, sticky="w", pady=(14, 4))
        Pill(btns, "Add member", self.add_member, kind="solid",
             color=TEAL, fg=BG, height=38).pack(side="left", padx=(0, 10))
        Pill(btns, "Delete selected", self.delete_member, kind="outline",
             color=GOLD, height=38).pack(side="left")

        NoteStrip(
            content, "How this works",
            "Hours per week is the time the member can give the project - the "
            "planner divides tasks so everyone gets a fair share of the total "
            "hours. If a task goes to someone who does not have its skill, "
            "the plan cost goes up.",
            edge=GOLD).grid(row=1, column=0, columnspan=2, sticky="ew",
                            pady=(14, 0))

    def refresh_members(self):
        self.member_tree.delete(*self.member_tree.get_children())
        for i, m in enumerate(self.members):
            skills = ", ".join(m.skills)
            tag = "even" if i % 2 == 0 else "odd"
            self.member_tree.insert("", "end",
                                    values=(m.name, f"{m.weekly_hours:g} h", skills),
                                    tags=(tag,))
        self.member_tree.tag_configure("even", background=STRIPE)
        self.member_tree.tag_configure("odd", background=WHITE)
        self.refresh_dashboard()

    def add_skill_row(self):
        """Add the picked or typed skill to the new member's skill list."""
        skill = self.m_skill_cat.get().strip()
        if not skill:
            messagebox.showerror("Invalid skill", "Pick or type a skill name.")
            return
        existing = {line.strip() for line in self.m_skill_box.get(0, "end")}
        if skill in existing:
            messagebox.showinfo("Already added",
                                f"'{skill}' is already in the list.")
            return
        self.m_skill_box.insert("end", skill)

    def remove_skill_row(self):
        selected = self.m_skill_box.curselection()
        if selected:
            self.m_skill_box.delete(selected[0])

    def _skills_from_box(self) -> list:
        return [line.strip() for line in self.m_skill_box.get(0, "end")
                if line.strip()]

    def add_member(self):
        try:
            hours = float(self.m_hours.get())
        except ValueError:
            messagebox.showerror("Invalid input",
                                 "Hours per week must be a number.")
            return
        try:
            member = Member(self.m_name.get().strip(),
                            self._skills_from_box(), hours)
            validate_member(member, [m.name for m in self.members])
        except ValidationError as e:
            messagebox.showerror("Invalid member", str(e))
            return
        self.members.append(member)
        self.refresh_members()
        self.m_name.delete(0, "end")
        self.m_hours.delete(0, "end")
        self.m_skill_box.delete(0, "end")

    def delete_member(self):
        selected = self.member_tree.selection()
        if not selected:
            return
        name = self.member_tree.item(selected[0], "values")[0]
        self.members = [m for m in self.members if m.name != name]
        self.refresh_members()

    # -------------------------------------------------------------- tasks
    def _build_tasks_tab(self, tab):
        content = tk.Frame(tab, bg=BG)
        content.pack(fill="both", expand=True, padx=40, pady=22)

        table_card = Card(content, "Project tasks", bar=TEAL)
        table_card.pack(fill="both", expand=True)
        self.task_tree = ttk.Treeview(
            table_card.body,
            columns=("name", "hours", "deadline", "skill", "deps", "status"),
            show="headings", height=7, style="Paper.Treeview")
        self.task_tree.heading("name", text="TASK")
        self.task_tree.heading("hours", text="HOURS NEEDED")
        self.task_tree.heading("deadline", text="DUE")
        self.task_tree.heading("skill", text="REQUIRED SKILL")
        self.task_tree.heading("deps", text="DEPENDS ON")
        self.task_tree.heading("status", text="STATUS")
        self.task_tree.column("name", width=180)
        self.task_tree.column("hours", width=70, anchor="center")
        self.task_tree.column("deadline", width=90, anchor="center")
        self.task_tree.column("skill", width=140)
        self.task_tree.column("deps", width=170)
        self.task_tree.column("status", width=90, anchor="center")
        self.task_tree.tag_configure("done", foreground="#5c7a1e")
        self.task_tree.tag_configure("pending", foreground="#9c7c22")
        self.task_tree.pack(fill="both", expand=True, pady=(10, 0))

        form_card = Card(content, "Add a task", bar=TEAL)
        form_card.pack(fill="x", pady=(14, 0))
        form = tk.Frame(form_card.body, bg=WHITE)
        form.pack(fill="both", expand=True)
        fields = [("Name", 20), ("Hours needed", 9),
                  ("Deadline day (day 0 = 1/12)", 9),
                  ("Depends on (comma)", 20), ("Status", 12)]
        self.t_fields = {}
        col = 0
        for label, width in fields:
            tk.Label(form, text=label, bg=WHITE, fg=MUT,
                     font=F_LABEL).grid(row=0, column=col, sticky="w",
                                        padx=(0, 10), pady=(10, 2))
            if label == "Status":
                self.t_status = ttk.Combobox(form, values=TASK_STATUSES,
                                             state="readonly", width=width,
                                             font=F_TEXT)
                self.t_status.set("pending")
                self.t_status.grid(row=1, column=col, sticky="w", padx=(0, 10))
            else:
                e = _entry(form, width)
                e.grid(row=1, column=col, sticky="w", padx=(0, 10), ipady=3)
                self.t_fields[label] = e
            col += 1
        # The skill is picked from a list or typed as a plain word.
        tk.Label(form, text="Skill", bg=WHITE, fg=MUT,
                 font=F_LABEL).grid(row=0, column=col, sticky="w",
                                    padx=(0, 10), pady=(10, 2))
        self.t_category = ttk.Combobox(form, values=SKILL_CATEGORIES,
                                       width=13, font=F_TEXT)
        self.t_category.set("coding")
        self.t_category.grid(row=1, column=col, sticky="w", padx=(0, 10))
        self.t_name = self.t_fields["Name"]
        self.t_hours = self.t_fields["Hours needed"]
        self.t_deadline = self.t_fields["Deadline day (day 0 = 1/12)"]
        self.t_deps = self.t_fields["Depends on (comma)"]

        btns = tk.Frame(form, bg=WHITE)
        btns.grid(row=2, column=0, columnspan=8, sticky="w",
                  pady=(14, 2))
        Pill(btns, "Add task", self.add_task, kind="solid", color=TEAL,
             fg=BG, height=36).pack(side="left", padx=(0, 10))
        Pill(btns, "Mark selected done", self.mark_selected_done,
             kind="solid", color=SAGE, fg=WHITE, height=36).pack(
                 side="left", padx=(0, 10))
        Pill(btns, "Mark selected pending", self.mark_selected_pending,
             kind="outline", color=GOLD, height=36).pack(side="left",
                                                         padx=(0, 10))
        Pill(btns, "Delete selected", self.delete_task, kind="outline",
             color=TERRA, height=36).pack(side="left")

    def refresh_tasks(self):
        self.task_tree.delete(*self.task_tree.get_children())
        for t in self.tasks:
            self.task_tree.insert(
                "", "end",
                values=(t.name, f"{t.estimated_hours:g}",
                        format_day_full(t.deadline_day),
                        t.required_skill,
                        ", ".join(t.dependencies) or "-", t.status),
                tags=(t.status,))
        self.refresh_dashboard()

    def add_task(self):
        try:
            hours = float(self.t_hours.get())
            deadline = float(self.t_deadline.get())
        except ValueError:
            messagebox.showerror("Invalid input",
                                 "Hours and deadline must be numbers.")
            return
        task = Task(self.t_name.get().strip(), hours, deadline,
                    self.t_category.get().strip() or "general",
                    _parse_dependencies(self.t_deps.get()), self.t_status.get())
        try:
            validate_task(task, [t.name for t in self.tasks])
        except ValidationError as e:
            messagebox.showerror("Invalid task", str(e))
            return
        self.tasks.append(task)
        self.refresh_tasks()
        for entry in (self.t_name, self.t_hours, self.t_deadline, self.t_deps):
            entry.delete(0, "end")

    def _set_selected_status(self, new_status: str):
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showinfo("Select a task",
                                "Click a task in the table first, then use "
                                "this button to change its status.")
            return
        name = self.task_tree.item(selected[0], "values")[0]
        for t in self.tasks:
            if t.name == name:
                t.status = new_status
        self.refresh_tasks()

    def mark_selected_done(self):
        self._set_selected_status("done")

    def mark_selected_pending(self):
        self._set_selected_status("pending")

    def delete_task(self):
        selected = self.task_tree.selection()
        if not selected:
            return
        name = self.task_tree.item(selected[0], "values")[0]
        self.tasks = [t for t in self.tasks if t.name != name]
        for t in self.tasks:
            t.dependencies = [d for d in t.dependencies if d != name]
        self.refresh_tasks()

    # ------------------------------------------------------------ results
    def _build_results_tab(self, tab):
        content = tk.Frame(tab, bg=BG)
        content.pack(fill="both", expand=True, padx=40, pady=22)

        controls = tk.Frame(content, bg=BG)
        controls.pack(fill="x")
        Pill(controls, "Run A* (best plan)", lambda: self.run_allocation("astar"),
             kind="solid", color=TEAL, fg=BG, height=40).pack(side="left",
                                                              padx=(0, 10))
        Pill(controls, "Run Greedy (quick plan)", lambda: self.run_allocation("greedy"),
             kind="outline", color=TEAL, height=40).pack(side="left", padx=(0, 10))
        Pill(controls, "Compare A* vs Greedy", self.run_compare,
             kind="outline", color=GOLD, height=40).pack(side="left", padx=(0, 16))
        tk.Label(controls, text="Re-plan from day", bg=BG, fg=MUT,
                 font=F_TEXT).pack(side="left")
        self.replan_day = _entry(controls, 5)
        self.replan_day.insert(0, "5")
        self.replan_day.pack(side="left", padx=(6, 4), ipady=3)
        tk.Label(controls, text="(day 0 = 1/12)", bg=BG, fg=MUT,
                 font=F_SMALL).pack(side="left", padx=(0, 10))
        Pill(controls, "Re-plan (keeps done)", self.run_replan,
             kind="outline", color=TEAL, height=40).pack(side="left")

        status_card = tk.Frame(content, bg=WHITE, highlightbackground=BORD,
                               highlightthickness=1)
        status_card.pack(fill="x", pady=(14, 0))
        tk.Frame(status_card, bg=TEAL, width=5).pack(side="left", fill="y")
        self.result_status = tk.Label(
            status_card, text="Press 'Run A* (best plan)' to see who should "
                              "do what, or 'Compare A* vs Greedy' to see why "
                              "A* is worth it.",
            bg=WHITE, fg=INK, font=(SANS, 10, "bold"), anchor="w",
            justify="left", wraplength=1000)
        self.result_status.pack(side="left", fill="x", expand=True,
                                padx=14, pady=12)

        body = tk.Frame(content, bg=BG)
        body.pack(fill="both", expand=True, pady=(14, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(1, weight=1)

        table_card = Card(body, "The plan - who does what", bar=TEAL)
        table_card.grid(row=0, column=0, rowspan=2, sticky="nsew",
                        padx=(0, 12))
        self.result_tree = ttk.Treeview(
            table_card.body,
            columns=("task", "member", "finish", "deadline", "mismatch", "late"),
            show="headings", height=8, style="Paper.Treeview")
        self.result_tree.heading("task", text="TASK")
        self.result_tree.heading("member", text="WHO")
        self.result_tree.heading("finish", text="FINISHES")
        self.result_tree.heading("deadline", text="DUE")
        self.result_tree.heading("mismatch", text="MISSING")
        self.result_tree.heading("late", text="DAYS LATE")
        self.result_tree.column("task", width=215)
        self.result_tree.column("member", width=80, anchor="center")
        self.result_tree.column("finish", width=150, anchor="center")
        self.result_tree.column("deadline", width=140, anchor="center")
        for col in ("mismatch", "late"):
            self.result_tree.column(col, width=100, anchor="center")
        self.result_tree.pack(fill="both", expand=True, pady=(10, 0))

        self.gap_note = NoteStrip(
            body, "Why the gap matters",
            "A* explores with the true cost g(n) + an admissible estimate h(n), "
            "so its plan is provably the cheapest. Greedy chases h(n) alone and "
            "cannot see the overload it creates.",
            edge=GOLD)
        self.gap_note.grid(row=2, column=0, sticky="ew", padx=(0, 12),
                           pady=(12, 0))

        wl_card = Card(body, "Hours each member will do", bar=TEAL)
        wl_card.grid(row=0, column=1, sticky="nsew")
        self.workload_canvas = tk.Canvas(wl_card.body, bg=WHITE, height=170,
                                         highlightthickness=0)
        self.workload_canvas.pack(fill="both", expand=True, pady=(8, 0))

        cmp_card = Card(body, "Plan cost: A* vs Greedy", bar=TEAL)
        cmp_card.grid(row=1, column=1, rowspan=2, sticky="nsew", pady=(12, 0))
        self.compare_canvas = tk.Canvas(cmp_card.body, bg=WHITE, height=150,
                                        highlightthickness=0)
        self.compare_canvas.pack(fill="both", expand=True, pady=(8, 0))
        tk.Label(cmp_card.body,
                 text="Same tasks, two search methods. A* always finds the "
                      "cheapest plan; Greedy is faster but can overload "
                      "someone.",
                 bg=WHITE, fg=MUT, font=F_SMALL, justify="left",
                 wraplength=340).pack(anchor="w", pady=(4, 0))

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
        self._draw_workload_chart(self.workload_canvas, fair)
        self._draw_workload_chart(self.dash_workload_canvas, fair)
        self.select_tab(3)

    def _show_breakdown(self, breakdown, label, expanded, elapsed):
        self.result_tree.delete(*self.result_tree.get_children())
        for i, row in enumerate(breakdown["rows"]):
            self.result_tree.insert(
                "", "end",
                values=(row["task"], row["member"],
                        format_day_full(row["finish_day"]),
                        format_day_full(row["deadline_day"]),
                        "yes" if row["mismatch"] else "no",
                        f"{row['days_late']:g} d"),
                tags=("late" if row["days_late"] > 0 else "ok",))
        self.result_tree.tag_configure("late", foreground=TERRA)
        self.result_tree.tag_configure("ok", foreground=INK)
        self.result_status.config(
            text=f"{label}: plan cost {breakdown['g']} - "
                 f"missing skills {breakdown['mismatch_total']:g}, "
                 f"{breakdown['lateness_total']:g} days late, "
                 f"overload {breakdown['overload_total']:g}. "
                 f"Checked {expanded} options in {elapsed:.2f} s.")

    def run_compare(self):
        try:
            validate_project(self.members, self.tasks)
        except ValidationError as e:
            messagebox.showerror("Cannot compare", str(e))
            return
        comp = compare(self.members, self.tasks)
        self.last_compare = comp
        a, g = comp["astar"], comp["greedy"]
        gap = comp["optimal_gap"]
        if gap > 1e-9:
            verdict = f"A* is better by {gap:.2f}"
        else:
            verdict = "both found the same cost here"
        self.result_status.config(
            text=f"A*: cost {a['cost']:.2f} (checked {a['expanded']} options)"
                 f"   ·   Greedy: cost {g['cost']:.2f} (checked "
                 f"{g['expanded']} options)   ·   {verdict}.")
        self._draw_compare_chart(a["cost"], g["cost"])
        self.select_tab(3)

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
                             f"RE-PLAN from {format_day(day)} (day {day:g}); "
                             f"finished tasks stay fixed "
                             f"({', '.join(out['frozen']) or 'none'})",
                             out["result"].expanded, out["result"].elapsed)
        fair = fairness(self.members, out["plan"], self.tasks)
        self._draw_workload_chart(self.workload_canvas, fair)
        self._draw_workload_chart(self.dash_workload_canvas, fair)
        self.select_tab(3)

    # ------------------------------------------------------------- charts
    def _draw_workload_chart(self, canvas, fair):
        c = canvas
        c.delete("all")
        hours = fair["hours"]
        if not hours:
            return
        width = c.winfo_width() or 400
        top, base = 42, 150
        max_h = max(hours.values()) or 1
        scale_max = max_h * 1.15
        for frac in (0.25, 0.5, 0.75, 1.0):
            y = base - (base - top) * frac
            c.create_line(20, y, width - 20, y, fill="#eee6d3")
        names = list(hours.items())
        bar_w = min(58, (width - 60) / len(names) - 24)
        gap = (width - 60 - bar_w * len(names)) / (len(names) + 1)
        x = 30 + gap
        for i, (name, h) in enumerate(names):
            height = (base - top) * (h / scale_max)
            color = BAR_COLORS[i % len(BAR_COLORS)]
            _rrect(c, x, base - height, x + bar_w, base, 8,
                   fill=color, outline="")
            c.create_text(x + bar_w / 2, base + 12, text=name, fill=MUT,
                          font=F_SMALL)
            c.create_text(x + bar_w / 2, base - height - 10, text=f"{h:g} h",
                          fill=INK, font=(SANS, 9, "bold"))
            x += bar_w + gap
        c.create_text(24, 10, anchor="w",
                      text=f"mean {fair['mean']} h   ·   stdev {fair['stdev']}",
                      fill=MUT, font=F_SMALL)
        c.create_text(24, 24, anchor="w",
                      text="share of weekly hours: " + ", ".join(
                          f"{k} {v}%" for k, v in
                          fair["utilization_pct"].items()),
                      fill=MUT, font=F_SMALL)

    def _draw_compare_chart(self, astar_cost, greedy_cost):
        c = self.compare_canvas
        c.delete("all")
        width = c.winfo_width() or 360
        top, base = 34, 130
        max_c = max(astar_cost, greedy_cost, 1) * 1.15
        for frac in (0.25, 0.5, 0.75, 1.0):
            y = base - (base - top) * frac
            c.create_line(20, y, width - 20, y, fill="#eee6d3")
        slot = (width - 60) / 2
        for i, (label, cost, color) in enumerate(
                (("A*", astar_cost, TEAL), ("Greedy", greedy_cost, TERRA))):
            height = (base - top) * (cost / max_c)
            x = 30 + slot * i + (slot - 64) / 2
            _rrect(c, x, base - height, x + 64, base, 8, fill=color, outline="")
            c.create_text(x + 32, base + 12, text=label, fill=MUT, font=F_SMALL)
            c.create_text(x + 32, base - height - 10, text=f"{cost:.0f}",
                          fill=INK, font=(SANS, 10, "bold"))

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
            note = ("Scenario 1 loaded: 3 members, 6 real project tasks, "
                    "36 hours of work, 14 hours per week each.")
        elif number == 2:
            self.members, self.tasks = scenario_2()
            note = ("Scenario 2 loaded: Design the Solution -> "
                    "Build the Prototype -> Write the Report.")
        else:
            self.members, self.tasks, day, who, lost = scenario_3()
            for m in self.members:
                if m.name == who:
                    m.weekly_hours -= lost
            self.replan_day.delete(0, "end")
            self.replan_day.insert(0, str(int(day)))
            note = (f"Scenario 3 loaded: 2 tasks done, {who} now has "
                    f"{14 - lost:.0f} h/week. Press 'Re-plan (keeps done)' "
                    f"- today is day {day:g} ({format_day(day)}).")
        self.refresh_members()
        self.refresh_tasks()
        self.dash_status.config(text=note)


def run_app():
    app = FairShareApp()
    app.mainloop()
