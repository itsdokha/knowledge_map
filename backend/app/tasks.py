"""Задания, попытки, диагностика"""

import random
from typing import Literal, Union

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import events, progress
from .auth import current_user
from .course import course_elements, descendants, pick_task
from .db import get_db
from .errors import ApiError
from .models import Attempt, CourseElement, Diagnostic, Task, TaskElement, User, now

router = APIRouter(tags=["tasks"])

DIAGNOSTIC_MIN, DIAGNOSTIC_TARGET, DIAGNOSTIC_MAX = 10, 12, 15


class ChoiceAnswer(BaseModel):
    type: Literal["choice"]
    optionId: str


class NumericAnswer(BaseModel):
    type: Literal["numeric"]
    value: float


class EssayAnswer(BaseModel):
    type: Literal["essay"]
    text: str = Field(min_length=1, max_length=1000)


class AttemptCreate(BaseModel):
    taskId: str
    answer: Union[ChoiceAnswer, NumericAnswer, EssayAnswer] = Field(discriminator="type")


class DiagnosticCreate(BaseModel):
    sectionId: str


def task_out(task: Task) -> dict:
    """Задание без ответа"""
    out = {"id": task.id, "type": task.type, "text": task.body["text"]}
    if task.type == "choice":
        out["options"] = task.body["options"]
    if task.body.get("hint"):
        out["hint"] = task.body["hint"]
    return out


def check_answer(task: Task, answer: BaseModel) -> str:
    """Автопроверка (FR-6)"""
    if task.type == "choice":
        return "correct" if answer.optionId == task.answer_key["correct"] else "incorrect"
    if task.type == "numeric":
        diff = abs(answer.value - task.answer_key["value"])
        return "correct" if diff <= task.answer_key.get("tolerance", 0) + 1e-9 else "incorrect"
    raise ValueError(task.type)


def task_element_ids(db: Session, task_id: str) -> list[str]:
    return list(db.scalars(select(TaskElement.element_id).where(TaskElement.task_id == task_id)))


def attempt_out(db: Session, attempt: Attempt, task: Task, updated: list | None = None) -> dict:
    if updated is None:
        states = progress.states_for(db, attempt.user_id, task_element_ids(db, task.id))
        updated = list(states.values())
    return {
        "id": attempt.id,
        "taskId": attempt.task_id,
        "status": attempt.status,
        "result": attempt.result,
        "explanation": attempt.explanation,
        "referenceSolution": task.reference_solution if attempt.status == "checked" else None,
        "updatedElements": [{"elementId": s.element_id, "state": s.state} for s in updated],
        "createdAt": attempt.created_at.isoformat(),
    }


@router.post("/attempts", status_code=201)
def create_attempt(
    body: AttemptCreate,
    response: Response,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    answer = body.answer.model_dump()
    existing = db.scalar(select(Attempt).where(Attempt.user_id == user.id, Attempt.idempotency_key == idempotency_key))
    if existing:
        if existing.task_id != body.taskId or existing.answer != answer:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT", "Этот ключ уже использован для другого ответа")
        response.status_code = 201 if existing.status == "checked" else 202
        return attempt_out(db, existing, db.get(Task, existing.task_id))

    task = db.get(Task, body.taskId)
    if not task:
        raise ApiError(404, "NOT_FOUND", "Задание не найдено")
    if body.answer.type != task.type:
        if body.answer.type == "essay":
            raise ApiError(400, "VALIDATION_ERROR", "Развёрнутые ответы с AI-проверкой появятся в следующей итерации")
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Тип ответа не совпадает с типом задания",
            [{"field": "answer.type", "issue": f"expected {task.type}"}],
        )

    result = check_answer(task, body.answer)
    attempt = Attempt(
        user_id=user.id,
        task_id=task.id,
        answer=answer,
        status="checked",
        result=result,
        score=progress.SCORES[result],
        idempotency_key=idempotency_key,
    )
    db.add(attempt)
    db.flush()
    updated = progress.recalc(db, user.id, task_element_ids(db, task.id))
    db.commit()
    return attempt_out(db, attempt, task, updated)


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    attempt = db.get(Attempt, attempt_id)
    if not attempt:
        raise ApiError(404, "NOT_FOUND", "Попытка не найдена")
    if attempt.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Нет доступа к этим данным")
    return attempt_out(db, attempt, db.get(Task, attempt.task_id))


def build_diagnostic(topic_tasks: dict[str, list[str]], rng: random.Random) -> list[str]:
    """Набор заданий диагностики (FR-5)"""
    chosen: list[str] = []
    for tasks in topic_tasks.values():
        free = [t for t in tasks if t not in chosen]
        if free:
            chosen.append(rng.choice(free))
    rest = sorted({t for tasks in topic_tasks.values() for t in tasks} - set(chosen))
    rng.shuffle(rest)
    target = min(max(DIAGNOSTIC_TARGET, len(chosen)), DIAGNOSTIC_MAX)
    chosen += rest[: max(0, target - len(chosen))]
    order = {t: i for i, tasks in enumerate(topic_tasks.values()) for t in tasks}
    return sorted(chosen, key=lambda t: order[t])


@router.post("/diagnostics", status_code=201)
def start_diagnostic(body: DiagnosticCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    section = db.get(CourseElement, body.sectionId)
    if not section or section.type != "section" or section.status != "published":
        raise ApiError(404, "NOT_FOUND", "Раздел не найден")
    elements = course_elements(db, section.course_id)
    inner = descendants(elements, section.id)
    topic_tasks: dict[str, list[str]] = {}
    for topic in (e for e in inner if e.type == "topic"):
        ids = [topic.id] + [e.id for e in descendants(elements, topic.id)]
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
    task_ids = build_diagnostic(topic_tasks, random.Random())
    if not task_ids:
        raise ApiError(404, "NOT_FOUND", "В разделе пока нет заданий")
    diagnostic = Diagnostic(user_id=user.id, section_id=section.id, task_ids=task_ids)
    db.add(diagnostic)
    db.commit()
    tasks = {t.id: t for t in db.scalars(select(Task).where(Task.id.in_(task_ids)))}
    return {
        "id": diagnostic.id,
        "courseId": section.course_id,
        "sectionId": section.id,
        "sectionTitle": section.title,
        "tasks": [task_out(tasks[i]) for i in task_ids],
    }


@router.post("/diagnostics/{diagnostic_id}/finish")
def finish_diagnostic(diagnostic_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    diagnostic = db.get(Diagnostic, diagnostic_id)
    if not diagnostic:
        raise ApiError(404, "NOT_FOUND", "Диагностика не найдена")
    if diagnostic.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Нет доступа к этим данным")
    if diagnostic.finished_at is None:
        diagnostic.finished_at = now()
        events.log(db, user.id, "diagnostic_finished", {"sectionId": diagnostic.section_id})
        db.commit()
    return {"id": diagnostic.id, "sectionId": diagnostic.section_id}


@router.get("/elements/{element_id}/task")
def element_task(
    element_id: str, source: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    element = db.get(CourseElement, element_id)
    if not element or element.status != "published":
        raise ApiError(404, "NOT_FOUND", "Элемент не найден")
    task = pick_task(db, user.id, element_id)
    if not task:
        raise ApiError(404, "NOT_FOUND", "По этому элементу пока нет заданий")
    if source == "recommendation":
        events.log(db, user.id, "recommendation_started", {"elementId": element_id, "taskId": task.id})
        db.commit()
    return {
        "element": {"id": element.id, "title": element.title, "courseId": element.course_id},
        "task": task_out(task),
    }
