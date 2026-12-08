from fastapi import HTTPException


def fail(code: str, status: int = 400, field: str | None = None) -> HTTPException:
    """The browser turns `code` into a Marathi or English message."""
    return HTTPException(status, detail={"code": code, "field": field})
