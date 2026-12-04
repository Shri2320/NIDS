from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from config import get_settings
from database import init_db, async_session_maker
from services import runtime_state
from routers import packets, alerts, threat_actors, metrics, websocket, geo, control

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    # Make sure the lifetime counters exist (seeded from the DB on first run)
    try:
        async with async_session_maker() as session:
            await runtime_state.seed_counters(session)
    except Exception as exc:  # Redis may still be starting - metrics will retry
        print(f"Counter seeding skipped: {exc}")
    yield


app = FastAPI(
    title="NetSec Analysis API",
    description="Real-time Network Threat Detection Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(packets.router)
app.include_router(alerts.router)
app.include_router(threat_actors.router)
app.include_router(metrics.router)
app.include_router(websocket.router)
app.include_router(geo.router)
app.include_router(control.router)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/")
async def root():
    return {"message": "NetSec Analysis API", "version": "0.1.0"}