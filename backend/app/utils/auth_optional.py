from typing import Any

import jwt
from fastapi import Header

from backend.app.config import settings


def current_identity(
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return {"student_id": None, "role": "kiosk"}
    token = authorization.split(" ", 1)[1].strip()
    if not settings.JWT_SECRET:
        return {"student_id": None, "role": "kiosk"}
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return {"student_id": None, "role": "kiosk"}
    return {
        "student_id": payload.get("sub"),
        "role": payload.get("role", "student"),
    }
