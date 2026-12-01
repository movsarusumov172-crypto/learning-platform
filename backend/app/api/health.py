import sqlite3

from fastapi import APIRouter, Request, Response, status

from app.database.connection import check_database

router = APIRouter()


@router.get("/health", include_in_schema=False)
def health(request: Request, response: Response) -> dict[str, str]:
    try:
        check_database(request.app.state.settings.database_path)
    except sqlite3.Error:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}

    return {"status": "ok"}
