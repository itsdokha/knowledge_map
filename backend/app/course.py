"""Модель курса, карта, карточка"""

import csv
import io
from dataclasses import dataclass, field

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import events, progress, recommendations
from .auth import admin_user, current_user
from .db import get_db
from .errors import ApiError
from .models import Attempt, Course, CourseElement, Dependency, Task, TaskElement, User

router = APIRouter(tags=["course"])

ELEMENT_TYPES = ("section", "topic", "concept", "knowledge", "ability", "skill")
TASK_TYPES = ("choice", "numeric")
DIAGNOSTIC_MIN, DIAGNOSTIC_TARGET, DIAGNOSTIC_MAX = 10, 12, 15


class CourseModelError(Exception):
    def __init__(self, message: str, row: int | None = None, cycle: list[str] | None = None):
        super().__init__(message)
        self.message = message
        self.row = row
        self.cycle = cycle or []


@dataclass
class ElementRow:
    row: int
    code: str
    type: str
    title: str
    description: str = ""
    parent: str | None = None
    prerequisites: list[str] = field(default_factory=list)


# загрузка курса


def parse_elements_csv(text: str) -> list[ElementRow]:
    """Элементы из CSV"""
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for i, rec in enumerate(reader, start=2):
        prereq = [p.strip() for p in (rec.get("prerequisites") or "").split(";") if p.strip()]
        rows.append(
            ElementRow(
                i,
                (rec.get("id") or "").strip(),
                (rec.get("type") or "").strip(),
                (rec.get("title") or "").strip(),
                (rec.get("description") or "").strip(),
                (rec.get("parent") or "").strip() or None,
                prereq,
            )
        )
    return rows


def parse_elements_json(items: list[dict]) -> list[ElementRow]:
    return [
        ElementRow(
            i,
            str(item.get("id", "")).strip(),
            str(item.get("type", "")).strip(),
            str(item.get("title", "")).strip(),
            str(item.get("description", "")).strip(),
            item.get("parent") or None,
            list(item.get("prerequisites") or []),
        )
        for i, item in enumerate(items, start=1)
    ]


def find_cycle(rows: list[ElementRow]) -> tuple[int, list[str]] | None:
    """Поиск цикла (DFS)"""
    graph = {r.code: r.prerequisites for r in rows}
    row_of = {r.code: r.row for r in rows}
    color = {code: 0 for code in graph}  # 0 новый, 1 в стеке, 2 готов
    stack: list[str] = []

    def visit(code: str) -> list[str] | None:
        color[code] = 1
        stack.append(code)
        for nxt in graph[code]:
            if color[nxt] == 1:
                return stack[stack.index(nxt) :]
            if color[nxt] == 0:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        color[code] = 2
        return None

    for code in graph:
        if color[code] == 0:
            cycle = visit(code)
            if cycle:
                return max(row_of[c] for c in cycle), cycle
    return None


def validate_elements(rows: list[ElementRow]) -> None:
    seen: set[str] = set()
    for r in rows:
        if not r.code or not r.title:
            raise CourseModelError(f"Строка {r.row}: не заполнены id или название", r.row)
        if r.code in seen:
            raise CourseModelError(f"Строка {r.row}: id «{r.code}» повторяется", r.row)
        if r.type not in ELEMENT_TYPES:
            raise CourseModelError(f"Строка {r.row}: неизвестный тип «{r.type}»", r.row)
        seen.add(r.code)
    for r in rows:
        if r.parent and r.parent not in seen:
            raise CourseModelError(f"Строка {r.row}: родитель «{r.parent}» не найден", r.row)
        for p in r.prerequisites:
            if p not in seen:
                raise CourseModelError(f"Строка {r.row}: пререквизит «{p}» не найден", r.row)
            if p == r.code:
                raise CourseModelError(f"Строка {r.row}: элемент «{p}» зависит сам от себя", r.row, [p])
    cycle = find_cycle(rows)
    if cycle:
        row, codes = cycle
        raise CourseModelError(f"Строка {row}: циклическая зависимость между элементами {', '.join(codes)}", row, codes)


def validate_tasks(tasks: list[dict], codes: set[str]) -> None:
    for i, t in enumerate(tasks, start=1):
        label = f"Задание {t.get('id', i)}"
        if t.get("type") not in TASK_TYPES:
            raise CourseModelError(f"{label}: неизвестный тип задания «{t.get('type')}»")
        if not t.get("elements"):
            raise CourseModelError(f"{label}: задание должно быть привязано хотя бы к одному элементу")
        for code in t["elements"]:
            if code not in codes:
                raise CourseModelError(f"{label}: элемент «{code}» не найден")
        if t["type"] == "choice":
            options = {o["id"] for o in t.get("options", [])}
            if t.get("answer") not in options:
                raise CourseModelError(f"{label}: правильный вариант не входит в список вариантов")
        if t["type"] == "numeric" and not isinstance(t.get("answer"), (int, float)):
            raise CourseModelError(f"{label}: для числового задания нужен числовой ответ")


def import_course(db: Session, data: dict, rows: list[ElementRow] | None = None) -> Course:
    """Импорт курса одной транзакцией"""
    if rows is None:
        rows = parse_elements_json(data.get("elements", []))
    if not rows:
        raise CourseModelError("В курсе должен быть хотя бы один элемент")
    validate_elements(rows)
    tasks = data.get("tasks", [])
    validate_tasks(tasks, {r.code for r in rows})

    try:
        course = Course(title=data.get("title", "Курс"))
        db.add(course)
        db.flush()
        by_code: dict[str, CourseElement] = {}
        for pos, r in enumerate(rows):
            el = CourseElement(
                course_id=course.id, code=r.code, type=r.type, title=r.title, description=r.description, position=pos
            )
            db.add(el)
            by_code[r.code] = el
        db.flush()
        for r in rows:
            if r.parent:
                by_code[r.code].parent_id = by_code[r.parent].id
            for p in r.prerequisites:
                db.add(Dependency(element_id=by_code[r.code].id, prerequisite_id=by_code[p].id))
        for pos, t in enumerate(tasks):
            body = {"text": t["text"]}
            if t["type"] == "choice":
                body["options"] = t["options"]
                key = {"correct": t["answer"]}
            else:
                key = {"value": t["answer"], "tolerance": t.get("tolerance", 0)}
                if t.get("hint"):
                    body["hint"] = t["hint"]
            task = Task(
                course_id=course.id,
                code=str(t.get("id", pos)),
                type=t["type"],
                body=body,
                answer_key=key,
                reference_solution=t.get("solution", ""),
                position=pos,
            )
            db.add(task)
            db.flush()
            for code in t["elements"]:
                db.add(TaskElement(task_id=task.id, element_id=by_code[code].id))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return course


# чтение курса


def course_elements(db: Session, course_id: str) -> list[CourseElement]:
    return list(
        db.scalars(
            select(CourseElement)
            .where(CourseElement.course_id == course_id, CourseElement.status == "published")
            .order_by(CourseElement.position)
        )
    )


def descendants(elements: list[CourseElement], root_id: str) -> list[CourseElement]:
    children: dict[str | None, list[CourseElement]] = {}
    for el in elements:
        children.setdefault(el.parent_id, []).append(el)
    result, queue = [], [root_id]
    while queue:
        current = queue.pop(0)
        for child in children.get(current, []):
            result.append(child)
            queue.append(child.id)
    return result


def topic_tasks_for_section(db: Session, elements: list[CourseElement], section: CourseElement) -> dict[str, list[str]]:
    topic_tasks: dict[str, list[str]] = {}
    for topic in (element for element in descendants(elements, section.id) if element.type == "topic"):
        ids = [topic.id] + [element.id for element in descendants(elements, topic.id)]
        topic_tasks[topic.id] = list(
            dict.fromkeys(
                db.scalars(
                    select(TaskElement.task_id)
                    .join(Task, Task.id == TaskElement.task_id)
                    .where(TaskElement.element_id.in_(ids))
                    .order_by(Task.position)
                )
            )
        )
    return topic_tasks


def diagnostic_ready(topic_tasks: dict[str, list[str]]) -> bool:
    distinct_tasks = {task_id for tasks in topic_tasks.values() for task_id in tasks}
    return (
        0 < len(topic_tasks) <= DIAGNOSTIC_MAX and all(topic_tasks.values()) and len(distinct_tasks) >= DIAGNOSTIC_MIN
    )


def course_dependencies(db: Session, element_ids: list[str]) -> list[tuple[str, str]]:
    if not element_ids:
        return []
    rows = db.execute(
        select(Dependency.element_id, Dependency.prerequisite_id).where(Dependency.element_id.in_(element_ids))
    )
    return [(a, b) for a, b in rows]


def elements_with_tasks(db: Session, element_ids: list[str]) -> set[str]:
    if not element_ids:
        return set()
    return set(db.scalars(select(TaskElement.element_id).where(TaskElement.element_id.in_(element_ids)).distinct()))


def pick_task(db: Session, user_id: str, element_id: str) -> Task | None:
    """Задание, которое решали реже всего"""
    tasks = list(
        db.scalars(
            select(Task)
            .join(TaskElement, TaskElement.task_id == Task.id)
            .where(TaskElement.element_id == element_id)
            .order_by(Task.position)
        )
    )
    if not tasks:
        return None
    attempts = list(
        db.scalars(select(Attempt).where(Attempt.user_id == user_id, Attempt.task_id.in_([t.id for t in tasks])))
    )

    count: dict[str, int] = {}
    last: dict[str, float] = {}
    for a in attempts:
        count[a.task_id] = count.get(a.task_id, 0) + 1
        last[a.task_id] = max(last.get(a.task_id, 0.0), a.created_at.timestamp())
    return min(tasks, key=lambda t: (count.get(t.id, 0), last.get(t.id, 0.0), t.position))


def get_course_or_404(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if not course:
        raise ApiError(404, "NOT_FOUND", "Курс не найден")
    return course


@router.get("/courses")
def list_courses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "title": c.title} for c in db.scalars(select(Course).order_by(Course.title))]


@router.get("/courses/{course_id}/sections")
def list_sections(course_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_course_or_404(db, course_id)
    elements = course_elements(db, course_id)
    result = []
    for section in (e for e in elements if e.type == "section"):
        inner = descendants(elements, section.id)
        topic_tasks = topic_tasks_for_section(db, elements, section)
        states = progress.states_for(db, user.id, [e.id for e in inner])
        learnable = elements_with_tasks(db, [e.id for e in inner])
        result.append(
            {
                "id": section.id,
                "title": section.title,
                "description": section.description,
                "topics": sum(1 for e in inner if e.type == "topic"),
                "mastered": sum(1 for i in learnable if states.get(i) and states[i].state == "mastered"),
                "total": len(learnable),
                "studied": any(s.attempts_used > 0 for s in states.values()),
                "diagnosticReady": diagnostic_ready(topic_tasks),
            }
        )
    return result


@router.get("/courses/{course_id}/map")
def course_map(
    course_id: str, sectionId: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    get_course_or_404(db, course_id)
    elements = course_elements(db, course_id)
    if sectionId:
        section = next((e for e in elements if e.id == sectionId and e.type == "section"), None)
        if not section:
            raise ApiError(404, "NOT_FOUND", "Раздел не найден")
        elements = [section] + descendants(elements, section.id)
    ids = [e.id for e in elements]
    states = progress.states_for(db, user.id, ids)
    deps = course_dependencies(db, ids)
    in_scope = set(ids)
    deps = [(a, b) for a, b in deps if b in in_scope]
    learnable = elements_with_tasks(db, ids)

    nodes = [recommendations.Node(e.id, e.title) for e in elements if e.id in learnable]
    step = recommendations.recommend(nodes, deps, {i: s.state for i, s in states.items()})
    next_step = None
    if step:
        task = pick_task(db, user.id, step["elementId"])
        next_step = {**step, "taskId": task.id if task else None}
        events.log(db, user.id, "recommendation_shown", {"elementId": step["elementId"]})
        db.commit()

    return {
        "courseId": course_id,
        "elements": [
            {
                "id": e.id,
                "type": e.type,
                "title": e.title,
                "parentId": e.parent_id,
                "state": states[e.id].state if e.id in states else "not_studied",
                "hasTasks": e.id in learnable,
            }
            for e in elements
        ],
        "dependencies": [{"elementId": a, "prerequisiteId": b} for a, b in deps],
        "nextStep": next_step,
    }


@router.get("/elements/{element_id}")
def element_card(element_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    el = db.get(CourseElement, element_id)
    if not el or el.status != "published":
        raise ApiError(404, "NOT_FOUND", "Элемент не найден")
    prereq_ids = list(db.scalars(select(Dependency.prerequisite_id).where(Dependency.element_id == el.id)))
    dependent_ids = list(db.scalars(select(Dependency.element_id).where(Dependency.prerequisite_id == el.id)))
    related = {
        e.id: e for e in db.scalars(select(CourseElement).where(CourseElement.id.in_(prereq_ids + dependent_ids)))
    }
    states = progress.states_for(db, user.id, [el.id] + prereq_ids + dependent_ids)
    own = states.get(el.id)
    attempts = progress.recent_attempts(db, user.id, el.id)
    task_codes = {t.id: t for t in db.scalars(select(Task).where(Task.id.in_([a.task_id for a in attempts])))}
    parent = db.get(CourseElement, el.parent_id) if el.parent_id else None

    def short(ids: list[str]) -> list[dict]:
        return [
            {
                "id": i,
                "title": related[i].title,
                "type": related[i].type,
                "state": states[i].state if i in states else "not_studied",
            }
            for i in ids
            if i in related
        ]

    return {
        "id": el.id,
        "type": el.type,
        "title": el.title,
        "description": el.description,
        "parent": {"id": parent.id, "title": parent.title} if parent else None,
        "state": own.state if own else "not_studied",
        "rule": own.rule if own else "Попыток пока нет",
        "attempts": [
            {
                "id": a.id,
                "result": a.result,
                "createdAt": a.created_at.isoformat(),
                "task": task_codes[a.task_id].body["text"][:90] if a.task_id in task_codes else "",
            }
            for a in attempts
        ],
        "prerequisites": short(prereq_ids),
        "dependents": short(dependent_ids),
        "hasTasks": bool(elements_with_tasks(db, [el.id])),
    }


@router.post("/admin/courses/import", status_code=201)
def admin_import(data: dict, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    try:
        course = import_course(db, data)
    except CourseModelError as exc:
        details = [{"field": f"row {exc.row}" if exc.row else "file", "issue": exc.message}]
        if exc.cycle:
            details.append({"field": "cycle", "issue": ", ".join(exc.cycle)})
        raise ApiError(400, "VALIDATION_ERROR", exc.message, details)
    return {"id": course.id, "title": course.title}
