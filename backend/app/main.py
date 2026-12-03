from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routes import (
    agents,
    auth,
    businesses,
    graph,
    health,
    marketing,
    metrics,
    negotiations,
    network,
    onboarding,
)

settings = get_settings()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="GuildForge API",
    description="Cost-Aware Agentic Network for Collaborative Economic Growth",
    version="0.1.0",
)

origins = (
    ["*"]
    if settings.cors_origins.strip() == "*"
    else [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(network.router)
app.include_router(negotiations.router)
app.include_router(onboarding.router)
app.include_router(marketing.router)
app.include_router(businesses.router)
app.include_router(graph.router)
app.include_router(agents.router)
app.include_router(metrics.router)
