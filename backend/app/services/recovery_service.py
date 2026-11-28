
import logging

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import Job, Node
from app.core.clock import (
    initialize_clock,
    get_current_time
)
from app.services.scheduler import schedule_jobs


logger = logging.getLogger(__name__)


def recover_application_state(db: Session) -> dict:

    # Initialize only if no simulation state exists.
    initialize_clock(db)

    current_time = get_current_time(db)

    logger.info(
        "Recovering application at simulation time %s",
        current_time
    )

    # Process any pending events and resume scheduling.
    schedule_jobs(db)

    queued_jobs = db.scalar(
        select(func.count(Job.id)).where(
            Job.status == "queued"
        )
    )

    running_jobs = db.scalar(
        select(func.count(Job.id)).where(
            Job.status == "running"
        )
    )

    alive_nodes = db.scalar(
        select(func.count(Node.id)).where(
            Node.status.in_(["starting", "ready"])
        )
    )

    recovery_summary = {
        "current_time": current_time,
        "queued_jobs": queued_jobs,
        "running_jobs": running_jobs,
        "alive_nodes": alive_nodes
    }

    logger.info(
        "Application recovery completed: %s",
        recovery_summary
    )

    return recovery_summary
