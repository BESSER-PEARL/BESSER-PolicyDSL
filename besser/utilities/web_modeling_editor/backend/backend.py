"""
BESSER Backend API

This module provides FastAPI endpoints for the BESSER web modeling editor backend.
It handles code generation from UML diagrams using various generators.

The editor is available at: https://editor.besser-pearl.org
"""

# Standard library imports
import asyncio
import logging
import os
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse

try:
    from besser.llm.catalog import load_model_catalog
except ImportError:
    def load_model_catalog(): pass

try:
    from besser.utilities.provenance import get_besser_version, get_build_sha
except ImportError:
    def get_besser_version(): return "unknown"
    def get_build_sha(): return "unknown"

try:
    from besser.utilities.web_modeling_editor.backend.middleware import setup_middleware
except ImportError:
    def setup_middleware(app): pass

# Backend constants (no circular dependency risk)
from besser.utilities.web_modeling_editor.backend.constants.constants import (
    MAX_REQUEST_SIZE,
    API_VERSION,
    DEFAULT_CORS_ORIGINS,
)

# Pre-load services.converters before config to avoid circular import
import besser.utilities.web_modeling_editor.backend.services.converters  # noqa: F401

# Backend configuration (safe now that converters are loaded)
from besser.utilities.web_modeling_editor.backend.config import (
    SUPPORTED_GENERATORS,
)

# Backend response models
from besser.utilities.web_modeling_editor.backend.models.responses import (
    ApiInfoResponse,
)

# Backend exceptions
from besser.utilities.web_modeling_editor.backend.services.exceptions import (
    ConversionError,
    ValidationError,
    GenerationError,
)

# Temporary file cleanup
from besser.utilities.web_modeling_editor.backend.services.cleanup import (
    cleanup_old_temp_files,
    schedule_cleanup,
)

# Application routers (always present)
from besser.utilities.web_modeling_editor.backend.routers import (
    github_oauth,
    generation_router,
    conversion_router,
    validation_router,
    deployment_router,
)

try:
    from besser.utilities.web_modeling_editor.backend.routers import github_deploy_api
    _HAS_GITHUB_DEPLOY_ROUTER = True
except ImportError:
    _HAS_GITHUB_DEPLOY_ROUTER = False

# Optional routers (new in BESSER-master, present if installed)
try:
    from besser.utilities.web_modeling_editor.backend.routers import kg_router
    _HAS_KG_ROUTER = True
except ImportError:
    _HAS_KG_ROUTER = False

try:
    from besser.utilities.web_modeling_editor.backend.routers import spec_driven_router
    _HAS_SPEC_DRIVEN_ROUTER = True
except ImportError:
    _HAS_SPEC_DRIVEN_ROUTER = False

try:
    from besser.utilities.web_modeling_editor.backend.routers import telemetry_router
    _HAS_TELEMETRY_ROUTER = True
except ImportError:
    _HAS_TELEMETRY_ROUTER = False

try:
    from besser.utilities.web_modeling_editor.backend.routers import agent_simulator_router
    _HAS_AGENT_SIMULATOR_ROUTER = True
except ImportError:
    _HAS_AGENT_SIMULATOR_ROUTER = False

# Per-app state, built in the lifespan
from besser.utilities.web_modeling_editor.backend.services.agent_simulation import AgentSimulatorState
from besser.utilities.web_modeling_editor.backend.services.deployment.session_store import GitHubSessions

try:
    from besser.utilities.web_modeling_editor.backend.services.kg.validation import consistency_check_slots
    _HAS_KG_VALIDATION = True
except ImportError:
    _HAS_KG_VALIDATION = False
    def consistency_check_slots(): return None

try:
    from besser.utilities.web_modeling_editor.backend.services.reverse_engineering import sdmx_import_slots
    _HAS_REVERSE_ENGINEERING = True
except ImportError:
    _HAS_REVERSE_ENGINEERING = False
    def sdmx_import_slots(): return None

try:
    from besser.utilities.web_modeling_editor.backend.services.validators.alloy.semantic_consistency import (
        semantic_check_slots,
    )
    _HAS_SEMANTIC_CHECK = True
except ImportError:
    _HAS_SEMANTIC_CHECK = False
    def semantic_check_slots(): return None

try:
    from besser.utilities.web_modeling_editor.backend.services.spec_driven import (
        SpecDrivenRuntime,
    )
    from besser.utilities.web_modeling_editor.backend.services.spec_driven.run_record import enable_run_log
    _HAS_SPEC_DRIVEN = True
except ImportError:
    _HAS_SPEC_DRIVEN = False
    def enable_run_log(): pass

from besser.utilities.web_modeling_editor.backend.settings import BackendSettings, get_settings

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' https://api.github.com https://github.com; "
            "frame-ancestors 'none'"
        )
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


class RequestSizeLimitMiddleware:
    """Reject requests that exceed MAX_REQUEST_SIZE.

    Pure ASGI on purpose, and not ``BaseHTTPMiddleware``. Inspects
    ``content-length`` and counts bytes as they stream past, leaving the body
    untouched for the application to read normally.
    """

    def __init__(self, app, max_size: Optional[int] = None):
        self.app = app
        self.max_size = MAX_REQUEST_SIZE if max_size is None else max_size

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)

        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length")
        if declared:
            try:
                if int(declared) > self.max_size:
                    return await StarletteResponse(
                        "Request too large", status_code=413)(scope, receive, send)
            except ValueError:
                pass

        seen = 0

        async def counting_receive():
            nonlocal seen
            message = await receive()
            if message.get("type") == "http.request":
                seen += len(message.get("body", b"") or b"")
                if seen > self.max_size:
                    logger.warning(
                        "Request body exceeded %d bytes with content-length %r; "
                        "cutting the stream", self.max_size, declared)
                    return {"type": "http.disconnect"}
            return message

        return await self.app(scope, counting_receive, send)


def _validate_env_vars() -> None:
    """Log a warning for each optional environment variable that is not set."""
    settings = BackendSettings()
    optional = {
        "GITHUB_CLIENT_ID": settings.github_client_id,
        "GITHUB_CLIENT_SECRET": settings.github_client_secret.get_secret_value(),
        "SMTP_PASSWORD": settings.smtp_password.get_secret_value(),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY"),
        "AGENT_SIMULATOR_API_TOKEN": settings.agent_simulator_api_token.get_secret_value(),
    }
    for var, value in optional.items():
        if not value:
            logger.warning(
                "Optional environment variable %s is not set. "
                "Related functionality will be unavailable.", var,
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_env_vars()
    if _HAS_SPEC_DRIVEN:
        enable_run_log()
    load_model_catalog()

    cleanup_old_temp_files()
    cleanup_task = schedule_cleanup()

    app.state.github_sessions = GitHubSessions.create(get_settings())
    app.state.agent_simulator = AgentSimulatorState.create(get_settings())
    app.state.kg_consistency_slots = consistency_check_slots()
    app.state.sdmx_import_slots = sdmx_import_slots()
    app.state.semantic_check_slots = semantic_check_slots()

    smart_gen_sweeper = None
    durable_run_sweeper = None

    if _HAS_SPEC_DRIVEN:
        from besser.utilities.web_modeling_editor.backend.services.spec_driven import SpecDrivenRuntime
        runtime = SpecDrivenRuntime.create(get_settings())
        app.state.spec_driven = runtime
        logger.info("Spec-driven runtime started (%d run slots)", get_settings().llm_max_concurrent_runs)
        await runtime.registry.restore_persisted()
        smart_gen_sweeper = asyncio.create_task(
            runtime.registry.periodic_sweep(),
            name="spec-driven-registry-sweeper",
        )
        durable_run_sweeper = asyncio.create_task(
            runtime.durable_runs.periodic_sweep(get_settings().llm_download_ttl_seconds),
            name="spec-driven-durable-run-sweeper",
        )

    yield

    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass

    if _HAS_SPEC_DRIVEN and smart_gen_sweeper and durable_run_sweeper:
        smart_gen_sweeper.cancel()
        durable_run_sweeper.cancel()
        try:
            await smart_gen_sweeper
        except asyncio.CancelledError:
            pass
        try:
            await durable_run_sweeper
        except asyncio.CancelledError:
            pass
        app.state.spec_driven.close()
        logger.info("Spec-driven runtime stopped")


# Initialize FastAPI application
app = FastAPI(
    title="BESSER Backend API",
    description="Backend services for web modeling editor",
    version=API_VERSION,
    lifespan=lifespan,
)

# Security middlewares (applied before CORS so headers are set on all responses)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)

# Configure CORS middleware
_cors_env = get_settings().cors_origins
ALLOWED_ORIGINS = [origin.strip() for origin in _cors_env.split(",") if origin.strip()] if _cors_env else DEFAULT_CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-GitHub-Session", "Content-Disposition",
                   "Authorization", "Idempotency-Key"],
    expose_headers=["Content-Disposition", "X-BESSER-Run-Id"],
)

# Request logging middleware (outermost)
setup_middleware(app)

# Include GitHub OAuth and deployment routers
app.include_router(github_oauth.router, prefix="/besser_api")
if _HAS_GITHUB_DEPLOY_ROUTER:
    app.include_router(github_deploy_api.router, prefix="/besser_api")

# Include core application routers
app.include_router(generation_router.router)
app.include_router(conversion_router.router)
app.include_router(validation_router.router)
app.include_router(deployment_router.router)

# Include optional routers (present when the corresponding service is installed)
if _HAS_KG_ROUTER:
    app.include_router(kg_router.router)
    app.include_router(kg_router.legacy_router)

if _HAS_SPEC_DRIVEN_ROUTER:
    app.include_router(spec_driven_router.router)

if _HAS_TELEMETRY_ROUTER:
    app.include_router(telemetry_router.router)

if _HAS_AGENT_SIMULATOR_ROUTER:
    app.include_router(agent_simulator_router.router)


# Exception handlers
_REDACTED_VALIDATION_ERROR_KEYS = frozenset({"input", "ctx"})


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(request, exc):
    errors = [
        {key: value for key, value in error.items() if key not in _REDACTED_VALIDATION_ERROR_KEYS}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


@app.exception_handler(ConversionError)
async def conversion_error_handler(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(ValidationError)
async def validation_error_handler(request, exc):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(GenerationError)
async def generation_error_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


# Health check endpoint
@app.get("/health")
async def health_check():
    """Simple health check for load balancers and monitoring."""
    logger.debug("Health check requested")
    return {"status": "ok"}


# API Root Endpoint
@app.get("/besser_api/", response_model=ApiInfoResponse)
def get_api_root():
    """Get API root information."""
    return {
        "message": "BESSER Backend API",
        "version": API_VERSION,
        "besser_version": get_besser_version(),
        "besser_build": get_build_sha(),
        "supported_generators": list(SUPPORTED_GENERATORS.keys()),
        "endpoints": {
            "generate": "/besser_api/generate-output",
            "generate_from_project": "/besser_api/generate-output-from-project",
            "deploy": "/besser_api/deploy-app",
            "export_buml": "/besser_api/export-buml",
            "export_project": "/besser_api/export-project-as-buml",
            "get_project_json_model": "/besser_api/get-project-json-model",
            "get_json_model": "/besser_api/get-json-model",
            "validate_diagram": "/besser_api/validate-diagram",
        }
    }


def run(host: str = "0.0.0.0", port: int = 9000, log_level: str = "info") -> None:
    """Serve ``app`` with uvicorn until interrupted."""
    import uvicorn
    uvicorn.run(app, host=host, port=port, log_level=log_level)


def main(argv: Optional[list] = None) -> None:
    """Parse ``--host`` / ``--port`` / ``--log-level`` and run the server."""
    from besser.utilities.web_modeling_editor.backend.cli import build_parser
    args = build_parser().parse_args(argv)
    run(host=args.host, port=args.port, log_level=args.log_level)


# Main application entry point
if __name__ == "__main__":
    main()
