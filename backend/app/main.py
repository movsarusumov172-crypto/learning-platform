import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from sqlite3 import OperationalError

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.learning import router as learning_router
from app.config import Settings
from app.database.migrate import migrate
from app.services.auth import AuthService
from app.services.course_builder import BackgroundRunner
from app.services.errors import ApiError
from app.services.lesson_engine import AssessmentInputError, AssessmentUnavailable, LessonEngine
from app.services.learning import LearningService
from app.services.mail import build_mailer
from app.services.published_engine import PublishedEngineCourse
from app.services.reference_course import ReferenceCourse

logger = logging.getLogger(__name__)


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status, content={"error": {"code": code, "message": message, "details": {}}},
        headers={"Cache-Control": "no-store"},
    )


def create_app(
    settings: Settings | None = None, *, engine: LessonEngine | None = None,
    run_in_background: BackgroundRunner | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        active_engine = engine
        if active_engine is None:
            active_engine = (
                PublishedEngineCourse.from_environment(settings.ai_engine_dir)
                if settings.ai_enabled else ReferenceCourse()
            )
        migrate(settings.database_path)
        if isinstance(active_engine, PublishedEngineCourse):
            active_engine.provider.bind_database(settings.database_path)
        app.state.settings = settings
        learning_service = LearningService(settings.database_path, active_engine, run_in_background)
        app.state.learning_service = learning_service
        app.state.auth_service = (
            AuthService(settings.database_path, settings.auth_secret, build_mailer(settings.mail))
            if settings.auth_secret is not None else None
        )
        learning_service.builder.resume_unfinished()
        yield
        learning_service.builder.shutdown()

    app = FastAPI(title="Learning Platform Backend", lifespan=lifespan)
    if settings.frontend_origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=list(settings.frontend_origins), allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "PUT"], allow_headers=["Content-Type", "X-CSRF-Token"],
        )

    @app.middleware("http")
    async def prevent_private_caching(
        request: Request, call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(AssessmentUnavailable)
    async def assessment_unavailable(_request: Request, _exc: AssessmentUnavailable) -> JSONResponse:
        return error_response(503, "assessment_unavailable", "Answer assessment is temporarily unavailable.")

    @app.exception_handler(AssessmentInputError)
    async def assessment_input_error(_request: Request, _exc: AssessmentInputError) -> JSONResponse:
        return error_response(422, "invalid_answers", "The grader could not accept an answer.")

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return error_response(422, "invalid_request", "Request does not match the API schema.")

    @app.exception_handler(OperationalError)
    async def database_error(_request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("SQLite operation failed", exc_info=exc)
        return error_response(503, "storage_unavailable", "Storage is temporarily unavailable.")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error in %s %s", request.method, request.url.path, exc_info=exc)
        return error_response(500, "internal_error", "The server could not complete the request.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> Response:
        if request.url.path.startswith("/api/v1/"):
            response = error_response(exc.status_code, "http_error", str(exc.detail))
            if exc.headers:
                response.headers.update(exc.headers)
            return response
        return await http_exception_handler(request, exc)

    app.include_router(health_router)
    app.include_router(learning_router)
    app.include_router(auth_router)
    return app


app = create_app()
