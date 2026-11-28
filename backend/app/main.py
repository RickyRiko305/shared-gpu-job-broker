
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine, SessionLocal
from app.api.jobs import router as jobs_router
from app.core.clock import initialize_clock
from app.api.simulation import router as simulation_router
from app.api.nodes import router as nodes_router
from app.api.metrics import router as metrics_router
from contextlib import asynccontextmanager

from app.database import Base, engine, SessionLocal
from app.services.recovery_service import (
    recover_application_state
)


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     Base.metadata.create_all(bind=engine)

#     with SessionLocal() as db:
#         initialize_clock(db)

#     yield


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Create database tables if they do not exist.
    Base.metadata.create_all(bind=engine)

    # Recover previously persisted application state.
    with SessionLocal() as db:
        recover_application_state(db)

    yield

# app = FastAPI(
#     title="Northwind Labs - GPU Job Broker",
#     description="Shared GPU Job Scheduling Service",
#     version="1.0.0",
#     lifespan=lifespan
# )

app = FastAPI(
    title="Shared GPU Job Broker",
    lifespan=lifespan
)

app.include_router(jobs_router)
app.include_router(simulation_router)
app.include_router(nodes_router)
app.include_router(metrics_router)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "gpu-job-broker"
    }
