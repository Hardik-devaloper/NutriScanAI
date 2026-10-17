from fastapi import FastAPI

from app.api.auth import router as auth_router


app = FastAPI(
    title="NutriScan AI API",
    version="1.0.0",
)


app.include_router(auth_router)


@app.get("/health")
def health_check():
    return {
        "success": True,
        "message": "NutriScan AI backend is running",
    }