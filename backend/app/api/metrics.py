from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db

from app.services.billing_service import (
    get_cost_summary
)

from app.services.metrics_service import (
    get_performance_summary
)


router = APIRouter(
    prefix="/metrics",
    tags=["Metrics"]
)


@router.get("/cost")
def get_cost_metrics(
    db: Session = Depends(get_db)
):

    return get_cost_summary(db)


@router.get("/summary")
def get_metrics_summary(
    db: Session = Depends(get_db)
):

    return get_performance_summary(db)