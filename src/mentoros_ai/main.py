"""Internal AI service. No database, Java process or Ollama required for decisions."""

import hmac
import logging
import time
from contextlib import asynccontextmanager
from typing import Annotated, Any
from uuid import UUID, uuid4

import httpx
from fastapi import Depends, FastAPI, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mentoros_ai.adapters.http_backend import HTTPBackendContextLoader
from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.assessment.schemas import Evaluator
from mentoros_ai.assessment.service import evaluate_assessment
from mentoros_ai.contracts.adaptive import AdaptiveLearningResult, AdaptiveRequest
from mentoros_ai.contracts.assessment import AssessmentRequest, AssessmentResponse
from mentoros_ai.contracts.context import ContextLoader
from mentoros_ai.contracts.errors import ErrorResponse, HealthResponse
from mentoros_ai.contracts.mastery import MasteryRequest, MasteryResponse
from mentoros_ai.contracts.misconceptions import MisconceptionRequest, MisconceptionResponse
from mentoros_ai.contracts.tutoring import (
    TutoringGenerationResponse,
    TutoringRequest,
    TutoringResponse,
)
from mentoros_ai.core.config import Settings, get_settings, reject_content_tracing
from mentoros_ai.core.exceptions import MentorOSError
from mentoros_ai.core.logging import configure_logging, request_id_var
from mentoros_ai.mastery.service import propose_mastery
from mentoros_ai.misconceptions.evidence import analyze_misconceptions
from mentoros_ai.teaching.generation import TeachingGenerator

MAX_BODY_BYTES = 262144
bearer = HTTPBearer(auto_error=False)


def create_app(
    settings: Settings | None = None, *, loader: ContextLoader | None = None,
    evaluator: Evaluator | None = None, generator: TeachingGenerator | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    # Revalidate even injected/copied settings so test adapters cannot bypass release guards.
    settings = Settings.model_validate(settings.model_dump())
    if settings.app_env == "production":
        reject_content_tracing()
    if settings.app_env == "production" and isinstance(loader, InMemoryContextLoader):
        raise ValueError("Production cannot inject a synthetic loader")
    evaluator = evaluator or MathEvaluator(timeout_seconds=settings.sympy_timeout_seconds)
    client = httpx.AsyncClient(base_url=settings.backend_base_url)
    if loader is None:
        loader = (
            InMemoryContextLoader(environment=settings.app_env)
            if settings.backend_mode == "mock" else HTTPBackendContextLoader(
                client, token_provider=settings.backend_token.get_secret_value,
                timeout_seconds=settings.backend_timeout_seconds,
            )
        )
    service = TutoringAgentService(loader, evaluator, generator=generator, settings=settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            if len(settings.service_token.get_secret_value().strip()) < 32:
                raise RuntimeError("Set SERVICE_TOKEN to a secret of at least 32 characters")
            configure_logging(settings.log_level)
            yield
        finally:
            await client.aclose()

    app = FastAPI(title="MentorOS AI internal API", version="1.0.0", lifespan=lifespan)

    def error(code: str, status: int, request: Request) -> JSONResponse:
        return JSONResponse(status_code=status, content={
            "error": {"code": code, "request_id": getattr(request.state, "trace_id", None)},
        })

    def authorized(value: str) -> bool:
        token = settings.service_token.get_secret_value()
        return len(token) >= 32 and hmac.compare_digest(value.encode(), f"Bearer {token}".encode())

    async def authenticate(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
    ) -> None:
        # Middleware enforces this before reading a body. Dependency publishes the
        # same Bearer security requirement in OpenAPI.
        if credentials is None or not authorized(f"{credentials.scheme} {credentials.credentials}"):
            raise MentorOSError("Service authentication failed")

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        started = time.monotonic()
        try:
            trace_id = str(UUID(request.headers.get("X-Request-ID", "")))
        except ValueError:
            trace_id = str(uuid4())
        request.state.trace_id = trace_id
        context_token = request_id_var.set(trace_id)
        try:
            if request.url.path != "/health" and not authorized(request.headers.get("Authorization", "")):
                response = error("service_unauthorized", 401, request)
            else:
                data = bytearray()
                async for chunk in request.stream():
                    data.extend(chunk)
                    if len(data) > MAX_BODY_BYTES:
                        response = error("request_too_large", 413, request)
                        break
                else:
                    request._body = bytes(data)
                    try:
                        response = await call_next(request)
                    except Exception:  # noqa: BLE001 -- final key-safe HTTP exception boundary
                        # Suppress the server's traceback logger too: exception
                        # messages from providers may contain trusted answer keys.
                        response = error("internal_error", 500, request)
            response.headers["X-Request-ID"] = trace_id
            response.headers["Cache-Control"] = "no-store"
            logging.getLogger("mentoros_ai.api").info("request_complete", extra={
                "status": response.status_code, "duration_ms": round((time.monotonic() - started) * 1000),
            })
            return response
        finally:
            request_id_var.reset(context_token)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default includes the rejected input, possibly a private key.
        return error("invalid_request", 422, request)

    @app.exception_handler(MentorOSError)
    async def domain_error(request: Request, exc: MentorOSError):
        return error(exc.code, exc.status_code, request)

    @app.exception_handler(ValueError)
    async def evidence_error(request: Request, exc: ValueError):
        return error("invalid_evidence", 422, request)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        return error("internal_error", 500, request)

    @app.get("/health", response_model=HealthResponse)
    async def health():
        return {"status": "ok", "service": "mentoros-ai", "contract_version": "1"}

    errors: dict[int | str, dict[str, Any]] = {status: {
        "description": description, "model": ErrorResponse,
    } for status, description in [
        (401, "Service authentication required"), (403, "Context ownership mismatch"),
        (404, "Authorized context unavailable"), (413, "Request exceeds 256 KiB"),
        (409, "Attempt already present in supplied observation ledger"),
        (422, "Invalid request or evidence"), (503, "Backend unavailable"),
        (500, "Sanitized internal error"),
    ]}
    dependencies = [Depends(authenticate)]

    @app.post("/internal/v1/tutoring/decide", response_model=TutoringResponse,
              dependencies=dependencies, responses=errors)
    async def decide(payload: TutoringRequest):
        return await service.decide(payload)

    @app.post("/internal/v1/assessment/evaluate", response_model=AssessmentResponse,
              dependencies=dependencies, responses=errors)
    async def evaluate(payload: AssessmentRequest):
        return await evaluate_assessment(payload, evaluator)

    @app.post("/internal/v1/mastery/calculate", response_model=MasteryResponse,
              dependencies=dependencies, responses=errors)
    async def mastery(payload: MasteryRequest):
        return propose_mastery(payload)

    @app.post("/internal/v1/misconceptions/analyze", response_model=MisconceptionResponse,
              dependencies=dependencies, responses=errors)
    async def misconceptions(payload: MisconceptionRequest):
        return analyze_misconceptions(payload)

    @app.post("/internal/v1/tutoring/generate", response_model=TutoringGenerationResponse,
              dependencies=dependencies, responses=errors)
    async def generate(payload: TutoringRequest):
        return await service.generate(payload)

    @app.post("/internal/v1/tutoring/adapt", response_model=AdaptiveLearningResult,
              dependencies=dependencies, responses=errors)
    async def adapt(payload: AdaptiveRequest):
        return await service.adapt(payload)

    return app


app = create_app()
