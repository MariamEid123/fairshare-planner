"""Input validation for team members, tasks and whole projects."""

from typing import List

from models import Member, Task, TASK_STATUSES


class ValidationError(ValueError):
    pass


def validate_member(member: Member, existing_names: List[str] = None) -> None:
    if not member.name or not member.name.strip():
        raise ValidationError("Member name cannot be empty.")
    if existing_names and member.name.strip().casefold() in [n.strip().casefold() for n in existing_names]: # Changed: Case insensitive and removed whitespaces
        raise ValidationError(f"A member named '{member.name}' already exists.")
    if member.weekly_hours <= 0:
        raise ValidationError(f"{member.name}: weekly hours must be positive.")
    if member.weekly_hours > 168:
        raise ValidationError(f"{member.name}: weekly hours cannot exceed 168.")
    for skill in member.skills:
        if not str(skill).strip():
            raise ValidationError(f"{member.name}: skill names cannot be empty.")


def validate_task(task: Task, existing_names: List[str] = None) -> None:
    if not task.name or not task.name.strip():
        raise ValidationError("Task name cannot be empty.")
    if existing_names and task.name.strip().casefold() in [n.strip().casefold() for n in existing_names]: # Change: Case insensitive
        raise ValidationError(f"A task named '{task.name}' already exists.")
    if task.estimated_hours <= 0:
        raise ValidationError(f"{task.name}: estimated hours must be positive.")
    if task.deadline_day < 0:
        raise ValidationError(f"{task.name}: deadline cannot be negative.")
    # Rafiq: check the new hours_done field too.
    if task.hours_done < 0:
        raise ValidationError(f"{task.name}: hours done cannot be negative.")
    if task.hours_done > task.estimated_hours:
        raise ValidationError(
            f"{task.name}: hours done cannot exceed the estimated hours.")
    if not task.required_skills:
        raise ValidationError(f"{task.name}: select at least one required skill.")
    if any(not skill.strip() for skill in task.required_skills):
        raise ValidationError(f"{task.name}: required skills cannot be empty.")
    if task.status not in TASK_STATUSES:
        raise ValidationError(
            f"{task.name}: status must be one of {', '.join(TASK_STATUSES)}.")


def validate_project(members: List[Member], tasks: List[Task]) -> None:
    """Cross-object checks: duplicates, dependency targets and cycles."""
    if not members:
        raise ValidationError("Add at least one team member.")
    if not tasks:
        raise ValidationError("Add at least one task.")

    member_names = [m.name.strip().casefold() for m in members] # added strip() and casefold()
    if len(set(member_names)) != len(member_names):
        raise ValidationError("Duplicate member names are not allowed.")
    task_names_clear = [t.name.strip().casefold() for t in tasks]
    if len(set(task_names_clear)) != len(task_names_clear): # changed
        raise ValidationError("Duplicate task names are not allowed.")

    for m in members:
        validate_member(m)
    for t in tasks:
        validate_task(t)
    validate_dependencies(tasks)


def validate_dependencies(tasks: List[Task]) -> None:
    """Validate dependency references and reject self-links and cycles."""
    task_names = {task.name for task in tasks}
    for task in tasks:
        for dependency in task.dependencies:
            if dependency == task.name:
                raise ValidationError(
                    f"{task.name}: a task cannot depend on itself.")
            if dependency not in task_names:
                raise ValidationError(
                    f"{task.name}: unknown dependency '{dependency}'.")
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
