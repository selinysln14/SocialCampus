from fastapi import FastAPI

app = FastAPI(
    title="SocialCampus API",
    description="A university student social networking platform.",
    version="0.1.0"
)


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