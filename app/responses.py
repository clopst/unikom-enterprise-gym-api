from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def success(
    data: Any,
    message: str,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {"status": "success", "message": message, "data": data}
    return JSONResponse(jsonable_encoder(body), status_code=status_code, headers=headers)


def error(message: str, status_code: int, headers: dict[str, str] | None = None) -> JSONResponse:
    body = {"status": "error", "message": message, "data": None}
    return JSONResponse(body, status_code=status_code, headers=headers)
