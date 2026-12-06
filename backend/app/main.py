from fastapi import FastAPI
from app.routers.auth import router as auth_router
from app.routers.profile import router as profile_router
from app.routers.events import router as events_router
app = FastAPI(
    title="SocialCampus API",
    description="A university student social networking platform.",
    version="0.1.0"
)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(events_router)
@app.get("/")
async def root():
    return {
        "message": "Welcome to SocialCampus API"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }