"""Точка входа API"""

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from sqlalchemy import func, select

from . import admin, auth, course, tasks
from .db import Base, SessionLocal, engine
from .errors import install_error_handlers
from .models import Course, User

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "probability_theory.json"


def init_db() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.scalar(select(func.count()).select_from(Course)):
            course.import_course(db, json.loads(SEED_FILE.read_text(encoding="utf-8")))
        admin_email = os.getenv("ADMIN_EMAIL")
        admin_password = os.getenv("ADMIN_PASSWORD")
        if admin_email and admin_password and not db.scalar(select(User).where(User.email == admin_email)):
            db.add(User(email=admin_email, password_hash=auth.hash_password(admin_password), role="admin"))
            db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Knowledge Map API", version="0.1.0", lifespan=lifespan)
install_error_handlers(app)
for module in (auth, course, tasks, admin):
    app.include_router(module.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/health")
def health_root():
    return {"status": "ok"}
