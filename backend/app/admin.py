"""Загрузка файлов курса и управление банком заданий."""

import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .auth import admin_user
from .course import CourseModelError, get_course_or_404, import_course, parse_elements_csv
from .db import get_db
from .errors import ApiError
from .models import Attempt, CourseElement, Task, TaskElement, User, new_id

router = APIRouter(prefix="/admin", tags=["admin"])


class CourseFile(BaseModel):
    filename: str
    content: str = Field(max_length=5_000_000)
    title: str | None = None


class ChoiceOption(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class TaskInput(BaseModel):
    type: Literal["choice", "numeric"]
    text: str = Field(min_length=1, max_length=2000)
    elements: list[str] = Field(min_length=1)
    referenceSolution: str = ""
    options: list[ChoiceOption] = Field(default_factory=list)
    correctOptionId: str | None = None
    value: float | None = Field(default=None, allow_inf_nan=False)
    tolerance: float = Field(default=0, ge=0, allow_inf_nan=False)
    hint: str = ""

    @model_validator(mode="after")
    def valid_answer(self):
        if not self.text.strip() or not self.referenceSolution.strip() or len(set(self.elements)) != len(self.elements):
            raise ValueError("Укажите условие, эталонное решение и неповторяющиеся элементы")
        if self.type == "choice":
            ids = [option.id for option in self.options]
            if len(ids) < 2 or len(ids) != len(set(ids)) or self.correctOptionId not in ids:
                raise ValueError("Нужны два разных варианта и правильный вариант из списка")
            if any(not option.text.strip() for option in self.options):
                raise ValueError("Текст варианта не может быть пустым")
        elif self.value is None:
            raise ValueError("Для числового задания укажите правильный ответ")
        return self


def _course_error(exc: CourseModelError) -> ApiError:
    details = [{"field": f"row {exc.row}" if exc.row else "file", "issue": exc.message}]
    if exc.cycle:
        details.append({"field": "cycle", "issue": ", ".join(exc.cycle)})
    return ApiError(400, "VALIDATION_ERROR", exc.message, details)


@router.post("/courses/import-file", status_code=201)
def import_file(body: CourseFile, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    filename = Path(body.filename)
    content = body.content.lstrip("\ufeff")
    if body.title is not None and not body.title.strip():
        raise ApiError(400, "VALIDATION_ERROR", "Название курса не может быть пустым")
    try:
        if filename.suffix.lower() == ".json":
            data = json.loads(content)
            if not isinstance(data, dict):
                raise CourseModelError("JSON-файл должен содержать объект курса")
            if body.title:
                data["title"] = body.title.strip()
            course = import_course(db, data)
        elif filename.suffix.lower() == ".csv":
            rows = parse_elements_csv(content)
            course = import_course(db, {"title": (body.title or filename.stem).strip(), "tasks": []}, rows)
        else:
            raise CourseModelError("Поддерживаются только файлы .json и .csv")
    except json.JSONDecodeError as exc:
        raise ApiError(400, "VALIDATION_ERROR", f"Некорректный JSON: строка {exc.lineno}") from exc
    except CourseModelError as exc:
        raise _course_error(exc) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError(400, "VALIDATION_ERROR", "Некорректная структура файла") from exc
    return {"id": course.id, "title": course.title}


@router.get("/courses/{course_id}/elements")
def list_elements(course_id: str, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    get_course_or_404(db, course_id)
    return [
        {"id": element.id, "title": element.title, "type": element.type}
        for element in db.scalars(
            select(CourseElement).where(CourseElement.course_id == course_id).order_by(CourseElement.position)
        )
    ]


def _task_out(db: Session, task: Task) -> dict:
    element_ids = list(db.scalars(select(TaskElement.element_id).where(TaskElement.task_id == task.id)))
    return {
        "id": task.id,
        "courseId": task.course_id,
        "type": task.type,
        "text": task.body["text"],
        "elements": element_ids,
        "referenceSolution": task.reference_solution,
        "options": task.body.get("options", []),
        "correctOptionId": task.answer_key.get("correct"),
        "value": task.answer_key.get("value"),
        "tolerance": task.answer_key.get("tolerance", 0),
        "hint": task.body.get("hint", ""),
    }


@router.get("/courses/{course_id}/tasks")
def list_tasks(course_id: str, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    get_course_or_404(db, course_id)
    tasks = db.scalars(select(Task).where(Task.course_id == course_id).order_by(Task.position))
    return [_task_out(db, task) for task in tasks]


def _apply_task(db: Session, task: Task, body: TaskInput) -> None:
    ids = set(body.elements)
    found = set(
        db.scalars(select(CourseElement.id).where(CourseElement.course_id == task.course_id, CourseElement.id.in_(ids)))
    )
    if found != ids:
        raise ApiError(400, "VALIDATION_ERROR", "Все элементы задания должны принадлежать выбранному курсу")
    task.type = body.type
    task.body = {"text": body.text.strip()}
    if body.type == "choice":
        task.body["options"] = [option.model_dump() for option in body.options]
        task.answer_key = {"correct": body.correctOptionId}
    else:
        if body.hint:
            task.body["hint"] = body.hint
        task.answer_key = {"value": body.value, "tolerance": body.tolerance}
    task.reference_solution = body.referenceSolution
    db.execute(delete(TaskElement).where(TaskElement.task_id == task.id))
    db.add_all(TaskElement(task_id=task.id, element_id=element_id) for element_id in body.elements)


@router.post("/courses/{course_id}/tasks", status_code=201)
def create_task(course_id: str, body: TaskInput, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    get_course_or_404(db, course_id)
    position = db.scalar(select(func.coalesce(func.max(Task.position), -1) + 1).where(Task.course_id == course_id))
    task = Task(course_id=course_id, code=new_id(), type=body.type, body={}, answer_key={}, position=position)
    db.add(task)
    db.flush()
    _apply_task(db, task, body)
    db.commit()
    return _task_out(db, task)


def _editable_task(db: Session, task_id: str) -> Task:
    task = db.get(Task, task_id)
    if not task:
        raise ApiError(404, "NOT_FOUND", "Задание не найдено")
    if db.scalar(select(Attempt.id).where(Attempt.task_id == task_id).limit(1)):
        raise ApiError(409, "TASK_IN_USE", "Задание уже решали; его нельзя изменить или удалить")
    return task


@router.put("/tasks/{task_id}")
def update_task(task_id: str, body: TaskInput, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    task = _editable_task(db, task_id)
    _apply_task(db, task, body)
    db.commit()
    return _task_out(db, task)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: str, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    task = _editable_task(db, task_id)
    db.execute(delete(TaskElement).where(TaskElement.task_id == task.id))
    db.delete(task)
    db.commit()
