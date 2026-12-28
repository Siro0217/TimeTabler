from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import schedule, notifications

app = FastAPI(title="TimeTabler API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(schedule.router, prefix="/api/schedule", tags=["Schedule"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}