"""Input validation for team members, tasks and whole projects."""

from typing import List

from models import Member, Task, SKILL_MIN, SKILL_MAX, TASK_STATUSES


class ValidationError(ValueError):
    pass


def validate_member(member: Member, existing_names: List[str] = None) -> None:
    if not member.name or not member.name.strip():
        raise ValidationError("Member name cannot be empty.")
    if existing_names and member.name in existing_names:
        raise ValidationError(f"A member named '{member.name}' already exists.")
    if member.weekly_hours <= 0:
        raise ValidationError(f"{member.name}: weekly hours must be positive.")
    if member.weekly_hours > 168:
        raise ValidationError(f"{member.name}: weekly hours cannot exceed 168.")
    for category, level in member.skills.items():
        if not category.strip():
            raise ValidationError(f"{member.name}: skill category cannot be empty.")
        if not (SKILL_MIN <= int(level) <= SKILL_MAX):
            raise ValidationError(
                f"{member.name}: skill '{category}' must be between "
                f"{SKILL_MIN} and {SKILL_MAX}.")


def validate_task(task: Task, existing_names: List[str] = None) -> None:
    if not task.name or not task.name.strip():
        raise ValidationError("Task name cannot be empty.")
    if existing_names and task.name in existing_names:
        raise ValidationError(f"A task named '{task.name}' already exists.")
    if task.estimated_hours <= 0:
        raise ValidationError(f"{task.name}: estimated hours must be positive.")
    if task.deadline_day < 0:
        raise ValidationError(f"{task.name}: deadline cannot be negative.")
    if not (SKILL_MIN <= int(task.required_skill_level) <= SKILL_MAX):
        raise ValidationError(
            f"{task.name}: required skill level must be between "
            f"{SKILL_MIN} and {SKILL_MAX}.")
    if not task.required_skill_category.strip():
        raise ValidationError(f"{task.name}: required skill category cannot be empty.")
    if task.status not in TASK_STATUSES:
        raise ValidationError(
            f"{task.name}: status must be one of {', '.join(TASK_STATUSES)}.")


def validate_project(members: List[Member], tasks: List[Task]) -> None:
    """Cross-object checks: duplicates, dependency targets and cycles."""
    if not members:
        raise ValidationError("Add at least one team member.")
    if not tasks:
        raise ValidationError("Add at least one task.")

    member_names = [m.name for m in members]
    if len(set(member_names)) != len(member_names):
        raise ValidationError("Duplicate member names are not allowed.")
    task_names = [t.name for t in tasks]
    if len(set(task_names)) != len(task_names):
        raise ValidationError("Duplicate task names are not allowed.")

    for m in members:
        validate_member(m)
    for t in tasks:
        validate_task(t)
        for dep in t.dependencies:
            if dep == t.name:
                raise ValidationError(f"{t.name}: a task cannot depend on itself.")
            if dep not in task_names:
                raise ValidationError(
                    f"{t.name}: unknown dependency '{dep}'.")

    _check_cycles(tasks)


def _check_cycles(tasks: List[Task]) -> None:
    deps = {t.name: list(t.dependencies) for t in tasks}
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {name: WHITE for name in deps}

    def visit(node: str, trail: List[str]) -> None:
        color[node] = GRAY
        for nxt in deps[node]:
            if color[nxt] == GRAY:
                cycle = " -> ".join(trail + [node, nxt])
                raise ValidationError(f"Dependency cycle detected: {cycle}.")
            if color[nxt] == WHITE:
                visit(nxt, trail + [node])
        color[node] = BLACK

    for name in deps:
        if color[name] == WHITE:
            visit(name, [])
