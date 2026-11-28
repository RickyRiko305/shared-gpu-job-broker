
import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base

from app.models import (
    Job,
    Node,
    SimulationState
)

from app.schemas import JobCreate

from app.core.config import (
    SchedulingPolicy,
    scheduler_config
)

from app.services.job_service import submit_job

from app.services import scheduler

from app.provider.fake_provider import LaunchResult


START_TIME = 1700000000


@pytest.fixture
def policy_db(monkeypatch):

    engine = create_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(bind=engine)

    SessionFactory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )

    def mock_launch_node(
        node_type,
        current_time,
        attempt
    ):

        return LaunchResult(
            provider_node_id=f"fake-node-{attempt:05d}",
            ready_at=current_time + 300,
            failure_at=None
        )

    monkeypatch.setattr(
        scheduler.provider,
        "launch_node",
        mock_launch_node
    )

    with SessionFactory() as db:

        state = SimulationState(
            id=1,
            current_time=START_TIME,
            provider_attempts=0,
            next_provider_retry_at=0,
            launch_backoff_seconds=30,
            last_scheduled_team=None
        )

        db.add(state)
        db.commit()

        yield db

    engine.dispose()


def create_job(
    db,
    key,
    team,
    priority="normal",
    gpus=1
):

    job_data = JobCreate(
        team=team,
        gpus=gpus,
        estimated_minutes=10,
        priority=priority,
        idempotency_key=key
    )

    job, created = submit_job(
        db,
        job_data
    )

    return job


def test_fifo_ignores_priority(
    policy_db,
    monkeypatch
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        SchedulingPolicy.FIFO
    )

    monkeypatch.setattr(
        scheduler,
        "MAX_NODES",
        1
    )

    first_job = create_job(
        policy_db,
        key="fifo-001",
        team="vision",
        priority="low"
    )

    second_job = create_job(
        policy_db,
        key="fifo-002",
        team="vision",
        priority="high"
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(first_job)
    policy_db.refresh(second_job)

    assert first_job.node_id is not None
    assert second_job.node_id is None



def test_round_robin_respects_priority(
    policy_db,
    monkeypatch
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        SchedulingPolicy.ROUND_ROBIN
    )

    monkeypatch.setattr(
        scheduler,
        "MAX_NODES",
        1
    )

    first_job = create_job(
        policy_db,
        key="rr-priority-001",
        team="vision",
        priority="low"
    )

    second_job = create_job(
        policy_db,
        key="rr-priority-002",
        team="vision",
        priority="high"
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(first_job)
    policy_db.refresh(second_job)

    assert first_job.node_id is None
    assert second_job.node_id is not None



def test_fifo_across_teams(
    policy_db,
    monkeypatch
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        SchedulingPolicy.FIFO
    )

    monkeypatch.setattr(
        scheduler,
        "MAX_NODES",
        1
    )

    first_job = create_job(
        policy_db,
        key="fifo-team-001",
        team="vision"
    )

    second_job = create_job(
        policy_db,
        key="fifo-team-002",
        team="nlp"
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(first_job)
    policy_db.refresh(second_job)

    assert first_job.node_id is not None
    assert second_job.node_id is None



def test_round_robin_team_rotation(
    policy_db,
    monkeypatch
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        SchedulingPolicy.ROUND_ROBIN
    )

    monkeypatch.setattr(
        scheduler,
        "MAX_NODES",
        1
    )

    state = policy_db.get(
        SimulationState,
        1
    )

    state.last_scheduled_team = "vision"

    policy_db.commit()

    vision_job = create_job(
        policy_db,
        key="rr-team-001",
        team="vision"
    )

    nlp_job = create_job(
        policy_db,
        key="rr-team-002",
        team="nlp"
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(vision_job)
    policy_db.refresh(nlp_job)

    assert vision_job.node_id is None
    assert nlp_job.node_id is not None




@pytest.mark.parametrize(
    "policy",
    [
        SchedulingPolicy.ROUND_ROBIN,
        SchedulingPolicy.FIFO
    ]
)
def test_policy_preserves_team_isolation(
    policy_db,
    monkeypatch,
    policy
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        policy
    )

    first_job = create_job(
        policy_db,
        key="isolation-001",
        team="vision",
        gpus=2
    )

    second_job = create_job(
        policy_db,
        key="isolation-002",
        team="nlp",
        gpus=2
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(first_job)
    policy_db.refresh(second_job)

    assert first_job.node_id is not None
    assert second_job.node_id is not None

    assert (
        first_job.node_id
        != second_job.node_id
    )

    first_node = policy_db.get(
        Node,
        first_job.node_id
    )

    second_node = policy_db.get(
        Node,
        second_job.node_id
    )

    assert first_node.team == "vision"
    assert second_node.team == "nlp"




def test_fifo_skips_unallocatable_job(
    policy_db,
    monkeypatch
):

    monkeypatch.setattr(
        scheduler_config,
        "scheduling_policy",
        SchedulingPolicy.FIFO
    )

    monkeypatch.setattr(
        scheduler,
        "MAX_NODES",
        1
    )

    existing_job = create_job(
        policy_db,
        key="fifo-existing-001",
        team="vision",
        gpus=2
    )

    scheduler.schedule_jobs(policy_db)

    blocked_job = create_job(
        policy_db,
        key="fifo-blocked-001",
        team="nlp",
        gpus=1
    )

    eligible_job = create_job(
        policy_db,
        key="fifo-eligible-001",
        team="vision",
        gpus=2
    )

    scheduler.schedule_jobs(policy_db)

    policy_db.refresh(existing_job)
    policy_db.refresh(blocked_job)
    policy_db.refresh(eligible_job)

    # NLP cannot share Vision's node.
    assert blocked_job.node_id is None

    # Vision can use the remaining two GPUs.
    assert (
        eligible_job.node_id
        == existing_job.node_id
    )

    nodes = policy_db.scalars(
        select(Node)
    ).all()

    assert len(nodes) == 1
