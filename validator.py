
from asyncio import tasks
from typing import List

from models import Member, Task, TASK_STATUSES


class ValidationError(ValueError):
    pass


def validate_member(member: Member, existing_names: List[str] = None):

    if not member.name or not member.name.strip():#   "" or " "

        raise ValidationError("Member name cannot be empty.")
    
    if existing_names and member.name.strip().casefold() in [n.strip().casefold() for n in existing_names]: 
        
        raise ValidationError(f"A member named '{member.name}' already exists.")
    
    if member.weekly_hours <= 0:

        raise ValidationError(f"{member.name}: weekly hours must be positive.")
    
    if member.weekly_hours > 168:#24*7

        raise ValidationError(f"{member.name}: weekly hours cannot exceed 168.")
    
    for skill in member.skills:#skils of the member

        if not str(skill).strip():

            raise ValidationError(f"{member.name}: skill names cannot be empty.")


def validate_task(task: Task, existing_names: List[str] = None):

    if not task.name or not task.name.strip():

        raise ValidationError("Task name cannot be empty.")
    
    if existing_names and task.name.strip().casefold() in [n.strip().casefold() for n in existing_names]: # Change: Case insensitive
        
        raise ValidationError(f"A task named '{task.name}' already exists.")
    
    if task.estimated_hours <= 0:

        raise ValidationError(f"{task.name}: estimated hours must be positive.")
    
    if task.deadline_day < 0:

        raise ValidationError(f"{task.name}: deadline cannot be negative.")
    
    if task.hours_done < 0:

        raise ValidationError(f"{task.name}: hours done cannot be negative.")
    
    if task.hours_done > task.estimated_hours:

        raise ValidationError(f"{task.name}: hours done cannot exceed the estimated hours.")
   
    if not task.required_skills:

        raise ValidationError(f"{task.name}: select at least one required skill.")
    
    for skill in task.required_skills:
     
     if skill.strip() == "":

        raise ValidationError(f"{task.name}: required skills cannot be empty.")
     
    if task.status not in TASK_STATUSES:

        raise ValidationError(f"{task.name}: status must be one of {TASK_STATUSES}.")


def validate_project(members: List[Member], tasks: List[Task]):
    
    if not members:
    
        raise ValidationError("Add at least one team member.")
    
    if not tasks:
    
        raise ValidationError("Add at least one task.")
    
    member_names = []
    for m in members:
        name = m.name.strip().casefold()
        member_names.append(name)
    
    if len(set(member_names)) != len(member_names):

        raise ValidationError("Duplicate member names are not allowed.")

    
    task_names_clear = []

    for t in tasks:
        name = t.name.strip().casefold()
        task_names_clear.append(name)

    if len(set(task_names_clear)) != len(task_names_clear): 

        raise ValidationError("Duplicate task names are not allowed.")

    for m in members:
        validate_member(m)#call the first methode 
    for t in tasks:
        validate_task(t)
    validate_dependencies(tasks)# call the validate_dependencies function to check for cycles and self-links in task dependencies


def validate_dependencies(tasks: List[Task]):

    task_names = {task.name for task in tasks}

    for task in tasks:

        for dependency in task.dependencies:

            if dependency == task.name:

                raise ValidationError(f"{task.name}: a task cannot depend on itself.")
            if dependency not in task_names:
                raise ValidationError(f"{task.name}: unknown dependency '{dependency}'.")
     
    _check_cycles(tasks)


def _check_cycles(tasks: List[Task]):

    deps = {t.name: list(t.dependencies) for t in tasks}

    unvisted, current, done = 0, 1, 2

    color = {name: unvisted for name in deps}

    def visit(node: str, trail: List[str]):
        color[node] = current
        for nxt in deps[node]:

            if color[nxt] == current:

                cycle = " -> ".join(trail + [node, nxt])

                raise ValidationError(f"Dependency cycle detected: {cycle}.")
            
            if color[nxt] == unvisted:

                visit(nxt, trail + [node])

        color[node] = done

    for name in deps:
        if color[name] == unvisted:
            visit(name, [])
