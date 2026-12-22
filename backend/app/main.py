from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.auth import router as auth_router
from app.api.body_metrics import router as body_metrics_router
from app.api.coach import router as coach_router
from app.api.diary import router as diary_router
from app.api.foods import router as foods_router
from app.api.kitchen import router as kitchen_router
from app.api.planning import router as planning_router
from app.api.profile import router as profile_router
from app.api.recipes import router as recipes_router
from app.api.scanner import router as scanner_router
from app.api.marketplace import router as marketplace_router
from app.api.sync import router as sync_router
from app.api.water import router as water_router
from app.api.workouts import router as workouts_router
from app.core.config import safe_database_summary, settings
from app.db.session import check_database_connection, engine

logger = logging.getLogger("nutriscan.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db_info = safe_database_summary(settings.database_url)
    logger.info(
        "NutriScan API starting env=%s db_scheme=%s db_host=%s pooler=%s ai_configured=%s",
        settings.environment,
        db_info["scheme"],
        db_info["host"],
        db_info["pooler"],
        bool(settings.gemini_api_key),
    )
    try:
        yield
    finally:
        logger.info("NutriScan API shutting down; disposing database connection pool")
        engine.dispose()


app = FastAPI(
    title="NutriScan AI API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)

if settings.behind_trusted_proxy and settings.trusted_proxies:
    app.add_middleware(
        ProxyHeadersMiddleware,
        trusted_hosts=settings.trusted_proxies,
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=bool(settings.cors_origins),
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    # Log only exception class name so database DSNs, tokens, or payloads never reach logs/clients.
    logger.error("Unhandled server exception type=%s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(recipes_router, prefix="/api/v1/recipes", tags=["recipes"])
app.include_router(foods_router)
app.include_router(diary_router)
app.include_router(water_router)
app.include_router(body_metrics_router)
app.include_router(workouts_router)
app.include_router(kitchen_router)
app.include_router(planning_router)
app.include_router(sync_router)
app.include_router(coach_router)
app.include_router(scanner_router)
app.include_router(marketplace_router, prefix="/api/v1/marketplace", tags=["marketplace"])


@app.get("/health")
def health_check():
    return {
        "success": True,
        "status": "ok",
        "environment": settings.environment,
        "message": "NutriScan AI backend is running",
    }


@app.get("/health/ready")
@app.get("/ready")
def readiness_check():
    ok, error = check_database_connection()
    if not ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "success": False,
                "status": "unavailable",
                "database": "error",
                "error": error or "DatabaseError",
            },
        )
    return {
        "success": True,
        "status": "ready",
        "database": "ok",
        "environment": settings.environment,
    }
