"""API-тесты"""

import uuid

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Event, Task
from conftest import register

API = "/api/v1"


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def first_course(client):
    return client.get(f"{API}/courses").json()[0]["id"]


def answer(client, task, correct=True, key=None):
    with SessionLocal() as db:
        full = db.get(Task, task["id"])
    if full.type == "choice":
        option = (
            full.answer_key["correct"]
            if correct
            else next(o["id"] for o in task["options"] if o["id"] != full.answer_key["correct"])
        )
        body = {"type": "choice", "optionId": option}
    else:
        body = {"type": "numeric", "value": full.answer_key["value"] if correct else full.answer_key["value"] + 100}
    return client.post(
        f"{API}/attempts",
        json={"taskId": task["id"], "answer": body},
        headers={"Idempotency-Key": key or str(uuid.uuid4())},
    )


def test_tc_1_1_and_1_2_register_login(client):
    register(client)
    assert client.get(f"{API}/me").status_code == 200
    client.post(f"{API}/auth/logout")
    assert client.get(f"{API}/me").status_code == 401
    bad = client.post(f"{API}/auth/login", json={"email": "student@km.test", "password": "wrong"})
    assert bad.status_code == 401 and bad.json()["message"] == "Неверный email или пароль"
    dup = client.post(f"{API}/auth/register", json={"email": "student@km.test", "password": "secret1"})
    assert dup.status_code == 409
    assert client.post(f"{API}/auth/login", json={"email": "student@km.test", "password": "secret1"}).status_code == 200


def test_main_scenario_and_tc_11_1_events(client):
    register(client)
    course_id = first_course(client)
    section = client.get(f"{API}/courses/{course_id}/sections").json()[0]
    assert section["diagnosticReady"] is True
    diag = client.post(f"{API}/diagnostics", json={"sectionId": section["id"]}).json()
    assert diag["courseId"] == course_id
    assert 10 <= len(diag["tasks"]) <= 15

    for i, task in enumerate(diag["tasks"]):
        r = answer(client, task, correct=i % 3 != 0)
        assert r.status_code == 201, r.text
        assert r.json()["status"] == "checked" and r.json()["referenceSolution"]
    client.post(f"{API}/diagnostics/{diag['id']}/finish")

    data = client.get(f"{API}/courses/{course_id}/map", params={"sectionId": section["id"]}).json()
    states = {e["state"] for e in data["elements"]}
    assert states - {"not_studied"}
    step = data["nextStep"]
    assert step["reason"] and step["taskId"]

    card = client.get(f"{API}/elements/{step['elementId']}").json()
    assert {"rule", "attempts", "prerequisites", "dependents"} <= card.keys()

    started = client.get(f"{API}/elements/{step['elementId']}/task", params={"source": "recommendation"})
    assert started.status_code == 200
    assert started.json()["element"]["courseId"] == course_id

    with SessionLocal() as db:
        types = set(db.scalars(select(Event.type)))
    assert types == {"registered", "diagnostic_finished", "recommendation_shown", "recommendation_started"}


def test_idempotent_attempt(client):
    register(client)
    section = client.get(f"{API}/courses/{first_course(client)}/sections").json()[0]
    task = client.post(f"{API}/diagnostics", json={"sectionId": section["id"]}).json()["tasks"][0]
    key = str(uuid.uuid4())
    first = answer(client, task, key=key)
    again = answer(client, task, key=key)
    assert first.json()["id"] == again.json()["id"]
    conflict = answer(client, task, correct=False, key=key)
    assert conflict.status_code == 409 and conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"


def test_tc_n4_1_student_cannot_read_other_data(client):
    register(client, "a@km.test")
    section = client.get(f"{API}/courses/{first_course(client)}/sections").json()[0]
    task = client.post(f"{API}/diagnostics", json={"sectionId": section["id"]}).json()["tasks"][0]
    attempt_id = answer(client, task).json()["id"]
    client.post(f"{API}/auth/logout")

    register(client, "b@km.test")
    r = client.get(f"{API}/attempts/{attempt_id}")
    assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN"
    assert client.post(f"{API}/admin/courses/import", json={}).status_code == 403


def test_tc_4_1_task_without_element_rejected(client):
    client.post(f"{API}/auth/login", json={"email": "admin@km.test", "password": "admin-pass"})
    bad = {
        "title": "X",
        "elements": [{"id": "A", "type": "topic", "title": "A"}],
        "tasks": [{"id": "t", "type": "numeric", "text": "?", "answer": 1, "elements": []}],
    }
    r = client.post(f"{API}/admin/courses/import", json=bad)
    assert r.status_code == 400 and r.json()["code"] == "VALIDATION_ERROR"


def test_validation_error_format(client):
    register(client)
    r = client.post(f"{API}/attempts", json={"taskId": "x"}, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert r.status_code == 400
    assert set(r.json()) >= {"code", "message", "requestId"}
