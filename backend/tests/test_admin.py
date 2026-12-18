"""Сценарии администратора: импорт файла и банк заданий."""

import json
import uuid

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Course
from conftest import register

API = "/api/v1"


def admin_login(client):
    response = client.post(f"{API}/auth/login", json={"email": "admin@km.test", "password": "admin-pass"})
    assert response.status_code == 200


def test_import_csv_file_and_reject_invalid_cycle(client):
    admin_login(client)
    csv = (
        "id,type,title,description,parent,prerequisites\n"
        "S,section,Новый раздел,,,\n"
        "A,topic,Тема А,,S,\n"
        "B,topic,Тема Б,,S,A\n"
    )
    response = client.post(f"{API}/admin/courses/import-file", json={"filename": "course.csv", "content": csv})
    assert response.status_code == 201, response.text
    course_id = response.json()["id"]
    elements = client.get(f"{API}/admin/courses/{course_id}/elements").json()
    assert [element["title"] for element in elements] == ["Новый раздел", "Тема А", "Тема Б"]
    section = client.get(f"{API}/courses/{course_id}/sections").json()[0]
    assert section["diagnosticReady"] is False
    assert client.post(f"{API}/diagnostics", json={"sectionId": section["id"]}).status_code == 409

    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(Course))
    invalid = csv.replace("A,topic,Тема А,,S,", "A,topic,Тема А,,S,B")
    rejected = client.post(f"{API}/admin/courses/import-file", json={"filename": "cycle.csv", "content": invalid})
    assert rejected.status_code == 400
    assert "Строка 4" in rejected.json()["message"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Course)) == before


def test_import_json_file_and_student_access(client):
    admin_login(client)
    data = {"title": "JSON курс", "elements": [{"id": "S", "type": "section", "title": "Раздел"}], "tasks": []}
    response = client.post(
        f"{API}/admin/courses/import-file", json={"filename": "course.json", "content": json.dumps(data)}
    )
    assert response.status_code == 201
    course_id = response.json()["id"]
    client.post(f"{API}/auth/logout")
    register(client)
    assert client.get(f"{API}/admin/courses/{course_id}/elements").status_code == 403
    assert client.get(f"{API}/admin/courses/{course_id}/tasks").status_code == 403
    assert (
        client.post(f"{API}/admin/courses/import-file", json={"filename": "x.json", "content": "{}"}).status_code == 403
    )


def test_task_crud_and_attempt_history_protection(client):
    admin_login(client)
    course_id = client.get(f"{API}/courses").json()[0]["id"]
    element_id = client.get(f"{API}/admin/courses/{course_id}/elements").json()[1]["id"]
    path = f"{API}/admin/courses/{course_id}/tasks"
    choice = {
        "type": "choice",
        "text": "Новый вопрос?",
        "elements": [element_id],
        "options": [{"id": "a", "text": "Да"}, {"id": "b", "text": "Нет"}],
        "correctOptionId": "a",
        "referenceSolution": "Правильный вариант — да.",
    }
    invalid = client.post(path, json={**choice, "elements": []})
    assert invalid.status_code == 400
    assert client.post(path, json={**choice, "referenceSolution": ""}).status_code == 400
    created = client.post(path, json=choice)
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]
    assert any(task["id"] == task_id for task in client.get(path).json())

    numeric = {
        "type": "numeric",
        "text": "Сколько будет 2+2?",
        "elements": [element_id],
        "value": 4,
        "tolerance": 0,
        "referenceSolution": "2 + 2 = 4.",
    }
    updated = client.put(f"{API}/admin/tasks/{task_id}", json=numeric)
    assert updated.status_code == 200
    assert updated.json()["value"] == 4
    assert updated.json()["options"] == []

    client.post(f"{API}/auth/logout")
    register(client)
    attempt = client.post(
        f"{API}/attempts",
        json={"taskId": task_id, "answer": {"type": "numeric", "value": 4}},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert attempt.status_code == 201
    assert client.put(f"{API}/admin/tasks/{task_id}", json=numeric).status_code == 403
    client.post(f"{API}/auth/logout")
    admin_login(client)
    assert client.put(f"{API}/admin/tasks/{task_id}", json=numeric).status_code == 409
    assert client.delete(f"{API}/admin/tasks/{task_id}").status_code == 409

    unused = client.post(path, json=choice).json()["id"]
    assert client.delete(f"{API}/admin/tasks/{unused}").status_code == 204
    assert all(task["id"] != unused for task in client.get(path).json())
