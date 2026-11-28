
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.database import get_db
from app.core.clock import get_current_time
from app.services.scheduler import schedule_jobs
from app.services.simulation_service import (
    advance_simulation as advance_simulation_time
)


router = APIRouter(
    prefix="/simulation",
    tags=["Simulation"]
)


class AdvanceRequest(BaseModel):
    seconds: int = Field(gt=0, le=7 * 24 * 3600)


@router.get("/time")
def simulation_time(
    db: Session = Depends(get_db)
):
    return {
        "current_time": get_current_time(db)
    }


@router.post("/advance")
def advance_simulation_endpoint(
    request: AdvanceRequest,
    db: Session = Depends(get_db)
):
    try:
        current_time = advance_simulation_time(
            db,
            request.seconds
        )

        return {
            "current_time": current_time,
            "advanced_seconds": request.seconds
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


@router.post("/run-scheduler")
def run_scheduler(
    db: Session = Depends(get_db)
):
    schedule_jobs(db)

    return {
        "message": "Scheduler executed",
        "current_time": get_current_time(db)
    }
