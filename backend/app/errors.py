"""Единый формат ошибок API: {code, message, details, requestId}."""

import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list | None = None, headers: dict | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


def _body(code: str, message: str, details: list | None = None) -> dict:
    body = {"code": code, "message": message, "requestId": "req-" + uuid.uuid4().hex[:10]}
    if details:
        body["details"] = details
    return body


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, exc: ApiError):
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(part) for part in err["loc"] if part != "body"), "issue": err["msg"]}
            for err in exc.errors()
        ]
        return JSONResponse(_body("VALIDATION_ERROR", "Запрос заполнен неверно", details), status_code=400)
