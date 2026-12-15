from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers.auth import router as auth_router
from app.routers.profile import router as profile_router
from app.routers.events import router as events_router
from app.routers.blocks import router as blocks_router
from app.routers.messages import router as messages_router
from app.routers.chat_ws import router as chat_ws_router
from app.routers.discovery import router as discovery_router
from app.routers.clubs import router as clubs_router
from app.routers.admin import router as admin_router
from app.routers.follows import router as follows_router
from app.routers.notifications import router as notifications_router
app = FastAPI(
    title="SocialCampus API",
    description="A university student social networking platform.",
    version="0.1.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(events_router)
app.include_router(blocks_router)
app.include_router(messages_router)
app.include_router(chat_ws_router)
app.include_router(discovery_router)
app.include_router(clubs_router)
app.include_router(admin_router)
app.include_router(follows_router)
app.include_router(notifications_router)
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