from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.profile import router as profile_router
from app.api.recipes import router as recipes_router
from app.core.config import settings


app = FastAPI(
    title="NutriScan AI API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(recipes_router, prefix="/api/v1/recipes", tags=["recipes"])


@app.get("/health")
def health_check():
    return {
        "success": True,
        "message": "NutriScan AI backend is running",
    }