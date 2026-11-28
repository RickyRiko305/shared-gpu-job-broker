
import time

from sqlalchemy.orm import Session

from app.models import SimulationState


def initialize_clock(db: Session) -> None:
    state = db.get(SimulationState, 1)

    if state is None:
        state = SimulationState(
            id=1,
            current_time=int(time.time()),
            provider_attempts=0,
            next_provider_retry_at=0,
            launch_backoff_seconds=30,
            last_scheduled_team=None
        )
        db.add(state)
        db.commit()


def get_current_time(db: Session) -> int:
    state = db.get(SimulationState, 1)

    if state is None:
        initialize_clock(db)
        state = db.get(SimulationState, 1)

    return state.current_time


def advance_clock(db: Session, seconds: int) -> int:
    if seconds < 0:
        raise ValueError("Clock cannot move backwards")

    state = db.get(SimulationState, 1)

    if state is None:
        initialize_clock(db)
        state = db.get(SimulationState, 1)

    state.current_time += seconds

    db.commit()

    return state.current_time
