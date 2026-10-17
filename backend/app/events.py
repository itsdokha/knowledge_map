"""Модуль events: журнал событий для метрик M-2 и GR-1 (FR-11)."""

from sqlalchemy.orm import Session

from .models import Event

EVENT_TYPES = {"registered", "diagnostic_finished", "recommendation_shown", "recommendation_started"}


def log(db: Session, user_id: str, event_type: str, payload: dict | None = None) -> None:
    """Добавляет событие в текущую транзакцию; фиксирует его вызывающий код вместе с действием."""
    assert event_type in EVENT_TYPES, event_type
    db.add(Event(user_id=user_id, type=event_type, payload=payload or {}))
